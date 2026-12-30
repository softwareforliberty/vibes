"""bin/plugin-current: whether the running copy of vibes is the one
Claude Code has installed.

    python3 -I -m unittest discover -s tests/plugin_current -t tests/plugin_current
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "bin", "plugin-current")


class PluginCurrentTest(unittest.TestCase):
    """A plugins folder with two cached versions of vibes."""

    def setUp(self) -> None:
        self.plugins = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.plugins)
        for version in ("0.21.2", "0.22.0"):
            os.makedirs(self.cached(version))

    def cached(self, version: str) -> str:
        return os.path.join(self.plugins, "cache", "vibes", "vibes", version)

    def install(self, *versions: str) -> None:
        entries = [
            {"scope": "user", "installPath": self.cached(v), "version": v}
            for v in versions
        ]
        with open(
            os.path.join(self.plugins, "installed_plugins.json"),
            "w",
            encoding="utf-8",
        ) as stream:
            json.dump({"version": 2, "plugins": {"vibes@vibes": entries}}, stream)

    def run_from(self, version: str, *args: str) -> tuple[int, str]:
        ran = subprocess.run(
            [SCRIPT, "--root", self.cached(version), *args],
            text=True,
            capture_output=True,
            check=False,
        )
        return ran.returncode, ran.stdout

    def test_current(self) -> None:
        self.install("0.22.0")
        self.assertEqual(self.run_from("0.22.0"), (0, "CURRENT 0.22.0\n"))

    def test_a_newer_version_is_installed(self) -> None:
        self.install("0.22.0")
        status, out = self.run_from("0.21.2")
        self.assertEqual(status, 1)
        self.assertEqual(
            out,
            "STALE: running 0.21.2, installed 0.22.0;"
            " run /reload-plugins at the next safe point\n",
        )

    def test_current_when_any_scope_installs_it(self) -> None:
        self.install("0.22.0", "0.21.2")
        self.assertEqual(self.run_from("0.21.2")[0], 0)

    def test_not_in_a_plugin_cache(self) -> None:
        ran = subprocess.run(
            [SCRIPT, "--root", ROOT], text=True, capture_output=True, check=False
        )
        self.assertEqual((ran.returncode, ran.stdout), (3, "UNKNOWN\n"))

    def test_no_record_of_it(self) -> None:
        self.assertEqual(self.run_from("0.22.0"), (3, "UNKNOWN\n"))

    def test_runs_from_its_own_copy_by_default(self) -> None:
        ran = subprocess.run([SCRIPT], text=True, capture_output=True, check=False)
        self.assertIn(ran.returncode, (0, 1, 3))

    def test_usage(self) -> None:
        for args in (("--root",), ("--other",)):
            with self.subTest(args=args):
                ran = subprocess.run(
                    [SCRIPT, *args], text=True, capture_output=True, check=False
                )
                self.assertEqual(ran.returncode, 2)
