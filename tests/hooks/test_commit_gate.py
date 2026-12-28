"""The commit gate's choice of checks: a commit of documents only runs
scripts/check --static, and any other commit runs all of it.

    python3 -I -m unittest discover -s tests/hooks -t tests/hooks
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOOK = os.path.join(ROOT, "hooks", "git_pre_commit")
# A /vibes:debug log tag, built in two parts so the gate's debug-tag
# check doesn't refuse a commit of this file.
DEBUG_TAG = "vibes-" + "debug-month-end"


def stops(pid: int) -> bool:
    """Whether the process `pid` is gone, or goes within five seconds."""
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.1)
    return False


# Records the arguments it's run with.
CHECK = """#!/usr/bin/env bash
#
# Guides: languages/BASH
set -euo pipefail
printf '%s\\n' "${*:-<none>}" >>"${ARGS_LOG}"
"""


class DocsOnlyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.log = os.path.join(self.repo, ".git", "args.log")
        self.git("init", "-q", "-b", "main")
        self.write("scripts/check", CHECK)
        os.chmod(os.path.join(self.repo, "scripts", "check"), 0o755)
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "-m",
            "Add the checks",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.repo)

    def git(self, *args: str) -> None:
        subprocess.run(["git", "-C", self.repo, *args], check=True, capture_output=True)

    def write(self, path: str, text: str) -> None:
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as stream:
            stream.write(text)

    def gate(self, *paths: str) -> str:
        """Stages the paths, runs the gate, and returns the arguments
        scripts/check was run with."""
        for path in paths:
            self.write(path, "text\n")
        self.git("add", *paths)
        result = subprocess.run(
            [HOOK],
            cwd=self.repo,
            capture_output=True,
            text=True,
            env={**os.environ, "ARGS_LOG": self.log},
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(self.log, encoding="utf-8") as stream:
            return stream.read().strip()

    def test_documents_only_run_the_static_checks(self) -> None:
        self.assertEqual(
            self.gate("docs/specs/x/spec.md", "README.md", "docs/a.rst"), "--static"
        )

    def test_license_files_are_documents(self) -> None:
        self.assertEqual(
            self.gate(
                "LICENSE",
                "LICENCE",
                "LICENSE.txt",
                "LICENSE-MPL",
                "COPYING",
                "COPYING.LESSER",
                "NOTICE",
                "AUTHORS",
                "CONTRIBUTORS",
                "LICENSES/GPL-3.0-or-later.txt",
                "LICENSES/MPL-2.0.txt",
                "assets/logo.png.license",
            ),
            "--static",
        )

    def test_code_named_like_a_license_runs_everything(self) -> None:
        for path in (
            "src/license.sh",
            "LICENSE.sh",
            "lib/notice.sh",
            "LICENSES/fetch.sh",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.gate(path), "<none>")
                os.remove(self.log)
                self.git("rm", "-q", "-f", path)

    def test_code_moved_to_a_document_runs_everything(self) -> None:
        self.write("scripts/build.sh", "text\n")
        self.git("add", "scripts/build.sh")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "-m",
            "Add the build",
        )
        os.makedirs(os.path.join(self.repo, "docs"))
        self.git("mv", "scripts/build.sh", "docs/build.md")
        self.assertEqual(self.gate("docs/build.md"), "<none>")

    def test_code_runs_everything(self) -> None:
        self.assertEqual(self.gate("scripts/build.sh"), "<none>")

    def test_documents_with_code_run_everything(self) -> None:
        self.assertEqual(self.gate("README.md", "scripts/build.sh"), "<none>")

    def test_refuses_a_debug_runs_tagged_logs(self) -> None:
        self.write("scripts/build.sh", f'echo "{DEBUG_TAG}: due=$due" >&2\n')
        self.git("add", "scripts/build.sh")
        result = subprocess.run(
            [HOOK],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "ARGS_LOG": self.log},
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn(f'scripts/build.sh: echo "{DEBUG_TAG}', result.stderr)

    def test_a_mention_of_the_tag_is_not_a_tagged_log(self) -> None:
        self.assertEqual(self.gate("docs/debugging.md"), "--static")
        self.write("docs/debugging.md", "Logs are tagged vibes-debug-<slug>.\n")
        self.git("add", "docs/debugging.md")
        self.assertEqual(
            subprocess.run(
                [HOOK],
                cwd=self.repo,
                capture_output=True,
                check=False,
                env={**os.environ, "ARGS_LOG": self.log},
            ).returncode,
            0,
        )

    def test_test_data_runs_everything(self) -> None:
        for path in (
            "tests/fixtures/input.md",
            "fixtures/a.md",
            "pkg/testdata/case.md",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.gate(path), "<none>")
                os.remove(self.log)


class ClaudeHookTest(unittest.TestCase):
    """The Claude Code hook, with a gate that always fails."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.git("init", "-q", "-b", "main")
        self.write("scripts/check", "#!/bin/sh\n# Guides: languages/BASH\nexit 1\n")
        os.chmod(os.path.join(self.repo, "scripts", "check"), 0o755)
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "Add the checks",
        )
        self.write("scripts/build.sh", "true\n")
        self.git("add", "scripts/build.sh")

    def tearDown(self) -> None:
        shutil.rmtree(self.repo)

    git = DocsOnlyTest.git
    write = DocsOnlyTest.write

    def hook(self, command: str) -> subprocess.CompletedProcess:
        event = {
            "tool_name": "Bash",
            "cwd": self.repo,
            "tool_input": {"command": command},
        }
        return subprocess.run(
            [os.path.join(ROOT, "hooks", "claude_commit_gate")],
            input=json.dumps(event),
            text=True,
            capture_output=True,
            check=False,
        )

    def test_finds_a_commit_behind_a_wrapper(self) -> None:
        for command in (
            "git commit -q -m 'Add the build'",
            "time git commit -q -F - <<'EOF' 2>&1 | tail -60\nAdd the build\nEOF",
            "time -p git commit -m x",
            "(time git commit -q -m x) 2>&1 | tail -15",
            "env GIT_EDITOR=true git commit",
            "nice -n 5 git commit -m x",
            "command git commit -m x",
            "timeout 900 /usr/bin/git commit -m x",
            "sudo -u git git commit -m x",
        ):
            with self.subTest(command=command):
                self.assertEqual(self.hook(command).returncode, 2)

    def test_leaves_other_commands_alone(self) -> None:
        for command in (
            "git log --oneline | head",
            "time make test",
            "echo 'git commit' > notes.txt",
            "git status",
        ):
            with self.subTest(command=command):
                self.assertEqual(self.hook(command).returncode, 0)

    def test_refuses_while_a_vibes_hook_link_is_broken(self) -> None:
        hook = os.path.join(self.repo, ".git", "hooks", "pre-commit")
        os.symlink("/gone/vibes/0.3.0/hooks/git_pre_commit", hook)
        result = self.hook("git commit -m x")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no longer exists", result.stderr)
        self.assertIn("install-git-hooks", result.stderr)


# A gate that passes, with lines that stand for its checks.
LOOSENING_CHECK = """#!/usr/bin/env bash
#
# Guides: languages/BASH languages/Python
set -euo pipefail
: lint --strict scripts
: test unit
"""
LOOSENING_CHECK_FILE = """#!/usr/bin/env bash
: format "$@"
"""


