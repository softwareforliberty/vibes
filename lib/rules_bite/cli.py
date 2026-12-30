"""rules-bite's command: check each boundary rule in scripts/check still
fails on the breach that proved it.

    rules-bite [--staged | --changed <base> | --changed-between <old> <new>]

When a builder adds a rule to scripts/check, such as that only a
component's entry points may be imported from outside it, it proves the
rule bites by breaking it once, and keeps that breach as a patch in
scripts/breaches/<rule>.patch, committed with the rule. Each patch starts
with header lines, before its diff:

    Rule: the core never imports an edge
    Fails with: ==> core never imports edges failed (
    Reads: .importlinter src/core/*
    Check: core never imports edges
    Test: tests/test_layers.py

Rule and Fails with are required. Reads names, as patterns from the
repository root where * matches any characters, / included, the files
besides scripts/check and scripts/check-file that the rule depends on,
such as the config of the tool that enforces it. Check names the check to
run alone with `scripts/check --only <name>`; without it, a Fails with
line in the form "==> <name> failed" names it. Test names a test to run
with `scripts/test-one` instead, for a rule that is itself a test, one
test a line, as test-one takes it, spaces and all.

With no option, rules-bite proves every breach again. With --staged, the
gate's mode, it proves again only the breaches that what's staged
affects, and with --changed <base>, the vibe's, those that the branch's
commits since it left <base> affect: each breach whose own patch, or a
file its Reads line names, changed, and all of them when
scripts/check-file changed and scripts/check runs it. A change to
scripts/check counts for every breach with --changed, and with --staged
only for those whose check it could change, as check_change reads it, so
that a commit adding one check doesn't prove every other again. The
vibe's --changed then proves them all once, which catches a change
check_change missed.

With --changed-between <old> <new>, the vibe's after a clean rebase from
the base at <old> onto the base at <new>, it proves again only the
breaches that the base's own changes between the two affect, by the same
test as --changed, still on HEAD, the rebased code. The branch's own
changes were proved by its commits' gates, and the finish's --changed
proves them all again.

scripts/check, scripts/check-file and scripts/test-one stand for the
scripts the commit's .vibes-entry-points names, when it names others. A
change to the file, or to what its gate-tree line names, counts as one
to scripts/check-file. With --staged, a gate-tree file whose header names
the checks it feeds, as "# Gate check: <name>" lines, counts only for
those checks' breaches, as gate_steps reads it.

Every breach must also still fit the code, whether it's proved again or
not: its patch must apply, and a folder it adds a file to must exist, if
it existed when the breach was last changed. Otherwise the code has moved
away from the rule, and a breach recreating the old folder would still be
caught there while the moved code isn't. That costs a few git commands,
not a run of the checks.

A breach proved again is applied to a throwaway worktree of HEAD, or with
--staged, of what's staged, and checked there by the narrowest command it
can: `scripts/test-one` with its Test line, `scripts/check --only` with its
check, and the whole `scripts/check` otherwise, or when --only exits 2,
as a script without it does. VIBES_GATE_CHECKOUT names the checkout, as
in the gate's copy, unless it's already set, so a project's checks can
use what the checkout has already built, and VIBES_RULES_BITE is 1, so
they can tell a copy holding a breach from the gate's. Several breaches
are proved at once, each in a worktree of its own: as many as the
machine has processors, at most 4, or as VIBES_RULES_BITE_JOBS says.
The worktrees are removed at the end, and on SIGTERM or SIGHUP; each run
first removes those a run killed outright left, as its pid file shows. One line is
printed for each breach, in the order of their names:

    BITES <patch>       the check failed, saying what the patch expects
    MISSED <patch>      the check passed: the rule no longer catches it
    ELSEWHERE <patch>   the check failed, but not saying what's expected
    STALE <patch>       the breach no longer fits the code
    UNCHANGED <patch>   nothing it depends on changed, and it still fits

Then each breach that neither bites nor is unchanged is named again, last,
so that output cut to its tail still says why it failed:

    blocked by: STALE <patch> (.vibes/rules-bite/<name>.log)

Each breach proved again has its line after two with the time its run
started and the time and seconds it ended (lib/timing), and its output in
.vibes/rules-bite/<patch>.log, as does a stale breach's reason. When the
project has an executable scripts/check-cleanup, it runs in each worktree
just before the worktree is removed, to remove what the checks started
for it, such as a container; a failure is reported but changes no
verdict. Curly and straight quotes count as the same, since a tool's
quotes can depend on the locale. Prints NO BREACHES when there are none.
Exits 0 when every breach bites or is unchanged, or there are none, 1 when
any doesn't, and 2 on an error.
"""

