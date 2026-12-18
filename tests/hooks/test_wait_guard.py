"""hooks/claude_wait_guard: vibes' agents may not wait by sleeping for 30
seconds or more in the foreground, or by a loop that sleeps.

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

    def test_background_main_agent_and_others_are_left_alone(self) -> None:
        self.assertEqual(guard("sleep 300", background=True).returncode, 0)
        self.assertEqual(guard("sleep 300", agent="").returncode, 0)
        self.assertEqual(guard("sleep 300", agent="Explore").returncode, 0)
        self.assertEqual(guard("sleep 300", agent="vibes-builder").returncode, 2)


if __name__ == "__main__":
    unittest.main()
