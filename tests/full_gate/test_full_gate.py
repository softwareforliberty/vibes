"""full-gate: the full gate on a branch's newest commit, at a handoff.

python3 -I -m unittest discover -s tests/full_gate -t tests/full_gate
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(ROOT, "bin", "full-gate")
GIT = {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
}
# Logs the files it sees changed since HEAD, as a gate that checks only
# what a commit touches would, and fails when the commit holds a file
# named "broken".
CHECK = """#!/usr/bin/env bash
#
# Guides: languages/BASH
set -euo pipefail
{
  printf '%s:' "${0##*/}"
  git diff --name-only HEAD | tr '\\n' ' '
  printf '\\n'
} >>"${RUNS_LOG}"
if [[ -e broken ]]; then
  echo "[2026-12-28 10:00:00] ==> tests failed (3 s):"
  echo "the build is broken"
  exit 1
fi
"""


class FullGateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        self.runs_log = os.path.join(self.repo, ".git", "runs.log")
        self.git("init", "-q", "-b", "main")
        self.script("scripts/check")
        self.commit("start.txt", "Start")
        self.base = self.head()
        self.git("switch", "-q", "-c", "vibe/orders")

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-C", self.repo, *args],
            check=True,
            capture_output=True,
            text=True,
            env={**os.environ, **GIT},
        ).stdout.strip()

    def script(self, path: str) -> None:
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as stream:
            stream.write(CHECK)
        os.chmod(full, 0o755)

    def commit(self, path: str, subject: str) -> None:
        full = os.path.join(self.repo, path)
        if not os.path.exists(full):
            with open(full, "w", encoding="utf-8") as stream:
                stream.write(f"{subject}\n")
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", subject)

    def head(self) -> str:
        return self.git("rev-parse", "HEAD")

    def run_tool(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [TOOL, "--since", self.base, *args],
            cwd=self.repo,
            capture_output=True,
            text=True,
            env={**os.environ, **GIT, "RUNS_LOG": self.runs_log},
            check=False,
        )

    def runs(self) -> list[str]:
        with open(self.runs_log, encoding="utf-8") as stream:
            return stream.read().splitlines()

    def test_checks_every_change_since_the_run_began(self) -> None:
        self.commit("a.txt", "Add a")
        self.commit("b.txt", "Add b")
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("PASSED "), result.stdout)
        self.assertIn("Add a", result.stdout)
        self.assertIn("Add b", result.stdout)
        self.assertEqual(self.runs(), ["check:a.txt b.txt "])

    def test_the_next_run_starts_from_the_last_pass(self) -> None:
        self.commit("a.txt", "Add a")
        self.run_tool()
        self.commit("b.txt", "Add b")
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("Add a", result.stdout)
        self.assertEqual(self.runs()[-1], "check:b.txt ")

    def test_a_commit_that_passed_is_not_checked_again(self) -> None:
        self.commit("a.txt", "Add a")
        self.run_tool()
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("passed already", result.stdout)
        self.assertEqual(len(self.runs()), 1)

    def test_a_failure_names_the_commits_and_what_failed(self) -> None:
        self.commit("a.txt", "Add a")
        self.run_tool()
        self.commit("broken", "Break the build")
        result = self.run_tool()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertTrue(result.stdout.startswith("FAILED "), result.stdout)
        self.assertIn("Break the build", result.stdout)
        self.assertIn("the build is broken", result.stdout)
        log = os.path.join(self.repo, ".vibes", "commit-gate", "full-gate.log")
        with open(log, encoding="utf-8") as stream:
            self.assertIn("the build is broken", stream.read())
        # The fix is checked with the commits that failed.
        os.remove(os.path.join(self.repo, "broken"))
        self.commit("fix.txt", "Fix the build")
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Break the build", result.stdout)

    def test_runs_the_handoff_gate_the_project_names(self) -> None:
        self.script("scripts/handoff")
        with open(
            os.path.join(self.repo, ".vibes-entry-points"), "w", encoding="utf-8"
        ) as stream:
            stream.write("gate-handoff scripts/handoff\n")
        self.commit("a.txt", "Add a")
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.runs()[0].startswith("handoff:"), self.runs())

    def test_runs_the_gate_the_project_names_without_a_handoff_line(self) -> None:
        self.git("mv", "scripts/check", "scripts/gate")
        with open(
            os.path.join(self.repo, ".vibes-entry-points"), "w", encoding="utf-8"
        ) as stream:
            stream.write("gate scripts/gate\n")
        self.commit("a.txt", "Add a")
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.runs()[0].startswith("gate:"), self.runs())

    def when(self) -> str:
        return subprocess.run(
            [TOOL, "--when"],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def test_runs_at_each_handoff_by_default(self) -> None:
        self.assertEqual(self.when(), "handoff")

    def test_runs_once_a_batch_when_the_handoff_gate_asks(self) -> None:
        path = os.path.join(self.repo, "scripts", "check")
        with open(path, "a", encoding="utf-8") as stream:
            stream.write("# Gate: copy per-batch\n")
        self.assertEqual(self.when(), "batch")

    def test_only_one_runs_at_a_time(self) -> None:
        self.commit("a.txt", "Add a")
        lock = os.path.join(self.repo, ".git", "vibes-full-gate.lock")
        os.mkdir(lock)
        with open(os.path.join(lock, "owner"), "w", encoding="utf-8") as stream:
            stream.write(f"{os.getpid()} abc1234\n")
        result = self.run_tool()
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertIn("already checking abc1234", result.stdout)
        self.assertTrue(os.path.isdir(lock))

    def test_a_lock_left_by_a_dead_run_is_taken_over(self) -> None:
        self.commit("a.txt", "Add a")
        lock = os.path.join(self.repo, ".git", "vibes-full-gate.lock")
        os.mkdir(lock)
        dead = subprocess.Popen(["true"])
        dead.wait()
        with open(os.path.join(lock, "owner"), "w", encoding="utf-8") as stream:
            stream.write(f"{dead.pid} abc1234\n")
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(os.path.exists(lock))

    def test_leaves_the_checkout_and_no_copy_behind(self) -> None:
        self.commit("a.txt", "Add a")
        status = self.git("status", "--porcelain")
        self.run_tool()
        self.assertEqual(self.git("status", "--porcelain"), status)
        self.assertEqual(len(self.git("worktree", "list").splitlines()), 1)

    def test_records_the_tree_for_check_all(self) -> None:
        self.commit("a.txt", "Add a")
        self.run_tool()
        path = os.path.join(self.repo, ".git", "vibes-gate-full-trees")
        with open(path, encoding="utf-8") as stream:
            self.assertEqual(
                stream.read().split(), [self.git("rev-parse", "HEAD^{tree}")]
            )


if __name__ == "__main__":
    unittest.main()
