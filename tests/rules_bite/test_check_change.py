"""lib/rules_bite/check_change: which checks a change to scripts/check
could change, so the gate proves again only their breaches.

    python3 -I -m unittest discover -s tests/rules_bite -t tests/rules_bite
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from rules_bite.check_change import changed_checks  # noqa: E402

# A scripts/check in the commit-gate skill's shape, with a wrapper like
# Solibre's host_check, checks that share a function, and file lists
# computed before the checks that use them.
SCRIPT = """#!/usr/bin/env bash
#
# Guides: languages/BASH
# Gate: copy

set -euo pipefail

ONLY=""
failed=()

# Runs a check, unless --only names another.
check() {
  [[ -z "${ONLY}" || "$1" == "${ONLY}" ]] || return 0
  shift
  "$@" || failed+=("$1")
}

host_check() {
  check "$@"
}

lines() {
  grep -n "$1" -- "${@:2}" && return 1
  return 0
}

lint_imports() {
  lines 'import' "$@"
}

core_files() {
  git ls-files 'src/core/*'
}

report() {
  ((${#failed[@]} == 0))
}

main() {
  if [[ "${1-}" == --only ]]; then
    ONLY="$2"
  fi
  local core edge
  mapfile -t core < <(core_files)
  mapfile -t edge < <(
    git ls-files 'src/edge/*'
  )
  check 'format' shfmt -d scripts
  check 'core imports' lint_imports "${core[@]}"
  host_check 'edge imports' lint_imports "${edge[@]}"
  host_check 'edge names' lines 'name' "${edge[@]}"
  cat <<'EOF'
Checks done: it's all here.
EOF
  report
}

main "$@"
"""

ALL = frozenset({"format", "core imports", "edge imports", "edge names"})


class ChangedChecksTest(unittest.TestCase):
    def change(self, old: str, new: str, count: int = 1) -> frozenset[str] | None:
        """The checks that replacing old with new changes, or None for
        every check."""
        self.assertEqual(SCRIPT.count(old), count, old)
        found = changed_checks(SCRIPT, SCRIPT.replace(old, new))
        if found.every:
            return None
        self.assertEqual(found.known, ALL | found.checks)
        return found.checks

    def assert_every(self, found: frozenset[str] | None) -> None:
        """Every check, as such or by name."""
        self.assertIn(found, (None, ALL))

    def test_nothing_changed(self) -> None:
        self.assertEqual(changed_checks(SCRIPT, SCRIPT).checks, frozenset())

    def test_a_check_line(self) -> None:
        self.assertEqual(
            self.change("shfmt -d scripts", "shfmt -d -s scripts"), {"format"}
        )

    def test_a_check_through_its_wrapper(self) -> None:
        self.assertEqual(self.change("lines 'name'", "lines 'named'"), {"edge names"})

    def test_a_function_two_checks_use(self) -> None:
        self.assertEqual(
            self.change("lines 'import' \"$@\"", "lines 'import ' \"$@\""),
            {"core imports", "edge imports"},
        )

    def test_a_function_every_check_uses_through_another(self) -> None:
        self.assertEqual(
            self.change('grep -n "$1"', 'grep -nw "$1"'),
            {"core imports", "edge imports", "edge names"},
        )

    def test_a_variable_through_its_assignment(self) -> None:
        self.assertEqual(
            self.change("    git ls-files 'src/edge/*'", "    git ls-files 'src/e/*'"),
            {"edge imports", "edge names"},
        )
        self.assertEqual(
            self.change("git ls-files 'src/core/*'", "git ls-files 'src/c/*'"),
            {"core imports"},
        )

    def test_a_new_check_with_its_own_files(self) -> None:
        # As a vibe adds a rule: a variable declared, its files listed,
        # and the check that reads them.
        added = SCRIPT.replace(
            "  local core edge\n",
            "  local core edge docs\n  mapfile -t docs < <(git ls-files 'docs/*')\n",
        ).replace(
            "  report\n",
            "  check 'docs' lines 'TODO' \"${docs[@]}\"\n  report\n",
        )
        found = changed_checks(SCRIPT, added)
        self.assertFalse(found.every)
        self.assertEqual(found.checks, {"docs"})

    def test_renaming_a_check(self) -> None:
        self.assertEqual(
            self.change("check 'format'", "check 'shell format'"),
            {"format", "shell format"},
        )

    def test_a_removed_check(self) -> None:
        self.assertEqual(
            self.change("  check 'format' shfmt -d scripts\n", ""), {"format"}
        )

    def test_comments_and_blank_lines(self) -> None:
        self.assertEqual(
            self.change("# Runs a check, unless --only names another.", "# Runs."),
            frozenset(),
        )
        self.assertEqual(self.change("\nhost_check() {", "\n\nhost_check() {"), set())

    def test_a_hash_inside_a_word_starts_no_comment(self) -> None:
        # As in a regular expression: read as a comment, its bracket
        # would stay open and swallow the functions after it.
        script = SCRIPT.replace(
            "lines() {\n",
            'blank() {\n  [[ "$1" =~ ^[[:space:]]*(#|$) ]]\n}\n\nlines() {\n',
        ).replace("check 'format' shfmt", "check 'format' blank x && shfmt")
        found = changed_checks(script, script.replace("'name'", "'named'"))
        self.assertEqual(found.checks, {"edge names"})

    def test_a_heredoc_is_its_statement(self) -> None:
        self.assertIsNone(self.change("Checks done: it's all here.", "Done."))

    def test_the_script_itself_changes_every_check(self) -> None:
        for old, new in (
            ('    ONLY="$2"', '    ONLY="${2:-}"'),
            ("set -euo pipefail", "set -uo pipefail"),
            ('ONLY=""', 'ONLY="x"'),
            ("  report\n", "  report || true\n"),
            ("# Gate: copy", "# Gate: copy fail-fast"),
            ("#!/usr/bin/env bash", "#!/bin/bash"),
        ):
            with self.subTest(old=old):
                self.assert_every(self.change(old, new))

    def test_the_wrapper_every_check_uses(self) -> None:
        self.assert_every(self.change('  "$@" || failed+=("$1")', '  "$@"'))

    def test_a_function_no_check_uses(self) -> None:
        # It may be called in a way that can't be read, such as through a
        # variable.
        unused = SCRIPT.replace("main() {", "unused() {\n  true\n}\n\nmain() {")
        self.assertTrue(changed_checks(SCRIPT, unused).every)

    def test_a_check_named_by_a_variable(self) -> None:
        old = SCRIPT.replace("check 'format'", 'check "${name}"')
        found = changed_checks(old, old.replace("shfmt -d", "shfmt -s -d"))
        self.assertTrue(found.every)

    def test_unreadable_changes_every_check(self) -> None:
        self.assertTrue(changed_checks(SCRIPT, SCRIPT + "echo 'open\n").every)
        self.assertTrue(changed_checks(SCRIPT + "f() {\n", SCRIPT).every)


class AffectsTest(unittest.TestCase):
    def test_a_check_named_or_unknown_or_unnamed(self) -> None:
        found = changed_checks(SCRIPT, SCRIPT.replace("shfmt -d", "shfmt -s -d"))
        self.assertTrue(found.affects("format"))
        self.assertFalse(found.affects("edge names"))
        self.assertTrue(found.affects("a check with no line"))
        self.assertTrue(found.affects(""))


if __name__ == "__main__":
    unittest.main()