from __future__ import annotations

import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path

from check_cleanup import clean_up
from entry_points import FILE, EntryPoints, EntryPointsError, from_text
from timing import timed
from unsigned_git import unsigned

from rules_bite.check_change import CheckChange, changed_checks
from rules_bite.gate_steps import step_checks

BREACHES = Path("scripts") / "breaches"
LOGS = Path(".vibes") / "rules-bite"
HEADER = re.compile(r"^(Rule|Fails with|Reads|Check|Test):\s*(.*?)\s*$")
# The line the commit-gate skill's check function prints for a failed check.
FAILED_CHECK = re.compile(r"==> (.+?) failed\b")
# A file the patch creates: its diff --git line, then "new file mode".
NEW_FILE = re.compile(r"^diff --git a/(\S+) b/\S+\nnew file mode ", re.MULTILINE)
# What --only and a script without it exit with on a usage error.
USAGE_ERROR = 2
TIMEOUT = 3600
# How many breaches are proved at once, at most, unless the variable says:
# a gate that bin/capacity didn't count runs them, perhaps beside another
# builder's.
MOST_JOBS = 4
JOBS_VARIABLE = "VIBES_RULES_BITE_JOBS"
USAGE = (
    "usage: rules-bite [--staged | --changed <base> | --changed-between <old> <new>]"
)
# Quotes a tool may print curly or straight, depending on the locale, as
# gfortran does: compared as straight ones.
QUOTES = str.maketrans(
    {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "`": "'"}
)

# What git sets for a hook, which would point the throwaway worktree's
# commands at the real repository's index and tree.
HOOK_VARIABLES = (
    "GIT_INDEX_FILE",
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_PREFIX",
    "GIT_OBJECT_DIRECTORY",
    "GIT_COMMON_DIR",
)


@dataclass(frozen=True)
class Breach:
    """A breach patch and what its header says."""

    path: str
    text: bytes
    fails: str
    reads: tuple[str, ...]
    check: str
    test: tuple[str, ...]

    @property
    def name(self) -> str:
        return Path(self.path).stem

    def commands(self, points: EntryPoints) -> list[list[str]]:
        """The commands to try in turn, narrowest first, with the scripts
        the entry points name.
        """
        gate = points.script("gate")
        if self.test:
            narrow = [[points.script("test-one"), *self.test]]
        elif self.check:
            narrow = [[gate, "--only", self.check]]
        else:
            narrow = []
        return [*narrow, [gate]]

    def depends_on(
        self,
        changed: frozenset[str],
        points: EntryPoints,
        checks: CheckChange | None = None,
        unused: frozenset[str] = frozenset(),
        steps: Mapping[str, frozenset[str]] | None = None,
    ) -> bool:
        """Whether changing the paths given could change the breach's
        verdict. A change to the gate's other files, such as scripts/check-file
        or what gate-tree names, can change any rule, unless it's in unused,
        files the gate never runs, or in steps, which names the checks a
        gate-tree file feeds, and the breach names another check; one to
        scripts/check, the rules of the checks that checks says it changes,
        or any without it.
        """
        gate = points.script("gate")
        if self.path in changed:
            return True
        for path in changed:
            if path == gate or path in unused or not points.changes_gate(path):
                continue
            named = (steps or {}).get(path)
            if named is None or not self.check or self.check in named:
                return True
        if gate in changed and (checks is None or checks.affects(self.check)):
            return True
        return any(
            fnmatchcase(path, pattern) for path in changed for pattern in self.reads
        )


def plain(text: str) -> str:
    return text.translate(QUOTES)


def git(*args: str, cwd: Path, env: dict[str, str] | None = None) -> str:
    found = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        env=env if env is not None else unsigned(os.environ),
    )
    if found.returncode != 0:
        raise RuntimeError(found.stderr.strip() or f"git {args[0]} failed")
    return found.stdout.strip()


def succeeds(*args: str, cwd: Path) -> bool:
    return (
        subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, check=False
        ).returncode
        == 0
    )


