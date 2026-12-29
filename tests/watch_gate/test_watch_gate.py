"""bin/watch-gate: reports each failed check while a commit's gate runs.

python3 -I -m unittest discover -s tests/watch_gate -t tests/watch_gate
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "bin", "watch-gate")
FAST = {"VIBES_WATCH_GATE_POLL_SECONDS": "0.05"}
FAILED_LINT = "[2026-12-14 10:00:00] ==> lint failed (0 s):\n"
FAILED_TYPES = "[2026-12-14 10:00:01] ==> types failed (1 s):\n"


class Watching(unittest.TestCase):
    """A repository, and an output file that the test writes to."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        self.folder = os.path.join(self.repo, ".vibes", "commit-gate")
        os.makedirs(self.folder)
        self.live = os.path.join(self.folder, "live")
        self.output = os.path.join(self.repo, ".git", "output")
        self.gate: subprocess.Popen[bytes] | None = None

    def tearDown(self) -> None:
        if self.gate is not None:
            self.gate.kill()
            self.gate.wait()

    def say(self, text: str) -> None:
        with open(self.output, "a", encoding="utf-8") as stream:
            stream.write(text)

    def watch(self, *args: str, start_seconds: str = "1") -> subprocess.Popen[str]:
        return subprocess.Popen(
            [SCRIPT, *args],
            cwd=self.repo,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env={
                **os.environ,
                **FAST,
                "VIBES_WATCH_GATE_START_SECONDS": start_seconds,
            },
        )

    def result(self, watcher: subprocess.Popen[str]) -> tuple[int, str]:
        out, _ = watcher.communicate(timeout=20)
        return watcher.returncode, out


