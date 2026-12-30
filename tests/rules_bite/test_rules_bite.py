"""bin/rules-bite, on a project whose check forbids an edge reaching into
the core's internals.

    python3 -I -m unittest discover -s tests/rules_bite -t tests/rules_bite
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# The date and time that lib/timing prints around a step.
STAMP = r"\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\]"
SCRIPT = os.path.join(ROOT, "bin", "rules-bite")

CHECK = """#!/bin/sh
# Guides: languages/SH
# Edges use only the core's entry points.
if grep -rn 'core/internal' src/edge; then
  echo 'edge reaches into core/internal' >&2
  exit 1
fi
"""

BREACH = """Rule: an edge uses only the core's entry points
Fails with: edge reaches into core/internal

diff --git a/src/edge/breach.sh b/src/edge/breach.sh
new file mode 100644
--- /dev/null
+++ b/src/edge/breach.sh
@@ -0,0 +1 @@
+. ../core/internal/parse.sh
"""


# A check that runs one check alone with --only, as the commit-gate skill
# asks, logging how it was run, and the checkout it stands for.
CHECK_ONLY = """#!/bin/sh
# Guides: languages/SH
echo "args:$*" >> "${ARGS_LOG}"
echo "checkout:${VIBES_GATE_CHECKOUT:-}" >> "${ARGS_LOG}"
if [ "$1" = --only ] && [ "$2" != 'edge entry points' ]; then
  echo "no check named $2" >&2
  exit 2
fi
if grep -rn 'core/internal' src/edge; then
  echo '==> edge entry points failed (0 s):'
  exit 1
fi
"""

# The same check, without --only: it refuses the option.
CHECK_NO_ONLY = """#!/bin/sh
# Guides: languages/SH
echo "args:$*" >> "${ARGS_LOG}"
if [ "$1" = --only ]; then
  echo 'usage: scripts/check [--static | --all]' >&2
  exit 2
fi
if grep -rn 'core/internal' src/edge; then
  echo '==> edge entry points failed (0 s):'
  exit 1
fi
"""

# A scripts/test-one that fails the edge's test while the breach is there.
TEST_ONE = """#!/bin/sh
# Guides: languages/SH
echo "test-one:$#:$*" >> "${ARGS_LOG}"
if grep -rn 'core/internal' src/edge; then
  echo 'not ok 1 an edge uses only entry points'
  exit 1
