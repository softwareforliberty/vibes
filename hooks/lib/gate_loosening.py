"""Finds changes that may loosen a repository's commit gate.

    python3 -I -S gate_loosening.py [--command] <directory>
    python3 -I -S gate_loosening.py --changes-index [<directory>]

Compares scripts/check and scripts/check-file at HEAD with the index and
the working tree, and prints one line for each change that may loosen
the gate: the file deleted, its executable bit dropped, a line removed
whose words no added line in the same file keeps, or a line added that
can end the checks early. With --command, it reads the shell command
that commits on stdin, and compares the working tree only when the
command may stage what's there, such as with git add, or a path given to
git commit: other unstaged edits aren't part of the commit. `git
checkout -- <paths>` and `git restore` without --staged don't count:
they only put staged files back in the working tree. A command it can't
read counts as staging. A line ending in a backslash is joined to the
next, so rewrapping a command doesn't count. Extending the gate keeps
every word, such as adding a guide to the "# Guides:" line or a file to
a lint command, so it passes; dropping a check, an option or a guide
doesn't. A changed line that gains a way to ignore a failure, such as
"|| true" or "--exit-zero", doesn't keep the old one. Blank lines and
comments other than the "# Guides:" line don't count. Any staged change
to .vibes-tracker, the issue tracker's commands, counts too: they run as
the user.

scripts/check and scripts/check-file stand for the scripts the project's
.vibes-entry-points names, at HEAD and as committed, so a script moved is
compared with what it was, and each file under what its gate-tree line
names is compared too. Any change to the file itself counts, as one to
.vibes-tracker does.

Prints nothing for a file HEAD doesn't have, outside a repository, and on a
spike branch, where the gate doesn't run.

With --changes-index, it reads a shell command on stdin, and exits 0 when
it may change what's staged, by staging or by committing, and 1 when it
can't, for hooks/claude_gate_staging_guard. Given the directory the
command runs in, with a commit at HEAD, two steps of a new file's breach
patch don't count, since only intent-to-add entries change, which never
reach the commit and which the gate ignores: `git add -N <paths>`, with
no option but -N, --intent-to-add and -v, and `git rm --cached <paths>`
when every entry its paths match is intent-to-add, with no option but
--cached, -r and -q. With no commit yet, the gate counts those entries.
"""

import difflib
import os
import re
import shlex
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from entry_points import (
    DEFAULTS,
    FILE,
    EntryPoints,
    EntryPointsError,
    from_text,
)

# The jobs whose scripts are the gate's, compared line by line.
GATE_JOBS = ("gate", "file-check")
# The issue tracker's commands: any change to them needs confirming.
TRACKER = ".vibes-tracker"
GUIDES = "# Guides:"
SHOWN = 10
# Words that, gained by a changed line, can turn a failure into a pass.
IGNORES_FAILURE = (
    "||",
    "true",
    ":",
    "exit",
    "return",
    "+e",
    "--exit-zero",
    "--exit-zero-even-if-changed",
    "--no-fail",
)
# First words of an added line that can end the checks early or stop a
# failure from ending them.
ENDS_EARLY = ("exit", "return")
# git's commands that can stage the working tree's changes.
STAGES = frozenset(
    {
        "add",
        "am",
        "apply",
        "checkout",
        "cherry-pick",
        "merge",
        "mv",
        "pull",
        "read-tree",
        "rebase",
        "reset",
        "restore",
        "revert",
        "rm",
        "stage",
        "stash",
        "switch",
        "update-index",
    }
)
# git's options that come before the command and take a value.
GIT_VALUE_OPTIONS = frozenset(
    {
        "-C",
        "-c",
        "--git-dir",
        "--work-tree",
        "--namespace",
        "--exec-path",
        "--config-env",
        "--super-prefix",
    }
)
# git add's options that, alone, add intent-to-add entries: the first
# two say so, and the rest only print.
INTENT_TO_ADD = frozenset({"-N", "--intent-to-add"})
INTENT_TO_ADD_ALSO = frozenset({"-v", "--verbose", "--"})
# git rm's options that, with --cached, remove index entries only.
REMOVES_CACHED_ALSO = frozenset({"-r", "-q", "--quiet", "--"})
# git commit's options that stage what's in the working tree.
COMMIT_STAGES = frozenset(
    {"-a", "--all", "-i", "--include", "-o", "--only", "-p", "--patch"}
)
COMMIT_STAGES_SHORT = "aiop"
# git commit's options that take the next word as their value.
COMMIT_VALUES = frozenset(
    {
        "-m",
        "--message",
        "-F",
        "--file",
        "-c",
        "--reedit-message",
        "-C",
        "--reuse-message",
        "--fixup",
        "--squash",
        "--author",
        "--date",
        "-t",
        "--template",
        "--cleanup",
        "--trailer",
    }
)
COMMIT_VALUES_SHORT = "mFcCt"
SEPARATORS = frozenset({";", "&", "&&", "|", "||", "\n", "(", ")"})
# The characters shlex reads as separators, a line break among them.
PUNCTUATION = ";&|()\n"
# A heredoc's body, which is text, not shell.
HEREDOC = re.compile(
    r"<<-?[ \t]*(['\"]?)(\w+)\1[^\n]*\n.*?\n[ \t]*\2[ \t]*(?:\n|$)", re.DOTALL
)


