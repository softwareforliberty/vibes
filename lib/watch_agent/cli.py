"""watch-agent's command: wait silently while an agent makes progress,
and end only when it stalls.

    watch-agent <mark> <minutes> <path>...

The vibe workflow keeps watch on each long-running agent it starts. A
timer that ends every half hour tells the person each time, by a
notification, even when all is well. This waits instead, printing
nothing, for as long as something under the paths changes: a file
written, added or removed, anywhere but inside a `.git` folder. Each
change moves the mark's time on, as `touch` would. Once nothing has
changed for the minutes given since the mark's time, it prints one
`NO PROGRESS` line and exits 1, so the run hears from it only then.

Touching the mark from outside also counts as progress. Removing it
stops the watch: it prints `STOPPED` and exits 0. Exits 2 on a usage
error, or when the mark or a path doesn't exist. It looks once a
minute, or as often as WATCH_AGENT_POLL_SECONDS says, for the tests.
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

TOOL = "watch-agent"
USAGE = f"usage: {TOOL} <mark> <minutes> <path>..."
POLL_SECONDS = 60.0


def _changed_since(paths: Sequence[Path], since: float) -> bool:
    """Say whether anything under the paths changed after the time.

    A folder's own time changes when an entry is added, removed or
    renamed, so a deleted file counts. Stops at the first change found.
    A folder below a path that holds a `.git` entry is another checkout,
    such as the worktree a slow test run or an audit works in: it isn't
    walked, since its writes aren't the agent's progress, and walking a
    whole checkout every poll costs more than all the rest.
    """
    stack = [str(path) for path in paths]
    for path in stack:
        try:
            if os.stat(path, follow_symlinks=False).st_mtime > since:
                return True
        except OSError:
            continue
    while stack:
        folder = stack.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    if entry.name == ".git":
                        continue
                    try:
                        is_dir = entry.is_dir(follow_symlinks=False)
                        if is_dir and os.path.lexists(os.path.join(entry.path, ".git")):
                            continue
                        if entry.stat(follow_symlinks=False).st_mtime > since:
                            return True
                        if is_dir:
                            stack.append(entry.path)
                    except OSError:
                        continue
        except OSError:
            continue
    return False


def _poll_seconds() -> float:
    try:
        return float(os.environ.get("WATCH_AGENT_POLL_SECONDS", POLL_SECONDS))
    except ValueError:
        return POLL_SECONDS


def _parse(argv: Sequence[str]) -> tuple[Path, float, list[Path]] | None:
    if len(argv) < 3:
        return None
    try:
        minutes = float(argv[1])
    except ValueError:
        return None
    if minutes <= 0:
        return None
    return Path(argv[0]), minutes, [Path(path) for path in argv[2:]]


def watch(mark: Path, minutes: float, paths: Sequence[Path]) -> int:
    """Wait until nothing under the paths has changed for the minutes."""
    poll = _poll_seconds()
    while True:
        try:
            since = mark.stat().st_mtime
            changed = _changed_since(paths, since)
            if changed:
                os.utime(mark)
        except FileNotFoundError:
            # Gone before the stat, or between it and the touch.
            print(f"STOPPED: {mark} is gone")
            return 0
        if not changed and time.time() - since >= minutes * 60:
            places = " ".join(str(path) for path in paths)
            last = datetime.fromtimestamp(since).strftime("%H:%M")
            print(
                f"NO PROGRESS: nothing under {places} changed since {last}, "
                f"{(time.time() - since) / 60:.0f} min ago"
            )
            return 1
        time.sleep(poll)


def main(argv: Sequence[str]) -> int:
    parsed = _parse(argv)
    if parsed is None:
        print(USAGE, file=sys.stderr)
        return 2
    mark, minutes, paths = parsed
    for path in (mark, *paths):
        if not path.exists():
            print(f"{TOOL}: {path} doesn't exist", file=sys.stderr)
            return 2
    return watch(mark, minutes, paths)