fi
"""


class Project(unittest.TestCase):
    """A project with the rule, and the breach that proved it."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        self.git("init", "-q", "-b", "main")
        self.write("scripts/check", CHECK, executable=True)
        self.write("src/edge/main.sh", ". ../core/entry.sh\n")
        self.write("src/core/entry.sh", "true\n")
        self.write("scripts/breaches/edge-entry-points.patch", BREACH)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "Add the rule and its breach")

    def git(self, *args: str) -> None:
        subprocess.run(
            [
                "git",
                "-C",
                self.repo,
                "-c",
                "user.name=t",
                "-c",
                "user.email=t@example.com",
                *args,
            ],
            check=True,
            capture_output=True,
        )

    def write(self, path: str, text: str, executable: bool = False) -> None:
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as stream:
            stream.write(text)
        if executable:
            os.chmod(full, 0o755)

    def bite(
        self, *args: str, env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess:
        return subprocess.run(
            [SCRIPT, *args],
            cwd=self.repo,
            text=True,
            capture_output=True,
            check=False,
            env={**os.environ, "ARGS_LOG": self.args_log, **(env or {})},
        )

    @property
    def args_log(self) -> str:
        return os.path.join(self.repo, ".git", "args.log")

    def runs(self) -> list[str]:
        """The lines the checks logged, or none when nothing ran."""
        try:
            with open(self.args_log, encoding="utf-8") as stream:
                return stream.read().splitlines()
        except FileNotFoundError:
            return []

    def breach(self, header: str, path: str = "edge-entry-points") -> None:
        """Replaces the breach's header lines with those given."""
        self.write(
            f"scripts/breaches/{path}.patch",
            header + BREACH.split("\n", 2)[2],
        )

    def log(self, name: str = "edge-entry-points") -> str:
        with open(
            os.path.join(self.repo, ".vibes", "rules-bite", f"{name}.log"),
            encoding="utf-8",
        ) as stream:
            return stream.read()


class RulesBiteTest(Project):
    def test_a_rule_that_still_bites(self) -> None:
        result = self.bite()
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 3, result.stdout)
        self.assertRegex(
            lines[0],
            rf"\A{STAMP} start: scripts/breaches/edge-entry-points.patch\Z",
        )
        self.assertRegex(
            lines[1],
            rf"\A{STAMP} end: scripts/breaches/edge-entry-points.patch \(\d+ s\)\Z",
        )
        self.assertEqual(lines[2], "BITES scripts/breaches/edge-entry-points.patch")
        with open(
            os.path.join(self.repo, ".vibes", "rules-bite", "edge-entry-points.log"),
            encoding="utf-8",
        ) as stream:
            self.assertIn("edge reaches into core/internal", stream.read())

    def test_leaves_no_worktree_or_change_behind(self) -> None:
        self.bite()
        worktrees = subprocess.run(
            ["git", "-C", self.repo, "worktree", "list"],
            text=True,
            capture_output=True,
            check=True,
        ).stdout.splitlines()
        self.assertEqual(len(worktrees), 1)
        self.assertFalse(
            os.path.exists(os.path.join(self.repo, "src", "edge", "breach.sh"))
        )

    def test_a_rule_that_stopped_biting(self) -> None:
        self.write(
            "scripts/check", CHECK.replace("src/edge", "src/edges"), executable=True
        )
        self.git("commit", "-qam", "Point the check elsewhere")
        result = self.bite()
        self.assertEqual(result.returncode, 1)
        self.assertIn("MISSED scripts/breaches/edge-entry-points.patch", result.stdout)

    def test_staged_checks_what_is_about_to_be_committed(self) -> None:
        self.write(
            "scripts/check", CHECK.replace("src/edge", "src/edges"), executable=True
        )
        self.git("add", "scripts/check")
        self.assertEqual(self.bite().returncode, 0)
        result = self.bite("--staged")
        self.assertEqual(result.returncode, 1)
        self.assertIn("MISSED", result.stdout)

    def test_a_failure_for_another_reason_isnt_proof(self) -> None:
        self.write(
            "scripts/breaches/edge-entry-points.patch",
            BREACH.replace(
                "Fails with: edge reaches into core/internal",
                "Fails with: something else",
            ),
        )
        self.git("commit", "-qam", "Expect another message")
        result = self.bite()
        self.assertEqual(result.returncode, 1)
        self.assertIn("ELSEWHERE", result.stdout)

    def test_quotes_count_as_the_same_in_any_form(self) -> None:
        self.write(
            "scripts/check",
            CHECK.replace(
                "echo 'edge reaches into core/internal'",
                'echo "edge reaches into \u2018core/internal\u2019"',
            ),
            executable=True,
        )
        self.write(
            "scripts/breaches/edge-entry-points.patch",
            BREACH.replace(
                "Fails with: edge reaches into core/internal",
                "Fails with: edge reaches into 'core/internal'",
            ),
        )
        self.git("commit", "-qam", "Quote the path")
        result = self.bite()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_a_breach_that_no_longer_applies(self) -> None:
        self.write("src/edge/breach.sh", "already here\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Take the breach's file")
        result = self.bite()
        self.assertEqual(result.returncode, 1)
        self.assertIn("STALE", result.stdout)

    def test_ends_by_naming_each_breach_that_blocks(self) -> None:
        self.write(
            "scripts/breaches/an-old-rule.patch",
            BREACH.replace("src/edge/breach.sh", "src/gone/breach.sh"),
        )
        self.write("src/gone/breach.sh", "already here\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Add a breach that no longer applies")
        result = self.bite()
        self.assertEqual(result.returncode, 1)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[0], "STALE scripts/breaches/an-old-rule.patch")
        self.assertEqual(lines[-2], "BITES scripts/breaches/edge-entry-points.patch")
        self.assertEqual(
            lines[-1],
            "blocked by: STALE scripts/breaches/an-old-rule.patch"
            " (.vibes/rules-bite/an-old-rule.log)",
        )

    def test_a_breach_needs_its_rule_and_message(self) -> None:
        self.write("scripts/breaches/edge-entry-points.patch", BREACH.split("\n", 2)[2])
        self.git("commit", "-qam", "Drop the header")
        result = self.bite()
        self.assertEqual(result.returncode, 2)
        self.assertIn("needs a Rule: line", result.stderr)

    def test_no_breaches(self) -> None:
        self.git("rm", "-q", "scripts/breaches/edge-entry-points.patch")
        self.git("commit", "-qm", "Drop it")
        self.assertEqual(self.bite().stdout, "NO BREACHES\n")

    def test_runs_the_check_unsigned(self) -> None:
        log = os.path.join(self.repo, ".git", "signing.log")
        self.write(
            "scripts/check",
            CHECK.replace(
                "#!/bin/sh\n",
                '#!/bin/sh\ngit config --type=bool --get commit.gpgsign >> "${SIGN_LOG}"\n'
                'git config --get user.name >> "${SIGN_LOG}"\n',
                1,
            ),
            executable=True,
        )
        self.git("commit", "-qam", "Record the signing")
        result = self.bite(
            env={
                "SIGN_LOG": log,
                "GIT_CONFIG_COUNT": "2",
                "GIT_CONFIG_KEY_0": "commit.gpgsign",
                "GIT_CONFIG_VALUE_0": "true",
                "GIT_CONFIG_KEY_1": "user.name",
                "GIT_CONFIG_VALUE_1": "kept",
            }
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(log, encoding="utf-8") as stream:
            self.assertEqual(stream.read().split(), ["false", "kept"])

    def test_staged_on_a_first_commit(self) -> None:
        shutil.rmtree(os.path.join(self.repo, ".git"))
        self.git("init", "-q", "-b", "main")
        self.git("add", ".")
        result = self.bite("--staged")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("BITES", result.stdout)

    def test_runs_the_cleanup_in_the_copy_before_it_goes(self) -> None:
        log = os.path.join(self.repo, ".git", "cleanup.log")
        self.write(
            "scripts/check-cleanup",
            '#!/bin/sh\ntest -f scripts/check && pwd >> "${CLEANUP_LOG}"\n',
            executable=True,
        )
        self.git("add", ".")
        self.git("commit", "-qm", "Add the cleanup")
        result = self.bite(env={"CLEANUP_LOG": log})
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(log, encoding="utf-8") as stream:
            cleaned = stream.read().splitlines()
        self.assertEqual(len(cleaned), 1)
        self.assertNotEqual(os.path.realpath(cleaned[0]), self.repo)
        self.assertFalse(os.path.exists(cleaned[0]))

    def test_a_failed_cleanup_is_reported_but_keeps_the_verdict(self) -> None:
        self.write(
            "scripts/check-cleanup", "#!/bin/sh\necho stuck; exit 1\n", executable=True
        )
        self.git("add", ".")
        self.git("commit", "-qm", "Add the cleanup")
        result = self.bite()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("scripts/check-cleanup failed", result.stderr)
        self.assertIn("stuck", result.stderr)


# A check that, with the breach there, waits up to 5 seconds for another
# run of it to start, and says whether it ran alone.
CHECK_TOGETHER = """#!/bin/sh
# Guides: languages/SH
if grep -rn 'core/internal' src/edge; then
  echo "$$" >> "${ARGS_LOG}"
  tries=0
  while [ "$(wc -l < "${ARGS_LOG}")" -lt 2 ] && [ "${tries}" -lt 50 ]; do
    sleep 0.1
    tries=$((tries + 1))
  done
  [ "$(wc -l < "${ARGS_LOG}")" -ge 2 ] || echo 'ran alone'
  echo 'edge reaches into core/internal' >&2
  exit 1
fi
"""


class LeftBehindTest(Project):
    """Worktrees a rules-bite run left when it was killed outright, as with
    SIGKILL, are removed by the next run; a running one's are kept."""

    def left_run(self, pid: int, *, age_hours: float = 0) -> str:
        """A scratch folder as a run with the pid given left it, holding a
        registered worktree; returns the worktree's path.
        """
        scratch = os.path.realpath(tempfile.mkdtemp(prefix="rules-bite-"))
        self.addCleanup(shutil.rmtree, scratch, ignore_errors=True)
        if pid:
            with open(os.path.join(scratch, "pid"), "w", encoding="utf-8") as stream:
                stream.write(f"{pid}\n")
        work = os.path.join(scratch, "work-1")
        self.git("worktree", "add", "--detach", "--quiet", work, "HEAD")
        if age_hours:
            then = time.time() - age_hours * 3600
            os.utime(scratch, (then, then))
        return work

    def worktrees(self) -> list[str]:
        listed = subprocess.run(
            ["git", "-C", self.repo, "worktree", "list", "--porcelain"],
            text=True,
            capture_output=True,
            check=True,
        ).stdout
        return [
            line.removeprefix("worktree ")
            for line in listed.splitlines()
            if line.startswith("worktree ")
        ][1:]

    def dead_pid(self) -> int:
        gone = subprocess.Popen(["true"])
        gone.wait()
        return gone.pid

    def test_removes_a_dead_run_s_worktree(self) -> None:
        work = self.left_run(self.dead_pid())
        result = self.bite()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.worktrees(), [])
        self.assertFalse(os.path.exists(os.path.dirname(work)))
        self.assertIn(f"removing a worktree a stopped run left: {work}", result.stderr)

    def test_keeps_a_running_run_s_worktree(self) -> None:
        work = self.left_run(os.getpid())
        self.bite()
        self.assertEqual(self.worktrees(), [work])

    def test_without_a_pid_only_an_old_one_is_removed(self) -> None:
        new = self.left_run(0)
        old = self.left_run(0, age_hours=25)
        self.bite()
        self.assertEqual(self.worktrees(), [new])
        self.assertFalse(os.path.exists(old))

    def test_another_worktree_is_kept(self) -> None:
        other = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, other, ignore_errors=True)
        work = os.path.join(other, "work-1")
        self.git("worktree", "add", "--detach", "--quiet", work, "HEAD")
        self.bite()
        self.assertEqual(self.worktrees(), [work])

    def test_a_hangup_removes_its_worktrees(self) -> None:
        self.write(
            "scripts/check",
            CHECK.replace("if grep", "sleep 30\nif grep", 1),
            executable=True,
        )
        self.git("commit", "-qam", "A slow check")
        biting = subprocess.Popen(
            [SCRIPT],
            cwd=self.repo,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        deadline = time.monotonic() + 20
        while not self.worktrees() and time.monotonic() < deadline:
            time.sleep(0.1)
        self.assertTrue(self.worktrees())
        os.killpg(biting.pid, signal.SIGHUP)
        biting.wait(timeout=20)
        self.assertEqual(self.worktrees(), [])


class ParallelTest(Project):
    """Several breaches proved at once, each in a worktree of its own."""

    NAMES = ("c-third", "a-first", "b-second")

    def setUp(self) -> None:
        super().setUp()
        self.write("scripts/check", CHECK_TOGETHER, executable=True)
        for name in self.NAMES:
            self.write(f"scripts/breaches/{name}.patch", BREACH)
        self.git("add", ".")
        self.git("commit", "-qm", "Add more breaches")

    def verdicts(self, result: subprocess.CompletedProcess) -> list[str]:
        return [line for line in result.stdout.splitlines() if "[" not in line]

    def test_proves_breaches_at_once(self) -> None:
        result = self.bite(env={"VIBES_RULES_BITE_JOBS": "4"})
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in (*self.NAMES, "edge-entry-points"):
            with self.subTest(name=name):
                self.assertIn("edge reaches into core/internal", self.log(name))
                self.assertNotIn("ran alone", self.log(name))

    def test_prints_each_breach_whole_in_the_order_of_their_names(self) -> None:
        result = self.bite(env={"VIBES_RULES_BITE_JOBS": "4"})
        lines = result.stdout.splitlines()
        names = ["a-first", "b-second", "c-third", "edge-entry-points"]
        self.assertEqual(len(lines), 3 * len(names), result.stdout)
        for at, name in enumerate(names):
            path = f"scripts/breaches/{name}.patch"
            with self.subTest(name=name):
                self.assertRegex(lines[3 * at], rf"\A{STAMP} start: {path}\Z")
                self.assertRegex(lines[3 * at + 1], rf"\A{STAMP} end: {path} ")
                self.assertEqual(lines[3 * at + 2], f"BITES {path}")

    def test_one_job_proves_them_in_turn(self) -> None:
        result = self.bite(env={"VIBES_RULES_BITE_JOBS": "1"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ran alone", self.log("a-first"))

    def test_leaves_no_worktree_behind(self) -> None:
        self.bite(env={"VIBES_RULES_BITE_JOBS": "4"})
        worktrees = subprocess.run(
            ["git", "-C", self.repo, "worktree", "list"],
            text=True,
            capture_output=True,
            check=True,
        ).stdout.splitlines()
        self.assertEqual(len(worktrees), 1)

    def test_refuses_a_job_count_that_isnt_one_or_more(self) -> None:
        for jobs in ("0", "two", "-1"):
            with self.subTest(jobs=jobs):
                result = self.bite(env={"VIBES_RULES_BITE_JOBS": jobs})
                self.assertEqual(result.returncode, 2)
                self.assertIn("VIBES_RULES_BITE_JOBS", result.stderr)


class JobsTest(unittest.TestCase):
    """How many breaches are proved at once."""

    def jobs(self, processors: int, proving: int, named: str = "") -> int:
        sys.path.insert(0, os.path.join(ROOT, "lib"))
        self.addCleanup(sys.path.remove, os.path.join(ROOT, "lib"))
        from rules_bite import cli

        environ = {k: v for k, v in os.environ.items() if k != "VIBES_RULES_BITE_JOBS"}
        if named:
            environ["VIBES_RULES_BITE_JOBS"] = named
        with (
            mock.patch.dict(os.environ, environ, clear=True),
            mock.patch.object(cli.os, "cpu_count", return_value=processors),
        ):
            return cli.jobs(proving)

    def test_one_for_each_processor(self) -> None:
        self.assertEqual(self.jobs(processors=2, proving=70), 2)

    def test_at_most_four_on_a_large_machine(self) -> None:
        self.assertEqual(self.jobs(processors=16, proving=70), 4)

    def test_never_more_than_there_are_to_prove(self) -> None:
        self.assertEqual(self.jobs(processors=16, proving=3), 3)
        self.assertEqual(self.jobs(processors=16, proving=0), 1)

    def test_the_variable_names_any_number(self) -> None:
        self.assertEqual(self.jobs(processors=2, proving=70, named="12"), 12)


class OneCheckTest(Project):
    """Running only the check that catches the breach, for the checkout."""

    def test_runs_only_the_check_its_message_names(self) -> None:
        self.write("scripts/check", CHECK_ONLY, executable=True)
        self.breach(
            "Rule: an edge uses only the core's entry points\n"
            "Fails with: ==> edge entry points failed (\n"
        )
        self.git("commit", "-qam", "Run one check")
        result = self.bite()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("BITES", result.stdout)
        self.assertEqual(
            [line for line in self.runs() if line.startswith("args:")],
            ["args:--only edge entry points"],
        )

    def test_a_check_line_names_the_check(self) -> None:
        self.write("scripts/check", CHECK_ONLY, executable=True)
        self.breach(
            "Rule: an edge uses only the core's entry points\n"
            "Fails with: core/internal\n"
            "Check: edge entry points\n"
        )
        self.git("commit", "-qam", "Name the check")
        result = self.bite()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("args:--only edge entry points", self.runs())

    def test_runs_the_whole_check_when_it_cant_run_one(self) -> None:
        self.write("scripts/check", CHECK_NO_ONLY, executable=True)
        self.breach(
            "Rule: an edge uses only the core's entry points\n"
            "Fails with: ==> edge entry points failed (\n"
        )
        self.git("commit", "-qam", "Refuse --only")
        result = self.bite()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.runs(), ["args:--only edge entry points", "args:"])
        self.assertIn("usage: scripts/check", self.log())

    def test_a_check_that_still_passes_alone_missed(self) -> None:
        self.write(
            "scripts/check",
            CHECK_ONLY.replace("src/edge", "src/edges"),
            executable=True,
        )
        self.breach(
            "Rule: an edge uses only the core's entry points\n"
            "Fails with: ==> edge entry points failed (\n"
        )
        self.git("commit", "-qam", "Point the check elsewhere")
        result = self.bite()
        self.assertEqual(result.returncode, 1)
        self.assertIn("MISSED", result.stdout)

    def test_a_test_line_runs_only_that_test(self) -> None:
        self.write("scripts/check", CHECK_ONLY, executable=True)
        self.write("scripts/test-one", TEST_ONE, executable=True)
        self.breach(
            "Rule: an edge uses only the core's entry points\n"
            "Fails with: an edge uses only entry points\n"
            "Test: tests/edge.bats::an edge uses only entry points\n"
            "Test: tests/core.bats\n"
        )
        self.git("add", ".")
        self.git("commit", "-qm", "Prove it with a test")
        result = self.bite()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            self.runs(),
            [
                "test-one:2:tests/edge.bats::an edge uses only entry points"
                " tests/core.bats"
            ],
        )

    def test_the_check_stands_for_the_checkout(self) -> None:
        self.write("scripts/check", CHECK_ONLY, executable=True)
        self.git("commit", "-qam", "Log the checkout")
        self.bite()
        self.assertIn(f"checkout:{self.repo}", self.runs())

    def test_a_checkout_already_named_is_kept(self) -> None:
        self.write("scripts/check", CHECK_ONLY, executable=True)
        self.git("commit", "-qam", "Log the checkout")
        self.bite(env={"VIBES_GATE_CHECKOUT": "/the/checkout"})
        self.assertIn("checkout:/the/checkout", self.runs())

    def test_the_cleanup_stands_for_the_checkout_too(self) -> None:
        log = os.path.join(self.repo, ".git", "cleanup.log")
        self.write(
            "scripts/check-cleanup",
            '#!/bin/sh\necho "${VIBES_GATE_CHECKOUT:-}" >> "${CLEANUP_LOG}"\n',
            executable=True,
        )
        self.git("add", ".")
        self.git("commit", "-qm", "Add the cleanup")
        self.bite(env={"CLEANUP_LOG": log})
        with open(log, encoding="utf-8") as stream:
            self.assertEqual(stream.read().split(), [self.repo])

    def test_its_copies_say_they_are_rules_bite_s(self) -> None:
        # So a check that keeps state for the gate's own copy can tell a
        # copy holding a breach from it.
        log = os.path.join(self.repo, ".git", "cleanup.log")
        self.write(
            "scripts/check-cleanup",
            '#!/bin/sh\necho "${VIBES_RULES_BITE:-}" >> "${CLEANUP_LOG}"\n',
            executable=True,
        )
        self.git("add", ".")
        self.git("commit", "-qm", "Add the cleanup")
        self.bite(env={"CLEANUP_LOG": log, "VIBES_RULES_BITE": ""})
        with open(log, encoding="utf-8") as stream:
            self.assertEqual(stream.read().split(), ["1"])


class FitTest(Project):
    """A breach must still fit the code it was written against."""

    def test_a_folder_the_code_moved_away_from(self) -> None:
        # The rule still names src/edge, so the breach, recreating the
        # folder, would still be caught there, while the moved code isn't.
        self.git("mv", "src/edge", "src/edges")
        self.git("commit", "-qm", "Move the edge")
        result = self.bite()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            result.stdout.splitlines()[0],
            "STALE scripts/breaches/edge-entry-points.patch",
        )
        self.assertIn("src/edge", self.log())
        self.assertEqual(self.runs(), [])

    def test_a_breach_may_add_a_folder_of_its_own(self) -> None:
        self.write(
            "scripts/breaches/edge-entry-points.patch",
            BREACH.replace("src/edge/breach.sh", "src/edge/new/breach.sh"),
        )
        self.git("commit", "-qam", "Breach a new folder")
        result = self.bite()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_breach_moved_with_the_code_fits(self) -> None:
        self.git("mv", "src/edge", "src/edges")
        self.write(
            "scripts/check", CHECK.replace("src/edge", "src/edges"), executable=True
        )
        self.write(
            "scripts/breaches/edge-entry-points.patch",
            BREACH.replace("src/edge/", "src/edges/"),
        )
        self.git("commit", "-qam", "Move the edge, its rule and its breach")
        result = self.bite()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class OnABranch(Project):
    """A rule that reads the core, and a task branch off main."""

    def setUp(self) -> None:
        super().setUp()
        self.write("scripts/check", CHECK_ONLY, executable=True)
        self.breach(
            "Rule: an edge uses only the core's entry points\n"
            "Fails with: ==> edge entry points failed (\n"
            "Reads: src/core/* tools/lint.cfg\n"
        )
        self.git("commit", "-qam", "Read the core")
        self.git("switch", "-q", "-c", "task")


