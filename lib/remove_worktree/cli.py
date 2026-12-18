"""remove-worktree's command: remove a linked worktree once the project's
cleanup has run in it.

    remove-worktree <dir>

A project's checks can start things named after the checkout they run in,
such as Docker containers, images and volumes. `git worktree remove` takes
only the folder, so they'd be left behind, a full set for each worktree.
So when the worktree has an executable scripts/check-cleanup, or the
script its .vibes-entry-points names for cleanup, it runs there first, as in the commit gate's copy and rules-bite's; its failure
is reported, and the worktree still goes. The worktree is then removed
with --force, uncommitted changes and all, as the skills' throwaway
worktrees are. A folder already gone is pruned from git's list. Refuses a
folder that isn't a linked worktree, such as the main checkout. Exits 0
when the worktree is gone, 1 when it couldn't be removed, and 2 on a
usage error.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from check_cleanup import clean_up

TOOL = "remove-worktree"
USAGE = f"usage: {TOOL} <dir>"


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=False)


def main(argv: Sequence[str]) -> int:
    if len(argv) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    tree = Path(argv[0]).absolute()
    if not tree.exists():
        git("worktree", "prune")
        return 0
    # A linked worktree's .git is a file; the main checkout's is a folder.
    if not (tree / ".git").is_file():
        print(f"{TOOL}: {tree} is not a linked worktree", file=sys.stderr)
        return 1
    clean_up(tree, TOOL)
    removed = git("worktree", "remove", "--force", "--", str(tree))
    if removed.returncode != 0:
        print(f"{TOOL}: {removed.stderr.strip()}", file=sys.stderr)
        return 1
    return 0
