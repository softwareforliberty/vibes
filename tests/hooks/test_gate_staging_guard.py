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
            "ruff format a.py\ngit add a.py",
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

    def git(self, *args: str) -> None:
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )

    def write(self, path: str, text: str = "x\n") -> None:
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as stream:
            stream.write(text)

    def committed(self) -> None:
        self.write("kept.py")
        self.git("add", "kept.py")
        self.git("commit", "-q", "--no-verify", "-m", "First")

    def test_intent_to_add_goes_through(self) -> None:
        # It never reaches the commit, and the gate ignores it: the usual
        # first step of a new file's breach patch.
        self.committed()
        for command in (
            "git add -N src/new.py",
            "git add --intent-to-add src/new.py tests/new.py",
            "git add -N -- src/new.py && git diff > scripts/breaches/x.patch",
            "git stage -Nv src/new.py",
        ):
            with self.subTest(command=command):
                self.assertEqual(self.run_hook(command).returncode, 0)

    def test_intent_to_add_with_another_option_is_refused(self) -> None:
        self.committed()
        for command in (
            "git add -N -u src/new.py",
            "git add -Np src/new.py",
            "git add -N --pathspec-from-file=list",
            "git add -N a.py && git add b.py",
        ):
            with self.subTest(command=command):
                self.assertEqual(self.run_hook(command).returncode, 2)

    def test_removing_an_intent_to_add_entry_goes_through(self) -> None:
        self.committed()
        self.write("src/new.py")
        self.write("src/deep/new.py")
        self.git("add", "-N", "src")
        for command in (
            "git rm --cached src/new.py",
            "git rm -q --cached -- src/new.py",
            "git rm -r --cached src",
        ):
            with self.subTest(command=command):
                self.assertEqual(self.run_hook(command).returncode, 0)

    def test_removing_a_real_entry_is_refused(self) -> None:
        self.committed()
        self.write("new.py")
        self.git("add", "-N", "new.py")
        self.write("staged.py")
        self.git("add", "staged.py")
        for command in (
            "git rm --cached kept.py",
            "git rm --cached staged.py",
            "git rm --cached new.py kept.py",
            "git rm -r --cached .",
            "git rm --cached missing.py",
            "git rm new.py",
            "git -C .. rm --cached new.py",
        ):
            with self.subTest(command=command):
                self.assertEqual(self.run_hook(command).returncode, 2)

    def test_removing_intent_to_add_before_the_first_commit_is_refused(
        self,
    ) -> None:
        # With no commit yet, the gate counts intent-to-add entries.
        self.write("new.py")
        self.git("add", "-N", "new.py")
        self.assertEqual(self.run_hook("git rm --cached new.py").returncode, 2)
        self.assertEqual(self.run_hook("git add -N other.py").returncode, 2)

    def test_another_checkout_is_not_held(self) -> None:
        other = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, other)
        subprocess.run(["git", "init", "-q", other], check=True)
        self.assertEqual(self.run_hook("git add a.py", cwd=other).returncode, 0)


if __name__ == "__main__":
    unittest.main()