class ChangedTest(OnABranch):
    """--changed <base>: only the breaches whose inputs the branch changed
    are proved again; every breach must still fit."""

    def change(self, path: str) -> subprocess.CompletedProcess:
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "a", encoding="utf-8") as stream:
            stream.write("# More.\n")
        self.git("add", path)
        self.git("commit", "-qm", f"Change {path}")
        return self.bite("--changed", "main")

    def test_nothing_it_reads_changed(self) -> None:
        result = self.change("src/edge/main.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout, "UNCHANGED scripts/breaches/edge-entry-points.patch\n"
        )
        self.assertEqual(self.runs(), [])

    def test_the_checks_changed(self) -> None:
        result = self.change("scripts/check")
        self.assertIn("BITES", result.stdout)

    def test_check_file_counts_only_when_the_gate_runs_it(self) -> None:
        # A rule is checked by scripts/check --only, so scripts/check-file
        # changes its verdict only when scripts/check runs it.
        self.write("scripts/check-file", "#!/bin/sh\n", executable=True)
        self.git("add", "scripts/check-file")
        self.git("commit", "-qm", "Add the file check")
        self.git("branch", "-f", "main")
        self.assertIn("UNCHANGED", self.change("scripts/check-file").stdout)
        self.git("branch", "-f", "main")
        self.write(
            "scripts/check",
            CHECK_ONLY.replace("if [", "scripts/check-file src/*\nif [", 1),
            executable=True,
        )
        self.git("commit", "-qam", "Run the file check")
        self.git("branch", "-f", "main")
        self.assertIn("BITES", self.change("scripts/check-file").stdout)

    def test_a_file_it_reads_changed(self) -> None:
        for path in ("src/core/entry.sh", "src/core/deep/new.sh", "tools/lint.cfg"):
            with self.subTest(path=path):
                result = self.change(path)
                self.assertIn("BITES", result.stdout)

    def test_the_breach_itself_changed(self) -> None:
        result = self.change("scripts/breaches/edge-entry-points.patch")
        self.assertIn("BITES", result.stdout)

    def test_only_the_affected_breach_runs(self) -> None:
        self.write(
            "scripts/breaches/other.patch",
            "Rule: another\nFails with: ==> edge entry points failed (\n"
            "Reads: docs/other.txt\n" + BREACH.split("\n", 2)[2],
        )
        self.git("add", ".")
        self.git("commit", "-qm", "Add another")
        self.git("branch", "-f", "main")
        result = self.change("src/core/entry.sh")
        self.assertEqual(
            result.stdout.splitlines()[-2:],
            [
                "BITES scripts/breaches/edge-entry-points.patch",
                "UNCHANGED scripts/breaches/other.patch",
            ],
        )

    def test_a_breach_that_no_longer_fits_is_stale_unproved(self) -> None:
        self.git("mv", "src/edge", "src/edges")
        self.git("commit", "-qm", "Move the edge")
        result = self.bite("--changed", "main")
        self.assertEqual(result.returncode, 1)
        self.assertIn("STALE", result.stdout)
        self.assertEqual(self.runs(), [])

    def test_changes_on_the_base_dont_count(self) -> None:
        self.git("switch", "-q", "main")
        self.change("src/core/entry.sh")
        self.git("switch", "-q", "task")
        result = self.bite("--changed", "main")
        self.assertIn("UNCHANGED", result.stdout)

    def test_an_unknown_base(self) -> None:
        self.assertEqual(self.bite("--changed", "nowhere").returncode, 2)

    def test_usage(self) -> None:
        for args in (("--changed",), ("--staged", "main"), ("--other",)):
            with self.subTest(args=args):
                self.assertEqual(self.bite(*args).returncode, 2)

    def test_staged_proves_only_what_the_commit_affects(self) -> None:
        self.write("src/edge/main.sh", "true\n")
        self.git("add", "src/edge/main.sh")
        result = self.bite("--staged")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("UNCHANGED", result.stdout)
        self.write("src/core/entry.sh", "false\n")
        self.git("add", "src/core/entry.sh")
        self.assertIn("BITES", self.bite("--staged").stdout)