def parse(path: str, text: bytes) -> Breach:
    """The breach's header, which must name its rule and message."""
    fields: dict[str, list[str]] = {}
    for line in text.decode("utf-8", "replace").splitlines():
        if line.startswith("diff --git") or line.startswith("--- "):
            break
        match = HEADER.match(line)
        if match:
            fields.setdefault(match.group(1), []).append(match.group(2))
    rule = " ".join(fields.get("Rule", []))
    fails = " ".join(fields.get("Fails with", []))
    if not rule or not fails:
        raise ValueError(
            f"{path}: it needs a Rule: line and a Fails with: line before its diff"
        )
    named = FAILED_CHECK.search(fails)
    return Breach(
        path=path,
        text=text,
        fails=fails,
        reads=tuple(" ".join(fields.get("Reads", [])).split()),
        check=" ".join(fields.get("Check", [])) or (named.group(1) if named else ""),
        test=tuple(fields.get("Test", [])),
    )


def staged_commit(root: Path) -> str:
    """A commit holding what's staged, on top of HEAD when there is one,
    that no ref points to.
    """
    tree = git("write-tree", cwd=root)
    parent = (
        ["-p", "HEAD"] if succeeds("rev-parse", "--verify", "HEAD", cwd=root) else []
    )
    return git("commit-tree", tree, *parent, "-m", "Staged", cwd=root)


def changed_files(root: Path, before: str, commit: str) -> frozenset[str]:
    """The paths that differ between the two commits, a moved file as both
    of its paths; with no commit before, every path in the commit.
    """
    if before:
        listed = git("diff", "--name-only", "--no-renames", before, commit, cwd=root)
    else:
        listed = git("ls-tree", "-r", "--name-only", commit, cwd=root)
    return frozenset(listed.splitlines())


def checks_changed(
    root: Path, before: str, commit: str, gate: str
) -> CheckChange | None:
    """Which checks the commit's change to the gate's script, at the path
    given, changes, or None when either commit has none to compare.
    """
    versions = []
    for revision in (before, commit):
        if not revision or not succeeds(
            "cat-file", "-e", f"{revision}:{gate}", cwd=root
        ):
            return None
        versions.append(git("show", f"{revision}:{gate}", cwd=root))
    return changed_checks(*versions)


def text_at(root: Path, revision: str, path: str) -> str | None:
    """The file's text at the revision, or None when it has no such file."""
    if not revision or not succeeds("cat-file", "-e", f"{revision}:{path}", cwd=root):
        return None
    shown = subprocess.run(
        ["git", "show", f"{revision}:{path}"],
        cwd=root,
        capture_output=True,
        check=True,
    )
    return shown.stdout.decode("utf-8", "replace")


def steps_changed(
    root: Path, before: str, commit: str, paths: Iterable[str]
) -> dict[str, frozenset[str]]:
    """The checks that each of the gate-tree files given feeds, as its
    header names them in both commits, for those whose headers do.
    """
    found = {}
    for path in paths:
        named = step_checks(
            text_at(root, revision, path) for revision in (before, commit)
        )
        if named is not None:
            found[path] = named
    return found


def unused_by_gate(root: Path, commit: str, points: EntryPoints) -> frozenset[str]:
    """The file-check script, when the commit's gate script never names it.

    A rule is checked by scripts/check --only or scripts/test-one, so
    scripts/check-file changes a rule's verdict only when scripts/check
    runs it. A gate that names it, by path or by name, keeps it.
    """
    gate, file_check = points.script("gate"), points.script("file-check")
    if not succeeds("cat-file", "-e", f"{commit}:{gate}", cwd=root):
        return frozenset()
    text = git("show", f"{commit}:{gate}", cwd=root)
    return frozenset() if Path(file_check).name in text else frozenset({file_check})


def steps_in(changed: Iterable[str], points: EntryPoints) -> list[str]:
    """The changed files under what the gate-tree line names."""
    own = {points.script("gate"), points.script("file-check"), FILE}
    return [path for path in changed if path not in own and points.changes_gate(path)]


def entry_points_at(root: Path, commit: str) -> EntryPoints:
    """The entry points the commit's .vibes-entry-points names."""
    text = (
        git("show", f"{commit}:{FILE}", cwd=root)
        if succeeds("cat-file", "-e", f"{commit}:{FILE}", cwd=root)
        else ""
    )
    return from_text(text)


def commit_index(root: Path, commit: str, scratch: Path) -> dict[str, str]:
    """An environment whose git index holds the commit's tree, read once
    for every breach's check that its patch still applies.
    """
    env = {**unsigned(os.environ), "GIT_INDEX_FILE": str(scratch / "index")}
    git("read-tree", commit, cwd=root, env=env)
    return env


