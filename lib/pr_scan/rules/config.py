"""Changes to .vibes-review, and to the paths it protects."""

from __future__ import annotations

from collections.abc import Iterator

from ..escape import ascii_only
from ..model import CONFIG_FILE, HIGH, REVIEW, Context, Finding, matches

# The issue tracker's commands, which bin/tracker runs.
TRACKER_FILE = ".vibes-tracker"


def check(ctx: Context) -> Iterator[Finding]:
    if ctx.config_changed:
        yield Finding(
            HIGH,
            "config-changed",
            CONFIG_FILE,
            0,
            "the pull request changes the review's own config; "
            "this scan used the base branch's version",
        )
    for number, line in ctx.config.errors:
        yield Finding(
            REVIEW,
            "config-invalid",
            CONFIG_FILE,
            number,
            f"line not understood, so ignored: {ascii_only(line, 80)}",
        )
    for change in ctx.files:
        paths = {change.path, change.change.old_path or change.path}
        if TRACKER_FILE in paths:
            yield Finding(
                HIGH,
                "tracker-changed",
                change.path,
                0,
                "the pull request changes the commands vibes runs "
                "against the issue tracker with your credentials",
            )
        if any(matches(path, ctx.config.protected) for path in paths):
            yield Finding(
                HIGH,
                "config-protected",
                change.path,
                0,
                f"a protected path is {'deleted' if change.deleted else 'changed'}",
            )
