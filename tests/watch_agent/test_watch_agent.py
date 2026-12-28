"""bin/watch-agent: wait silently, and speak only when an agent stalls.

python3 -I -m unittest discover -s tests/watch_agent -t tests/watch_agent
"""

from __future__ import annotations

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from collections.abc import Callable
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(ROOT, "bin", "watch-agent")
sys.path.insert(0, os.path.join(ROOT, "lib"))

from watch_agent import cli  # noqa: E402

# How often the tool looks, in seconds, so a test takes seconds, not hours.
POLL = "0.05"
# A stall of 0.75 seconds, in minutes.
STALL = "0.0125"


class WatchAgentTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.tree = os.path.join(self.dir, "tree")
        os.makedirs(os.path.join(self.tree, ".git"))
        self.write("src/a.txt", "a\n")
        self.mark = os.path.join(self.dir, "watch-builder")
        with open(self.mark, "w", encoding="utf-8"):
            pass

    def write(self, path: str, text: str) -> None:
        full = os.path.join(self.tree, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as stream:
            stream.write(text)

    def watch(self, *args: str) -> tuple[subprocess.CompletedProcess[str], float]:
        started = time.monotonic()
        result = subprocess.run(
            [TOOL, *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
            env={**os.environ, "WATCH_AGENT_POLL_SECONDS": POLL},
        )
        return result, time.monotonic() - started

    def in_background(self, work: Callable[[], None]) -> None:
        thread = threading.Thread(target=work)
        thread.start()
        self.addCleanup(thread.join)

    def keep_writing(self, path: str, seconds: float) -> None:
        """Rewrite a file every 0.15 seconds, for the seconds given."""

        def run() -> None:
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                self.write(path, str(time.monotonic()))
                time.sleep(0.15)

        self.in_background(run)

    def after(self, seconds: float, work: Callable[[], None]) -> None:
        def run() -> None:
            time.sleep(seconds)
            work()

        self.in_background(run)

    def test_says_when_nothing_changes(self) -> None:
        result, _ = self.watch(self.mark, STALL, self.tree)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("NO PROGRESS", result.stdout)
        self.assertIn(self.tree, result.stdout)

    def test_waits_silently_while_files_change(self) -> None:
        self.keep_writing("src/a.txt", 2)
        result, took = self.watch(self.mark, STALL, self.tree)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertGreaterEqual(took, 2)
        self.assertEqual(result.stdout.count("\n"), 1)

    def test_counts_a_new_file_deep_down(self) -> None:
        self.after(0.5, lambda: self.write("src/deep/er/b.txt", "b\n"))
        _, took = self.watch(self.mark, STALL, self.tree)
        self.assertGreaterEqual(took, 1.2)

    def test_counts_a_deleted_file(self) -> None:
        self.after(0.5, lambda: os.remove(os.path.join(self.tree, "src", "a.txt")))
        _, took = self.watch(self.mark, STALL, self.tree)
        self.assertGreaterEqual(took, 1.2)

    def test_ignores_changes_inside_git(self) -> None:
        self.keep_writing(".git/index", 2.5)
        result, took = self.watch(self.mark, STALL, self.tree)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertLess(took, 2)

    def test_ignores_a_checkout_inside_a_path(self) -> None:
        # Such as the worktree the slow tests or the audit run in, under
        # the run directory: their writes aren't the agent's progress.
        os.makedirs(os.path.join(self.tree, ".vibes", "task", "audit", ".git"))
        self.keep_writing(".vibes/task/audit/build/out.o", 2.5)
        result, took = self.watch(self.mark, STALL, self.tree)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertLess(took, 2)

    def test_watches_every_path_given(self) -> None:
        run = os.path.join(self.dir, "run")
        os.makedirs(run)
        self.keep_writing("../run/build-1.md", 2)
        _, took = self.watch(self.mark, STALL, self.tree, run)
        self.assertGreaterEqual(took, 2)

    def test_moves_the_mark_on_with_progress(self) -> None:
        minute_ago = time.time() - 60
        os.utime(self.mark, (minute_ago, minute_ago))
        self.keep_writing("src/a.txt", 1)
        self.watch(self.mark, STALL, self.tree)
        self.assertGreater(os.path.getmtime(self.mark), time.time() - 10)

    def test_a_touched_mark_counts_as_progress(self) -> None:
        def run() -> None:
            end = time.monotonic() + 2
            while time.monotonic() < end:
                os.utime(self.mark)
                time.sleep(0.15)

        self.in_background(run)
        _, took = self.watch(self.mark, STALL, self.tree)
        self.assertGreaterEqual(took, 2)

    def test_stops_quietly_when_the_mark_goes(self) -> None:
        self.after(0.5, lambda: os.remove(self.mark))
        self.keep_writing("src/a.txt", 1)
        result, took = self.watch(self.mark, "10", self.tree)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(took, 3)
        self.assertIn("STOPPED", result.stdout)

    def test_stops_when_the_mark_goes_as_it_counts_a_change(self) -> None:
        def changed_and_gone(*_: object) -> bool:
            os.remove(self.mark)
            return True

        out = io.StringIO()
        with (
            mock.patch.object(cli, "_changed_since", changed_and_gone),
            contextlib.redirect_stdout(out),
        ):
            self.assertEqual(cli.watch(Path(self.mark), 10, [Path(self.tree)]), 0)
        self.assertIn("STOPPED", out.getvalue())

    def test_refuses_a_missing_mark(self) -> None:
        os.remove(self.mark)
        result, _ = self.watch(self.mark, STALL, self.tree)
        self.assertEqual(result.returncode, 2)
        self.assertIn(self.mark, result.stderr)

    def test_refuses_a_missing_path(self) -> None:
        missing = os.path.join(self.dir, "nowhere")
        result, _ = self.watch(self.mark, STALL, missing)
        self.assertEqual(result.returncode, 2)
        self.assertIn(missing, result.stderr)

    def test_refuses_bad_usage(self) -> None:
        cases = (
            [self.mark, STALL],
            [self.mark, "soon", self.tree],
            [self.mark, "0", self.tree],
        )
        for args in cases:
            with self.subTest(args=args):
                result, _ = self.watch(*args)
                self.assertEqual(result.returncode, 2)
                self.assertIn("usage", result.stderr)


if __name__ == "__main__":
    unittest.main()
