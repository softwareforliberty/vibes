"""remove-worktree: a worktree's cleanup runs before it goes.

python3 -I -m unittest discover -s tests/remove_worktree -t tests/remove_worktree
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# The date and time that lib/timing prints around a step.
STAMP = r"\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\]"
TOOL = os.path.join(ROOT, "bin", "remove-worktree")


class RemoveWorktreeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.log = os.path.join(self.repo, ".git", "cleanup.log")
        self.tree = os.path.join(self.repo, ".vibes", "task", "audit")
        self.git("init", "-q", "-b", "main")
        self.write(".gitignore", ".vibes/\n")
        self.cleanup('test -f scripts/check-cleanup && pwd >> "${CLEANUP_LOG}"')
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", "Start")

    def tearDown(self) -> None:
        shutil.rmtree(self.repo)

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            cwd=self.repo,
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def write(self, path: str, text: str) -> None:
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as stream:
            stream.write(text)

    def cleanup(self, body: str, executable: bool = True) -> None:
        """A scripts/check-cleanup that runs the body."""
        self.write("scripts/check-cleanup", f"#!/bin/sh\n{body}\n")
        mode = 0o755 if executable else 0o644
        os.chmod(os.path.join(self.repo, "scripts", "check-cleanup"), mode)

    def recommit(self) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", "Change the cleanup")

    def add_tree(self) -> None:
        self.git("worktree", "add", "-q", "--detach", self.tree, "HEAD")

    def remove(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [TOOL, *args],
            cwd=self.repo,
            check=False,
            capture_output=True,
            text=True,
            env={**os.environ, "CLEANUP_LOG": self.log},
        )

    def cleaned(self) -> list[str]:
        if not os.path.exists(self.log):
            return []
        with open(self.log, encoding="utf-8") as stream:
            return [os.path.realpath(line) for line in stream.read().splitlines()]

    def listed(self) -> bool:
        return self.tree in self.git("worktree", "list", "--porcelain")

    def test_runs_the_cleanup_in_the_worktree_then_removes_it(self) -> None:
        self.add_tree()
        result = self.remove(self.tree)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.cleaned(), [self.tree])
        self.assertFalse(os.path.exists(self.tree))
        self.assertFalse(self.listed())

    def test_runs_the_cleanup_the_entry_points_name(self) -> None:
        self.git("mv", "scripts/check-cleanup", "scripts/remove-things")
        self.write(".vibes-entry-points", "cleanup scripts/remove-things\n")
        self.write("scripts/remove-things", '#!/bin/sh\npwd >> "${CLEANUP_LOG}"\n')
        self.recommit()
        self.add_tree()
        result = self.remove(self.tree)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("start: scripts/remove-things", result.stdout)
        self.assertEqual(self.cleaned(), [self.tree])

    def test_times_the_cleanup(self) -> None:
        self.add_tree()
        lines = self.remove(self.tree).stdout.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertRegex(
            lines[0],
            rf"\A{STAMP} start: scripts/check-cleanup\Z",
        )
        self.assertRegex(
            lines[1],
            rf"\A{STAMP} end: scripts/check-cleanup \(\d+ s\)\Z",
        )

    def test_removes_a_worktree_with_uncommitted_changes(self) -> None:
        self.add_tree()
        with open(os.path.join(self.tree, "new.txt"), "w", encoding="utf-8") as stream:
            stream.write("left over\n")
        result = self.remove(self.tree)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(os.path.exists(self.tree))

    def test_a_failed_cleanup_is_reported_and_the_worktree_still_goes(self) -> None:
        self.cleanup("echo stuck; exit 1")
        self.recommit()
        self.add_tree()
        result = self.remove(self.tree)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("scripts/check-cleanup failed", result.stderr)
        self.assertIn("stuck", result.stderr)
        self.assertFalse(os.path.exists(self.tree))

    def test_a_cleanup_that_isnt_executable_doesnt_run(self) -> None:
        self.cleanup('pwd >> "${CLEANUP_LOG}"', executable=False)
        self.recommit()
        self.add_tree()
        result = self.remove(self.tree)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.cleaned(), [])
        self.assertFalse(os.path.exists(self.tree))

    def test_a_project_without_a_cleanup_just_removes_it(self) -> None:
        os.remove(os.path.join(self.repo, "scripts", "check-cleanup"))
        self.recommit()
        self.add_tree()
        result = self.remove(self.tree)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(os.path.exists(self.tree))

    def test_a_folder_already_gone_is_pruned(self) -> None:
        self.add_tree()
        shutil.rmtree(self.tree)
        result = self.remove(self.tree)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.cleaned(), [])
        self.assertFalse(self.listed())

    def test_the_main_checkout_is_refused_without_its_cleanup(self) -> None:
        result = self.remove(self.repo)
        self.assertEqual(result.returncode, 1)
        self.assertIn("not a linked worktree", result.stderr)
        self.assertEqual(self.cleaned(), [])
        self.assertTrue(os.path.exists(os.path.join(self.repo, ".git")))

    def test_works_from_a_subfolder_with_a_relative_path(self) -> None:
        self.add_tree()
        result = subprocess.run(
            [TOOL, os.path.join("task", "audit")],
            cwd=os.path.join(self.repo, ".vibes"),
            check=False,
            capture_output=True,
            text=True,
            env={**os.environ, "CLEANUP_LOG": self.log},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.cleaned(), [self.tree])
        self.assertFalse(self.listed())

    def test_needs_exactly_one_folder(self) -> None:
        for args in ((), ("a", "b")):
            with self.subTest(args=args):
                result = self.remove(*args)
                self.assertEqual(result.returncode, 2)
                self.assertIn("usage: remove-worktree <dir>", result.stderr)


if __name__ == "__main__":
    unittest.main()
