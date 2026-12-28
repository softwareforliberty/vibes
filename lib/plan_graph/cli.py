"""plan-graph's command.

    plan-graph <rebuild-plan.md> [--done <batches>] [--running <batches>]
               [--root <dir>]

Reads the batch list at the top of a rebuild plan, under `## Batches`, where
each batch says what it waits for and what it touches:

    1. [Gate and parser](#batch-1-gate-and-parser) (9 entries)
       After: none
       Touches: scripts/check, src/parser/

`After:` names the batches it needs finished first, or `none`; without the
line, a batch waits for the one before it. `Touches:` names the files and
directories, ending in `/`, it changes; without the line, it touches
everything, so it never runs beside another. A `Reads:` line names the
files and directories of existing code it reads or changes, which are
counted in `--root`, the current directory by default. Prints:

    READY: 2, 3        the batches that can start now
    WIDTH: 2           the most batches that could ever run at once
    READS: 2=2500      the lines of existing code each batch reads
    MAP: 2             the batches that read enough to need a code map
    PROBLEMS:          two batches that could run at once but touch the
    - ...              same path, a cycle, a batch that doesn't exist, or
                       one that reads more than a builder's context holds

Batches done or running are given as comma-separated numbers. Exits 0, 1
when there are problems, and 2 on an error.
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Sequence

BATCH = re.compile(r"^(\d+)\.\s")
FIELD = re.compile(r"^\s+(?:-\s+)?(After|Touches|Reads):\s*(.*)$", re.IGNORECASE)
EVERYTHING = "*"
# The most lines of existing code one builder can read. On Solibre, a
# builder's context held about 366,000 tokens, of which code reading took
# about 42%; a quarter of the builders filled it and stopped, and most of
# their code reading went to files they had already read. At about 12
# tokens a line, each read two or three times, that share holds about
# 6,000 lines.
READ_BUDGET = 6000
# A batch reading more than this gets a code map first.
MAP_FROM = 2000


class Plan:
    """A plan's batches in order, and what each waits for, touches and
    reads.
    """

    def __init__(self) -> None:
        self.order: list[int] = []
        self.after: dict[int, set[int]] = {}
        self.touches: dict[int, list[str]] = {}
        self.reads: dict[int, list[str]] = {}


def _paths(value: str) -> list[str]:
    return [p.strip().strip("`") for p in value.split(",") if p.strip()]


def parse(text: str) -> Plan:
    """The plan's batch list."""
    plan = Plan()
    order, after, touches = plan.order, plan.after, plan.touches
    section = re.search(
        r"^## Batches\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL
    )
    if not section:
        raise ValueError("no `## Batches` section")
    current: int | None = None
    for line in section.group(1).splitlines():
        start = BATCH.match(line)
        if start:
            current = int(start.group(1))
            order.append(current)
            continue
        field = FIELD.match(line)
        if field and current is not None:
            name, value = field.group(1).lower(), field.group(2).strip()
            if name == "after":
                after[current] = {int(n) for n in re.findall(r"\d+", value)}
            elif name == "touches":
                touches[current] = _paths(value)
            else:
                plan.reads[current] = _paths(value)
    if not order:
        raise ValueError("no batches listed under `## Batches`")
    for index, batch in enumerate(order):
        after.setdefault(batch, {order[index - 1]} if index else set())
        touches.setdefault(batch, [EVERYTHING])
    return plan


def _lines_in(path: str) -> int:
    """A text file's lines; a binary or unreadable file has none."""
    try:
        with open(path, "rb") as stream:
            data = stream.read()
    except OSError:
        return 0
    return 0 if b"\0" in data else data.count(b"\n")


def lines_read(root: str, paths: list[str]) -> int:
    """The lines in the files the paths name, each counted once, a
    directory's files included and hidden ones skipped. A path that
    doesn't exist yet has none.
    """
    files: set[str] = set()
    for path in paths:
        full = os.path.normpath(os.path.join(root, path))
        if os.path.isfile(full):
            files.add(full)
        for top, dirs, names in os.walk(full):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            files.update(os.path.join(top, n) for n in names if not n.startswith("."))
    return sum(_lines_in(f) for f in files)


