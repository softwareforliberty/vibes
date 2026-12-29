"""bin/entry-point, and hooks/lib/entry_points.sh under it: the scripts
vibes runs for a project, as its .vibes-entry-points names them.

    python3 -I -m unittest discover -s tests/entry_points -t tests/entry_points
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "bin", "entry-point")
DEFAULTS = (
    "gate scripts/check\n"
    "file-check scripts/check-file\n"
    "test-one scripts/test-one\n"
    "audit scripts/audit\n"
    "cleanup scripts/check-cleanup\n"
)


class EntryPointTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        subprocess.run(["git", "init", "-q", self.repo], check=True)

    def script(self, path: str) -> None:
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as stream:
            stream.write("#!/bin/sh\n")
        os.chmod(full, 0o755)

    def entry_points(self, text: str) -> None:
        with open(
            os.path.join(self.repo, ".vibes-entry-points"), "w", encoding="utf-8"
        ) as stream:
            stream.write(text)

    def run_tool(
        self, *args: str, stdin: str = "", cwd: str = ""
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [SCRIPT, *args],
            cwd=cwd or self.repo,
            input=stdin,
            capture_output=True,
            text=True,
            check=False,
        )

    def out(self, *args: str) -> str:
        result = self.run_tool(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def error(self, *args: str, stdin: str = "") -> str:
        result = self.run_tool(*args, stdin=stdin)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertEqual(result.stdout, "")
        return result.stderr

    def test_without_the_file_each_job_has_its_default(self) -> None:
        self.assertEqual(self.out("--all"), DEFAULTS)
        self.assertEqual(self.out("gate"), "scripts/check\n")
        self.assertEqual(
            self.out("--gate"),
            "scripts/check\nscripts/check-file\n.vibes-entry-points\n",
        )

    def test_a_line_names_a_job_s_script(self) -> None:
        self.script("scripts/on-commit/gate.bash")
        self.script("scripts/by-hand/run-named-tests.bash")
        self.entry_points(
            "# Where each script is.\n"
            "\n"
            "gate   scripts/on-commit/gate.bash   # the gate\n"
            "\ttest-one\tscripts/by-hand/run-named-tests.bash\n"
        )
        self.assertEqual(self.out("gate"), "scripts/on-commit/gate.bash\n")
        self.assertEqual(self.out("test-one"), "scripts/by-hand/run-named-tests.bash\n")
        self.assertEqual(self.out("audit"), "scripts/audit\n")
        self.assertEqual(
            self.out("--all"),
            DEFAULTS.replace(
                "scripts/check\n", "scripts/on-commit/gate.bash\n"
            ).replace("scripts/test-one", "scripts/by-hand/run-named-tests.bash"),
        )

    def test_gate_tree_names_more_of_the_gate(self) -> None:
        self.script("scripts/on-commit/gate.bash")
        os.makedirs(os.path.join(self.repo, "scripts", "lib"))
        self.entry_points(
            "gate scripts/on-commit/gate.bash\n"
            "gate-tree scripts/on-commit/ scripts/lib\n"
        )
        self.assertEqual(
            self.out("--gate"),
            "scripts/on-commit/gate.bash\nscripts/check-file\n"
            ".vibes-entry-points\nscripts/on-commit/\nscripts/lib\n",
        )
        self.assertTrue(
            self.out("--all").endswith("gate-tree scripts/on-commit/ scripts/lib\n")
        )

    def test_quick_has_no_default(self) -> None:
        # A project names its quick checks' script, or has none.
        self.assertEqual(self.out("quick"), "")
        self.script("scripts/on-commit/quick.bash")
        self.entry_points("quick scripts/on-commit/quick.bash\n")
        self.assertEqual(self.out("quick"), "scripts/on-commit/quick.bash\n")
        self.assertEqual(
            self.out("--all"), DEFAULTS + "quick scripts/on-commit/quick.bash\n"
        )
        self.assertNotIn("quick", self.out("--gate"))

    def test_the_light_gate_has_no_default(self) -> None:
        # Without a light gate, every commit runs the gate.
        self.assertEqual(self.out("gate-light"), "")
        self.assertEqual(
            self.out("--gate"),
            "scripts/check\nscripts/check-file\n.vibes-entry-points\n",
        )

    def test_the_light_gate_is_part_of_the_gate(self) -> None:
        self.script("scripts/on-commit/light.bash")
        self.entry_points("gate-light scripts/on-commit/light.bash\n")
        self.assertEqual(self.out("gate-light"), "scripts/on-commit/light.bash\n")
        self.assertIn("scripts/on-commit/light.bash\n", self.out("--gate"))

    def test_the_handoff_gate_is_the_gate_unless_named(self) -> None:
        self.assertEqual(self.out("gate-handoff"), "scripts/check\n")
        self.assertEqual(self.out("--all"), DEFAULTS)
        self.script("scripts/on-commit/handoff.bash")
        self.entry_points("gate-handoff scripts/on-commit/handoff.bash\n")
        self.assertEqual(self.out("gate-handoff"), "scripts/on-commit/handoff.bash\n")
        self.assertIn("scripts/on-commit/handoff.bash\n", self.out("--gate"))
        self.assertTrue(
            self.out("--all").endswith("gate-handoff scripts/on-commit/handoff.bash\n")
        )

    def test_the_handoff_gate_follows_the_gate_the_file_names(self) -> None:
        self.script("scripts/on-commit/gate.bash")
        self.entry_points("gate scripts/on-commit/gate.bash\n")
        self.assertEqual(self.out("gate-handoff"), "scripts/on-commit/gate.bash\n")

    def test_from_another_folder(self) -> None:
        other = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, other)
        os.makedirs(os.path.join(self.repo, "src"))
        result = self.run_tool("gate", os.path.join(self.repo, "src"), cwd=other)
        self.assertEqual(result.stdout, "scripts/check\n", result.stderr)
        self.assertIn("in no repository", self.error("gate", other))

    def test_each_problem_names_its_line(self) -> None:
        self.script("scripts/a")
        with open(os.path.join(self.repo, "plain"), "w", encoding="utf-8"):
            pass
        for text, problem in (
            ("gates scripts/a\n", ':1: there\'s no job "gates"; the jobs are gate,'),
            ("gate scripts/a\n\ngate scripts/a\n", ':3: "gate" is named again'),
            ("gate\n", ':1: "gate" names no path'),
            ("gate scripts/a scripts/a\n", ':1: "gate" names more than one script'),
            ("gate /usr/bin/true\n", ':1: "/usr/bin/true" isn\'t a path from'),
            ("gate scripts/../scripts/a\n", ':1: "scripts/../scripts/a" has a'),
            ("gate scripts/gone\n", ':1: "scripts/gone" isn\'t an executable file'),
            ("gate plain\n", ':1: "plain" isn\'t an executable file'),
            ("gate scripts\n", ':1: "scripts" isn\'t an executable file'),
            ("gate-tree scripts/a gone/\n", ':1: "gone/" isn\'t there'),
        ):
            with self.subTest(text=text):
                self.entry_points(text)
                for args in (("gate",), ("audit",), ("--all",), ("--gate",)):
                    self.assertIn(f".vibes-entry-points{problem}", self.error(*args))

    def test_every_problem_is_named(self) -> None:
        self.entry_points("gate gone\ntest-one gone\n")
        self.assertEqual(len(self.error("gate").splitlines()), 2)

    def test_form_checks_only_the_text(self) -> None:
        result = self.run_tool("--form", stdin="gate  gone # comment\n\ncleanup x")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "gate gone\ncleanup x\n")
        self.assertIn(":1: there's no job", self.error("--form", stdin="x y\n"))

    def test_usage(self) -> None:
        for args in ((), ("tests",), ("--other",), ("gate", ".", "x"), ("--form", ".")):
            with self.subTest(args=args):
                self.assertEqual(self.run_tool(*args).returncode, 2)


if __name__ == "__main__":
    unittest.main()
