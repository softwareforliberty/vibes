"""plugin-current's command: say whether the running copy of vibes is the
one Claude Code has installed.

    plugin-current [--root <dir>]

A session runs the plugin from the cache folder it loaded,
<plugins>/cache/<marketplace>/<plugin>/<version>, until its user runs
/reload-plugins in it, however many newer versions are installed since,
even by another session. So a long vibe run checks at each phase and
batch, a safe point to reload. The root is this copy's own folder, or the
one named, and <plugins>/installed_plugins.json records what's installed.
Prints one of:

    CURRENT <version>   a scope installs this very copy
    STALE: running <version>, installed <version>; run /reload-plugins ...
    UNKNOWN             not in a plugin cache, or nothing records it

Exits 0 for CURRENT, 1 for STALE, 3 for UNKNOWN and 2 on misuse.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

USAGE = "usage: plugin-current [--root <dir>]"


def installed(root: Path) -> list[tuple[Path, str]] | None:
    """Each installed copy of the plugin the root is a copy of, as its
    folder and version, or None when the root isn't in a plugin cache.
    """
    if len(root.parents) < 4 or root.parents[2].name != "cache":
        return None
    plugins = root.parents[3]
    key = f"{root.parent.name}@{root.parents[1].name}"
    try:
        record = json.loads(
            (plugins / "installed_plugins.json").read_text(encoding="utf-8")
        )
        entries = record["plugins"][key]
        return [
            (Path(entry["installPath"]), str(entry["version"])) for entry in entries
        ]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def main(argv: Sequence[str]) -> int:
    own, *args = argv
    if args and (len(args) != 2 or args[0] != "--root"):
        print(USAGE, file=sys.stderr)
        return 2
    root = Path(os.path.realpath(args[1] if args else own))
    copies = installed(root)
    if not copies:
        print("UNKNOWN")
        return 3
    for path, version in copies:
        if Path(os.path.realpath(path)) == root:
            print(f"CURRENT {version}")
            return 0
    print(
        f"STALE: running {root.name}, installed {copies[0][1]};"
        " run /reload-plugins at the next safe point"
    )
    return 1
