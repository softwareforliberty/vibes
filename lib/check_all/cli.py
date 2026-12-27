"""check-all's command: run the slow tests, once for each tree.

    check-all [--passed | --record | --covered-by-audit] [--tree <dir>]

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

With --covered-by-audit it runs nothing: it prints the project's audit
script, and exits 0, when the script says, on a "# Audit: runs-check"
line, that it runs scripts/check --all itself, and otherwise prints
nothing and exits 1. The vibe workflow then runs the audit alone, rather
than check-all and then the audit.

With --record it runs nothing: it keeps the tree of HEAD as passed, as a
run of its own would, and prints "RECORDED <tree>". The vibe workflow
runs it once such an audit passes on these files. It refuses, exiting 2,
an audit without that line, and a working tree with changes.

scripts/check and scripts/audit are the scripts the project's
.vibes-entry-points names for the gate and the audit, when it names
them.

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


USAGE = "usage: check-all [--passed | --record | --covered-by-audit] [--tree <dir>]"
# The options that pick what check-all does instead of a run.
ACTIONS = ("--passed", "--record", "--covered-by-audit")
# The word an audit's "# Audit:" line holds when it runs the full check.
RUNS_CHECK = "runs-check"


def parse(argv: list[str]) -> tuple[str, Path] | None:
    """The action given, or "" for a run, and the folder; None for a usage
    error.
    """
    action, folder, rest = "", None, list(argv)
    while rest:
        arg = rest.pop(0)
        if arg in ACTIONS and not action:
            action = arg
        elif arg == "--tree" and folder is None and rest:
            folder = Path(rest.pop(0))
        else:
            return None
    return action, folder or Path(os.getcwd())


def audit_runs_check(root: Path) -> str | None:
    """The project's audit script, when one of its "# Audit:" lines says it
    runs the full check itself, as the gate's hooks read "# Gate:" lines.

    Raises:
        EntryPointsError: When .vibes-entry-points has a problem.
    """
    name = load(root).script("audit")
    try:
        lines = (root / name).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    for line in lines:
        if line.startswith("# Audit:") and RUNS_CHECK in line.split()[2:]:
            return name
    return None


def record_tree(root: Path, tree: str) -> None:
    """Keeps a tree as passed, the newest last."""
    record = record_path(root)
    trees = [t for t in passed(record) if t != tree] + [tree]
    record.write_text("\n".join(trees[-KEEP:]) + "\n", encoding="utf-8")


def changes_refused(status: str) -> None:
    print(
        "check-all: the working tree has changes; commit or stash "
        "them first, so the files run are the ones recorded:\n" + status,
        file=sys.stderr,
    )


def record_audit(root: Path, tree: str, status: str) -> int:
    """--record: keeps the tree as passed for an audit that runs the full
    check, and returns the exit status.
    """
    try:
        audit = audit_runs_check(root)
    except EntryPointsError as error:
        print(f"check-all: {error}", file=sys.stderr)
        return 2
    if audit is None:
        print(
            "check-all: the project's audit has no '# Audit: runs-check' "
            "line, so its pass doesn't show the slow tests passed",
            file=sys.stderr,
        )
        return 2
    if status:
        changes_refused(status)
        return 2
    record_tree(root, tree)
    print(f"RECORDED {tree}")
    return 0


def covered_by_audit(root: Path) -> int:
    """--covered-by-audit: prints the audit when it runs the full check,
    and returns the exit status.
    """
    try:
        audit = audit_runs_check(root)
    except EntryPointsError as error:
        print(f"check-all: {error}", file=sys.stderr)
        return 2
    if audit is None:
        return 1
    print(audit)
    return 0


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
    action, start = parsed
    try:
        root = Path(git(start, "rev-parse", "--show-toplevel"))
        tree, status = state(root)
    except (subprocess.CalledProcessError, OSError):
        print(
            f"check-all: {start} isn't in a git repository with a commit",
            file=sys.stderr,
        )
        return 2
    if action == "--passed":
        if status or tree not in passed(record_path(root)):
            return 1
        print(tree)
        return 0
    if action == "--record":
        return record_audit(root, tree, status)
    if action == "--covered-by-audit":
        return covered_by_audit(root)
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
        changes_refused(status)
        return 2
    if tree in passed(record_path(root)):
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
    record_tree(root, tree)
    print(f"PASSED {tree}")
    return 0