class RebasedTest(OnABranch):
    """--changed-between <old> <new>: after a clean rebase, only the
    breaches whose inputs the base changed are proved again."""

    def commit_change(self, path: str) -> None:
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "a", encoding="utf-8") as stream:
            stream.write("# More.\n")
        self.git("add", path)
        self.git("commit", "-qm", f"Change {path}")

    def rebase_onto(self, path: str) -> subprocess.CompletedProcess:
        """Changes the path on main, rebases the task onto it, and proves
        what the base changed between the old fork point and the new.
        """
        self.git("tag", "old-base", "main")
        self.git("switch", "-q", "main")
        self.commit_change(path)
        self.git("switch", "-q", "task")
        self.git("rebase", "-q", "main")
        return self.bite("--changed-between", "old-base", "main")

    def test_the_base_changed_nothing_it_reads(self) -> None:
        result = self.rebase_onto("src/edge/main.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout, "UNCHANGED scripts/breaches/edge-entry-points.patch\n"
        )
        self.assertEqual(self.runs(), [])

    def test_the_base_changed_a_file_it_reads(self) -> None:
        self.assertIn("BITES", self.rebase_onto("src/core/entry.sh").stdout)

    def test_the_base_changed_the_checks(self) -> None:
        self.assertIn("BITES", self.rebase_onto("scripts/check").stdout)

    def test_the_branch_s_own_changes_dont_count(self) -> None:
        self.commit_change("scripts/check")
        result = self.rebase_onto("src/edge/main.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("UNCHANGED", result.stdout)

    def test_a_breach_the_base_moved_away_from_is_stale(self) -> None:
        self.git("tag", "old-base", "main")
        self.git("switch", "-q", "main")
        self.git("mv", "src/edge", "src/edges")
        self.git("commit", "-qm", "Move the edge")
        self.git("switch", "-q", "task")
        self.git("rebase", "-q", "main")
        result = self.bite("--changed-between", "old-base", "main")
        self.assertEqual(result.returncode, 1)
        self.assertIn("STALE", result.stdout)

    def test_an_unknown_commit(self) -> None:
        result = self.bite("--changed-between", "nowhere", "main")
        self.assertEqual(result.returncode, 2)

    def test_usage(self) -> None:
        for args in (
            ("--changed-between",),
            ("--changed-between", "main"),
            ("--changed-between", "main", "main", "main"),
        ):
            with self.subTest(args=args):
                self.assertEqual(self.bite(*args).returncode, 2)


# A check with two rules, as the commit-gate skill writes one, each run
# alone with --only.
CHECK_TWO = """#!/bin/sh
# Guides: languages/SH
echo "args:$*" >> "${ARGS_LOG}"
only=''
[ "${1-}" = --only ] && only="$2"
check() {
  [ -z "${only}" ] || [ "$1" = "${only}" ] || return 0
  name="$1"
  shift
  if "$@"; then
    return 0
  fi
  echo "==> ${name} failed (0 s):"
  exit 1
}
check 'edge entry points' sh -c '! grep -rn core/internal src/edge'
check 'core size' sh -c '! grep -rn huge src/core'
"""

SIZE_BREACH = """Rule: the core stays small
Fails with: ==> core size failed (

diff --git a/src/core/huge.sh b/src/core/huge.sh
new file mode 100644
--- /dev/null
+++ b/src/core/huge.sh
@@ -0,0 +1 @@
+huge
"""


class EntryPointsTest(Project):
    """The scripts a project's .vibes-entry-points names, in place of
    scripts/check and scripts/test-one, and the gate's other files."""

    def setUp(self) -> None:
        super().setUp()
        self.git("rm", "-q", "scripts/check")
        self.write("scripts/on-commit/gate", CHECK_ONLY, executable=True)
        self.write("scripts/by-hand/tests", TEST_ONE, executable=True)
        self.write("scripts/lib/helper.sh", "true\n")
        self.write(
            ".vibes-entry-points",
            "gate scripts/on-commit/gate\n"
            "test-one scripts/by-hand/tests\n"
            "gate-tree scripts/lib/\n",
        )
        self.breach(
            "Rule: an edge uses only the core's entry points\n"
            "Fails with: ==> edge entry points failed (\n"
            "Reads: src/core/*\n"
        )
        self.git("add", ".")
        self.git("commit", "-qm", "Name the entry points")
        self.git("switch", "-q", "-c", "task")

    change = ChangedTest.change

    def test_runs_the_named_gate(self) -> None:
        result = self.bite()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("BITES", result.stdout)
        self.assertIn("args:--only edge entry points", self.runs())

    def test_runs_the_named_test_one(self) -> None:
        self.breach(
            "Rule: an edge uses only the core's entry points\n"
            "Fails with: an edge uses only entry points\n"
            "Test: tests/edge.bats\n"
        )
        self.git("commit", "-qam", "Prove it with a test")
        result = self.bite()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.runs(), ["test-one:1:tests/edge.bats"])

    def test_a_change_to_the_gate_proves_it_again(self) -> None:
        for path in (
            "scripts/on-commit/gate",
            "scripts/lib/helper.sh",
            "scripts/lib/new.sh",
            ".vibes-entry-points",
        ):
            with self.subTest(path=path):
                self.assertIn("BITES", self.change(path).stdout)

    def test_the_old_names_are_no_longer_the_gate(self) -> None:
        # file-check has no line, so scripts/check-file still is.
        for path in ("scripts/check", "scripts/lib-old"):
            with self.subTest(path=path):
                self.assertIn("UNCHANGED", self.change(path).stdout)

    def test_a_problem_in_the_file_is_named(self) -> None:
        self.write(".vibes-entry-points", "gates scripts/on-commit/gate\n")
        self.git("commit", "-qam", "Break the entry points")
        result = self.bite()
        self.assertEqual(result.returncode, 2)
        self.assertIn(".vibes-entry-points:1: there's no job", result.stderr)


