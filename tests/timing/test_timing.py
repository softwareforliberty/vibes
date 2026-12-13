"""lib/timing: the lines with the time before and after a step.

python3 -I -m unittest discover -s tests/timing -t tests/timing
"""

from __future__ import annotations

import contextlib
import io
import os
import re
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lib"))

import timing  # noqa: E402

STAMP = r"\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\]"


class TimedTest(unittest.TestCase):
    def lines(self, fail: bool = False) -> list[str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                with timing.timed("scripts/check --all"):
                    print("the step's own output")
                    if fail:
                        raise RuntimeError("stopped")
            except RuntimeError:
                pass
        return out.getvalue().splitlines()

    def test_prints_the_time_before_and_after_with_the_seconds(self) -> None:
        lines = self.lines()
        self.assertEqual(len(lines), 3)
        self.assertRegex(lines[0], rf"\A{STAMP} start: scripts/check --all\Z")
        self.assertEqual(lines[1], "the step's own output")
        self.assertRegex(lines[2], rf"\A{STAMP} end: scripts/check --all \(\d+ s\)\Z")

    def test_prints_the_end_even_when_the_step_fails(self) -> None:
        lines = self.lines(fail=True)
        self.assertRegex(lines[-1], rf"\A{STAMP} end: scripts/check --all \(\d+ s\)\Z")

    def test_counts_whole_seconds(self) -> None:
        out = io.StringIO()
        clock = mock.patch.object(timing.time, "monotonic", side_effect=[10.0, 72.6])
        with clock, contextlib.redirect_stdout(out), timing.timed("step"):
            pass
        self.assertTrue(re.search(r"end: step \(63 s\)", out.getvalue()))

    def test_adds_the_lines_to_a_list_instead_when_given_one(self) -> None:
        out = io.StringIO()
        lines: list[str] = []
        with contextlib.redirect_stdout(out), timing.timed("step", into=lines):
            pass
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(len(lines), 2)
        self.assertRegex(lines[0], rf"\A{STAMP} start: step\Z")
        self.assertRegex(lines[1], rf"\A{STAMP} end: step \(\d+ s\)\Z")


if __name__ == "__main__":
    unittest.main()
