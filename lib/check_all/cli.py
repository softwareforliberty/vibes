"""check-all's command: run the slow tests, once for each tree.

    check-all [--passed] [--tree <dir>]

Runs the project's `scripts/check --all` in the repository holding <dir>
(the current directory by default), unless it already passed on the same
files: the tree of HEAD. Each tree that passed is kept, one a line, in
vibes-check-all-passed in the repository's shared git folder, so every
worktree of it shares them, such as a builder's worktree and the main
checkout after it joins. A tree that failed is run again every time.

The working tree must be clean, so that the tree that's run is the one
that's recorded; check-all refuses one with changes, staged or not, or
with untracked files. It prints the run's output, between lines with the
time it started and the time and seconds it ended (lib/timing), then one
line:

    PASSED <tree>             it ran and passed
    PASSED <tree> (already)   it passed on this tree before, so didn't run
    FAILED <tree>             it ran and failed
    CHANGED <tree>            it passed, but the files changed while it ran,
                              so nothing is recorded

Exits 0 for PASSED, 1 for FAILED or CHANGED, and 2 on an error, such as no
repository, no executable scripts/check or a working tree with changes.

With --passed it runs nothing: it prints the tree, and exits 0, when the
working tree is clean and its tree passed before, and otherwise prints
nothing and exits 1. A project's scripts/audit can then skip the slow
tests that check-all already passed on the same files: the vibe workflow
hands it the tree in VIBES_CHECK_ALL_PASSED.

scripts/check is the script the project's .vibes-entry-points names for
the gate, when it names one.

On a tree the commit gate already passed in full, as it records in
vibes-gate-full-trees in the shared git folder, it runs `scripts/check
--slow` instead: only the slow tests, since the gate ran the static checks
and the fast tests on those very files. A script without `--slow` exits
2 for it, and check-all then runs `--all`.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from entry_points import EntryPointsError, load
from timing import timed
from unsigned_git import unsigned

RECORD = "vibes-check-all-passed"
# The most trees kept; the oldest go first.
KEEP = 200
# The trees the commit gate passed in full, which it keeps in the same
# shared git folder (hooks/lib/commit_gate.sh's GATE_FULL_TREES_FILE).
GATE_FULL_TREES = "vibes-gate-full-trees"
# What scripts/check exits with for a mode it doesn't have.
USAGE_ERROR = 2
# Runs a heavy command in one of the slots every worktree shares.
HEAVY_SLOT = Path(__file__).resolve().parents[2] / "bin" / "heavy-slot"


def git(root: Path, *args: str) -> str:
    """The output of a git command in the repository, without its newline."""
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def state(root: Path) -> tuple[str, str]:
    """HEAD's tree, and git's short status of the working tree."""
    return (
        git(root, "rev-parse", "HEAD^{tree}"),
        git(root, "status", "--porcelain", "--untracked-files=normal"),
    )


def record_path(root: Path) -> Path:
    common = Path(git(root, "rev-parse", "--git-common-dir"))
    return (common if common.is_absolute() else root / common) / RECORD


def gate_passed(root: Path) -> list[str]:
    """The trees the commit gate passed in full, as it records them."""
    return passed(record_path(root).with_name(GATE_FULL_TREES))


def passed(record: Path) -> list[str]:
    try:
        return record.read_text(encoding="utf-8").split()
    except OSError:
        return []


USAGE = "usage: check-all [--passed] [--tree <dir>]"


def parse(argv: list[str]) -> tuple[bool, Path] | None:
    """Whether --passed was given, and the folder; None for a usage error."""
    query, folder, rest = False, None, list(argv)
    while rest:
        arg = rest.pop(0)
        if arg == "--passed" and not query:
            query = True
        elif arg == "--tree" and folder is None and rest:
            folder = Path(rest.pop(0))
        else:
            return None
    return query, folder or Path(os.getcwd())


def run_check(check: Path, name: str, mode: str, root: Path) -> int:
    """Runs the gate's script in the mode given, timed, in a slot for heavy
    runs (bin/heavy-slot), and returns its status.
    """
    with timed(f"{name} {mode}"):
        return subprocess.run(
            [str(HEAVY_SLOT), "run", "the slow tests", "--", str(check), mode],
            cwd=root,
            check=False,
            env=unsigned(os.environ),
        ).returncode


def main(argv: list[str]) -> int:
    parsed = parse(argv)
    if parsed is None:
        print(USAGE, file=sys.stderr)
        return 2
    query, start = parsed
    try:
        root = Path(git(start, "rev-parse", "--show-toplevel"))
        tree, status = state(root)
    except (subprocess.CalledProcessError, OSError):
        print(
            f"check-all: {start} isn't in a git repository with a commit",
            file=sys.stderr,
        )
        return 2
    if query:
        if status or tree not in passed(record_path(root)):
            return 1
        print(tree)
        return 0
    try:
        name = load(root).script("gate")
    except EntryPointsError as error:
        print(f"check-all: {error}", file=sys.stderr)
        return 2
    check = root / name
    if not os.access(check, os.X_OK):
        print(f"check-all: {root} has no executable {name}", file=sys.stderr)
        return 2
    if status:
        print(
            "check-all: the working tree has changes; commit or stash "
            "them first, so the files run are the ones recorded:\n" + status,
            file=sys.stderr,
        )
        return 2
    record = record_path(root)
    trees = passed(record)
    if tree in trees:
        print(f"PASSED {tree} (already)")
        return 0
    mode = "--slow" if tree in gate_passed(root) else "--all"
    status_code = run_check(check, name, mode, root)
    if mode == "--slow" and status_code == USAGE_ERROR:
        print(f"check-all: {name} has no --slow, so it runs --all")
        status_code = run_check(check, name, "--all", root)
    if status_code != 0:
        print(f"FAILED {tree}")
        return 1
    if state(root) != (tree, ""):
        print(f"CHANGED {tree}")
        return 1
    trees = [t for t in passed(record) if t != tree] + [tree]
    record.write_text("\n".join(trees[-KEEP:]) + "\n", encoding="utf-8")
    print(f"PASSED {tree}")
    return 0