def misfit(
    root: Path, commit: str, breach: Breach, patch: Path, index: dict[str, str]
) -> str:
    """Why the breach no longer fits the commit's code, or "" if it does.
    index is commit_index's environment: a check leaves it as it was.
    """
    applied = subprocess.run(
        ["git", "apply", "--cached", "--check", str(patch)],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env=index,
    )
    if applied.returncode != 0:
        return f"the patch no longer applies:\n{applied.stderr}"
    written: str | None = None
    text = breach.text.decode("utf-8", "replace")
    for folder in sorted({str(Path(new).parent) for new in NEW_FILE.findall(text)}):
        if folder == "." or succeeds("cat-file", "-e", f"{commit}:{folder}", cwd=root):
            continue
        # Only a folder the commit lacks needs the commit that last
        # changed the breach, which walks the history.
        if written is None:
            written = git(
                "log", "-1", "--format=%H", commit, "--", breach.path, cwd=root
            )
        if written and succeeds("cat-file", "-e", f"{written}:{folder}", cwd=root):
            return (
                f"it adds a file to {folder}/, which the code had when the "
                "breach was written and has no longer: move the breach, and "
                "the rule if it names the folder, to where the code went.\n"
            )
    return ""


def run(
    work: Path,
    breach: Breach,
    patch: Path,
    log: Path,
    points: EntryPoints,
    *,
    fresh: bool = False,
) -> str:
    """Apply the breach to the worktree, run its check, and return the
    verdict. A worktree used before is first put back as the commit has
    it; a fresh one already is.
    """
    if not fresh:
        git("reset", "--hard", "--quiet", "HEAD", cwd=work)
        git("clean", "-fdq", cwd=work)
    applied = subprocess.run(
        ["git", "apply", "--whitespace=nowarn", str(patch)],
        cwd=work,
        capture_output=True,
        text=True,
        check=False,
    )
    if applied.returncode != 0:
        log.write_text(applied.stderr, encoding="utf-8")
        return "STALE"
    output, status = "", 0
    for command in breach.commands(points):
        try:
            ran = subprocess.run(
                [str(work / command[0]), *command[1:]],
                cwd=work,
                capture_output=True,
                text=True,
                check=False,
                timeout=TIMEOUT,
                env=unsigned(os.environ),
            )
            said, status = ran.stdout + ran.stderr, ran.returncode
        except subprocess.TimeoutExpired:
            said, status = f"timed out after {TIMEOUT}s\n", 1
        output += f"$ {' '.join(command)}\n{said}"
        if status != USAGE_ERROR:
            break
    log.write_text(output, encoding="utf-8")
    if status == 0:
        return "MISSED"
    return "BITES" if plain(breach.fails) in plain(output) else "ELSEWHERE"


def parse_args(argv: Sequence[str]) -> tuple[str, str, str] | None:
    """The mode (all, staged, changed or between) and the commits it
    compares, empty when it has none; None on misuse.
    """
    args = list(argv)
    if not args:
        return "all", "", ""
    if args == ["--staged"]:
        return "staged", "", ""
    if len(args) == 2 and args[0] == "--changed":
        return "changed", args[1], ""
    if len(args) == 3 and args[0] == "--changed-between":
        return "between", args[1], args[2]
    return None


def breaches_in(root: Path, commit: str) -> list[Breach]:
    paths = sorted(
        path
        for path in git(
            "ls-tree", "-r", "--name-only", commit, "--", str(BREACHES), cwd=root
        ).splitlines()
        if path.endswith(".patch")
    )
    return [
        parse(
            path,
            subprocess.run(
                ["git", "show", f"{commit}:{path}"],
                cwd=root,
                capture_output=True,
                check=True,
            ).stdout,
        )
        for path in paths
    ]


def jobs(proving: int) -> int:
    """How many breaches to prove at once: VIBES_RULES_BITE_JOBS when it's
    set, and otherwise one for each processor, at most MOST_JOBS; never
    more than there are to prove.
    """
    named = os.environ.get(JOBS_VARIABLE, "")
    if named:
        if not named.isdigit() or int(named) < 1:
            raise ValueError(f"{JOBS_VARIABLE} must be a whole number above 0")
        wanted = int(named)
    else:
        wanted = min(os.cpu_count() or 1, MOST_JOBS)
    return max(1, min(wanted, proving))