class OneRuleChangedTest(Project):
    """--staged, the gate's mode, proves again only the breaches whose
    checks a change to scripts/check could change; --changed, the vibe's
    last check, still proves every breach."""

    def setUp(self) -> None:
        super().setUp()
        self.write("scripts/check", CHECK_TWO, executable=True)
        self.breach(
            "Rule: an edge uses only the core's entry points\n"
            "Fails with: ==> edge entry points failed (\n"
        )
        self.write("scripts/breaches/core-size.patch", SIZE_BREACH)
        self.git("add", ".")
        self.git("commit", "-qm", "Add the size rule")
        self.git("switch", "-q", "-c", "task")
        self.write(
            "scripts/check",
            CHECK_TWO.replace("grep -rn huge", "grep -rnw huge"),
            executable=True,
        )
        self.git("add", "scripts/check")

    def test_staged_proves_only_the_changed_check(self) -> None:
        result = self.bite("--staged")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.splitlines()[-2:],
            [
                "BITES scripts/breaches/core-size.patch",
                "UNCHANGED scripts/breaches/edge-entry-points.patch",
            ],
        )

    def test_staged_proves_every_breach_when_the_script_changes(self) -> None:
        self.write(
            "scripts/check",
            CHECK_TWO.replace("only=''", "only=''\nset -u"),
            executable=True,
        )
        self.git("add", "scripts/check")
        result = self.bite("--staged")
        self.assertEqual(result.stdout.count("BITES"), 2, result.stdout)

    def test_changed_still_proves_every_breach(self) -> None:
        self.git("commit", "-qm", "Match a whole word")
        result = self.bite("--changed", "main")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("BITES"), 2, result.stdout)


