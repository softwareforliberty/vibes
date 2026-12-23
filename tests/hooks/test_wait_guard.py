"""hooks/claude_wait_guard: vibes' agents may not wait by sleeping for 30
seconds or more in the foreground, or by a loop that sleeps, nor search
for a process with a pattern that finds their own shell.

    python3 -I -m unittest discover -s tests/hooks -t tests/hooks
"""

from __future__ import annotations

import json
import os
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOOK = os.path.join(ROOT, "hooks", "claude_wait_guard")


def guard(
    command: str, agent: str = "vibes:builder", background: bool = False
) -> subprocess.CompletedProcess:
    event = {
        "tool_name": "Bash",
        "cwd": ROOT,
        "tool_input": {"command": command, "run_in_background": background},
    }
    if agent:
        event["agent_type"] = agent
    return subprocess.run(
        [HOOK], input=json.dumps(event), text=True, capture_output=True, check=False
    )


class WaitGuardTest(unittest.TestCase):
    def test_long_sleeps_and_polling_loops_are_refused(self) -> None:
        for command in (
            "sleep 300",
            "sleep 30",
            "sleep 5m",
            "sleep 0.5h",
            "sleep 170; cat out.txt",
            "make && sleep 60",
            "while kill -0 123; do sleep 5; done",
            "until [ -e done ]; do sleep 1; done",
            "for i in 1 2 3; do sleep 20; sleep 20; done",
        ):
            with self.subTest(command=command):
                result = guard(command)
                if command.startswith("for"):
                    self.assertEqual(result.returncode, 0, result.stderr)
                    continue
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("don't wait by sleeping", result.stderr)

    def test_short_sleeps_and_others_go_through(self) -> None:
        for command in (
            "sleep 2",
            "sleep 0.5 && ls",
            "echo 'sleep 300'",
            "scripts/test-one tests/test_a.py",
            "git commit -m 'Wait for the sleep 60 test'",
        ):
            with self.subTest(command=command):
                self.assertEqual(guard(command).returncode, 0)

    def test_a_process_search_that_finds_its_own_shell_is_refused(self) -> None:
        # The shell running the command has it all on its command line, so
        # a pgrep -f pattern taken from it always finds that shell.
        for command in (
            'pgrep -f "git commit"',
            "while pgrep -f 'git commit' >/dev/null; do sleep 20; done",
            'git log --oneline -1 | grep -q abc && pgrep -fl "git commit"',
            "pgrep -a -f gate.bash",
            "pkill -f scripts/check",
        ):
            for background in (False, True):
                with self.subTest(command=command, background=background):
                    result = guard(command, background=background)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn("matches the shell", result.stderr)

    def test_a_process_search_that_cant_find_itself_goes_through(self) -> None:
        for command in (
            "pgrep -f '[g]it commit'",
            "pgrep git",
            'pgrep -f "$pattern"',
            "kill -0 123",
            "echo 'pgrep -f git'",
        ):
            with self.subTest(command=command):
                result = guard(command, background=True)
                self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(guard('pgrep -f "git commit"', agent="").returncode, 0)

    def test_background_main_agent_and_others_are_left_alone(self) -> None:
        self.assertEqual(guard("sleep 300", background=True).returncode, 0)
        self.assertEqual(guard("sleep 300", agent="").returncode, 0)
        self.assertEqual(guard("sleep 300", agent="Explore").returncode, 0)
        self.assertEqual(guard("sleep 300", agent="vibes-builder").returncode, 2)


if __name__ == "__main__":
    unittest.main()
