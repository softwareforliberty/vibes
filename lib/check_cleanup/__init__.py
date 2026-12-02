"""Run a project's scripts/check-cleanup in a worktree before it goes.

A project whose checks start things that outlive them, such as containers
or volumes named after the checkout, removes them in scripts/check-cleanup.
The tools that make a worktree of their own and remove it, such as
rules-bite and remove-worktree, run it there first, as the commit gate
does in its copy. Its failure is reported, and the worktree still goes.
Its run is printed between lines with the time it started and the time
and seconds it ended (lib/timing).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from timing import timed
from unsigned_git import unsigned

CLEANUP = Path("scripts") / "check-cleanup"
TIMEOUT = 3600


def clean_up(work: Path, tool: str) -> None:
    """Run the project's scripts/check-cleanup in the worktree, when it has
    an executable one, and report its failure as the tool named.
    """
    script = work / CLEANUP
    if not os.access(script, os.X_OK):
        return
    try:
        with timed(str(CLEANUP)):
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
        print(f"{tool}: {CLEANUP} failed: {error}", file=sys.stderr)
        return
    if run.returncode != 0:
        print(
            f"{tool}: {CLEANUP} failed, so what it removes may be left behind:",
            file=sys.stderr,
        )
        print(run.stdout + run.stderr, file=sys.stderr, end="")