class Worktrees:
    """Throwaway worktrees of the commit, one for each breach being proved
    at once, each made when first needed and reused after.
    """

    def __init__(self, root: Path, commit: str, scratch: Path) -> None:
        self.root = root
        self.commit = commit
        self.scratch = scratch
        self.free: queue.SimpleQueue[Path] = queue.SimpleQueue()
        self.made: list[Path] = []
        # git worktree add, run twice at once, can fail on its lock.
        self.adding = threading.Lock()

    def take(self) -> tuple[Path, bool]:
        """A free worktree, and whether it's fresh, never used yet."""
        try:
            return self.free.get_nowait(), False
        except queue.Empty:
            pass
        with self.adding:
            work = self.scratch / f"work-{len(self.made) + 1}"
            git(
                "worktree",
                "add",
                "--detach",
                "--quiet",
                str(work),
                self.commit,
                cwd=self.root,
            )
            self.made.append(work)
        return work, True

    def give_back(self, work: Path) -> None:
        self.free.put(work)

    def remove(self) -> None:
        for work in self.made:
            clean_up(work, "rules-bite")
            subprocess.run(
                ["git", "worktree", "remove", "--force", str(work)],
                cwd=self.root,
                capture_output=True,
                check=False,
            )


# The file in a run's scratch folder naming its process, so a later run
# can tell a folder left by one killed outright, as with SIGKILL, which
# runs no cleanup, from a running one's.
PID_FILE = "pid"
# A scratch folder without a pid file, from before there was one, counts as
# left behind once it's this old.
LEFT_HOURS = 24
# A run's scratch folder, and a worktree in it.
SCRATCH = re.compile(r"rules-bite-[^/]+")
WORK = re.compile(r"work-\d+")


def running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def left_behind(scratch: Path) -> bool:
    """Whether the run that made the scratch folder is gone."""
    try:
        pid = int((scratch / PID_FILE).read_text(encoding="utf-8"))
    except FileNotFoundError:
        try:
            age = time.time() - scratch.stat().st_mtime
        except FileNotFoundError:
            return True
        return age > LEFT_HOURS * 3600
    except (OSError, ValueError):
        return False
    return not running(pid)


def remove_left_worktrees(root: Path) -> None:
    """Remove each worktree, and its scratch folder, that a run killed
    outright left registered in the repository.
    """
    listed = git("worktree", "list", "--porcelain", cwd=root)
    paths = [
        Path(line.removeprefix("worktree "))
        for line in listed.splitlines()
        if line.startswith("worktree ")
    ]
    left = [
        path
        for path in paths
        if WORK.fullmatch(path.name)
        and SCRATCH.fullmatch(path.parent.name)
        and left_behind(path.parent)
    ]
    for work in left:
        print(
            f"rules-bite: removing a worktree a stopped run left: {work}",
            file=sys.stderr,
        )
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(work)],
            cwd=root,
            capture_output=True,
            check=False,
        )
        shutil.rmtree(work.parent, ignore_errors=True)
    if left:
        subprocess.run(
            ["git", "worktree", "prune"], cwd=root, capture_output=True, check=False
        )


# A breach's verdict, after the lines with the times its run started and
# ended, when it ran.
Outcome = tuple[list[str], str]


def prove(
    worktrees: Worktrees,
    breach: Breach,
    patch: Path,
    log: Path,
    points: EntryPoints,
) -> Outcome:
    """Prove the breach again in a free worktree."""
    lines: list[str] = []
    work, fresh = worktrees.take()
    try:
        with timed(breach.path, into=lines):
            verdict = run(work, breach, patch, log, points, fresh=fresh)
    finally:
        worktrees.give_back(work)
    return lines, verdict


def settled(verdict: str) -> Future[Outcome]:
    """The verdict of a breach that isn't run, as one that is would be."""
    future: Future[Outcome] = Future()
    future.set_result(([], verdict))
    return future


