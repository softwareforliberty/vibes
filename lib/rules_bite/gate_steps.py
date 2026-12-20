"""Which checks a change to one of the gate's step files could change.

A project whose gate-tree holds a file for each check, such as
scripts/on-commit/3-lint/cxx-clang-tidy.bash for "c++ lint", can say so
in the file's header, the comment lines at its top before any other
line, one check a line:

    #!/usr/bin/env bash
    # Gate check: c++ lint

rules-bite --staged then proves again, for a change to the file, only
the breaches of the checks it names, rather than every breach: in a
project with a hundred breaches, proving all of them costs minutes a
commit. A file without such a header, such as a library every step
sources, still changes every check, and so does a change that adds,
drops or renames a check in the header, since either version could be
wrong. The vibe's last rules-bite, with --changed, proves every breach
again when the branch changed the gate, which catches a header that
names too few checks.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

STEP_HEADER = re.compile(r"#\s*Gate check:\s*(.*?)\s*")


def checks_named(text: str) -> frozenset[str]:
    """The checks the file's header names."""
    found: set[str] = set()
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if not stripped.startswith("#"):
            break
        match = STEP_HEADER.fullmatch(stripped)
        if match and match.group(1):
            found.add(match.group(1))
    return frozenset(found)


def step_checks(versions: Iterable[str | None]) -> frozenset[str] | None:
    """The checks a change between the file's versions could change, None
    standing for a version that has no such file: the checks the headers
    name when every version there is names the same ones, and otherwise
    None, for every check.
    """
    named = {checks_named(text) for text in versions if text is not None}
    if len(named) != 1:
        return None
    checks = named.pop()
    return checks or None