class LooseningTest(unittest.TestCase):
    """The Claude Code hook lets a commit that may loosen the gate through
    without asking anyone, and tells the agent what it changed, so the
    agent can say so in its report. One that extends the gate passes
    without a word."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.git("init", "-q", "-b", "main")
        for path, text in (
            ("scripts/check", LOOSENING_CHECK),
            ("scripts/check-file", LOOSENING_CHECK_FILE),
        ):
            self.write(path, text)
            os.chmod(os.path.join(self.repo, path), 0o755)
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "Add the checks",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.repo)

    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    hook = ClaudeHookTest.hook

    def edit(self, old: str, new: str) -> None:
        path = os.path.join(self.repo, "scripts", "check")
        with open(path, encoding="utf-8") as stream:
            text = stream.read()
        self.assertIn(old, text)
        self.write("scripts/check", text.replace(old, new))
        self.git("add", "scripts/check")

    def decision(self, command: str = "git commit -m x") -> str:
        """The note the hook gives the agent, or "" when it gives none. The
        hook never asks, and never refuses the commit."""
        result = self.hook(command)
        self.assertEqual(result.returncode, 0, result.stderr)
        if not result.stdout.strip():
            return ""
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertNotIn("permissionDecision", output)
        return output["additionalContext"]

    def test_extending_the_gate_needs_no_confirmation(self) -> None:
        self.edit(
            "# Guides: languages/BASH languages/Python",
            "# Guides: languages/BASH languages/Python languages/SH",
        )
        self.edit(": lint --strict scripts", ": lint --strict scripts src")
        self.edit(": test unit\n", ": test unit\n: test integration\n")
        self.assertEqual(self.decision(), "")

    def test_dropping_a_check_is_noted(self) -> None:
        self.edit(": test unit\n", "")
        reason = self.decision()
        self.assertIn("changes the commit gate", reason)
        self.assertIn("scripts/check: removes or changes `: test unit`", reason)

    def test_a_removed_line_is_not_called_a_loosening(self) -> None:
        # It may tighten the gate instead, as when a line that let a
        # failure pass goes.
        self.edit(": test unit\n", "")
        reason = self.decision()
        self.assertNotIn("loosens", reason)
        self.assertIn("may tighten the gate rather than loosen it", reason)

    def test_dropping_an_option_or_a_guide_is_noted(self) -> None:
        for old, new in (
            (": lint --strict scripts", ": lint scripts"),
            ("set -euo pipefail", "set -uo pipefail"),
            ("# Guides: languages/BASH languages/Python", "# Guides: languages/BASH"),
        ):
            with self.subTest(old=old):
                self.edit(old, new)
                self.assertIn(f"`{old}`", self.decision())
                self.git("checkout", "HEAD", "--", "scripts/check")

    def test_ignoring_a_failure_is_noted(self) -> None:
        for old, new in (
            (": test unit", ": test unit || true"),
            (": test unit", ": test unit||:"),
            (": lint --strict scripts", ": lint --strict --exit-zero scripts"),
            ("set -euo pipefail\n", "set -euo pipefail\nset +e\n"),
            ("set -euo pipefail\n", "set -euo pipefail\nexit 0\n"),
        ):
            with self.subTest(new=new):
                self.edit(old, new)
                self.assertIn("changes the commit gate", self.decision())
                self.git("checkout", "HEAD", "--", "scripts/check")

    def test_the_note_asks_for_a_report(self) -> None:
        self.edit(": test unit\n", "")
        self.assertIn("Say in your report", self.decision())

    def test_rewrapping_a_command_keeps_its_words(self) -> None:
        self.edit(": lint --strict scripts", ": lint \\\n  --strict scripts")
        self.assertEqual(self.decision(), "")
        self.edit(": lint \\\n  --strict scripts", ": lint --strict \\\n  scripts src")
        self.assertEqual(self.decision(), "")

    def test_a_rewrapped_command_that_loses_a_word_is_noted(self) -> None:
        self.edit(": lint --strict scripts", ": lint \\\n  scripts")
        self.assertIn("`: lint --strict scripts`", self.decision())

    def test_comments_and_blank_lines_do_not_count(self) -> None:
        self.edit("#\n# Guides", "# The project's checks.\n# Guides")
        self.assertEqual(self.decision(), "")

    def test_deleting_the_gate_is_noted(self) -> None:
        self.git("rm", "-q", "scripts/check-file")
        self.assertIn("scripts/check-file: deleted", self.decision())

    def test_deleting_the_check_is_noted_though_it_turns_the_gate_off(self) -> None:
        self.git("rm", "-q", "scripts/check")
        self.assertIn("scripts/check: deleted", self.decision())

    def test_dropping_the_executable_bit_is_noted(self) -> None:
        os.chmod(os.path.join(self.repo, "scripts", "check"), 0o644)
        self.git("add", "scripts/check")
        self.assertIn("no longer executable", self.decision())

    def test_sees_a_change_staged_in_the_same_command(self) -> None:
        # With the git hook installed, the gate runs inside git, so the
        # change needn't be staged before the command runs.
        self.write(".git/hooks/pre-commit", "# vibes-commit-gate\n")
        self.write("scripts/check", LOOSENING_CHECK.replace(": test unit\n", ""))
        self.assertIn(
            "`: test unit`", self.decision("git add scripts/check && git commit -m x")
        )

    def test_unstaged_edits_count_only_when_the_command_stages_them(
        self,
    ) -> None:
        # As when a builder goes on editing scripts/check while a commit of
        # something else, checked in a copy, runs.
        self.write(".git/hooks/pre-commit", "# vibes-commit-gate\n")
        self.write("scripts/check", LOOSENING_CHECK.replace(": test unit\n", ""))
        self.write("notes.md", "notes\n")
        self.git("add", "notes.md")
        for command in (
            "git commit -m 'Add the notes'",
            "git commit -q -m \"$(cat <<'EOF'\nAdd the notes\n\nIt's done.\nEOF\n)\"",
            "git status && git commit --author 'A <a@example.com>' -m x",
            # As when a builder sets its edits aside and puts the staged
            # files back before it commits.
            "cp scripts/check /tmp/x && git checkout -- scripts/check "
            "&& git commit -m x",
            "git restore scripts/check && git commit -m x",
            "git restore -W scripts/check; git commit -m x",
        ):
            with self.subTest(command=command):
                self.assertEqual(self.decision(command), "")
        # The hook refuses -a and --all before it gets this far.
        for command in (
            "git commit -m x scripts/check",
            "git commit -m x -- scripts/check",
            "git commit -i -m x scripts",
            "git add -A && git commit -m x",
            "git stage scripts && git commit -m x",
            "git checkout HEAD -- scripts/check && git commit -m x",
            "git checkout -p -- scripts/check && git commit -m x",
            "git checkout main && git commit -m x",
            "git restore --staged scripts/check && git commit -m x",
            "git restore -SW scripts/check && git commit -m x",
            "git commit -m 'unbalanced",
        ):
            with self.subTest(command=command):
                self.assertIn("`: test unit`", self.decision(command))

    def test_spike_branches_are_left_alone(self) -> None:
        self.git("checkout", "-q", "-b", "spike/x")
        self.edit(": test unit\n", "")
        self.assertEqual(self.decision(), "")


class LooseningEntryPointsTest(unittest.TestCase):
    """The loosening note follows the gate's files as .vibes-entry-points
    names them."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        self.git("init", "-q", "-b", "main")
        for path, text in (
            ("scripts/on-commit/gate", LOOSENING_CHECK),
            ("scripts/lib/lint.sh", ": lint --strict\n"),
            ("scripts/check", LOOSENING_CHECK),
        ):
            self.write(path, text)
            os.chmod(os.path.join(self.repo, path), 0o755)
        self.write(
            ".vibes-entry-points",
            "gate scripts/on-commit/gate\ngate-tree scripts/lib/\n",
        )
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "Add the checks",
        )

    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    hook = ClaudeHookTest.hook
    decision = LooseningTest.decision

    def change(self, path: str, old: str, new: str) -> None:
        full = os.path.join(self.repo, path)
        with open(full, encoding="utf-8") as stream:
            text = stream.read()
        self.assertIn(old, text)
        self.write(path, text.replace(old, new))
        self.git("add", path)

    def test_the_named_gate(self) -> None:
        self.change("scripts/on-commit/gate", ": test unit\n", "")
        self.assertIn(
            "scripts/on-commit/gate: removes or changes `: test unit`",
            self.decision(),
        )

    def test_a_file_the_gate_tree_names(self) -> None:
        # The gate runs inside git, where it refuses a gate-tree line
        # naming nothing.
        self.write(".git/hooks/pre-commit", "# vibes-commit-gate\n")
        self.change("scripts/lib/lint.sh", " --strict", "")
        self.assertIn("scripts/lib/lint.sh: removes or changes", self.decision())
        self.git("rm", "-qf", "scripts/lib/lint.sh")
        self.assertIn("scripts/lib/lint.sh: deleted", self.decision())

    def test_the_old_name_is_not_the_gate(self) -> None:
        self.change("scripts/check", ": test unit\n", "")
        self.assertEqual(self.decision(), "")

    def test_a_gate_moved_is_compared_with_what_it_was(self) -> None:
        self.git("mv", "scripts/on-commit/gate", "scripts/gate")
        self.change("scripts/gate", ": test unit\n", "")
        self.change(".vibes-entry-points", "scripts/on-commit/gate", "scripts/gate")
        note = self.decision()
        self.assertIn(
            "scripts/gate, which was scripts/on-commit/gate: removes or changes "
            "`: test unit`",
            note,
        )
        self.assertNotIn("deleted", note)
        self.assertIn(".vibes-entry-points: changes which scripts", note)


class WatchReminderTest(unittest.TestCase):
    """A commit run in the background, whose gate checks a copy inside
    git, reminds the agent to start watch-gate beside it."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        self.git("init", "-q", "-b", "main")
        self.write(
            "scripts/check",
            LOOSENING_CHECK.replace("set -euo", "# Gate: copy\nset -euo"),
        )
        os.chmod(os.path.join(self.repo, "scripts", "check"), 0o755)
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "Add the checks",
        )
        self.write(".git/hooks/pre-commit", "# vibes-commit-gate\n")
        self.write("notes.md", "notes\n")
        self.git("add", "notes.md")

    git = DocsOnlyTest.git
    write = DocsOnlyTest.write

    def note(self, *, background: bool = True, cwd: str = "") -> str:
        """The note the hook gives the agent for a commit, or "" for none."""
        event = {
            "tool_name": "Bash",
            "cwd": cwd or self.repo,
            "tool_input": {
                "command": f"git -C {self.repo} commit -m 'Add the notes'",
                "run_in_background": background,
            },
        }
        result = subprocess.run(
            [os.path.join(ROOT, "hooks", "claude_commit_gate")],
            input=json.dumps(event),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        if not result.stdout.strip():
            return ""
        return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_a_background_commit_is_reminded(self) -> None:
        note = self.note()
        self.assertIn(f'"{os.path.join(ROOT, "bin", "watch-gate")}" in', note)
        self.assertIn("background mode now", note)

    def test_a_gate_the_entry_points_name(self) -> None:
        self.git("mv", "scripts/check", "scripts/gate")
        self.write(".vibes-entry-points", "gate scripts/gate\n")
        self.git("add", ".vibes-entry-points")
        self.assertIn("background mode now", self.note())

    def test_another_checkout_is_named(self) -> None:
        other = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, other)
        self.assertIn(f'watch-gate" "{self.repo}" in', self.note(cwd=other))

    def test_no_reminder(self) -> None:
        self.assertEqual(self.note(background=False), "")
        os.remove(os.path.join(self.repo, ".git", "hooks", "pre-commit"))
        # Without the git hook, the gate runs, and passes, before the
        # commit starts.
        self.assertEqual(self.note(), "")

    def test_no_reminder_when_the_gate_checks_the_checkout(self) -> None:
        self.write("scripts/check", LOOSENING_CHECK + ": more\n")
        self.git("add", "scripts/check")
        self.assertEqual(self.note(), "")

    def test_follows_a_loosening_note(self) -> None:
        self.write(
            "scripts/check",
            LOOSENING_CHECK.replace("set -euo", "# Gate: copy\nset -euo").replace(
                ": test unit\n", ""
            ),
        )
        self.git("add", "scripts/check")
        note = self.note()
        self.assertIn("`: test unit`", note)
        self.assertIn("\n\nvibes: the gate checks a copy", note)


class ChangedWhileCheckingTest(unittest.TestCase):
    """A file that changes while scripts/check runs, as when an agent goes
    on editing during a slow gate, refuses the commit."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.git("init", "-q", "-b", "main")
        self.write("scripts/build.sh", "true\n")
        self.write("scripts/check", "#!/bin/sh\n# Guides: languages/SH\n")
        os.chmod(os.path.join(self.repo, "scripts", "check"), 0o755)
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "Add the checks",
        )
        self.write("scripts/build.sh", "true\ntrue\n")
        self.git("add", "scripts/build.sh")

    def tearDown(self) -> None:
        shutil.rmtree(self.repo)

    git = DocsOnlyTest.git
    write = DocsOnlyTest.write

    def gate(self, during: str) -> subprocess.CompletedProcess:
        """Runs the gate with a scripts/check that does `during`, standing
        in for whatever else changes the checkout while it runs."""
        self.write(
            "scripts/check", "#!/bin/sh\n# Guides: languages/SH\n" + during + "\n"
        )
        self.git("add", "scripts/check")
        return subprocess.run(
            [HOOK], cwd=self.repo, capture_output=True, text=True, check=False
        )

    def test_an_edit_to_a_tracked_file(self) -> None:
        result = self.gate("echo more >> scripts/build.sh")
        self.assertEqual(result.returncode, 1)
        self.assertIn("files changed while the gate was checking them", result.stderr)
        self.assertIn("  scripts/build.sh", result.stderr)

    def test_a_new_file(self) -> None:
        result = self.gate("echo x > scripts/new.sh")
        self.assertEqual(result.returncode, 1)
        self.assertIn("  scripts/new.sh", result.stderr)

    def test_a_change_to_what_is_staged(self) -> None:
        result = self.gate("echo x > scripts/other.sh && git add scripts/other.sh")
        self.assertEqual(result.returncode, 1)
        self.assertIn("  scripts/other.sh", result.stderr)

    def test_nothing_changing_passes(self) -> None:
        result = self.gate("true")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_an_ignored_file_is_fine(self) -> None:
        self.write(".gitignore", "build/\n")
        self.git("add", ".gitignore")
        result = self.gate("mkdir -p build && echo x > build/out.o")
        self.assertEqual(result.returncode, 0, result.stderr)