class GateStepTest(Project):
    """--staged proves again, for a change to a gate-tree file whose
    header names the checks it feeds, only those checks' breaches; any
    other gate-tree file still proves every one, and --changed does too.
    """

    def setUp(self) -> None:
        super().setUp()
        self.write("scripts/check", CHECK_TWO, executable=True)
        self.breach(
            "Rule: an edge uses only the core's entry points\n"
            "Fails with: ==> edge entry points failed (\n"
        )
        self.write("scripts/breaches/core-size.patch", SIZE_BREACH)
        self.write(".vibes-entry-points", "gate-tree scripts/steps/\n")
        self.write(
            "scripts/steps/size.sh", "#!/bin/sh\n# Gate check: core size\ntrue\n"
        )
        self.write("scripts/steps/shared.sh", "#!/bin/sh\ntrue\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Add the size rule and its step")
        self.git("switch", "-q", "-c", "task")

    def stage(self, path: str, text: str) -> subprocess.CompletedProcess:
        self.write(path, text)
        self.git("add", "-A", "scripts/steps")
        return self.bite("--staged")

    def verdicts(self, result: subprocess.CompletedProcess) -> list[str]:
        return [
            line
            for line in result.stdout.splitlines()
            if line.split(" ", 1)[0] in ("BITES", "UNCHANGED")
        ]

    def test_a_step_proves_only_the_checks_it_names(self) -> None:
        result = self.stage(
            "scripts/steps/size.sh", "#!/bin/sh\n# Gate check: core size\n:\n"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.verdicts(result),
            [
                "BITES scripts/breaches/core-size.patch",
                "UNCHANGED scripts/breaches/edge-entry-points.patch",
            ],
        )

    def test_a_step_may_name_several_checks(self) -> None:
        result = self.stage(
            "scripts/steps/size.sh",
            "#!/bin/sh\n# Gate check: core size\n# Gate check: edge entry points\n:\n",
        )
        self.assertEqual(result.stdout.count("BITES"), 2, result.stdout)

    def test_a_new_step_proves_only_the_checks_it_names(self) -> None:
        result = self.stage(
            "scripts/steps/more.sh", "#!/bin/sh\n# Gate check: core size\n:\n"
        )
        self.assertIn(
            "UNCHANGED scripts/breaches/edge-entry-points.patch", result.stdout
        )

    def test_a_removed_step_proves_the_checks_it_named(self) -> None:
        os.remove(os.path.join(self.repo, "scripts/steps/size.sh"))
        self.git("add", "-A", "scripts/steps")
        result = self.bite("--staged")
        self.assertEqual(
            self.verdicts(result),
            [
                "BITES scripts/breaches/core-size.patch",
                "UNCHANGED scripts/breaches/edge-entry-points.patch",
            ],
        )

    def test_a_step_without_a_header_proves_every_breach(self) -> None:
        result = self.stage("scripts/steps/shared.sh", "#!/bin/sh\n:\n")
        self.assertEqual(result.stdout.count("BITES"), 2, result.stdout)

    def test_dropping_or_changing_the_header_proves_every_breach(self) -> None:
        for text in (
            "#!/bin/sh\n:\n",
            "#!/bin/sh\n# Gate check: edge entry points\n:\n",
        ):
            with self.subTest(text=text):
                result = self.stage("scripts/steps/size.sh", text)
                self.assertEqual(result.stdout.count("BITES"), 2, result.stdout)

    def test_a_header_below_the_code_doesnt_count(self) -> None:
        result = self.stage(
            "scripts/steps/shared.sh", "#!/bin/sh\ntrue\n# Gate check: core size\n"
        )
        self.assertEqual(result.stdout.count("BITES"), 2, result.stdout)

    def test_a_breach_without_a_check_is_proved(self) -> None:
        self.breach(
            "Rule: an edge uses only the core's entry points\n"
            "Fails with: edge reaches into core/internal\n"
        )
        self.git("commit", "-qam", "Name no check")
        result = self.stage(
            "scripts/steps/size.sh", "#!/bin/sh\n# Gate check: core size\n:\n"
        )
        self.assertNotIn("UNCHANGED", result.stdout)

    def test_changed_still_proves_every_breach(self) -> None:
        self.stage("scripts/steps/size.sh", "#!/bin/sh\n# Gate check: core size\n:\n")
        self.git("commit", "-qm", "Change the size step")
        result = self.bite("--changed", "main")
        self.assertEqual(result.stdout.count("BITES"), 2, result.stdout)