class WatchGateTest(Watching):
    """A stand-in for the gate: a live file naming a process and its
    output."""

    def start_gate(self) -> None:
        """Starts the stand-in gate: a process, and the live file naming it
        and its empty output."""
        self.gate = subprocess.Popen(["sleep", "60"])
        with open(self.output, "w", encoding="utf-8"):
            pass
        with open(self.live, "w", encoding="utf-8") as stream:
            stream.write(f"{self.gate.pid}\n{self.output}\n")

    def test_reports_the_first_failed_check_with_its_lines(self) -> None:
        self.start_gate()
        self.say("[t] ok: format (0 s)\n" + FAILED_LINT + "bad style in a.sh\n")
        self.say(FAILED_TYPES + "wrong type in b.py\n")
        status, out = self.result(self.watch())
        self.assertEqual(status, 1)
        self.assertEqual(out, "FAILED 1: " + FAILED_LINT + "bad style in a.sh\n")

    def test_waits_quietly_until_a_check_fails(self) -> None:
        self.start_gate()
        watcher = self.watch()
        self.say("[t] ok: format (0 s)\n")
        time.sleep(0.5)
        self.assertIsNone(watcher.poll())
        self.say(FAILED_LINT + "bad style in a.sh\n")
        status, out = self.result(watcher)
        self.assertEqual(status, 1)
        self.assertTrue(out.startswith("FAILED 1: " + FAILED_LINT), out)

    def test_a_line_still_being_written_waits_until_whole(self) -> None:
        self.start_gate()
        watcher = self.watch()
        self.say("[2026-12-14 10:00:00] ==> lint fai")
        time.sleep(0.5)
        self.assertIsNone(watcher.poll())
        self.say("led (0 s):\nbad style\n")
        status, out = self.result(watcher)
        self.assertEqual(status, 1)
        self.assertIn("bad style", out)

    def test_skips_the_failures_already_seen(self) -> None:
        self.start_gate()
        self.say(FAILED_LINT + "bad style in a.sh\n")
        watcher = self.watch("--seen", "1")
        time.sleep(0.5)
        self.assertIsNone(watcher.poll())
        self.say(FAILED_TYPES + "wrong type in b.py\n")
        status, out = self.result(watcher)
        self.assertEqual(status, 1)
        self.assertEqual(out, "FAILED 2: " + FAILED_TYPES + "wrong type in b.py\n")

    def test_starts_before_the_gate_does(self) -> None:
        # Long enough that a busy machine, such as while the gate runs
        # these tests, starts the stand-in gate in time.
        watcher = self.watch(start_seconds="30")
        time.sleep(0.3)
        self.start_gate()
        self.say(FAILED_LINT)
        status, out = self.result(watcher)
        self.assertEqual(status, 1)
        self.assertIn("FAILED 1", out)

    def test_names_the_checkout(self) -> None:
        self.start_gate()
        self.say(FAILED_LINT)
        watcher = subprocess.Popen(
            [SCRIPT, self.repo],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            text=True,
            env={**os.environ, **FAST},
        )
        status, out = self.result(watcher)
        self.assertEqual(status, 1)
        self.assertIn("FAILED 1", out)

    def test_shows_at_most_200_lines_of_a_check(self) -> None:
        self.start_gate()
        self.say(FAILED_LINT + "".join(f"diff {i}\n" for i in range(1, 251)))
        status, out = self.result(self.watch())
        lines = out.splitlines()
        self.assertEqual(status, 1)
        self.assertEqual(len(lines), 201)
        self.assertEqual(lines[199], "diff 199")
        self.assertEqual(
            lines[200],
            "... 51 more lines so far; all will be in .vibes/commit-gate/check.log",
        )

    def test_ends_with_the_gate_not_its_check(self) -> None:
        # The check's output goes when it ends; the live file stays while
        # the gate goes on, such as to prove the boundary rules.
        self.start_gate()
        watcher = self.watch()
        self.say("[t] ok: format (0 s)\n")
        time.sleep(0.3)
        os.remove(self.output)
        time.sleep(0.3)
        self.assertIsNone(watcher.poll())
        assert self.gate is not None
        self.gate.kill()
        self.gate.wait()
        self.assertEqual(self.result(watcher), (0, "ENDED\n"))

    def test_says_nothing_on_stderr_once_the_check_output_goes(self) -> None:
        self.start_gate()
        watcher = self.watch()
        self.say("[t] ok: format (0 s)\n")
        time.sleep(0.3)
        os.remove(self.output)
        time.sleep(0.3)
        assert self.gate is not None
        self.gate.kill()
        self.gate.wait()
        _, err = watcher.communicate(timeout=20)
        self.assertEqual(err, "")

    def test_a_gate_that_died_has_ended(self) -> None:
        self.start_gate()
        assert self.gate is not None
        self.gate.kill()
        self.gate.wait()
        self.assertEqual(self.result(self.watch()), (0, "ENDED\n"))

    def test_no_gate(self) -> None:
        self.assertEqual(self.result(self.watch()), (3, "NO GATE\n"))

    def test_usage(self) -> None:
        for args in (("--seen",), ("--seen", "x"), ("--other",), ("a", "b")):
            with self.subTest(args=args):
                status, _ = self.result(self.watch(*args))
                self.assertEqual(status, 2)