class CopyTest(unittest.TestCase):
    """A scripts/check with a "# Gate: copy" line runs in a copy of what's
    staged, so the checkout can change while it runs."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        self.log = os.path.join(self.repo, ".git", "copy.log")
        self.git("init", "-q", "-b", "main")
        self.write("scripts/build.sh", "true\n")
        self.write("scripts/check", "#!/bin/sh\n# Guides: languages/SH\n")
        os.chmod(os.path.join(self.repo, "scripts", "check"), 0o755)
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "Add the checks",
        )
        self.write("scripts/build.sh", "true\ntrue\n")
        self.git("add", "scripts/build.sh")

    git = DocsOnlyTest.git
    write = DocsOnlyTest.write

    def gate(self, during: str, cleanup: str = "") -> subprocess.CompletedProcess:
        """Runs the gate with a copy-mode scripts/check that does `during`,
        and a scripts/check-cleanup that does `cleanup`, when given."""
        self.write(
            "scripts/check",
            "#!/bin/sh\n# Guides: languages/SH\n# Gate: copy\n" + during + "\n",
        )
        self.git("add", "scripts/check")
        if cleanup:
            self.write("scripts/check-cleanup", "#!/bin/sh\n" + cleanup + "\n")
            os.chmod(os.path.join(self.repo, "scripts", "check-cleanup"), 0o755)
            self.git("add", "scripts/check-cleanup")
        return subprocess.run(
            [HOOK],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "COPY_LOG": self.log},
        )

    def logged(self) -> list[str]:
        with open(self.log, encoding="utf-8") as stream:
            return stream.read().splitlines()

    def worktrees(self) -> list[str]:
        return subprocess.run(
            ["git", "-C", self.repo, "worktree", "list"],
            text=True,
            capture_output=True,
            check=True,
        ).stdout.splitlines()

    def test_an_edit_to_the_checkout_while_checking_passes(self) -> None:
        result = self.gate('echo more >> "${VIBES_GATE_CHECKOUT}/scripts/build.sh"')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_new_file_in_the_checkout_while_checking_passes(self) -> None:
        result = self.gate('echo x > "${VIBES_GATE_CHECKOUT}/scripts/new.sh"')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_change_to_what_is_staged_is_refused(self) -> None:
        result = self.gate(
            'cd "${VIBES_GATE_CHECKOUT}" && echo x > scripts/other.sh'
            " && git add scripts/other.sh"
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("what's staged changed while the gate", result.stderr)
        self.assertIn("  scripts/other.sh", result.stderr)

    def test_an_intent_to_add_entry_while_checking_passes(self) -> None:
        # As a builder makes a breach patch of a new file: the entry never
        # reaches the commit, and lasts long enough for the watch to see.
        result = self.gate(
            'cd "${VIBES_GATE_CHECKOUT}" && echo x > scripts/new.sh'
            " && git add -N scripts/new.sh && sleep 5"
            " && git rm -q --cached scripts/new.sh"
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_change_to_what_is_staged_stops_the_check_at_once(self) -> None:
        started = time.monotonic()
        result = self.gate(
            'cd "${VIBES_GATE_CHECKOUT}" && echo x > scripts/other.sh'
            " && git add scripts/other.sh"
            '; sleep 60 & echo $! >> "${COPY_LOG}"; wait'
            '; echo finished >> "${COPY_LOG}"'
        )
        self.assertLess(time.monotonic() - started, 30)
        self.assertEqual(result.returncode, 1)
        self.assertIn("what's staged changed while the gate", result.stderr)
        self.assertIn("  scripts/other.sh", result.stderr)
        (sleeper,) = self.logged()
        self.assertTrue(stops(int(sleeper)))
        self.assertEqual(len(self.worktrees()), 1)

    def test_a_stopped_gate_stops_its_check(self) -> None:
        self.write(
            "scripts/check",
            "#!/bin/sh\n# Guides: languages/SH\n# Gate: copy\n"
            'sleep 60 & echo $! >> "${COPY_LOG}"; wait\n',
        )
        self.git("add", "scripts/check")
        with subprocess.Popen(
            [HOOK],
            cwd=self.repo,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "COPY_LOG": self.log},
        ) as hook:
            deadline = time.monotonic() + 30
            while not (os.path.exists(self.log) and self.logged()):
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.1)
            hook.send_signal(signal.SIGTERM)
            self.assertNotEqual(hook.wait(timeout=30), 0)
        (sleeper,) = self.logged()
        self.assertTrue(stops(int(sleeper)))
        self.assertEqual(len(self.worktrees()), 1)

    def test_checks_run_in_a_copy_with_the_commit_staged(self) -> None:
        result = self.gate(
            'pwd >> "${COPY_LOG}"; echo "${VIBES_GATE_CHECKOUT}" >> "${COPY_LOG}"'
            '; git diff --cached --name-only >> "${COPY_LOG}"'
            '; cat scripts/build.sh >> "${COPY_LOG}"'
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        copy, checkout, *rest = self.logged()
        self.assertNotEqual(os.path.realpath(copy), self.repo)
        self.assertEqual(checkout, self.repo)
        self.assertEqual(rest, ["scripts/build.sh", "scripts/check", "true", "true"])

    def test_leaves_no_copy_behind(self) -> None:
        for during in ('pwd >> "${COPY_LOG}"', 'pwd >> "${COPY_LOG}"; exit 1'):
            with self.subTest(during=during):
                self.gate(during)
                self.assertFalse(os.path.exists(self.logged()[-1]))
                self.assertEqual(len(self.worktrees()), 1)

    def test_a_failure_in_the_copy_blocks_the_commit(self) -> None:
        result = self.gate("echo broken; exit 1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("broken", result.stderr)

    def test_the_cleanup_runs_in_the_copy_before_it_goes(self) -> None:
        result = self.gate(
            'pwd >> "${COPY_LOG}"',
            cleanup='pwd >> "${COPY_LOG}"; test -f scripts/build.sh'
            ' && echo "${VIBES_GATE_CHECKOUT}" >> "${COPY_LOG}"',
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        checked, cleaned, checkout = self.logged()
        self.assertEqual(cleaned, checked)
        self.assertEqual(checkout, self.repo)

    def test_a_failed_cleanup_is_reported_but_does_not_block(self) -> None:
        result = self.gate("true", cleanup="echo stuck; exit 1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("scripts/check-cleanup failed", result.stderr)
        self.assertIn("stuck", result.stderr)

    def test_the_first_commit_runs_in_a_copy(self) -> None:
        shutil.rmtree(os.path.join(self.repo, ".git"))
        self.git("init", "-q", "-b", "main")
        self.git("add", ".")
        result = self.gate(
            'pwd >> "${COPY_LOG}"; cat scripts/build.sh >> "${COPY_LOG}"'
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        copy, *rest = self.logged()
        self.assertNotEqual(os.path.realpath(copy), self.repo)
        self.assertEqual(rest, ["true", "true"])

    def test_unstaged_and_untracked_files_stay_out_of_the_copy(self) -> None:
        self.write("scripts/build.sh", "false\n")
        self.write("notes.txt", "not yet\n")
        result = self.gate(
            'cat scripts/build.sh >> "${COPY_LOG}"; '
            'if [ -e notes.txt ]; then echo notes >> "${COPY_LOG}"; fi'
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.logged(), ["true", "true"])

    def test_a_check_changed_since_staged_needs_a_clean_checkout(self) -> None:
        self.gate("true")
        self.write(
            "scripts/check",
            "#!/bin/sh\n# Guides: languages/SH\n# Gate: copy\nfalse\n",
        )
        result = subprocess.run(
            [HOOK], cwd=self.repo, capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("unstaged changes would not be checked", result.stderr)

    def test_the_advice_to_stash_names_the_stash(self) -> None:
        # Every worktree of a repository shares its stash, so a bare pop
        # can take another's entry.
        self.gate("true")
        self.write("scripts/build.sh", "false\n")
        self.git("add", "scripts/build.sh")
        self.write("scripts/build.sh", "false\nfalse\n")
        self.write("scripts/check", "#!/bin/sh\n# Guides: languages/SH\n")
        self.git("add", "scripts/check")
        result = subprocess.run(
            [HOOK], cwd=self.repo, capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            '  git stash push --keep-index --include-untracked -m "<name>"',
            result.stderr,
        )
        self.assertIn(
            '  git stash pop "$(git stash list --format=%gd --fixed-strings'
            " --grep=': <name>')\"",
            result.stderr,
        )
        self.assertIn("shared by every worktree", result.stderr)


class EntryPointsTest(unittest.TestCase):
    """A project's .vibes-entry-points names the scripts the gate runs, in
    place of scripts/check and scripts/check-cleanup."""

    GATE = "scripts/on-commit/gate"
    CLEANUP = "scripts/on-removal/cleanup"

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        self.log = os.path.join(self.repo, ".git", "gate.log")
        self.git("init", "-q", "-b", "main")
        self.write("scripts/build.sh", "true\n")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "Add the build",
        )
        self.write("scripts/build.sh", "true\ntrue\n")
        self.git("add", "scripts/build.sh")

    git = DocsOnlyTest.git
    write = DocsOnlyTest.write

    def script(self, path: str, text: str) -> None:
        self.write(path, text)
        os.chmod(os.path.join(self.repo, path), 0o755)
        self.git("add", path)

    def entry_points(self, text: str) -> None:
        self.write(".vibes-entry-points", text)
        self.git("add", ".vibes-entry-points")

    def gate(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [HOOK],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "ENTRY_LOG": self.log},
        )

    def logged(self) -> list[str]:
        try:
            with open(self.log, encoding="utf-8") as stream:
                return stream.read().splitlines()
        except FileNotFoundError:
            return []

    def named_gate(self, mode: str = "", status: int = 0) -> None:
        self.script(
            self.GATE,
            f"#!/bin/sh\n# Guides: languages/SH\n{mode}"
            'echo "gate $(pwd)" >>"${ENTRY_LOG}"\n'
            f"exit {status}\n",
        )

    def test_runs_the_gate_the_file_names(self) -> None:
        self.named_gate(status=1)
        self.entry_points(f"gate {self.GATE}\n")
        result = self.gate()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(f"{self.GATE} failed, so the commit is blocked", result.stderr)
        self.assertEqual(self.logged(), [f"gate {self.repo}"])

    def test_reads_the_guides_from_the_gate_the_file_names(self) -> None:
        self.script(self.GATE, "#!/bin/sh\nexit 0\n")
        self.entry_points(f"gate {self.GATE}\n")
        result = self.gate()
        self.assertEqual(result.returncode, 1)
        self.assertIn(f'{self.GATE} has no "# Guides:" line', result.stderr)

    def test_a_copy_runs_the_gate_and_cleanup_the_file_names(self) -> None:
        self.named_gate("# Gate: copy\n")
        self.script(self.CLEANUP, '#!/bin/sh\necho "cleanup $(pwd)" >>"${ENTRY_LOG}"\n')
        self.entry_points(f"gate {self.GATE}\ncleanup {self.CLEANUP}\n")
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        gate, cleanup = self.logged()
        self.assertTrue(gate.startswith("gate /"), gate)
        self.assertNotEqual(gate, f"gate {self.repo}")
        self.assertEqual(cleanup, "cleanup " + gate.removeprefix("gate "))

    def test_a_commit_that_moves_the_gate(self) -> None:
        # The gate is checked where the commit puts it.
        self.script("scripts/check", "#!/bin/sh\n# Guides: languages/SH\nexit 1\n")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "Add the checks",
        )
        self.git("rm", "-q", "scripts/check")
        self.named_gate("# Gate: copy\n")
        self.entry_points(f"gate {self.GATE}\n")
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.logged()), 1)

    def test_a_copy_needs_the_file_staged_as_it_is(self) -> None:
        self.named_gate("# Gate: copy\n")
        self.entry_points(f"gate {self.GATE}\n")
        self.write(".vibes-entry-points", f"gate {self.GATE}\n# changed\n")
        result = self.gate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("unstaged changes would not be checked", result.stderr)
        self.assertEqual(self.logged(), [])

    def test_a_problem_in_the_file_blocks_the_commit(self) -> None:
        self.named_gate()
        self.entry_points(f"gate {self.GATE}\ntest-one scripts/gone\n")
        result = self.gate()
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            '.vibes-entry-points:2: "scripts/gone" isn\'t an executable file',
            result.stderr,
        )
        self.assertIn("so the commit is\nvibes commit gate: blocked", result.stderr)
        self.assertEqual(self.logged(), [])

    def test_no_gate_without_its_script(self) -> None:
        self.entry_points("# Nothing yet.\n")
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")


class FullTreesTest(unittest.TestCase):
    """The gate records each tree it passed in full in the shared git
    folder, for bin/check-all to run only the slow tests on it."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    gate = CopyTest.gate

    def recorded(self) -> list[str]:
        path = os.path.join(self.repo, ".git", "vibes-gate-full-trees")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as stream:
            return stream.read().split()

    def tree(self) -> str:
        return subprocess.run(
            ["git", "-C", self.repo, "write-tree"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def test_a_full_pass_is_recorded(self) -> None:
        result = self.gate("true")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.recorded(), [self.tree()])

    def test_a_refused_run_is_not(self) -> None:
        result = self.gate("exit 1")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.recorded(), [])


