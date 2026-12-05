"""The spelling check of a commit message, in git's commit-msg hook.

python3 -I -m unittest discover -s tests/hooks -t tests/hooks
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOOK = os.path.join(ROOT, "hooks", "git_commit_msg")
TYPOS = shutil.which("typos")
GIT = {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}
CONFIG = '[default]\nlocale = "en-us"\n'
# The commands the hook needs, without typos.
TOOLS = ("bash", "git", "python3", "dirname", "realpath", "awk", "cat")


@unittest.skipUnless(TYPOS, "typos isn't installed")
class SpellingTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = os.path.realpath(temporary.name)
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        os.mkdir(os.path.join(self.repo, "scripts"))
        check = os.path.join(self.repo, "scripts", "check")
        with open(check, "w", encoding="utf-8") as handle:
            handle.write("#!/bin/sh\nexit 0\n")
        os.chmod(check, 0o755)
        self.write("_typos.toml", CONFIG)
        self.message = os.path.join(self.repo, ".git", "COMMIT_EDITMSG")

    def write(self, name: str, text: str) -> None:
        with open(os.path.join(self.repo, name), "w", encoding="utf-8") as handle:
            handle.write(text)

    def hook(self, text: str, path: str | None = None) -> subprocess.CompletedProcess:
        with open(self.message, "w", encoding="utf-8") as handle:
            handle.write(text)
        env = {**os.environ, **GIT}
        if path is not None:
            env["PATH"] = path
        return subprocess.run(
            [HOOK, self.message],
            cwd=self.repo,
            text=True,
            capture_output=True,
            env=env,
            check=False,
        )

    def test_refuses_a_misspelled_message(self) -> None:
        result = self.hook("Add a colour picker\n\nUsers asked for it.\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("`colour` should be `color`", result.stderr)

    def test_checks_the_body_too(self) -> None:
        result = self.hook("Add a color picker\n\nUsers asked teh team.\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("`teh` should be `the`", result.stderr)

    def test_lets_a_well_spelled_message_through(self) -> None:
        self.assertEqual(self.hook("Add a color picker\n").returncode, 0)

    def test_skips_comments_and_the_diff_below_the_scissors(self) -> None:
        text = (
            "Add a color picker\n"
            "# Please enter the commit message for your colour changes.\n"
            "# ------------------------ >8 ------------------------\n"
            "diff --git a/b b/b\n"
            "+colour = 1\n"
        )
        self.assertEqual(self.hook(text).returncode, 0)

    def test_reads_the_projects_comment_character(self) -> None:
        subprocess.run(
            ["git", "config", "core.commentChar", ";"], cwd=self.repo, check=True
        )
        result = self.hook("Add a color picker\n; Your colour changes.\n")
        self.assertEqual(result.returncode, 0)
        result = self.hook("Add a color picker\n# A colour heading\n")
        self.assertEqual(result.returncode, 1)

    def test_uses_the_projects_allowed_words(self) -> None:
        self.write(
            "_typos.toml",
            CONFIG + '\n[default.extend-words]\ncolour = "colour"\n',
        )
        self.assertEqual(self.hook("Add a colour picker\n").returncode, 0)

    def test_leaves_a_project_without_the_config_alone(self) -> None:
        os.remove(os.path.join(self.repo, "_typos.toml"))
        self.assertEqual(self.hook("Add a colour picker\n").returncode, 0)

    def test_says_when_typos_is_missing_and_lets_it_through(self) -> None:
        tools = tempfile.TemporaryDirectory()
        self.addCleanup(tools.cleanup)
        for tool in TOOLS:
            found = shutil.which(tool)
            if found is None:
                self.fail(f"{tool} isn't installed")
            os.symlink(found, os.path.join(tools.name, tool))
        result = self.hook("Add a colour picker\n", path=tools.name)
        self.assertEqual(result.returncode, 0)
        self.assertIn("typos isn't installed", result.stderr)


if __name__ == "__main__":
    unittest.main()