class AuditLogTest(Watching):
    """--log <file>: an audit's log, as the vibe writes it, which ends with
    an "exit <status> <time>" line."""

    def setUp(self) -> None:
        super().setUp()
        self.output = os.path.join(self.repo, ".git", "audit.log")

    def start_audit(self) -> None:
        with open(self.output, "w", encoding="utf-8") as stream:
            stream.write("start 2026-12-29 10:00:00\n")

    def watch_log(self, *args: str) -> subprocess.Popen[str]:
        return self.watch("--log", self.output, *args)

    def test_reports_the_first_failed_check_while_it_runs(self) -> None:
        self.start_audit()
        watcher = self.watch_log()
        self.say("[t] ok: build (0 s)\n" + FAILED_LINT + "bad style in a.sh\n")
        status, out = self.result(watcher)
        self.assertEqual(status, 1)
        self.assertEqual(out, "FAILED 1: " + FAILED_LINT + "bad style in a.sh\n")

    def test_skips_the_failures_already_seen(self) -> None:
        self.start_audit()
        self.say(FAILED_LINT + FAILED_TYPES + "wrong type\n")
        status, out = self.result(self.watch_log("--seen", "1"))
        self.assertEqual(status, 1)
        self.assertEqual(out, "FAILED 2: " + FAILED_TYPES + "wrong type\n")

    def test_an_indented_sub_step_isnt_a_check(self) -> None:
        self.start_audit()
        self.say(
            "  [t] ==> sh -c make _compile failed (154 s)\n"
            "[t] ==> build failed (155 s):\n"
            "exit 1 2026-12-29 10:05:00\n"
        )
        status, out = self.result(self.watch_log("--seen", "1"))
        self.assertEqual((status, out), (0, "ENDED\n"))

    def test_ends_at_the_exit_line(self) -> None:
        self.start_audit()
        self.say(FAILED_LINT + "exit 1 2026-12-29 10:05:00\n")
        status, out = self.result(self.watch_log("--seen", "1"))
        self.assertEqual((status, out), (0, "ENDED\n"))

    def test_a_failure_before_the_exit_line_is_reported(self) -> None:
        self.start_audit()
        self.say(FAILED_LINT + "bad\nexit 1 2026-12-29 10:05:00\n")
        status, out = self.result(self.watch_log())
        self.assertEqual(status, 1)
        self.assertEqual(out, "FAILED 1: " + FAILED_LINT + "bad\n")

    def test_waits_for_the_log(self) -> None:
        watcher = self.watch_log()
        time.sleep(0.3)
        self.start_audit()
        self.say("exit 0 2026-12-29 10:05:00\n")
        self.assertEqual(self.result(watcher), (0, "ENDED\n"))

    def test_no_log(self) -> None:
        self.assertEqual(self.result(self.watch_log()), (3, "NO GATE\n"))

    def test_usage(self) -> None:
        for args in (("--log",), ("--log", "a", "b")):
            with self.subTest(args=args):
                status, _ = self.result(self.watch(*args))
                self.assertEqual(status, 2)


class WithTheGateTest(unittest.TestCase):
    """watch-gate beside a real commit whose gate checks a copy."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        self.git("init", "-q", "-b", "main")
        self.write("scripts/build.sh", "true\n")
        self.write("scripts/check", "#!/bin/sh\n# Guides: languages/SH\n")
        self.git("add", ".")
        self.git("commit", "-q", "--no-verify", "-m", "Add the checks")
        self.write(
            "scripts/check",
            "#!/bin/sh\n# Guides: languages/SH\n# Gate: copy\n"
            f"printf '%s' '{FAILED_LINT}'\n"
            "echo 'bad style in scripts/build.sh'\n"
            "sleep 4\n"
            "exit 1\n",
        )
        self.git("add", "scripts/check")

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
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            check=True,
            capture_output=True,
        )

    def write(self, path: str, text: str) -> None:
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as stream:
            stream.write(text)
        if path == "scripts/check":
            os.chmod(full, 0o755)

    def test_reports_a_failure_before_the_gate_ends(self) -> None:
        with subprocess.Popen(
            [os.path.join(ROOT, "hooks", "git_pre_commit")],
            cwd=self.repo,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) as gate:
            watcher = subprocess.run(
                [SCRIPT],
                cwd=self.repo,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
                env={**os.environ, "VIBES_WATCH_GATE_POLL_SECONDS": "0.2"},
            )
            still_running = gate.poll() is None
            self.assertEqual(gate.wait(timeout=60), 1)
        self.assertEqual(watcher.returncode, 1, watcher.stderr)
        self.assertEqual(
            watcher.stdout,
            "FAILED 1: " + FAILED_LINT + "bad style in scripts/build.sh\n",
        )
        self.assertTrue(still_running)
        self.assertFalse(
            os.path.exists(os.path.join(self.repo, ".vibes", "commit-gate", "live"))
        )


if __name__ == "__main__":
    unittest.main()