# Records which gate ran, and its arguments, and exits as STATUS says.
LOGGED_CHECK = """#!/usr/bin/env bash
#
# Guides: languages/BASH
set -euo pipefail
printf '%s %s\\n' "${0##*/}" "${*:-<none>}" >>"${ARGS_LOG}"
exit "${STATUS:-0}"
"""


class LightGateTest(unittest.TestCase):
    """On a vibe/ branch, a project that names a light gate runs it on
    each commit instead of scripts/check, which bin/full-gate runs at
    each handoff."""

    git = DocsOnlyTest.git
    write = DocsOnlyTest.write

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        self.log = os.path.join(self.repo, ".git", "args.log")
        self.git("init", "-q", "-b", "main")
        for script in ("scripts/check", "scripts/light"):
            self.write(script, LOGGED_CHECK)
            os.chmod(os.path.join(self.repo, script), 0o755)
        self.write(".vibes-entry-points", "gate-light scripts/light\n")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "Add the checks",
        )
        self.git("switch", "-q", "-c", "vibe/orders")

    def gate(
        self, path: str = "src/a.sh", **env: str
    ) -> subprocess.CompletedProcess[str]:
        self.write(path, f"text {time.monotonic()}\n")
        self.git("add", path)
        return subprocess.run(
            [HOOK],
            cwd=self.repo,
            capture_output=True,
            text=True,
            env={**os.environ, "ARGS_LOG": self.log, **env},
            check=False,
        )

    def ran(self) -> str:
        with open(self.log, encoding="utf-8") as stream:
            return stream.read().strip()

    def test_a_vibe_branch_runs_the_light_gate(self) -> None:
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.ran(), "light <none>")

    def test_documents_run_the_light_gate_as_it_is(self) -> None:
        self.gate("docs/a.md")
        self.assertEqual(self.ran(), "light <none>")

    def test_another_branch_runs_the_gate(self) -> None:
        self.git("switch", "-q", "main")
        self.gate()
        self.assertEqual(self.ran(), "check <none>")

    def test_asking_for_the_full_gate_runs_it(self) -> None:
        self.gate(VIBES_GATE="full")
        self.assertEqual(self.ran(), "check <none>")

    def test_without_a_light_gate_the_gate_runs(self) -> None:
        self.write(".vibes-entry-points", "# None.\n")
        self.git("add", ".vibes-entry-points")
        self.gate()
        self.assertEqual(self.ran(), "check <none>")

    def test_a_failed_light_gate_blocks_the_commit(self) -> None:
        result = self.gate(STATUS="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("scripts/light failed, so the commit is blocked", result.stderr)

    def test_the_guides_are_still_the_gates(self) -> None:
        result = self.gate("src/a.py")
        self.assertEqual(result.returncode, 1)
        self.assertIn("scripts/check doesn't check every guide", result.stderr)

    def test_takes_no_slot_for_heavy_runs(self) -> None:
        env = {
            **os.environ,
            "VIBES_HEAVY_SLOTS": "1",
            "VIBES_HEAVY_POLL_SECONDS": "0.2",
        }
        env.pop("VIBES_HEAVY_SLOT", None)
        tool = os.path.join(ROOT, "bin", "heavy-slot")
        holder = subprocess.Popen(
            [tool, "run", "audit", "--", "sleep", "5"], cwd=self.repo, env=env
        )
        self.addCleanup(holder.wait)
        deadline = time.monotonic() + 5
        while (
            "audit"
            not in subprocess.run(
                [tool, "list"], cwd=self.repo, env=env, capture_output=True, text=True
            ).stdout
        ):
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.05)
        result = self.gate(VIBES_HEAVY_SLOTS="1", VIBES_HEAVY_POLL_SECONDS="0.2")
        self.assertEqual(result.returncode, 0, result.stderr)
        # It finished while the audit still held the only slot.
        self.assertIsNone(holder.poll())
        self.assertNotIn("slot", result.stderr)


class HeavySlotGateTest(unittest.TestCase):
    """The gate takes a slot for heavy runs, shared by every worktree of
    the repository, and waits, live, while another run holds the last."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write

    def test_waits_for_a_slot(self) -> None:
        env = {
            **os.environ,
            "VIBES_HEAVY_SLOTS": "1",
            "VIBES_HEAVY_POLL_SECONDS": "0.2",
        }
        env.pop("VIBES_HEAVY_SLOT", None)
        tool = os.path.join(ROOT, "bin", "heavy-slot")
        holder = subprocess.Popen(
            [tool, "run", "audit", "--", "sleep", "2"], cwd=self.repo, env=env
        )
        self.addCleanup(holder.wait)
        deadline = time.monotonic() + 5
        while (
            "audit"
            not in subprocess.run(
                [tool, "list"], cwd=self.repo, env=env, capture_output=True, text=True
            ).stdout
        ):
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.05)
        self.write("scripts/check", "#!/bin/sh\n# Guides: languages/SH\n# Gate: copy\n")
        self.git("add", "scripts/check")
        started = time.monotonic()
        result = subprocess.run(
            [HOOK], cwd=self.repo, capture_output=True, text=True, env=env
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertGreater(time.monotonic() - started, 1)
        self.assertIn("the commit gate in", result.stderr)
        self.assertIn("waits for one of 1 slots", result.stderr)


class QuickBeforeSlotTest(unittest.TestCase):
    """With every slot for heavy runs taken, the gate runs the project's
    quick script first, and refuses at once when it fails, rather than
    waiting for a slot to be refused by a check that takes seconds."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write

    def env(self) -> dict[str, str]:
        env = {
            **os.environ,
            "VIBES_HEAVY_SLOTS": "1",
            "VIBES_HEAVY_POLL_SECONDS": "0.2",
            "RAN_LOG": os.path.join(self.repo, ".git", "ran.log"),
        }
        env.pop("VIBES_HEAVY_SLOT", None)
        return env

    def hold_slot(self, seconds: int) -> None:
        """Holds the only slot, with an audit, for the seconds given."""
        env = self.env()
        tool = os.path.join(ROOT, "bin", "heavy-slot")
        holder = subprocess.Popen(
            [tool, "run", "audit", "--", "sleep", str(seconds)],
            cwd=self.repo,
            env=env,
            start_new_session=True,
        )
        self.addCleanup(holder.wait)
        self.addCleanup(self.stop_group, holder)
        deadline = time.monotonic() + 5
        while (
            "audit"
            not in subprocess.run(
                [tool, "list"], cwd=self.repo, env=env, capture_output=True, text=True
            ).stdout
        ):
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.05)

    @staticmethod
    def stop_group(holder: subprocess.Popen) -> None:
        """Stops a holder's whole process group while it runs, since bash
        puts off its trap until its sleep ends."""
        if holder.poll() is None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(holder.pid, signal.SIGTERM)

    def stage_scripts(self, quick: str, *, copy: bool = True) -> None:
        """Stages a scripts/check that logs "full", and what it was told
        of the quick script's pass, and a quick script, named in
        .vibes-entry-points, that logs "quick" and does `quick`."""
        self.write(
            "scripts/check",
            "#!/bin/sh\n# Guides: languages/SH\n"
            + ("# Gate: copy\n" if copy else "")
            + 'echo full >>"${RAN_LOG}"\n'
            + 'echo "${VIBES_GATE_QUICK_PASSED:-}" >"${RAN_LOG}.told"\n',
        )
        self.write(
            "scripts/quick",
            '#!/bin/sh\n# Guides: languages/SH\necho quick >>"${RAN_LOG}"\n' + quick,
        )
        os.chmod(os.path.join(self.repo, "scripts", "quick"), 0o755)
        self.write(".vibes-entry-points", "quick scripts/quick\n")
        self.git("add", "scripts/check", "scripts/quick", ".vibes-entry-points")

    def gate(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [HOOK], cwd=self.repo, capture_output=True, text=True, env=self.env()
        )

    def ran(self) -> list[str]:
        try:
            with open(self.env()["RAN_LOG"], encoding="utf-8") as stream:
                return stream.read().splitlines()
        except FileNotFoundError:
            return []

    def told(self) -> str:
        """What scripts/check was told of the quick script's pass."""
        with open(self.env()["RAN_LOG"] + ".told", encoding="utf-8") as stream:
            return stream.read().strip()

    def staged_tree(self) -> str:
        return subprocess.run(
            ["git", "write-tree"],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def runs_log(self) -> list[str]:
        path = os.path.join(self.repo, ".vibes", "commit-gate", "runs.log")
        with open(path, encoding="utf-8") as stream:
            return stream.read().splitlines()

    def test_a_commit_of_documents_only_takes_no_slot(self) -> None:
        self.stage_scripts("")
        self.git("commit", "-qm", "the scripts")
        self.write("README.md", "# Notes\n")
        self.git("add", "README.md")
        self.hold_slot(60)
        started = time.monotonic()
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(time.monotonic() - started, 30)
        self.assertEqual(self.ran(), ["full"])
        self.assertNotIn("waits for one of", result.stderr)
        (line,) = self.runs_log()
        self.assertIn(" static ", line)

    def test_a_failed_quick_check_refuses_without_waiting(self) -> None:
        self.hold_slot(60)
        self.stage_scripts("echo '==> api docs failed (0 s)'\nexit 1\n")
        started = time.monotonic()
        result = self.gate()
        self.assertNotEqual(result.returncode, 0)
        self.assertLess(time.monotonic() - started, 30)
        self.assertEqual(self.ran(), ["quick"])
        self.assertIn("api docs failed", result.stderr)
        self.assertNotIn("waits for one of", result.stderr)
        (line,) = self.runs_log()
        self.assertRegex(line, r" main copy quick \d+s blocked$")
        refused = os.path.join(self.repo, ".vibes", "commit-gate", "refused")
        (kept,) = os.listdir(refused)
        with open(os.path.join(refused, kept), encoding="utf-8") as stream:
            self.assertIn("api docs failed", stream.read())

    def test_a_passing_quick_check_then_waits_for_the_slot(self) -> None:
        self.hold_slot(2)
        self.stage_scripts("")
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.ran(), ["quick", "full"])
        self.assertIn("waits for one of 1 slots", result.stderr)
        (line,) = self.runs_log()
        self.assertRegex(line, r" main copy full \d+s passed$")

    def test_tells_the_full_check_the_quick_script_passed_its_tree(self) -> None:
        self.hold_slot(2)
        self.stage_scripts("")
        tree = self.staged_tree()
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.told(), tree)

    def test_tells_the_full_check_nothing_when_quick_didnt_run(self) -> None:
        self.stage_scripts("")
        env = {**self.env(), "VIBES_GATE_QUICK_PASSED": "made-up"}
        result = subprocess.run(
            [HOOK], cwd=self.repo, capture_output=True, text=True, env=env
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.ran(), ["full"])
        self.assertEqual(self.told(), "")

    def test_runs_in_the_checkout_too(self) -> None:
        self.hold_slot(60)
        self.stage_scripts("exit 1\n", copy=False)
        result = self.gate()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.ran(), ["quick"])
        (line,) = self.runs_log()
        self.assertRegex(line, r" main checkout quick \d+s blocked$")

    def test_a_waiter_ahead_keeps_the_free_slot(self) -> None:
        ahead = subprocess.Popen(["sleep", "60"])
        self.addCleanup(ahead.wait)
        self.addCleanup(ahead.kill)
        slots = os.path.join(self.repo, ".git", "vibes-heavy-slots")
        os.makedirs(slots)
        with open(os.path.join(slots, "queue"), "w", encoding="utf-8") as stream:
            stream.write(f"{ahead.pid} audit {self.repo}\n")
        self.stage_scripts("exit 1\n")
        result = self.gate()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.ran(), ["quick"])

    def test_a_free_slot_skips_the_quick_script(self) -> None:
        self.stage_scripts("exit 1\n")
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.ran(), ["full"])

    def test_without_a_quick_script_it_just_waits(self) -> None:
        self.hold_slot(2)
        self.stage_scripts("")
        self.write(".vibes-entry-points", "# none\n")
        self.git("add", ".vibes-entry-points")
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.ran(), ["full"])


