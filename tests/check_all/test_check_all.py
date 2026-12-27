"""check-all: scripts/check --all once for each tree.

python3 -I -m unittest discover -s tests/check_all -t tests/check_all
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
TOOL = os.path.join(ROOT, "bin", "check-all")


class CheckAllTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.runs = os.path.join(self.repo, ".git", "check-runs")
        self.git("init", "-q", "-b", "main")
        self.check("exit 0")
        self.write("a.txt", "a\n")
        self.commit("Start")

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

    def check(self, then: str) -> None:
        """A scripts/check that counts its runs and their arguments."""
        self.write("scripts/check", f'#!/bin/sh\necho "$*" >> "{self.runs}"\n{then}\n')
        os.chmod(os.path.join(self.repo, "scripts", "check"), 0o755)

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", message)

    def run_tool(
        self, cwd: str | None = None, *args: str
    ) -> subprocess.CompletedProcess:
        return subprocess.run(
            [TOOL, *args],
            cwd=cwd or self.repo,
            check=False,
            capture_output=True,
            text=True,
        )

    def tree(self) -> str:
        return self.git("rev-parse", "HEAD^{tree}").strip()

    def runs_of_check(self) -> list[str]:
        if not os.path.exists(self.runs):
            return []
        with open(self.runs, encoding="utf-8") as stream:
            return stream.read().splitlines()

    def test_a_pass_runs_with_all_and_is_remembered(self) -> None:
        first = self.run_tool()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertRegex(first.stdout, r"PASSED [0-9a-f]{40}\n\Z")
        second = self.run_tool()
        self.assertEqual(second.returncode, 0)
        self.assertIn("(already)", second.stdout)
        self.assertEqual(self.runs_of_check(), ["--all"])

    def test_runs_the_check_unsigned(self) -> None:
        self.check(
            f'git config --type=bool --get commit.gpgsign >> "{self.runs}"\n'
            f'git config --get user.name >> "{self.runs}"'
        )
        self.commit("Record the signing")
        result = subprocess.run(
            [TOOL],
            cwd=self.repo,
            check=False,
            capture_output=True,
            text=True,
            env={
                **os.environ,
                "GIT_CONFIG_COUNT": "2",
                "GIT_CONFIG_KEY_0": "commit.gpgsign",
                "GIT_CONFIG_VALUE_0": "true",
                "GIT_CONFIG_KEY_1": "user.name",
                "GIT_CONFIG_VALUE_1": "kept",
            },
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.runs_of_check(), ["--all", "false", "kept"])

    def test_the_same_files_at_another_commit_count_as_passed(self) -> None:
        self.run_tool()
        self.git("commit", "-q", "--no-verify", "--allow-empty", "-m", "Mark")
        self.assertIn("(already)", self.run_tool().stdout)
        self.assertEqual(len(self.runs_of_check()), 1)

    def test_new_files_run_again(self) -> None:
        self.run_tool()
        self.write("a.txt", "b\n")
        self.commit("Change a")
        result = self.run_tool()
        self.assertNotIn("(already)", result.stdout)
        self.assertEqual(len(self.runs_of_check()), 2)

    def test_a_failure_is_run_again_every_time(self) -> None:
        self.check("exit 1")
        self.commit("Break the check")
        for _ in range(2):
            result = self.run_tool()
            self.assertEqual(result.returncode, 1)
            self.assertIn("FAILED", result.stdout)
        self.assertEqual(len(self.runs_of_check()), 2)

    def test_a_tree_with_changes_is_refused(self) -> None:
        for change in ("modified", "untracked"):
            with self.subTest(change=change):
                path = "a.txt" if change == "modified" else "new.txt"
                self.write(path, "changed\n")
                result = self.run_tool()
                self.assertEqual(result.returncode, 2)
                self.assertIn("has changes", result.stderr)
                os.remove(
                    os.path.join(self.repo, path)
                ) if change == "untracked" else self.git("checkout", "a.txt")
        self.assertEqual(self.runs_of_check(), [])

    def test_a_change_while_it_runs_records_nothing(self) -> None:
        self.check(f'echo x > "{self.repo}/a.txt"')
        self.commit("A check that writes")
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("CHANGED", result.stdout)
        self.git("checkout", "a.txt")
        self.assertNotIn("(already)", self.run_tool().stdout)

    def test_worktrees_share_what_passed(self) -> None:
        self.run_tool()
        worktree = os.path.join(self.repo, ".git", "wt")
        self.git("worktree", "add", "-q", "--detach", worktree)
        self.assertIn("(already)", self.run_tool(worktree).stdout)

    def test_runs_the_gate_the_entry_points_name(self) -> None:
        self.git("mv", "scripts/check", "scripts/gate")
        self.write(".vibes-entry-points", "gate scripts/gate\n")
        self.commit("Move the gate")
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("start: scripts/gate --all", result.stdout)
        self.assertEqual(self.runs_of_check(), ["--all"])

    def test_a_problem_in_the_entry_points_is_an_error(self) -> None:
        self.write(".vibes-entry-points", "gate scripts/gone\n")
        self.commit("Break the entry points")
        result = self.run_tool()
        self.assertEqual(result.returncode, 2)
        self.assertIn(".vibes-entry-points:1:", result.stderr)

    def gate_passed(self) -> None:
        """Records HEAD's tree as one the commit gate passed in full."""
        common = self.git("rev-parse", "--git-common-dir").strip()
        with open(
            os.path.join(self.repo, common, "vibes-gate-full-trees"),
            "w",
            encoding="utf-8",
        ) as stream:
            stream.write(f"{self.tree()}\n")

    def test_runs_only_the_slow_tests_on_a_tree_the_gate_passed(self) -> None:
        self.gate_passed()
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.runs_of_check(), ["--slow"])
        self.assertIn("PASSED", result.stdout)

    def test_runs_everything_when_the_script_has_no_slow_mode(self) -> None:
        self.check('[ "$1" = --slow ] && exit 2; exit 0')
        self.commit("Refuse --slow")
        self.gate_passed()
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.runs_of_check(), ["--slow", "--all"])
        self.assertIn("has no --slow", result.stdout)

    def test_no_scripts_check_is_an_error(self) -> None:
        os.remove(os.path.join(self.repo, "scripts", "check"))
        self.commit("Drop the check")
        self.assertEqual(self.run_tool().returncode, 2)

    def test_times_the_run(self) -> None:
        for then, verdict in (("true", "PASSED"), ("false", "FAILED")):
            with self.subTest(verdict=verdict):
                self.check(then)
                self.commit(verdict)
                lines = self.run_tool().stdout.splitlines()
                self.assertRegex(
                    lines[0],
                    rf"\A{STAMP} start: scripts/check --all\Z",
                )
                self.assertRegex(
                    lines[-2],
                    rf"\A{STAMP} end: scripts/check --all \(\d+ s\)\Z",
                )
                self.assertTrue(lines[-1].startswith(verdict))

    def test_a_run_skipped_prints_no_times(self) -> None:
        self.run_tool()
        self.assertNotIn("start:", self.run_tool().stdout)
        self.assertNotIn("start:", self.run_tool(None, "--passed").stdout)

    def test_passed_prints_a_tree_that_passed_and_runs_nothing(self) -> None:
        self.run_tool()
        result = self.run_tool(None, "--passed")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, self.tree() + "\n")
        self.assertEqual(self.runs_of_check(), ["--all"])

    def test_passed_is_quiet_for_a_tree_that_hasnt_passed(self) -> None:
        result = self.run_tool(None, "--passed")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.runs_of_check(), [])

    def test_passed_is_quiet_for_a_tree_that_failed(self) -> None:
        self.check("exit 1")
        self.commit("Fail")
        self.run_tool()
        result = self.run_tool(None, "--passed")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.runs_of_check(), ["--all"])

    def test_passed_is_quiet_while_the_files_have_changes(self) -> None:
        self.run_tool()
        self.write("a.txt", "changed\n")
        result = self.run_tool(None, "--passed")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")

    def test_passed_reads_another_worktree(self) -> None:
        self.run_tool()
        worktree = os.path.join(self.repo, ".git", "wt")
        self.git("worktree", "add", "-q", "--detach", worktree)
        for args in (
            ("--passed", "--tree", worktree),
            ("--tree", worktree, "--passed"),
        ):
            with self.subTest(args=args):
                result = self.run_tool(None, *args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, self.tree() + "\n")

    def audit(self, header: str, path: str = "scripts/audit") -> None:
        """Commits an audit script with the header given."""
        self.write(path, f"#!/bin/sh\n#\n# The audit.\n{header}\nexit 0\n")
        os.chmod(os.path.join(self.repo, path), 0o755)
        self.commit("Add the audit")

    def test_covered_by_audit_when_the_audit_says_it_runs_the_check(self) -> None:
        self.audit("# Audit: runs-check")
        result = self.run_tool(None, "--covered-by-audit")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "scripts/audit\n")
        self.assertEqual(self.runs_of_check(), [])

    def test_not_covered_without_the_line(self) -> None:
        self.audit("# Audit: something-else")
        result = self.run_tool(None, "--covered-by-audit")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")

    def test_not_covered_without_an_audit(self) -> None:
        result = self.run_tool(None, "--covered-by-audit")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")

    def test_reads_the_audit_the_entry_points_name(self) -> None:
        self.write(".vibes-entry-points", "audit scripts/on-audit/audit.bash\n")
        self.audit("# Audit: runs-check", "scripts/on-audit/audit.bash")
        result = self.run_tool(None, "--covered-by-audit")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "scripts/on-audit/audit.bash\n")

    def test_record_keeps_the_tree_an_audit_passed(self) -> None:
        self.audit("# Audit: runs-check")
        result = self.run_tool(None, "--record")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, f"RECORDED {self.tree()}\n")
        self.assertEqual(self.run_tool().stdout, f"PASSED {self.tree()} (already)\n")
        self.assertEqual(self.runs_of_check(), [])

    def test_record_refuses_an_audit_that_doesnt_run_the_check(self) -> None:
        self.audit("")
        result = self.run_tool(None, "--record")
        self.assertEqual(result.returncode, 2)
        self.assertIn("# Audit: runs-check", result.stderr)
        self.assertEqual(self.run_tool(None, "--passed").returncode, 1)

    def test_record_refuses_a_tree_with_changes(self) -> None:
        self.audit("# Audit: runs-check")
        self.write("a.txt", "changed\n")
        result = self.run_tool(None, "--record")
        self.assertEqual(result.returncode, 2)
        self.assertIn("changes", result.stderr)

    def test_record_reads_another_worktree(self) -> None:
        self.audit("# Audit: runs-check")
        worktree = os.path.join(self.repo, ".git", "wt")
        self.git("worktree", "add", "-q", "--detach", worktree)
        result = self.run_tool(None, "--record", "--tree", worktree)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.run_tool(None, "--passed").stdout, self.tree() + "\n")

    def test_a_wrong_argument_is_a_usage_error(self) -> None:
        for args in (
            ("--tree",),
            ("--passed", "--passed"),
            ("--all",),
            ("--passed", "--record"),
            ("--record", "--covered-by-audit"),
        ):
            with self.subTest(args=args):
                result = self.run_tool(None, *args)
                self.assertEqual(result.returncode, 2)
                self.assertIn(
                    "usage: check-all [--passed | --record | --covered-by-audit]"
                    " [--tree <dir>]",
                    result.stderr,
                )


if __name__ == "__main__":
    unittest.main()
