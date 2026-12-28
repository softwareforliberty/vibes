"""bin/heavy-slot, on hooks/lib/heavy_slots.sh: heavy runs take one of a
few slots shared by every worktree of a repository, and wait while all
are taken.

    python3 -I -m unittest discover -s tests/heavy_slot -t tests/heavy_slot
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(ROOT, "bin", "heavy-slot")
FAST = {"VIBES_HEAVY_POLL_SECONDS": "0.2"}


class HeavySlotTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        self.env = {
            k: v for k, v in os.environ.items() if not k.startswith("VIBES_HEAVY")
        }
        self.env.update(FAST)

    def run_tool(
        self, *args: str, slots: str = "1", cwd: str = ""
    ) -> subprocess.CompletedProcess[str]:
        env = dict(self.env)
        if slots:
            env["VIBES_HEAVY_SLOTS"] = slots
        return subprocess.run(
            [TOOL, *args],
            cwd=cwd or self.repo,
            capture_output=True,
            text=True,
            check=False,
            env=env,
            timeout=30,
        )

    def hold(self, seconds: float, slots: str = "1") -> subprocess.Popen[str]:
        """A run holding a slot for the seconds given."""
        env = {**self.env, "VIBES_HEAVY_SLOTS": slots}
        holder = subprocess.Popen(
            [TOOL, "run", "holder", "--", "sleep", str(seconds)],
            cwd=self.repo,
            env=env,
            text=True,
        )
        self.addCleanup(holder.wait)
        self.addCleanup(holder.kill)
        deadline = time.monotonic() + 5
        while "holder" not in self.run_tool("list").stdout:
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.05)
        return holder

    def test_runs_the_command_and_passes_on_its_status(self) -> None:
        self.assertEqual(self.run_tool("run", "x", "--", "true").returncode, 0)
        self.assertEqual(
            self.run_tool("run", "x", "--", "sh", "-c", "exit 3").returncode, 3
        )
        self.assertEqual(self.run_tool("list").stdout, "")

    def test_waits_while_every_slot_is_taken(self) -> None:
        self.hold(1.5)
        started = time.monotonic()
        result = self.run_tool("run", "second", "--", "true")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertGreater(time.monotonic() - started, 0.8)
        self.assertIn("second waits for one of 1 slots", result.stderr)
        self.assertIn("holder", result.stderr)

    def test_two_slots_hold_two_runs(self) -> None:
        self.hold(3, slots="2")
        started = time.monotonic()
        result = self.run_tool("run", "second", "--", "true", slots="2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(time.monotonic() - started, 1.5)
        self.assertNotIn("waits", result.stderr)

    def test_a_run_inside_a_holder_runs_in_its_slot(self) -> None:
        result = self.run_tool(
            "run", "audit", "--", TOOL, "run", "check-all", "--", "echo", "inner"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "inner\n")

    def test_a_dead_holder_frees_its_slot(self) -> None:
        holder = self.hold(30)
        holder.kill()
        holder.wait()
        started = time.monotonic()
        self.assertEqual(self.run_tool("run", "x", "--", "true").returncode, 0)
        self.assertLess(time.monotonic() - started, 3)

    def queue_path(self) -> str:
        return os.path.join(self.repo, ".git", "vibes-heavy-slots", "queue")

    def queued(self) -> str:
        try:
            with open(self.queue_path(), encoding="utf-8") as stream:
                return stream.read()
        except FileNotFoundError:
            return ""

    def wait_for(self, name: str, poll: str, log: str) -> subprocess.Popen[str]:
        """A run, polling every `poll` seconds, that waits in the queue
        and then adds its name to the log."""
        env = {**self.env, "VIBES_HEAVY_SLOTS": "1", "VIBES_HEAVY_POLL_SECONDS": poll}
        waiter = subprocess.Popen(
            [TOOL, "run", name, "--", "sh", "-c", f'echo {name} >>"{log}"'],
            cwd=self.repo,
            env=env,
            text=True,
            stderr=subprocess.DEVNULL,
        )
        self.addCleanup(waiter.wait)
        self.addCleanup(waiter.kill)
        deadline = time.monotonic() + 5
        while f" {name} " not in self.queued():
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.05)
        return waiter

    def test_waiters_take_slots_in_the_order_they_came(self) -> None:
        log = os.path.join(self.repo, ".git", "order.log")
        self.hold(1)
        # The first polls slowly, so it'd lose a race for the free slot.
        first = self.wait_for("first", "1", log)
        second = self.wait_for("second", "0.05", log)
        self.assertEqual(first.wait(timeout=20), 0)
        self.assertEqual(second.wait(timeout=20), 0)
        with open(log, encoding="utf-8") as stream:
            self.assertEqual(stream.read().splitlines(), ["first", "second"])
        self.assertEqual(self.queued(), "")

    def test_a_live_waiter_ahead_keeps_its_place_until_it_dies(self) -> None:
        ahead = subprocess.Popen(["sleep", "30"])
        self.addCleanup(ahead.wait)
        self.addCleanup(ahead.kill)
        os.makedirs(os.path.dirname(self.queue_path()), exist_ok=True)
        with open(self.queue_path(), "w", encoding="utf-8") as stream:
            stream.write(f"{ahead.pid} audit {self.repo}\n")
        env = {**self.env, "VIBES_HEAVY_SLOTS": "1"}
        later = subprocess.Popen(
            [TOOL, "run", "later", "--", "true"],
            cwd=self.repo,
            env=env,
            text=True,
            stderr=subprocess.PIPE,
        )
        self.addCleanup(later.kill)
        time.sleep(1)
        self.assertIsNone(later.poll())
        ahead.kill()
        ahead.wait()
        _, stderr = later.communicate(timeout=10)
        self.assertEqual(later.returncode, 0, stderr)
        self.assertIn("later waits for one of 1 slots", stderr)
        self.assertIn("audit", stderr)

    def test_slots_from_capacity(self) -> None:
        self.check_one_slot_from({"builders": 1})

    def test_slots_apart_from_builders(self) -> None:
        self.check_one_slot_from({"slots": 1, "builders": 2})

    def check_one_slot_from(self, capacity: dict[str, int]) -> None:
        os.makedirs(os.path.join(self.repo, ".vibes"))
        with open(
            os.path.join(self.repo, ".vibes", "capacity.json"), "w", encoding="utf-8"
        ) as stream:
            json.dump(capacity, stream)
        holder = subprocess.Popen(
            [TOOL, "run", "holder", "--", "sleep", "1.5"],
            cwd=self.repo,
            env=self.env,
        )
        self.addCleanup(holder.wait)
        deadline = time.monotonic() + 5
        while "holder" not in self.run_tool("list", slots="").stdout:
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.05)
        result = self.run_tool("run", "second", "--", "true", slots="")
        self.assertIn("waits for one of 1 slots", result.stderr)

    def test_no_capacity_no_waiting(self) -> None:
        self.hold(3)
        started = time.monotonic()
        result = self.run_tool("run", "second", "--", "true", slots="")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(time.monotonic() - started, 1.5)

    def test_usage(self) -> None:
        for args in ((), ("run",), ("run", "x", "true"), ("list", "x"), ("other",)):
            with self.subTest(args=args):
                self.assertEqual(self.run_tool(*args).returncode, 2)


if __name__ == "__main__":
    unittest.main()