class KeptCopyTest(unittest.TestCase):
    """With "# Gate: copy keep", the gate keeps its copy between commits,
    brought up to what's staged, so what the checks built stays warm."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    logged = CopyTest.logged

    # Logs the copy's folder, whether its ignored build output was already
    # there, and the staged build script it sees.
    CHECK = (
        "#!/bin/sh\n# Guides: languages/SH\n# Gate: copy keep\n"
        'echo "$(pwd -P)" >> "${COPY_LOG}"\n'
        'if [ -e out/built ]; then echo warm >> "${COPY_LOG}"; '
        'else echo cold >> "${COPY_LOG}"; fi\n'
        "mkdir -p out && touch out/built\n"
        'cat scripts/build.sh >> "${COPY_LOG}"\n'
    )

    def gate(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [HOOK],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "COPY_LOG": self.log},
        )

    def kept(self) -> list[str]:
        listed = subprocess.run(
            ["git", "-C", self.repo, "worktree", "list", "--porcelain"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        return [
            line.removeprefix("worktree ")
            for line in listed.splitlines()
            if "vibes-gate-keep-" in line and line.startswith("worktree ")
        ]

    def stage_keep_gate(self) -> None:
        self.write(".gitignore", "out/\n")
        self.write("scripts/check", self.CHECK)
        os.chmod(os.path.join(self.repo, "scripts", "check"), 0o755)
        self.git("add", ".gitignore", "scripts/check")

    def test_keeps_the_copy_warm_between_commits(self) -> None:
        self.stage_keep_gate()
        first = self.gate()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.write("scripts/build.sh", "true\nfalse\n")
        self.git("add", "scripts/build.sh")
        second = self.gate()
        self.assertEqual(second.returncode, 0, second.stderr)
        log = self.logged()
        self.assertEqual(log[0], log[4])
        self.assertIn("vibes-gate-keep-", log[0])
        self.assertEqual(log[1:4], ["cold", "true", "true"])
        self.assertEqual(log[5:], ["warm", "true", "false"])
        self.assertEqual(len(self.kept()), 1)
        self.addCleanup(shutil.rmtree, self.kept()[0], True)

    def test_another_gate_s_copy_is_left_alone(self) -> None:
        self.stage_keep_gate()
        self.assertEqual(self.gate().returncode, 0)
        kept = self.kept()[0]
        self.addCleanup(shutil.rmtree, kept, True)
        busy = subprocess.Popen(["sleep", "60"])
        self.addCleanup(busy.wait)
        self.addCleanup(busy.kill)
        self.git("worktree", "lock", "--reason", f"vibes gate {busy.pid}", kept)
        self.write("scripts/build.sh", "true\nfalse\n")
        self.git("add", "scripts/build.sh")
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("vibes-gate-keep-", self.logged()[-4])
        self.assertEqual(self.kept(), [kept])

    def test_without_keep_the_copy_goes(self) -> None:
        result = CopyTest.gate(self, "true")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.kept(), [])


class LeftCopyTest(unittest.TestCase):
    """A gate killed outright, as with SIGKILL, can't remove its copy: the
    next copy-mode gate in the repository removes it, and leaves every
    copy whose gate still runs."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    logged = CopyTest.logged
    gate = CopyTest.gate

    def left_copy(self, reason: str | None, *, days_old: int = 0) -> str:
        """Registers a copy as a gate leaves one, locked with the reason
        given, or unlocked as before 0.10.5, and returns its path."""
        path = tempfile.mkdtemp(prefix="vibes-gate-")
        self.addCleanup(shutil.rmtree, path, True)
        os.rmdir(path)
        lock = ["--lock", "--reason", reason] if reason is not None else []
        self.git("worktree", "add", "--detach", *lock, path, "HEAD")
        if days_old:
            then = time.time() - days_old * 86400
            os.utime(path, (then, then))
        return os.path.realpath(path)

    def registered(self) -> str:
        return subprocess.run(
            ["git", "-C", self.repo, "worktree", "list", "--porcelain"],
            text=True,
            capture_output=True,
            check=True,
        ).stdout

    def dead_pid(self) -> int:
        process = subprocess.Popen(["true"])
        process.wait()
        return process.pid

    def test_the_copy_is_locked_for_its_gate(self) -> None:
        result = self.gate(
            'git -C "${VIBES_GATE_CHECKOUT}" worktree list --porcelain >> "${COPY_LOG}"'
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(
            any(re.fullmatch(r"locked vibes gate \d+", line) for line in self.logged()),
            self.logged(),
        )
        self.assertNotIn("vibes-gate-", self.registered())

    def test_a_dead_gates_copy_goes(self) -> None:
        path = self.left_copy(f"vibes gate {self.dead_pid()}")
        result = self.gate("true")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(path, self.registered())
        self.assertFalse(os.path.exists(path))

    def test_a_dead_gates_copy_already_deleted_is_unregistered(self) -> None:
        path = self.left_copy(f"vibes gate {self.dead_pid()}")
        shutil.rmtree(path)
        result = self.gate("true")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(path, self.registered())

    def test_a_running_gates_copy_stays(self) -> None:
        with subprocess.Popen(["sleep", "60"]) as running:
            try:
                path = self.left_copy(f"vibes gate {running.pid}")
                result = self.gate("true")
            finally:
                running.kill()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(path, self.registered())
        self.assertTrue(os.path.isdir(path))

    def test_an_unlocked_copy_goes_once_a_day_old(self) -> None:
        # One an earlier vibes left has no lock to say whose it is; its
        # gate may still run in a session not yet restarted.
        old = self.left_copy(None, days_old=2)
        new = self.left_copy(None)
        result = self.gate("true")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(old, self.registered())
        self.assertFalse(os.path.exists(old))
        self.assertIn(new, self.registered())

    def test_other_worktrees_stay(self) -> None:
        path = tempfile.mkdtemp(prefix="vibes-gate-")
        self.addCleanup(shutil.rmtree, path, True)
        os.rmdir(path)
        self.git(
            "worktree", "add", "--detach", "--lock", "--reason", "mine", path, "HEAD"
        )
        other = os.path.join(self.repo, ".git", "elsewhere")
        self.git("worktree", "add", "--detach", other, "HEAD")
        os.utime(other, (time.time() - 3 * 86400,) * 2)
        result = self.gate("true")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(os.path.realpath(path), self.registered())
        self.assertIn(os.path.realpath(other), self.registered())


class FullOutputTest(unittest.TestCase):
    """A failed scripts/check shows its last lines, and keeps all of them in
    .vibes/commit-gate/check.log."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        self.git("init", "-q", "-b", "main")
        self.write(
            "scripts/check",
            "#!/bin/sh\n# Guides: languages/SH\n"
            'i=1; while [ "$i" -le 100 ]; do echo "line $i"; i=$((i + 1)); done\n'
            "exit 1\n",
        )
        os.chmod(os.path.join(self.repo, "scripts", "check"), 0o755)
        self.git("add", ".")

    git = DocsOnlyTest.git
    write = DocsOnlyTest.write

    def test_keeps_the_whole_output(self) -> None:
        result = subprocess.run(
            [HOOK], cwd=self.repo, capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn(".vibes/commit-gate/check.log", result.stderr)
        self.assertIn("line 100", result.stderr)
        self.assertNotIn("line 40\n", result.stderr)
        with open(
            os.path.join(self.repo, ".vibes", "commit-gate", "check.log"),
            encoding="utf-8",
        ) as stream:
            kept = stream.read().splitlines()
        self.assertEqual(kept, [f"line {i}" for i in range(1, 101)])
        status = subprocess.run(
            ["git", "-C", self.repo, "status", "--porcelain", "--", ".vibes"],
            text=True,
            capture_output=True,
            check=True,
        ).stdout
        self.assertEqual(status, "")


# A failed check's line, as the commit-gate skill's check function prints
# it, then a long wait, logging the waiting process.
FAIL_THEN_WAIT = (
    "echo '[2026-12-13 10:00:00] ==> lint failed (0 s):'\n"
    "echo 'bad style in src/main.sh'\n"
    'sleep 60 & echo $! >> "${COPY_LOG}"; wait\n'
    "exit 1\n"
)


class FailFastTest(unittest.TestCase):
    """A scripts/check with a "# Gate: fail-fast" line is stopped at its
    first failed check, and the commit blocked then."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    logged = CopyTest.logged
    worktrees = CopyTest.worktrees

    def gate(self, gate_line: str, during: str) -> subprocess.CompletedProcess:
        self.write(
            "scripts/check",
            "#!/bin/sh\n# Guides: languages/SH\n" + gate_line + during,
        )
        self.git("add", "scripts/check")
        return subprocess.run(
            [HOOK],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            # A beat a second, so a removed heartbeat comes back in time.
            env={**os.environ, "COPY_LOG": self.log, "VIBES_GATE_BEAT_SECONDS": "1"},
        )

    def test_stops_at_the_first_failed_check(self) -> None:
        for gate_line in ("# Gate: fail-fast\n", "# Gate: copy fail-fast\n"):
            with self.subTest(gate_line=gate_line):
                started = time.monotonic()
                result = self.gate(gate_line, FAIL_THEN_WAIT)
                self.assertLess(time.monotonic() - started, 30)
                self.assertEqual(result.returncode, 1)
                self.assertIn("bad style in src/main.sh", result.stderr)
                self.assertIn("stopped at its first failed check", result.stderr)
                self.assertTrue(stops(int(self.logged()[-1])))
                self.assertEqual(len(self.worktrees()), 1)

    def test_a_check_stopped_for_a_failure_is_refused_whatever_it_exits_with(
        self,
    ) -> None:
        result = self.gate(
            "# Gate: fail-fast\n",
            "trap 'exit 0' TERM\n" + FAIL_THEN_WAIT.replace("exit 1", "exit 0"),
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("stopped at its first failed check", result.stderr)

    def test_without_the_line_every_check_runs(self) -> None:
        result = self.gate(
            "",
            "echo '==> lint failed (0 s):'\nsleep 3\n"
            'echo finished >> "${COPY_LOG}"\nexit 1\n',
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.logged(), ["finished"])
        self.assertNotIn("stopped at its first failed check", result.stderr)

    def test_a_passing_check_passes(self) -> None:
        result = self.gate("# Gate: fail-fast\n", "echo '[t] ok: lint (0 s)'\n")
        self.assertEqual(result.returncode, 0, result.stderr)


class HeartbeatTest(unittest.TestCase):
    """While scripts/check runs, the gate touches a heartbeat in the
    checkout, so a watch on the checkout sees the commit is going."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    logged = CopyTest.logged
    gate = FailFastTest.gate

    WAIT_FOR_BEAT = (
        'beat="${VIBES_GATE_CHECKOUT:-${PWD}}/.vibes/commit-gate/heartbeat"\n'
        "tries=0\n"
        'while [ ! -e "${beat}" ] && [ "${tries}" -lt 100 ]; do\n'
        "  sleep 0.1; tries=$((tries + 1))\n"
        "done\n"
        '[ -e "${beat}" ] && echo beat >> "${COPY_LOG}"\n'
        "true\n"
    )

    def test_beats_while_the_check_runs(self) -> None:
        for gate_line in ("", "# Gate: copy\n"):
            with self.subTest(gate_line=gate_line):
                shutil.rmtree(os.path.join(self.repo, ".vibes"), ignore_errors=True)
                result = self.gate(gate_line, self.WAIT_FOR_BEAT)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.logged()[-1], "beat")


BREACH = """Rule: no file is named breach.txt
Fails with: ==> no breach failed (
diff --git a/breach.txt b/breach.txt
new file mode 100644
index 0000000..1111111
--- /dev/null
+++ b/breach.txt
@@ -0,0 +1 @@
+x
"""


class ProvingRulesTest(unittest.TestCase):
    """The live file and the heartbeat last while bin/rules-bite proves
    the boundary rules after the checks, so a watch doesn't take the gate
    for ended."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    logged = CopyTest.logged
    gate = FailFastTest.gate

    # Run by the breach's proof only: records whether the live file is
    # there, and whether the heartbeat comes back once removed.
    WHILE_PROVING = (
        "if [ -e breach.txt ]; then\n"
        '  folder="${VIBES_GATE_CHECKOUT}/.vibes/commit-gate"\n'
        '  [ -s "${folder}/live" ] && echo live >> "${COPY_LOG}"\n'
        '  rm -f "${folder}/heartbeat"\n'
        "  tries=0\n"
        '  while [ ! -e "${folder}/heartbeat" ] && [ "${tries}" -lt 100 ]; do\n'
        "    sleep 0.1; tries=$((tries + 1))\n"
        "  done\n"
        '  [ -e "${folder}/heartbeat" ] && echo beat >> "${COPY_LOG}"\n'
        "  echo '==> no breach failed (0 s):'\n"
        "  exit 1\n"
        "fi\n"
    )

    def test_live_and_beating_while_proving(self) -> None:
        for gate_line in ("", "# Gate: copy\n"):
            with self.subTest(gate_line=gate_line):
                if os.path.exists(self.log):
                    os.remove(self.log)
                self.write("scripts/breaches/no-breach.patch", BREACH)
                self.git("add", "scripts/breaches")
                result = self.gate(gate_line, self.WHILE_PROVING)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.logged(), ["live", "beat"])
                self.assertFalse(
                    os.path.exists(
                        os.path.join(self.repo, ".vibes", "commit-gate", "live")
                    )
                )


class BreachesBesideChecksTest(unittest.TestCase):
    """bin/rules-bite proves the breaches beside the checks, not after
    them, and stops when the checks fail."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    logged = CopyTest.logged
    gate = FailFastTest.gate

    def worktrees(self) -> int:
        return len(
            subprocess.run(
                ["git", "-C", self.repo, "worktree", "list"],
                text=True,
                capture_output=True,
                check=True,
            ).stdout.splitlines()
        )

    def test_the_proof_runs_while_the_checks_do(self) -> None:
        # The checks wait for the breach's proof to start, which they'd
        # never see if it ran after them.
        during = (
            "if [ -e breach.txt ]; then\n"
            '  touch "${COPY_LOG}.proving"\n'
            "  echo '==> no breach failed (0 s):'\n"
            "  exit 1\n"
            "fi\n"
            "tries=0\n"
            'while [ ! -e "${COPY_LOG}.proving" ] && [ "${tries}" -lt 150 ]; do\n'
            "  sleep 0.1; tries=$((tries + 1))\n"
            "done\n"
            '[ -e "${COPY_LOG}.proving" ] && echo beside >> "${COPY_LOG}"\n'
        )
        for gate_line in ("", "# Gate: copy\n"):
            with self.subTest(gate_line=gate_line):
                for path in (self.log, self.log + ".proving"):
                    if os.path.exists(path):
                        os.remove(path)
                self.write("scripts/breaches/no-breach.patch", BREACH)
                self.git("add", "scripts/breaches")
                result = self.gate(gate_line, during)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.logged(), ["beside"])

    def test_failed_checks_stop_the_proof(self) -> None:
        during = (
            "if [ -e breach.txt ]; then sleep 60; exit 1; fi\n"
            "sleep 2\n"
            "echo '==> lint failed (2 s):'\n"
            "exit 1\n"
        )
        for gate_line in ("", "# Gate: copy\n"):
            with self.subTest(gate_line=gate_line):
                self.write("scripts/breaches/no-breach.patch", BREACH)
                self.git("add", "scripts/breaches")
                started = time.monotonic()
                result = self.gate(gate_line, during)
                self.assertEqual(result.returncode, 1)
                self.assertLess(time.monotonic() - started, 30)
                self.assertNotIn("boundary rule", result.stderr)
                self.assertEqual(self.worktrees(), 1)


LIBRARY = os.path.join(ROOT, "hooks", "lib", "commit_gate.sh")


def library(script: str, cwd: str, *args: str) -> str:
    """Runs a bash script with the gate's library sourced, in cwd, and
    returns what it printed."""
    return subprocess.run(
        ["bash", "-c", f'source "{LIBRARY}"; {script}', "bash", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


class HeartbeatLimitTest(unittest.TestCase):
    """The heartbeat beats for twice the slowest run in runs.log, from 30
    minutes to 4 hours, so a stuck check goes quiet and its watch speaks."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        os.makedirs(os.path.join(self.repo, ".vibes", "commit-gate"))

    def seconds(self, *runs: int) -> int:
        if runs:
            with open(
                os.path.join(self.repo, ".vibes", "commit-gate", "runs.log"),
                "w",
                encoding="utf-8",
            ) as stream:
                for run in runs:
                    stream.write(f"2026-12-14 10:00 vibe/a copy full {run}s passed\n")
        return int(library("gate::heartbeat_seconds", self.repo))

    def test_twice_the_slowest_run(self) -> None:
        self.assertEqual(self.seconds(600, 1412, 900), 2824)

    def test_at_least_half_an_hour(self) -> None:
        self.assertEqual(self.seconds(), 1800)
        self.assertEqual(self.seconds(60), 1800)

    def test_at_most_four_hours(self) -> None:
        self.assertEqual(self.seconds(20000), 14400)

    def beats(self, seconds: int) -> bool:
        """Whether a heartbeat that beats for the seconds given touches it
        in its first 5 seconds."""
        library(
            'gate::beat "$1" & sleep 5; kill $! 2>/dev/null || true',
            self.repo,
            str(seconds),
        )
        return os.path.exists(
            os.path.join(self.repo, ".vibes", "commit-gate", "heartbeat")
        )

    def test_beats_within_its_time(self) -> None:
        self.assertTrue(self.beats(100))

    def test_beats_every_half_minute_unless_told(self) -> None:
        self.assertEqual(library('echo "${GATE_BEAT_SECONDS}"', self.repo), "30\n")

    def test_stops_beating_after_it(self) -> None:
        self.assertFalse(self.beats(0))


class ScanOutputTest(unittest.TestCase):
    """Fail-fast reads only the output added since its last look, and only
    whole lines."""

    def setUp(self) -> None:
        self.dir = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.path = os.path.join(self.dir, "output")
        self.text = b""

    def scan(self, text: str) -> list[int]:
        """Adds text to the output and scans what's new since the last
        scan, returning where it got to, then where each failed check's
        line it found starts."""
        self.text += text.encode()
        with open(self.path, "wb") as stream:
            stream.write(self.text)
        scanned, *found = library(
            'gate::scan_output "$1" "$2" "$3"',
            self.dir,
            self.path,
            str(getattr(self, "scanned", 0)),
            str(len(self.text)),
        ).split()
        self.scanned = int(scanned)
        return [self.scanned, *map(int, found)]

    def add(self, text: str) -> tuple[int, int]:
        """As scan, returning whether it found a failure and where it got
        to."""
        scanned, *found = self.scan(text)
        return int(bool(found)), scanned

    def test_finds_a_failed_checks_line(self) -> None:
        for line in (
            "[2026-12-14 10:00:00] ==> lint failed (3 s):\n",
            "==> c++ format failed (3 s):\n",
        ):
            with self.subTest(line=line):
                self.scanned = 0
                self.text = b""
                self.assertEqual(self.add("[t] ok: types (1 s)\n" + line)[0], 1)

    def test_other_lines_are_not_failures(self) -> None:
        for line in (
            "[t] ok: lint (3 s)\n",
            "  the test said: ==> lint failed (3 s):\n",
            "==> duplication failed: it ended with status 1\n",
        ):
            with self.subTest(line=line):
                self.scanned = 0
                self.text = b""
                self.assertEqual(self.add(line)[0], 0)

    def test_reads_on_from_where_it_got_to(self) -> None:
        self.assertEqual(self.add("[t] ok: types (1 s)\n"), (0, 20))
        self.assertEqual(self.add("[t] ==> lint failed (3 s):\n")[0], 1)

    def test_a_line_still_being_written_is_read_again_once_whole(self) -> None:
        self.assertEqual(self.add("[t] ok: a (1 s)\n==> lint fai"), (0, 16))
        self.assertEqual(self.add("led (3 s):\n"), (1, 39))

    def test_counts_bytes_not_characters(self) -> None:
        self.assertEqual(self.add("caf\u00e9\n"), (0, 6))

    def test_says_where_each_failed_checks_line_starts(self) -> None:
        self.assertEqual(
            self.scan("ok\n==> a failed (1 s):\nwhy\n==> b failed (2 s):\n"),
            [47, 3, 27],
        )
        self.assertEqual(self.scan("more\n==> c failed (3 s):\n"), [72, 52])


class KeptLogsTest(unittest.TestCase):
    """check.log keeps the last run's output, and check.log.1 to .5 the
    five runs before it."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    gate = FailFastTest.gate

    def test_keeps_the_five_runs_before_the_last(self) -> None:
        count = os.path.join(self.repo, ".git", "count")
        for _ in range(7):
            self.gate(
                "",
                f'n=$(($(cat "{count}" 2>/dev/null || echo 0) + 1))\n'
                f'echo "$n" > "{count}"; echo "run $n"; exit 1\n',
            )
        folder = os.path.join(self.repo, ".vibes", "commit-gate")
        kept = {}
        for name in sorted(os.listdir(folder)):
            if name.startswith("check.log"):
                with open(os.path.join(folder, name), encoding="utf-8") as stream:
                    kept[name] = stream.read()
        self.assertEqual(
            kept,
            {
                "check.log": "run 7\n",
                "check.log.1": "run 6\n",
                "check.log.2": "run 5\n",
                "check.log.3": "run 4\n",
                "check.log.4": "run 3\n",
                "check.log.5": "run 2\n",
            },
        )


class RefusedLogsTest(unittest.TestCase):
    """Each refused run's output is kept in refused/, apart from the
    rotating logs, the newest 20 of them."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    gate = FailFastTest.gate

    def refused(self) -> list[str]:
        folder = os.path.join(self.repo, ".vibes", "commit-gate", "refused")
        if not os.path.isdir(folder):
            return []
        texts = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name), encoding="utf-8") as stream:
                texts.append(stream.read())
        return texts

    def test_keeps_each_refused_run_and_not_a_passed_one(self) -> None:
        count = os.path.join(self.repo, ".git", "count")
        for result in ("exit 1", "exit 1", "exit 0", "exit 1"):
            self.gate(
                "",
                f'n=$(($(cat "{count}" 2>/dev/null || echo 0) + 1))\n'
                f'echo "$n" > "{count}"; echo "run $n"; {result}\n',
            )
        self.assertEqual(self.refused(), ["run 1\n", "run 2\n", "run 4\n"])

    def test_keeps_the_newest_twenty(self) -> None:
        folder = os.path.join(self.repo, ".vibes", "commit-gate", "refused")
        os.makedirs(folder)
        # As the gate would have left it, so the folder isn't a change.
        with open(
            os.path.join(self.repo, ".vibes", ".gitignore"), "w", encoding="utf-8"
        ) as stream:
            stream.write("*\n")
        for i in range(20):
            with open(
                os.path.join(folder, f"20000101-0000{i:02d}-old.log"),
                "w",
                encoding="utf-8",
            ) as stream:
                stream.write(f"old {i}\n")
        self.gate("", 'echo "new run"; exit 1\n')
        texts = self.refused()
        self.assertEqual(len(texts), 20)
        self.assertNotIn("old 0\n", texts)
        self.assertEqual(texts[0], "old 1\n")
        self.assertEqual(texts[-1], "new run\n")