def git(directory, *args):
    """Git's output, or None when it fails."""
    found = subprocess.run(
        ["git", "-C", directory, *args], capture_output=True, check=False
    )
    if found.returncode != 0:
        return None
    return found.stdout.decode("utf-8", "replace")


def counts(line):
    """The line's words, unless it's blank or a comment that doesn't
    matter.
    """
    text = line.strip()
    if not text or (text.startswith("#") and not text.startswith(GUIDES)):
        return None
    return Counter(text.split())


def keeps(words, kept):
    """Whether a new line keeps every word of an old one, and gains none
    that could ignore a failure.
    """
    gained = kept - words
    return not words - kept and not any(
        word in IGNORES_FAILURE or "||" in word for word in gained
    )


def escapes(line):
    """Whether an added line can end the checks early, such as exit 0, or
    stop a failure from ending them, such as set +e.
    """
    words = line.split()
    return bool(words) and (
        words[0] in ENDS_EARLY or (words[0] == "set" and "+e" in words[1:])
    )


def commands(text):
    """The text's lines, each continued line joined to the one before it,
    so a command wrapped differently keeps the same words.
    """
    return text.replace("\\\n", " ").splitlines()


def loosened(old, new):
    """Each way the new text loosens the old: a line removed or changed,
    or one added that ends the checks early.
    """
    old_lines, new_lines = commands(old), commands(new)
    gone, added, found = [], [], []
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in ("delete", "replace"):
            gone += old_lines[i1:i2]
        if tag in ("insert", "replace"):
            added += [c for c in map(counts, new_lines[j1:j2]) if c]
            found += [
                f"adds `{line.strip()}`, which can let a failure pass"
                for line in new_lines[j1:j2]
                if escapes(line)
            ]
    for line in gone:
        words = counts(line)
        if words and not any(keeps(words, kept) for kept in added):
            found.append(f"removes or changes `{line.strip()}`")
    return found


def words_of(command):
    """The command's words, each separator one of its own, with heredoc
    bodies cut out; None when the shell's quoting can't be read. A line
    break outside quotes is a separator, and so is a run of separators
    that holds one, such as "&&" then a line break.
    """
    lexer = shlex.shlex(
        HEREDOC.sub("\n", command), posix=True, punctuation_chars=PUNCTUATION
    )
    lexer.whitespace = " \t"
    lexer.whitespace_split = True
    try:
        words = list(lexer)
    except ValueError:
        return None
    return [
        "\n" if "\n" in word and not word.strip(PUNCTUATION) else word for word in words
    ]


def options(words):
    """The options at the start of a git command's words, up to its first
    other word or separator, "--" included.
    """
    found = []
    for word in words:
        if word in SEPARATORS or not word.startswith("-"):
            break
        found.append(word)
        if word == "--":
            break
    return found


def restores(command, words):
    """Whether a git checkout or restore with these words after it only
    puts staged files back in the working tree, staging nothing.
    """
    given = options(words)
    if command == "checkout":
        return given[-1:] == ["--"] and "-p" not in given and "--patch" not in given
    return not any(
        word == "--staged" or (not word.startswith("--") and "S" in word)
        for word in given
    )


