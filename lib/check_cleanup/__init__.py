"""Run a project's scripts/check-cleanup in a worktree before it goes.

A project whose checks start things that outlive them, such as containers
or volumes named after the checkout, removes them in scripts/check-cleanup.
The tools that make a worktree of their own and remove it, such as
rules-bite and remove-worktree, run it there first, as the commit gate
does in its copy. Its failure is reported, and the worktree still goes.
The script is the one the worktree's .vibes-entry-points names for
cleanup, when it names one; a problem in the file is reported as a
failure. Its run is printed between lines with the time it started and
the time and seconds it ended (lib/timing).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from entry_points import EntryPointsError, load
from timing import timed
from unsigned_git import unsigned

TIMEOUT = 3600


def clean_up(work: Path, tool: str) -> None:
    """Run the project's scripts/check-cleanup in the worktree, when it has
    an executable one, and report its failure as the tool named.
    """
    try:
        name = load(work).script("cleanup")
    except EntryPointsError as error:
        print(f"{tool}: the cleanup can't be found:\n{error}", file=sys.stderr)
        return
    script = work / name
    if not os.access(script, os.X_OK):
        return
    try:
        with timed(name):
            run = subprocess.run(
                [str(script)],
                cwd=work,
                capture_output=True,
                text=True,
                check=False,
                timeout=TIMEOUT,
                env=unsigned(os.environ),
            )
    except (subprocess.TimeoutExpired, OSError) as error:
        print(f"{tool}: {name} failed: {error}", file=sys.stderr)
        return
    if run.returncode != 0:
        print(
            f"{tool}: {name} failed, so what it removes may be left behind:",
            file=sys.stderr,
        )
        print(run.stdout + run.stderr, file=sys.stderr, end="")