class FailedChecksShownTest(unittest.TestCase):
    """A failed run shows the first and last lines of each failed check's
    output, rather than only the run's last lines."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    gate = FailFastTest.gate

    def test_shows_the_ends_of_each_failed_check(self) -> None:
        result = self.gate(
            "",
            "echo 'early noise'\n"
            "echo '[2026-12-13 10:00:00] ==> format failed (3 s):'\n"
            'i=1; while [ "$i" -le 400 ]; do echo "diff $i"; i=$((i + 1)); done\n'
            "echo '[2026-12-13 10:00:04] ok: types (1 s)'\n"
            "echo '==> duplication failed: it ended with status 1'\n"
            "echo 'copied block in src/a.sh'\n"
            "echo 'Failed: format duplication'\n"
            "exit 1\n",
        )
        self.assertEqual(result.returncode, 1)
        shown = result.stderr.splitlines()
        self.assertNotIn("early noise", shown)
        self.assertIn("[2026-12-13 10:00:00] ==> format failed (3 s):", shown)
        self.assertIn("diff 1", shown)
        self.assertIn("diff 149", shown)
        self.assertNotIn("diff 150", shown)
        self.assertNotIn("diff 351", shown)
        self.assertIn("diff 352", shown)
        self.assertIn("[2026-12-13 10:00:04] ok: types (1 s)", shown)
        self.assertIn(
            "... 202 lines left out; all are in .vibes/commit-gate/check.log",
            shown,
        )
        self.assertIn("copied block in src/a.sh", shown)
        self.assertIn("Failed: format duplication", shown)


class RunsLogTest(unittest.TestCase):
    """Each run of scripts/check adds a line to .vibes/commit-gate/runs.log:
    when it ended, the branch, where and how it checked, its seconds and its
    result."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        self.git("init", "-q", "-b", "main")

    git = DocsOnlyTest.git
    write = DocsOnlyTest.write

    def gate(self, check: str, *paths: str) -> list[str]:
        """Stages a scripts/check of `check` and the paths, runs the gate, and
        returns the log's lines."""
        self.write("scripts/check", "#!/bin/sh\n# Guides: languages/SH\n" + check)
        os.chmod(os.path.join(self.repo, "scripts", "check"), 0o755)
        for path in paths:
            self.write(path, "text\n")
        self.git("add", "scripts/check", *paths)
        subprocess.run([HOOK], cwd=self.repo, capture_output=True, check=False)
        path = os.path.join(self.repo, ".vibes", "commit-gate", "runs.log")
        with open(path, encoding="utf-8") as stream:
            return stream.read().splitlines()

    def test_a_pass_in_the_checkout(self) -> None:
        (line,) = self.gate("true\n")
        self.assertRegex(
            line, r"^\d{4}-\d\d-\d\d \d\d:\d\d main checkout full \d+s passed$"
        )

    def test_a_failure_in_a_copy(self) -> None:
        (line,) = self.gate("# Gate: copy\nfalse\n")
        self.assertRegex(line, r" main copy full \d+s blocked$")

    def test_documents_only_run_static(self) -> None:
        (line,) = self.gate("true\n", "README.md")
        self.assertRegex(line, r" main checkout full \d+s passed$")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "Add the checks",
        )
        lines = self.gate("true\n", "docs/guide.md")
        self.assertEqual(len(lines), 2)
        self.assertRegex(lines[1], r" main checkout static \d+s passed$")

    def test_keeps_only_the_latest_lines(self) -> None:
        path = os.path.join(self.repo, ".vibes", "commit-gate", "runs.log")
        self.write(".vibes/.gitignore", "*\n")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as stream:
            stream.writelines(f"old {i}\n" for i in range(600))
        lines = self.gate("true\n")
        self.assertEqual(len(lines), 500)
        self.assertEqual(lines[0], "old 101")
        self.assertRegex(lines[-1], r" passed$")

    def test_a_commit_passed_before_adds_no_line(self) -> None:
        self.gate("true\n")
        subprocess.run([HOOK], cwd=self.repo, capture_output=True, check=False)
        path = os.path.join(self.repo, ".vibes", "commit-gate", "runs.log")
        with open(path, encoding="utf-8") as stream:
            self.assertEqual(len(stream.read().splitlines()), 1)


