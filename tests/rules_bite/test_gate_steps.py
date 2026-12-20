"""lib/rules_bite/gate_steps: which checks a change to a gate-tree file
could change, as its "# Gate check:" header names them.

    python3 -I -m unittest discover -s tests/rules_bite -t tests/rules_bite
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from rules_bite.gate_steps import checks_named, step_checks  # noqa: E402

STEP = """#!/usr/bin/env bash
#
# Runs clang-tidy over the staged C++ files.
# Gate check: c++ lint

run_clang_tidy "$@"
"""


class ChecksNamedTest(unittest.TestCase):
    def test_reads_the_header(self) -> None:
        self.assertEqual(checks_named(STEP), {"c++ lint"})

    def test_one_check_a_line(self) -> None:
        text = "# Gate check: c++ lint\n#Gate check:  c lint \ntrue\n"
        self.assertEqual(checks_named(text), {"c++ lint", "c lint"})

    def test_only_the_header_counts(self) -> None:
        text = "#!/bin/sh\ntrue\n# Gate check: c++ lint\n"
        self.assertEqual(checks_named(text), frozenset())

    def test_an_empty_name_doesnt_count(self) -> None:
        self.assertEqual(checks_named("# Gate check:\ntrue\n"), frozenset())


class StepChecksTest(unittest.TestCase):
    def test_the_same_header_in_both_versions(self) -> None:
        changed = STEP.replace('"$@"', "--quiet")
        self.assertEqual(step_checks([STEP, changed]), {"c++ lint"})

    def test_a_file_added_or_removed(self) -> None:
        self.assertEqual(step_checks([None, STEP]), {"c++ lint"})
        self.assertEqual(step_checks([STEP, None]), {"c++ lint"})

    def test_a_changed_header_changes_every_check(self) -> None:
        renamed = STEP.replace("c++ lint", "c lint")
        self.assertIsNone(step_checks([STEP, renamed]))

    def test_no_header_changes_every_check(self) -> None:
        self.assertIsNone(step_checks(["true\n", "false\n"]))
        self.assertIsNone(step_checks([None, None]))


if __name__ == "__main__":
    unittest.main()
