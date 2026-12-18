"""hooks/claude_gate_staging_guard: while a commit's gate runs, a command
that stages anything in that checkout, or commits, is refused, even once
a check has failed.

    python3 -I -m unittest discover -s tests/hooks -t tests/hooks
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOOK = os.path.join(ROOT, "hooks", "claude_gate_staging_guard")
FAILED = "[2026-12-18 10:00:00] ==> lint failed (3 s):\n"


class StagingGuardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        os.makedirs(os.path.join(self.repo, ".vibes", "commit-gate"))
        self.output = os.path.join(self.repo, ".git", "gate-output")
        with open(self.output, "w", encoding="utf-8") as stream:
            stream.write("[2026-12-18 10:00:00] ok: format (0 s)\n")
        self.gate = subprocess.Popen(["sleep", "60"])
        self.addCleanup(self.gate.wait)
        self.addCleanup(self.gate.kill)
        self.live(self.gate.pid)

    def live(self, pid: int) -> None:
        with open(
            os.path.join(self.repo, ".vibes", "commit-gate", "live"),
            "w",
            encoding="utf-8",
        ) as stream:
            stream.write(f"{pid}\n{self.output}\n")

    def run_hook(self, command: str, cwd: str = "") -> subprocess.CompletedProcess:
        event = {
            "tool_name": "Bash",
            "cwd": cwd or self.repo,
            "tool_input": {"command": command},
        }
        return subprocess.run(
            [HOOK], input=json.dumps(event), text=True, capture_output=True, check=False
        )

    def test_staging_and_committing_are_refused(self) -> None:
        for command in (
            "git add src/a.py",
            "git rm -q old.py",
            "git mv a.py b.py",
            "git stash push -m x",
            "git commit -m 'Add the thing'",
            "ruff format a.py && git add a.py",
        ):
            with self.subTest(command=command):
                result = self.run_hook(command)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("gate is running", result.stderr)

    def test_other_commands_go_through(self) -> None:
        for command in ("git status", "git diff", "scripts/test-one a", "ls"):
            with self.subTest(command=command):
                self.assertEqual(self.run_hook(command).returncode, 0)

    def test_refused_even_once_a_check_failed(self) -> None:
        # The run goes to its end, so it finds every failure.
        with open(self.output, "a", encoding="utf-8") as stream:
            stream.write(FAILED)
        result = self.run_hook("git add src/a.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("before it has found every failure", result.stderr)

    def test_no_running_gate(self) -> None:
        self.gate.kill()
        self.gate.wait()
        self.assertEqual(self.run_hook("git add a.py").returncode, 0)
        os.remove(os.path.join(self.repo, ".vibes", "commit-gate", "live"))
        self.assertEqual(self.run_hook("git add a.py").returncode, 0)

    def test_another_checkout_is_not_held(self) -> None:
        other = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, other)
        subprocess.run(["git", "init", "-q", other], check=True)
        self.assertEqual(self.run_hook("git add a.py", cwd=other).returncode, 0)


if __name__ == "__main__":
    unittest.main()