# Git config in the environment as a user with signing on might have it,
# with another entry that must be kept.
SIGNING_ON = {
    "GIT_CONFIG_COUNT": "2",
    "GIT_CONFIG_KEY_0": "commit.gpgsign",
    "GIT_CONFIG_VALUE_0": "true",
    "GIT_CONFIG_KEY_1": "user.name",
    "GIT_CONFIG_VALUE_1": "kept",
}
# Records what git in scripts/check would sign with, and the kept entry.
RECORD_SIGNING = (
    "for key in commit.gpgsign tag.gpgsign; do\n"
    '  git config --type=bool --get "${key}" >> "${COPY_LOG}"\n'
    "done\n"
    'git config --get user.name >> "${COPY_LOG}"\n'
)


class SigningTest(unittest.TestCase):
    """The checks the gate runs commit unsigned, whatever the user's git
    config says, as their throwaway commits fail to sign when many sign at
    once."""

    setUp = CopyTest.setUp
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    logged = CopyTest.logged

    def gate(self, *lines: str) -> subprocess.CompletedProcess:
        self.write(
            "scripts/check",
            "#!/bin/sh\n# Guides: languages/SH\n" + "".join(lines) + RECORD_SIGNING,
        )
        self.git("add", "scripts/check")
        return subprocess.run(
            [HOOK],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, **SIGNING_ON, "COPY_LOG": self.log},
        )

    def test_in_the_checkout(self) -> None:
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.logged(), ["false", "false", "kept"])

    def test_in_a_copy(self) -> None:
        result = self.gate("# Gate: copy\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.logged(), ["false", "false", "kept"])


class PassedBeforeTest(unittest.TestCase):
    """A retry of the very commit the gate just passed, as after a refused
    message, isn't checked again; anything else is."""

    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.runs = os.path.join(self.repo, ".git", "check-runs")
        self.git("init", "-q", "-b", "main")
        self.write("scripts/build.sh", "true\n")
        self.write(
            "scripts/check",
            f"#!/bin/sh\n# Guides: languages/SH\necho run >> {self.runs}\n",
        )
        os.chmod(os.path.join(self.repo, "scripts", "check"), 0o755)
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "Add the checks",
        )
        self.write("scripts/build.sh", "true\ntrue\n")
        self.git("add", "scripts/build.sh")

    def tearDown(self) -> None:
        shutil.rmtree(self.repo)

    git = DocsOnlyTest.git
    write = DocsOnlyTest.write

    def gate(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [HOOK], cwd=self.repo, capture_output=True, text=True, check=False
        )

    def runs_of_check(self) -> int:
        if not os.path.exists(self.runs):
            return 0
        with open(self.runs, encoding="utf-8") as stream:
            return len(stream.readlines())

    def test_the_same_commit_again_skips_the_checks(self) -> None:
        self.assertEqual(self.gate().returncode, 0)
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("passed the gate already", result.stderr)
        self.assertEqual(self.runs_of_check(), 1)

    def test_a_change_to_what_is_staged_is_checked(self) -> None:
        self.assertEqual(self.gate().returncode, 0)
        self.write("scripts/build.sh", "true\nfalse\n")
        self.git("add", "scripts/build.sh")
        self.assertEqual(self.gate().returncode, 0)
        self.assertEqual(self.runs_of_check(), 2)

    def test_a_commit_on_another_parent_is_checked(self) -> None:
        self.assertEqual(self.gate().returncode, 0)
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--no-verify",
            "-m",
            "Build twice",
        )
        self.write("scripts/other.sh", "true\n")
        self.git("add", "scripts/other.sh")
        self.assertEqual(self.gate().returncode, 0)
        self.assertEqual(self.runs_of_check(), 2)

    def test_a_failure_is_never_remembered(self) -> None:
        self.write(
            "scripts/check",
            f"#!/bin/sh\n# Guides: languages/SH\necho run >> {self.runs}\nexit 1\n",
        )
        self.git("add", "scripts/check")
        self.assertEqual(self.gate().returncode, 1)
        self.assertEqual(self.gate().returncode, 1)
        self.assertEqual(self.runs_of_check(), 2)

    def test_a_static_pass_is_not_a_full_pass(self) -> None:
        self.git("reset", "-q", "--hard")
        self.write("docs.md", "notes\n")
        self.git("add", "docs.md")
        self.assertEqual(self.gate().returncode, 0)
        with open(
            os.path.join(self.repo, ".git", "vibes-gate-passed"), encoding="utf-8"
        ) as stream:
            self.assertTrue(stream.read().strip().endswith(" static"))


REPO_VARS = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_NAMESPACE",
)

# Records what git gave it, then does what a project's tests that make a
# throwaway repository do: init, add, commit, branch, and set two options.
ENV_CHECK = """#!/usr/bin/env bash
#
# Guides: languages/BASH
set -euo pipefail
{
  pwd -P
  env | sort
  printf 'top=%s\\n' "$(git rev-parse --show-toplevel)"
  printf 'staged=%s\\n' "$(git diff --cached --name-only | tr '\\n' ' ')"
} >"${CHECK_OUT}"
if [[ -n "${CHECK_ADD:-}" ]]; then
  git add a.sh 2>"${CHECK_OUT}.add" || printf 'failed\\n' >>"${CHECK_OUT}.add"
fi
scratch="$(mktemp -d)"
(
  cd "${scratch}"
  git init -q
  echo x >inner.txt
  git add inner.txt
  git commit -q -m inner
  git branch inner-branch
  git config core.bare true
  git config core.hooksPath .husky
)
rm -rf "${scratch}"
"""


def clean_env() -> dict[str, str]:
    """The environment without the variables that point git at a
    repository, so a test can't act on the repository running it."""
    env = {k: v for k, v in os.environ.items() if k not in REPO_VARS}
    env.update(
        GIT_AUTHOR_NAME="t",
        GIT_AUTHOR_EMAIL="t@example.com",
        GIT_COMMITTER_NAME="t",
        GIT_COMMITTER_EMAIL="t@example.com",
    )
    return env


