"""bin/docs-only: whether a branch changed only documents since its base.

python3 -I -m unittest discover -s tests/docs_only -t tests/docs_only
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "bin", "docs-only")


class DocsOnlyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        self.git("init", "-q", "-b", "main")
        self.commit({"scripts/build.sh": "echo build\n", "README.md": "Hi\n"})
        self.git("switch", "-q", "-c", "task")

    def git(self, *args: str) -> None:
        subprocess.run(
            ["git", "-C", self.repo, "-c", "commit.gpgsign=false", *args],
            check=True,
            capture_output=True,
        )

    def commit(self, files: dict[str, str]) -> None:
        for path, text in files.items():
            full = os.path.join(self.repo, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as stream:
                stream.write(text)
        self.git("add", "-A")
        self.git(
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "-m",
            "Change",
        )

    def run_it(self, *args: str, cwd: str | None = None) -> tuple[int, str]:
        result = subprocess.run(
            [SCRIPT, *args],
            cwd=cwd or self.repo,
            capture_output=True,
            text=True,
            check=False,
        )
        return result.returncode, result.stdout.strip()

    def test_documents_only(self) -> None:
        self.commit({"docs/guide.md": "Guide\n", "LICENSE": "GPL\n"})
        self.assertEqual(self.run_it("main"), (0, "DOCUMENTS ONLY"))

    def test_a_file_that_is_not_a_document(self) -> None:
        self.commit({"docs/guide.md": "Guide\n", "scripts/test.sh": "true\n"})
        self.assertEqual(
            self.run_it("main"), (1, "NOT ONLY DOCUMENTS: scripts/test.sh")
        )

    def test_test_data_is_not_a_document(self) -> None:
        self.commit({"tests/fixtures/input.md": "Input\n"})
        self.assertEqual(
            self.run_it("main"),
            (1, "NOT ONLY DOCUMENTS: tests/fixtures/input.md"),
        )

    def test_a_deleted_script_is_not_a_document(self) -> None:
        self.git("rm", "-q", "scripts/build.sh")
        self.commit({"README.md": "Bye\n"})
        self.assertEqual(
            self.run_it("main"), (1, "NOT ONLY DOCUMENTS: scripts/build.sh")
        )

    def test_code_moved_to_a_document_is_not_one(self) -> None:
        os.makedirs(os.path.join(self.repo, "docs"))
        self.git("mv", "scripts/build.sh", "docs/build.md")
        self.commit({})
        self.assertEqual(
            self.run_it("main"), (1, "NOT ONLY DOCUMENTS: scripts/build.sh")
        )

    def test_only_changes_since_the_branch_started_count(self) -> None:
        self.commit({"docs/guide.md": "Guide\n"})
        self.git("switch", "-q", "main")
        self.commit({"scripts/later.sh": "true\n"})
        self.git("switch", "-q", "task")
        self.assertEqual(self.run_it("main"), (0, "DOCUMENTS ONLY"))

    def test_nothing_changed(self) -> None:
        self.assertEqual(self.run_it("main"), (1, "NOTHING CHANGED"))

    def test_works_from_a_subfolder(self) -> None:
        self.commit({"docs/guide.md": "Guide\n"})
        self.assertEqual(
            self.run_it("main", cwd=os.path.join(self.repo, "docs")),
            (0, "DOCUMENTS ONLY"),
        )

    def test_an_unknown_base_is_an_error(self) -> None:
        self.assertEqual(self.run_it("nowhere")[0], 2)

    def test_needs_one_base(self) -> None:
        self.assertEqual(self.run_it()[0], 2)
        self.assertEqual(self.run_it("main", "other")[0], 2)


if __name__ == "__main__":
    unittest.main()