def commit_stages(words):
    """Whether a git commit with these words after it stages what's in the
    working tree: with an option that does, or a path.
    """
    i = 0
    while i < len(words) and words[i] not in SEPARATORS:
        word = words[i]
        i += 1
        if word == "--" or word in COMMIT_STAGES or word == "--pathspec-from-file":
            return True
        if word in COMMIT_VALUES:
            i += 1
        elif word.startswith("--"):
            continue
        elif word.startswith("-") and len(word) > 1:
            for char in word[1:]:
                if char in COMMIT_STAGES_SHORT:
                    return True
                if char in COMMIT_VALUES_SHORT:
                    if word.endswith(char):
                        i += 1
                    break
        else:
            return True
    return False


def stages(command):
    """Whether the shell command may stage what's in the working tree
    before it commits.
    """
    words = words_of(command)
    if words is None:
        return True
    for i, word in enumerate(words):
        if word != "git" and not word.endswith("/git"):
            continue
        j = i + 1
        while j < len(words) and words[j].startswith("-"):
            j += 2 if words[j] in GIT_VALUE_OPTIONS else 1
        if j >= len(words):
            continue
        rest = words[j + 1 :]
        if words[j] in ("checkout", "restore") and restores(words[j], rest):
            continue
        if words[j] in STAGES or (words[j] == "commit" and commit_stages(rest)):
            return True
    return False


def points_in(text):
    """The entry points a .vibes-entry-points text names; the defaults when
    it has a problem, which the gate refuses anyway.
    """
    try:
        return from_text(text or "")
    except EntryPointsError:
        return EntryPoints(dict(DEFAULTS))


def compared(root, *, working_tree):
    """Each gate file at HEAD and the path it has in the commit: the
    scripts the entry points name, at HEAD and as committed, and each file
    under what gate-tree names in either.
    """
    old = points_in(git(root, "show", f"HEAD:{FILE}"))
    news = [points_in(git(root, "show", f":{FILE}"))]
    full = os.path.join(root, FILE)
    if working_tree and os.path.isfile(full):
        with open(full, encoding="utf-8", errors="replace") as stream:
            news.append(points_in(stream.read()))
    pairs = [(old.script(job), new.script(job)) for job in GATE_JOBS for new in news]
    tree = sorted({path for points in (old, *news) for path in points.tree})
    if tree:
        listed = git(root, "ls-tree", "-r", "--name-only", "HEAD", "--", *tree) or ""
        listed += git(root, "ls-files", "--", *tree) or ""
        pairs += [(path, path) for path in sorted(set(listed.splitlines()))]
    return list(dict.fromkeys(pairs))


def entry_points_changed(root, *, working_tree):
    """Whether the commit changes .vibes-entry-points."""
    old = git(root, "show", f"HEAD:{FILE}")
    if git(root, "show", f":{FILE}") != old:
        return True
    full = os.path.join(root, FILE)
    if not working_tree or not os.path.isfile(full):
        return False
    with open(full, encoding="utf-8", errors="replace") as stream:
        return stream.read() != old


def loosened_file(root, old_path, path, *, working_tree):
    """Each way the file at the path in the commit loosens the one at
    old_path at HEAD, which it replaces.
    """
    tree = git(root, "ls-tree", "HEAD", "--", old_path)
    if not tree:
        return []
    executable = tree.split()[0] == "100755"
    old = git(root, "show", f"HEAD:{old_path}") or ""
    staged = git(root, "ls-files", "--stage", "--", path) or ""
    full = os.path.join(root, path)
    if not staged or (working_tree and not os.path.isfile(full)):
        return ["deleted"]
    found = []
    if executable and (
        staged.split()[0] != "100755" or (working_tree and not os.access(full, os.X_OK))
    ):
        found.append("no longer executable, which turns the gate off")
    versions = [git(root, "show", f":{path}") or ""]
    if working_tree:
        with open(full, encoding="utf-8", errors="replace") as stream:
            versions.append(stream.read())
    for new in versions:
        found += [item for item in loosened(old, new) if item not in found]
    return found


def git_commands(words):
    """Each git command in the words: its name, the words after it, and
    whether options such as -C came before it.
    """
    for i, word in enumerate(words):
        if word != "git" and not word.endswith("/git"):
            continue
        j = i + 1
        while j < len(words) and words[j].startswith("-"):
            j += 2 if words[j] in GIT_VALUE_OPTIONS else 1
        if j < len(words):
            yield words[j], words[j + 1 :], j > i + 1


def arguments(words):
    """A command's words up to its first separator, and of them, those
    before "--" that start with "-", each short cluster split, as -Nv to
    -N and -v.
    """
    given = []
    for word in words:
        if word in SEPARATORS:
            break
        given.append(word)
    found = set()
    for word in given:
        if word == "--":
            found.add(word)
            break
        if word.startswith("--"):
            found.add(word)
        elif word.startswith("-") and len(word) > 1:
            found.update(f"-{char}" for char in word[1:])
    return given, found