class NothingStagedTest(unittest.TestCase):
    """git runs the hook before it finds there's nothing to commit, so
    with nothing staged the gate checks nothing; an amend or a merge,
    which commit what's already there, are still checked."""

    setUp = PassedBeforeTest.setUp
    tearDown = PassedBeforeTest.tearDown
    git = DocsOnlyTest.git
    write = DocsOnlyTest.write
    gate = PassedBeforeTest.gate
    runs_of_check = PassedBeforeTest.runs_of_check

    def commit(self, *args: str) -> None:
        """Commits as git does, running the gate as its pre-commit hook."""
        hooks = os.path.join(self.repo, ".git", "gate-hooks")
        if not os.path.exists(hooks):
            os.makedirs(hooks)
            os.symlink(HOOK, os.path.join(hooks, "pre-commit"))
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "-c",
            f"core.hooksPath={hooks}",
            "commit",
            "-q",
            *args,
        )

    def test_nothing_staged_checks_nothing(self) -> None:
        self.git("reset", "-q", "--hard")
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("nothing is staged", result.stderr)
        self.assertEqual(self.runs_of_check(), 0)

    def test_an_amend_with_nothing_staged_is_checked(self) -> None:
        self.git("reset", "-q", "--hard")
        self.commit("--amend", "--no-edit")
        self.assertEqual(self.runs_of_check(), 1)

    def test_a_merge_that_changes_nothing_is_checked(self) -> None:
        self.git("reset", "-q", "--hard")
        self.git("checkout", "-q", "-b", "other")
        self.commit("--no-verify", "--allow-empty", "-m", "Other")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "-s", "ours", "--no-ff", "--no-commit", "other")
        self.assertEqual(self.gate().returncode, 0)
        self.assertEqual(self.runs_of_check(), 1)


class RepositoryVariablesTest(unittest.TestCase):
    """The checks run without git's repository variables, so a test of a
    project's that makes a throwaway repository can't change the real one."""

    def setUp(self) -> None:
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.out = os.path.join(self.tmp, "out")
        self.env = {**clean_env(), "CHECK_OUT": self.out}

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp)

    def git(self, cwd: str, *args: str) -> str:
        return subprocess.run(
            ["git", "-C", cwd, *args],
            check=True,
            capture_output=True,
            text=True,
            env=self.env,
        ).stdout

    def write(self, root: str, path: str, text: str) -> None:
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as stream:
            stream.write(text)

    def make_checkouts(self) -> dict[str, str]:
        """A main checkout and a linked worktree, with the gate installed."""
        main = os.path.join(self.tmp, "main")
        os.mkdir(main)
        self.git(main, "init", "-q", "-b", "main")
        os.mkdir(os.path.join(main, "scripts"))
        self.write(main, "scripts/check", ENV_CHECK)
        os.chmod(os.path.join(main, "scripts", "check"), 0o755)
        self.write(main, "a.sh", "true\n")
        self.git(main, "add", ".")
        self.git(main, "commit", "-q", "--no-verify", "-m", "Add the checks")
        hook = os.path.join(main, ".git", "hooks", "pre-commit")
        self.write(main, ".git/hooks/pre-commit", f'#!/bin/sh\nexec "{HOOK}" "$@"\n')
        os.chmod(hook, 0o755)
        work = os.path.join(self.tmp, "work")
        self.git(main, "worktree", "add", "-q", "-b", "other", work)
        return {"main checkout": main, "linked worktree": work}

    def real_state(self, root: str) -> dict[str, str]:
        """What a throwaway repository must not change, apart from the
        commit being made: config, the other branches' tips and the other
        worktrees' HEADs."""
        common = self.git(
            root, "rev-parse", "--path-format=absolute", "--git-common-dir"
        ).strip()
        with open(os.path.join(common, "config"), encoding="utf-8") as stream:
            config = stream.read()
        mine = self.git(root, "symbolic-ref", "HEAD").strip()
        refs = [
            line
            for line in self.git(
                root, "for-each-ref", "--format=%(refname) %(objectname)"
            ).splitlines()
            if not line.startswith(mine + " ")
        ]
        others = [
            block
            for block in self.git(root, "worktree", "list", "--porcelain").split("\n\n")
            if f"worktree {root}\n" not in block + "\n"
        ]
        return {
            "config": config,
            "refs": "\n".join(refs),
            "worktrees": "\n".join(others),
        }

    def commit(self, root: str, kind: str) -> subprocess.CompletedProcess:
        """Changes a file and commits it the way `kind` says: `plain` stages
        it first, `docs` is a commit of a document only. Output files of an
        earlier commit are removed first."""
        for path in (self.out, self.out + ".add"):
            if os.path.exists(path):
                os.remove(path)
        name = "docs.md" if kind == "docs" else "a.sh"
        self.write(root, name, f"true\n# {kind}\n")
        if kind in ("plain", "docs"):
            self.git(root, "add", name)
        args = {
            "plain": [],
            "docs": [],
            "all": ["-a"],
            "path": ["a.sh"],
            "include": ["-i", "a.sh"],
        }[kind]
        return subprocess.run(
            ["git", "-C", root, "commit", "-q", "-m", f"Change a {kind}", *args],
            capture_output=True,
            text=True,
            env=self.env,
            check=False,
        )

    def recorded(self) -> list[str]:
        with open(self.out, encoding="utf-8") as stream:
            return stream.read().splitlines()

    # Covers: gate-git-env R1, R2, R6
    def test_a_plain_commit_runs_the_checks_without_repository_variables(self) -> None:
        self.env["GIT_CONFIG_PARAMETERS"] = "'core.abbrev=9'"
        for name, root in self.make_checkouts().items():
            with self.subTest(name):
                result = self.commit(root, "plain")
                self.assertEqual(result.returncode, 0, result.stderr)
                lines = self.recorded()
                self.assertEqual(lines[0], root)
                names = {line.split("=", 1)[0] for line in lines}
                self.assertFalse(names & set(REPO_VARS), names)
                self.assertIn("GIT_AUTHOR_NAME=t", lines)
                self.assertIn("GIT_PREFIX=", lines)
                self.assertIn("GIT_CONFIG_PARAMETERS='core.abbrev=9'", lines)
                self.assertIn(f"top={root}", lines)
                self.assertIn("staged=a.sh ", lines)
                self.assertIn(
                    "Change a plain", self.git(root, "log", "-1", "--format=%s")
                )

    # Covers: gate-git-env R4, R5
    def test_a_throwaway_repository_leaves_the_real_one_alone(self) -> None:
        for name, root in self.make_checkouts().items():
            for kind in ("plain", "all", "path", "include"):
                with self.subTest(name, kind=kind):
                    before = self.real_state(root)
                    count = int(self.git(root, "rev-list", "--count", "HEAD"))
                    result = self.commit(root, kind)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertTrue(self.recorded(), "scripts/check did not run")
                    self.assertEqual(self.real_state(root), before)
                    self.assertEqual(
                        int(self.git(root, "rev-list", "--count", "HEAD")), count + 1
                    )
                    self.assertEqual(
                        self.git(root, "show", "--format=", "--name-only", "HEAD"),
                        "a.sh\n",
                    )

    # Covers: gate-git-env R7
    def test_a_commit_of_all_or_a_path_reads_the_normal_index(self) -> None:
        self.env["CHECK_ADD"] = "1"
        for name, root in self.make_checkouts().items():
            for kind in ("all", "path", "include"):
                with self.subTest(name, kind=kind):
                    result = self.commit(root, kind)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    lines = self.recorded()
                    self.assertIn("staged=", lines)
                    with open(self.out + ".add", encoding="utf-8") as stream:
                        added = stream.read()
                    self.assertIn("index.lock", added)
                    self.assertIn("failed", added)

    # Covers: gate-git-env R1
    def test_a_commit_of_documents_runs_the_checks_without_the_variables(self) -> None:
        for name, root in self.make_checkouts().items():
            with self.subTest(name):
                result = self.commit(root, "docs")
                self.assertEqual(result.returncode, 0, result.stderr)
                names = {line.split("=", 1)[0] for line in self.recorded()}
                self.assertFalse(names & set(REPO_VARS), names)

    def commit_through_git_dir(self, tree: str, gitdir: str) -> list[str]:
        """Commits a.sh in `tree` through a bare repository kept apart from
        it, with the gate installed there, and returns what the check
        recorded."""
        os.makedirs(tree, exist_ok=True)
        subprocess.run(
            ["git", "init", "-q", "--bare", "-b", "main", gitdir],
            check=True,
            capture_output=True,
            env=self.env,
        )
        os.mkdir(os.path.join(tree, "scripts"))
        self.write(
            tree,
            "scripts/check",
            '#!/usr/bin/env bash\n#\n# Guides: languages/BASH\nenv >"${CHECK_OUT}"\n',
        )
        os.chmod(os.path.join(tree, "scripts", "check"), 0o755)
        self.write(tree, "a.sh", "true\n")
        hook = os.path.join(gitdir, "hooks", "pre-commit")
        self.write(gitdir, "hooks/pre-commit", f'#!/bin/sh\nexec "{HOOK}" "$@"\n')
        os.chmod(hook, 0o755)

        def run(*args: str, check: bool = True) -> subprocess.CompletedProcess:
            return subprocess.run(
                ["git", "--git-dir", gitdir, "--work-tree", tree, *args],
                capture_output=True,
                text=True,
                env=self.env,
                check=check,
                cwd=tree,
            )

        run("add", ".")
        run("commit", "-q", "--no-verify", "-m", "Add the checks")
        self.write(tree, "a.sh", "true\n# changed\n")
        run("add", "a.sh")
        result = run("commit", "-q", "-m", "Add", check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        return self.recorded()

    # Covers: gate-git-env R3
    def test_a_repository_used_through_git_dir_keeps_the_variables(self) -> None:
        outer = os.path.join(self.tmp, "outer")
        os.mkdir(outer)
        self.git(outer, "init", "-q")
        trees = {
            "no repository there": os.path.join(self.tmp, "tree"),
            "another repository there": os.path.join(outer, "tree"),
        }
        for name, tree in trees.items():
            with self.subTest(name):
                gitdir = os.path.join(self.tmp, f"separate-{len(name)}.git")
                lines = self.commit_through_git_dir(tree, gitdir)
                self.assertIn(f"GIT_DIR={gitdir}", lines)
                self.assertTrue(
                    any(line.startswith("GIT_INDEX_FILE=") for line in lines)
                )


class OwnCheckTest(unittest.TestCase):
    """vibes' own scripts/check drops the repository variables itself."""

    # Covers: gate-git-env R10
    def test_the_own_check_unsets_every_variable_before_the_tests(self) -> None:
        with open(os.path.join(ROOT, "scripts", "check"), encoding="utf-8") as stream:
            text = stream.read()
        found = re.search(r"^\s*unset ([A-Z_ \\\n]+?)\n\n", text, re.MULTILINE)
        assert found is not None, "scripts/check has no unset of the variables"
        names = found.group(1).replace("\\", " ").split()
        self.assertEqual(sorted(names), sorted(REPO_VARS))
        self.assertLess(found.start(), text.index("check 'fast tests' run_tests"))
        self.assertLess(found.start(), text.index("check 'all tests' run_tests"))

    def test_only_runs_the_check_named(self) -> None:
        result = subprocess.run(
            [os.path.join(ROOT, "scripts", "check"), "--only", "toml lint"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        started = re.findall(r"\] start: (.+)$", result.stdout, re.MULTILINE)
        self.assertEqual(started, ["toml lint"])

    def test_only_a_check_that_isnt_there(self) -> None:
        result = subprocess.run(
            [os.path.join(ROOT, "scripts", "check"), "--only", "no such check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("no check named no such check", result.stderr)
        self.assertNotIn("start:", result.stdout)

    def test_the_tests_commit_without_signing(self) -> None:
        """A user's commit.gpgsign would sign the tests' throwaway commits,
        and gpg fails some when many sign at once. scripts/check and
        scripts/test-one turn it off for the tests' git."""
        repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, repo)
        subprocess.run(["git", "init", "-q", repo], check=True)
        for key in ("commit.gpgsign", "tag.gpgsign"):
            with self.subTest(key=key):
                found = subprocess.run(
                    ["git", "-C", repo, "config", "--type=bool", "--get", key],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(found.stdout.strip(), "false")


if __name__ == "__main__":
    unittest.main()
