"""Lines with the date and time before and after a step a tool runs.

A tool that runs something slow, such as a project's scripts/check, prints

    [2026-12-02 10:15:03] start: scripts/check --all
    ...the step's own output...
    [2026-12-02 11:14:41] end: scripts/check --all (3578 s)

so its output or log shows when each step ran and how long it took. The
end line is printed whether the step passes, fails or raises. Both are
flushed at once, so they keep their place among the output of commands
the step runs, which write to the same stdout.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager


def now() -> str:
    """The local date and time, to the second."""
    return time.strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def timed(what: str, into: list[str] | None = None) -> Iterator[None]:
    """Print the time before the step, and the time and its seconds after.

    With a list, add the two lines to it instead, for a step run alongside
    others whose lines would otherwise be mixed with its own.
    """
    say = into.append if into is not None else _print
    say(f"[{now()}] start: {what}")
    began = time.monotonic()
    try:
        yield
    finally:
        seconds = round(time.monotonic() - began)
        say(f"[{now()}] end: {what} ({seconds} s)")


def _print(line: str) -> None:
    print(line, flush=True)