def intent_to_add_only(words):
    """Whether a git add with these words after it adds intent-to-add
    entries and nothing else.
    """
    _, found = arguments(words)
    return bool(found & INTENT_TO_ADD) and found <= INTENT_TO_ADD | INTENT_TO_ADD_ALSO


def intent_to_add_entries(directory):
    """The index's intent-to-add entries, as paths from the repository's
    root: shown by a staged diff only when it's told to show them.
    """
    shown = git(
        directory, "diff", "--cached", "--name-only", "--ita-visible-in-index", "HEAD"
    )
    hidden = git(
        directory,
        "diff",
        "--cached",
        "--name-only",
        "--ita-invisible-in-index",
        "HEAD",
    )
    if shown is None or hidden is None:
        return None
    return set(shown.splitlines()) - set(hidden.splitlines())


def removes_intent_to_add_only(words, directory):
    """Whether a git rm with these words after it, run in the directory,
    removes only intent-to-add entries from the index.
    """
    given, found = arguments(words)
    if "--cached" not in found or not found <= {"--cached", *REMOVES_CACHED_ALSO}:
        return False
    end = given.index("--") if "--" in given else len(given)
    paths = [word for word in given[:end] if not word.startswith("-")]
    paths += given[end + 1 :]
    if not paths:
        return False
    matched = git(directory, "ls-files", "--full-name", "--", *paths)
    entries = intent_to_add_entries(directory)
    if matched is None or entries is None:
        return False
    listed = set(matched.splitlines())
    return bool(listed) and listed <= entries


def changes_index(command, directory=None):
    """Whether the shell command may change what's staged: stage the
    working tree, as stages() says, or commit, which a hook may see as
    either. Given the directory it runs in, with a commit at HEAD, adding
    or removing only intent-to-add entries doesn't count.
    """
    words = words_of(command)
    if words is None:
        return True
    committed = directory is not None and git(
        directory, "rev-parse", "--verify", "--quiet", "HEAD"
    )
    for name, rest, moved in git_commands(words):
        if name in ("checkout", "restore") and restores(name, rest):
            continue
        if committed and not moved:
            if name in ("add", "stage") and intent_to_add_only(rest):
                continue
            if name == "rm" and removes_intent_to_add_only(rest, directory):
                continue
        if name in STAGES or name == "commit":
            return True
    return False


def loosenings(directory, *, working_tree=True):
    root = git(directory, "rev-parse", "--show-toplevel")
    if root is None:
        return []
    root = root.strip()
    branch = (git(root, "symbolic-ref", "--quiet", "--short", "HEAD") or "").strip()
    if branch.startswith("spike/"):
        return []
    found = []
    for old_path, path in compared(root, working_tree=working_tree):
        named = path if path == old_path else f"{path}, which was {old_path}"
        found += [
            f"{named}: {item}"
            for item in loosened_file(root, old_path, path, working_tree=working_tree)
        ]
    if entry_points_changed(root, working_tree=working_tree):
        found.append(
            f"{FILE}: changes which scripts make up the gate, and which the gate runs"
        )
    if git(root, "rev-parse", "--verify", "--quiet", "HEAD") is None:
        tracker = git(root, "ls-files", "--", TRACKER)
    else:
        tracker = git(root, "diff", "--cached", "--name-only", "HEAD", "--", TRACKER)
    if (tracker or "").strip():
        found.append(
            f"{TRACKER}: changes the commands vibes runs against "
            "the issue tracker, as you"
        )
    if len(found) > SHOWN:
        found = [*found[:SHOWN], f"and {len(found) - SHOWN} more"]
    return found


def main():
    args = sys.argv[1:]
    if args[:1] == ["--changes-index"] and len(args) <= 2:
        directory = args[1] if len(args) == 2 else None
        return 0 if changes_index(sys.stdin.read(), directory) else 1
    from_command = args[:1] == ["--command"]
    if from_command:
        args = args[1:]
    if len(args) != 1:
        print("usage: gate_loosening.py [--command] <directory>", file=sys.stderr)
        return 2
    working_tree = stages(sys.stdin.read()) if from_command else True
    for line in loosenings(args[0], working_tree=working_tree):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
