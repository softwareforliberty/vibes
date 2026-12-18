"""The scripts vibes runs for a project, and the files that make up its
gate, as its committed .vibes-entry-points names them.

Read through bin/entry-point, on hooks/lib/entry_points.sh, so every part
of vibes, the gate's shell included, reads the file the same way. A job
without a line keeps its default, such as scripts/check for the gate.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

TOOL = Path(__file__).resolve().parents[2] / "bin" / "entry-point"
FILE = ".vibes-entry-points"
DEFAULTS = {
    "gate": "scripts/check",
    "file-check": "scripts/check-file",
    "test-one": "scripts/test-one",
    "audit": "scripts/audit",
    "cleanup": "scripts/check-cleanup",
}
TREE = "gate-tree"


class EntryPointsError(Exception):
    """The file has a problem: the message names each line at fault."""


@dataclass(frozen=True)
class EntryPoints:
    """Each job's script, and the gate's other files and folders, as paths
    from the repository's root.
    """

    scripts: dict[str, str]
    tree: tuple[str, ...] = ()

    def script(self, job: str) -> str:
        return self.scripts[job]

    def gate_files(self) -> tuple[str, ...]:
        """What makes up the gate: its script, file-check's, this file and
        what gate-tree names.
        """
        return (self.scripts["gate"], self.scripts["file-check"], FILE, *self.tree)

    def changes_gate(self, path: str) -> bool:
        """Whether a change to the file at the path changes the gate."""
        for named in self.gate_files():
            folder = str(PurePosixPath(named))
            if path == folder or path.startswith(folder + "/"):
                return True
        return False


def _parse(lines: str) -> EntryPoints:
    scripts = dict(DEFAULTS)
    tree: tuple[str, ...] = ()
    for line in lines.splitlines():
        job, _, paths = line.partition(" ")
        if job == TREE:
            tree = tuple(paths.split())
        elif job in scripts:
            scripts[job] = paths
    return EntryPoints(scripts, tree)


def _run(*args: str, text: str = "") -> str:
    found = subprocess.run(
        [str(TOOL), *args], input=text, capture_output=True, text=True, check=False
    )
    if found.returncode != 0:
        raise EntryPointsError(found.stderr.strip())
    return found.stdout


def load(root: Path) -> EntryPoints:
    """The entry points of the repository holding the folder, each script
    checked to be there.
    """
    return _parse(_run("--all", str(root)))


def from_text(text: str) -> EntryPoints:
    """The entry points a file's text names, checked only for its form, as
    for a file at a commit.
    """
    return _parse(_run("--form", text=text))
