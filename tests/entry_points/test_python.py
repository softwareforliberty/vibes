"""lib/entry_points: bin/entry-point's answers, for vibes' Python tools.

python3 -I -m unittest discover -s tests/entry_points -t tests/entry_points
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from entry_points import (  # noqa: E402
    DEFAULTS,
    EntryPointsError,
    from_text,
    load,
)


class LoadTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Path(os.path.realpath(tempfile.mkdtemp()))
        self.addCleanup(shutil.rmtree, self.repo)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)

    def test_the_defaults(self) -> None:
        points = load(self.repo)
        self.assertEqual(points.scripts, DEFAULTS)
        self.assertEqual(points.tree, ())

    def test_the_file_s_scripts_and_tree(self) -> None:
        gate = self.repo / "scripts" / "gate"
        gate.parent.mkdir()
        gate.write_text("#!/bin/sh\n", encoding="utf-8")
        gate.chmod(0o755)
        (self.repo / ".vibes-entry-points").write_text(
            "gate scripts/gate\ngate-tree scripts/ docs/gate.md\n", encoding="utf-8"
        )
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "gate.md").write_text("", encoding="utf-8")
        points = load(self.repo)
        self.assertEqual(points.script("gate"), "scripts/gate")
        self.assertEqual(points.script("audit"), "scripts/audit")
        self.assertEqual(points.tree, ("scripts/", "docs/gate.md"))

    def test_a_problem_is_an_error_naming_its_line(self) -> None:
        (self.repo / ".vibes-entry-points").write_text("gate gone\n", encoding="utf-8")
        with self.assertRaisesRegex(EntryPointsError, r"entry-points:1: .*gone"):
            load(self.repo)


class FromTextTest(unittest.TestCase):
    def test_checks_only_the_form(self) -> None:
        points = from_text("gate scripts/gone\n")
        self.assertEqual(points.script("gate"), "scripts/gone")
        self.assertEqual(from_text("").scripts, DEFAULTS)
        with self.assertRaises(EntryPointsError):
            from_text("gate a b\n")

    def test_what_changes_the_gate(self) -> None:
        points = from_text("gate scripts/g\ngate-tree scripts/lib/ tools/x.cfg\n")
        for path, gate in (
            ("scripts/g", True),
            ("scripts/check-file", True),
            (".vibes-entry-points", True),
            ("scripts/lib/a.sh", True),
            ("scripts/lib/deep/a.sh", True),
            ("tools/x.cfg", True),
            ("scripts/check", False),
            ("scripts/library.sh", False),
            ("tools/x.cfg.bak", False),
        ):
            with self.subTest(path=path):
                self.assertEqual(points.changes_gate(path), gate)


if __name__ == "__main__":
    unittest.main()