class GateTest(Project):
    """The commit gate, run by git's own pre-commit hook, which sets
    GIT_INDEX_FILE."""

    def setUp(self) -> None:
        super().setUp()
        hooks = os.path.join(self.repo, ".git", "test-hooks")
        os.makedirs(hooks)
        hook = os.path.join(hooks, "pre-commit")
        with open(hook, "w", encoding="utf-8") as stream:
            stream.write(
                f"#!/bin/sh\nexec {os.path.join(ROOT, 'hooks', 'git_pre_commit')}\n"
            )
        os.chmod(hook, 0o755)
        self.git("config", "core.hooksPath", hooks)

    def commit(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                "git",
                "-C",
                self.repo,
                "-c",
                "user.name=t",
                "-c",
                "user.email=t@example.com",
                "commit",
                "-q",
                *args,
            ],
            text=True,
            capture_output=True,
            check=False,
        )

    def test_refuses_a_check_that_stops_biting(self) -> None:
        self.write(
            "scripts/check", CHECK.replace("src/edge", "src/edges"), executable=True
        )
        result = self.commit("-am", "Point the check elsewhere")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no longer fails on the breach", result.stderr)
        self.assertIn("MISSED", result.stderr)
        # The real index still holds only what was committed before.
        staged = subprocess.run(
            ["git", "-C", self.repo, "diff", "--cached", "--name-only"],
            text=True,
            capture_output=True,
            check=True,
        ).stdout
        self.assertEqual(staged, "")

    def test_lets_a_check_that_still_bites_through(self) -> None:
        self.write("scripts/check", CHECK + "# A comment.\n", executable=True)
        result = self.commit("-am", "Comment the check")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_copy_mode_check_runs_in_a_copy_through_git(self) -> None:
        self.write("scripts/check", CHECK + "# Gate: copy\n", executable=True)
        result = self.commit("-am", "Check in a copy")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.write(
            "scripts/check",
            CHECK.replace("src/edge", "src/edges") + "# Gate: copy\n",
            executable=True,
        )
        result = self.commit("-am", "Point the check elsewhere")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MISSED", result.stderr)

    def test_a_change_to_what_a_rule_reads_proves_it_again(self) -> None:
        self.breach(
            "Rule: an edge uses only the core's entry points\n"
            "Fails with: edge reaches into core/internal\n"
            "Reads: src/edge/*\n"
        )
        self.write(
            "scripts/check", CHECK.replace("src/edge", "src/edges"), executable=True
        )
        self.git("commit", "-q", "--no-verify", "-am", "Loosen it unchecked")
        self.write("src/edge/main.sh", ". ../core/entry.sh\n# More.\n")
        result = self.commit("-am", "Change the edge")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MISSED", result.stderr)

    def test_moving_code_away_from_a_breach_is_refused(self) -> None:
        self.git("mv", "src/edge", "src/edges")
        result = self.commit("-m", "Move the edge")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no longer fits the code", result.stderr)
        self.assertIn("STALE", result.stderr)

    def test_other_commits_dont_run_it(self) -> None:
        self.write(
            "scripts/check", CHECK.replace("src/edge", "src/edges"), executable=True
        )
        self.git("commit", "-q", "--no-verify", "-am", "Loosen it unchecked")
        self.write("src/core/entry.sh", "true\n# More.\n")
        result = self.commit("-am", "Change the core")
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