def reading(plan: Plan, root: str) -> tuple[list[str], list[str]]:
    """The lines about what each batch reads, and the batches that read
    too much.
    """
    counts = {b: lines_read(root, plan.reads[b]) for b in plan.order if b in plan.reads}
    if not counts:
        return [], []
    mapped = [b for b, n in counts.items() if MAP_FROM < n <= READ_BUDGET]
    lines = [f"READS: {', '.join(f'{b}={n}' for b, n in counts.items())}"]
    if mapped:
        lines.append(f"MAP: {', '.join(map(str, mapped))}")
    problems = [
        f"batch {b} reads {n} lines of existing code, over the {READ_BUDGET} "
        "one builder's context holds: split it"
        for b, n in counts.items()
        if n > READ_BUDGET
    ]
    return lines, problems


def overlap(a: list[str], b: list[str]) -> str | None:
    """A path both lists touch, counting a directory as everything in it."""
    for one in a:
        for other in b:
            if EVERYTHING in (one, other):
                return (
                    "everything"
                    if one == other
                    else (other if one == EVERYTHING else one)
                )
            if (
                one == other
                or (one.endswith("/") and other.startswith(one))
                or (other.endswith("/") and one.startswith(other))
            ):
                return one if len(one) >= len(other) else other
    return None


def reach(after: dict[int, set[int]]) -> dict[int, set[int]]:
    """Every batch each one waits for, directly or not."""
    found: dict[int, set[int]] = {}

    def visit(batch: int, path: tuple[int, ...]) -> set[int]:
        if batch in path:
            raise ValueError(
                "a cycle: "
                + " after ".join(map(str, (*path[path.index(batch) :], batch)))
            )
        if batch not in found:
            below: set[int] = set()
            for need in after.get(batch, set()):
                below |= {need} | visit(need, (*path, batch))
            found[batch] = below
        return found[batch]

    for batch in after:
        visit(batch, ())
    return found


def width(order: list[int], after: dict[int, set[int]]) -> int:
    """The most batches that run at once when each starts as soon as it
    can and all take the same time.
    """
    level: dict[int, int] = {}
    for batch in order:
        level[batch] = 1 + max((level.get(n, 0) for n in after[batch]), default=0)
    counts: dict[int, int] = {}
    for value in level.values():
        counts[value] = counts.get(value, 0) + 1
    return max(counts.values())


def report(
    text: str, done: set[int], running: set[int], root: str = "."
) -> tuple[list[str], list[str]]:
    """The lines to print, and the problems found."""
    plan = parse(text)
    order, after, touches = plan.order, plan.after, plan.touches
    problems = [
        f"batch {batch} waits for batch {need}, which isn't listed"
        for batch in order
        for need in sorted(after[batch])
        if need not in order
    ]
    if problems:
        return [], problems
    try:
        below = reach(after)
    except ValueError as error:
        return [], [str(error)]
    for index, one in enumerate(order):
        for other in order[index + 1 :]:
            if one in below[other] or other in below[one]:
                continue
            path = overlap(touches[one], touches[other])
            if path:
                problems.append(
                    f"batches {one} and {other} both touch "
                    f"{path}, and neither waits for the other"
                )
    ready = [
        b
        for b in order
        if b not in done
        and b not in running
        and after[b] <= done
        and not any(overlap(touches[b], touches[r]) for r in running)
    ]
    lines = [
        f"READY: {', '.join(map(str, ready)) or 'none'}",
        f"WIDTH: {width(order, after)}",
    ]
    read_lines, read_problems = reading(plan, root)
    return lines + read_lines, problems + read_problems


def _numbers(value: str) -> set[int]:
    return {int(n) for n in re.findall(r"\d+", value or "")}


def main(argv: Sequence[str] | None = None) -> int:
    args = list(argv or [])
    if not args or args[0].startswith("-"):
        print(
            "usage: plan-graph <rebuild-plan.md> [--done <batches>] "
            "[--running <batches>] [--root <dir>]",
            file=sys.stderr,
        )
        return 2
    path, rest = args[0], args[1:]
    options: dict[str, str] = {}
    while rest:
        if rest[0] not in ("--done", "--running", "--root") or len(rest) < 2:
            print(f"plan-graph: unknown argument {rest[0]}", file=sys.stderr)
            return 2
        options[rest[0]] = rest[1]
        rest = rest[2:]
    try:
        with open(path, encoding="utf-8") as stream:
            text = stream.read()
        lines, problems = report(
            text,
            _numbers(options.get("--done", "")),
            _numbers(options.get("--running", "")),
            options.get("--root", "."),
        )
    except (OSError, ValueError) as error:
        print(f"plan-graph: {error}", file=sys.stderr)
        return 2
    for line in lines:
        print(line)
    if problems:
        print("PROBLEMS:")
        for problem in problems:
            print(f"- {problem}")
        return 1
    return 0