def judge(
    root: Path,
    commit: str,
    breaches: Sequence[Breach],
    proving: frozenset[str],
    points: EntryPoints,
) -> int:
    """Print a verdict for each breach, proving those named again in
    worktrees of the commit, several at once, and return how many didn't
    bite or fit.
    """
    logs = root / LOGS
    logs.mkdir(parents=True, exist_ok=True)
    ignore = root / ".vibes" / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")
    remove_left_worktrees(root)
    scratch = Path(tempfile.mkdtemp(prefix="rules-bite-"))
    worktrees = Worktrees(root, commit, scratch)
    try:
        (scratch / PID_FILE).write_text(f"{os.getpid()}\n", encoding="utf-8")
        index = commit_index(root, commit, scratch)
        with ThreadPoolExecutor(max_workers=jobs(len(proving))) as pool:
            try:
                results: list[Future[Outcome]] = []
                for breach in breaches:
                    patch = scratch / f"{breach.name}.patch"
                    patch.write_bytes(breach.text)
                    log = logs / f"{breach.name}.log"
                    reason = misfit(root, commit, breach, patch, index)
                    if reason:
                        log.write_text(reason, encoding="utf-8")
                        results.append(settled("STALE"))
                    elif breach.path not in proving:
                        results.append(settled("UNCHANGED"))
                    else:
                        results.append(
                            pool.submit(prove, worktrees, breach, patch, log, points)
                        )
                blocking: list[str] = []
                for breach, result in zip(breaches, results):
                    lines, verdict = result.result()
                    print(*lines, f"{verdict} {breach.path}", sep="\n", flush=True)
                    if verdict not in ("BITES", "UNCHANGED"):
                        blocking.append(
                            f"blocked by: {verdict} {breach.path}"
                            f" ({LOGS / breach.name}.log)"
                        )
                # Repeated last, so output cut to its tail still says why.
                for line in blocking:
                    print(line, flush=True)
            except BaseException:
                # Stopped, as when the gate's checks failed: start no breach
                # still waiting; those running end with their checks.
                pool.shutdown(wait=False, cancel_futures=True)
                raise
    finally:
        worktrees.remove()
        shutil.rmtree(scratch, ignore_errors=True)
    return len(blocking)


def stop_on_term() -> None:
    """Turn SIGTERM, as the gate sends when its checks fail, and SIGHUP, as
    a closed terminal or session sends, into SystemExit, so the worktrees
    are removed on the way out, not left behind. SIGKILL can't be caught:
    the next run removes what such a run left.
    """

    def stop(signum: int, _frame: object) -> None:
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)


def main(argv: Sequence[str]) -> int:
    stop_on_term()
    parsed = parse_args(argv)
    if parsed is None:
        print(USAGE, file=sys.stderr)
        return 2
    mode, base, new_base = parsed
    try:
        root = Path(git("rev-parse", "--show-toplevel", cwd=Path.cwd()))
        # In a pre-commit hook, GIT_INDEX_FILE names the index being
        # committed: read it, then let no git command below see it.
        commit = staged_commit(root) if mode == "staged" else ""
        for name in HOOK_VARIABLES:
            os.environ.pop(name, None)
        # The checks and the cleanup stand for the checkout, as in the
        # gate's copy.
        os.environ.setdefault("VIBES_GATE_CHECKOUT", str(root))
        # So the checks can tell a copy holding a breach from the gate's.
        os.environ["VIBES_RULES_BITE"] = "1"
        if mode == "staged":
            before = (
                git("rev-parse", f"{commit}^", cwd=root)
                if succeeds("rev-parse", "--verify", f"{commit}^", cwd=root)
                else ""
            )
        elif mode == "between":
            # What the rebase brought in: the base's changes, not the
            # branch's, proved on the rebased code.
            commit = git("rev-parse", "HEAD", cwd=root)
            before = git("rev-parse", base, cwd=root)
        else:
            commit = git("rev-parse", "HEAD", cwd=root)
            before = git("merge-base", base, commit, cwd=root) if base else ""
        after = git("rev-parse", new_base, cwd=root) if new_base else commit
        breaches = breaches_in(root, commit)
        if not breaches:
            print("NO BREACHES")
            return 0
        points = entry_points_at(root, commit)
        gate = points.script("gate")
        if mode == "all":
            proving = frozenset(breach.path for breach in breaches)
        else:
            changed = changed_files(root, before, after)
            checks = (
                checks_changed(root, before, commit, gate)
                if mode == "staged" and gate in changed
                else None
            )
            unused = unused_by_gate(root, commit, points)
            steps = (
                steps_changed(root, before, commit, steps_in(changed, points))
                if mode == "staged"
                else None
            )
            proving = frozenset(
                breach.path
                for breach in breaches
                if breach.depends_on(changed, points, checks, unused, steps)
            )
        failed = judge(root, commit, breaches, proving, points)
    except (RuntimeError, ValueError, OSError, EntryPointsError) as error:
        print(f"rules-bite: {error}", file=sys.stderr)
        return 2
    return 1 if failed else 0
