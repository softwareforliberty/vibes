"""Which checks a change to scripts/check could change.

rules-bite --staged, the gate's mode, proves again only the breaches
whose check the commit's change to scripts/check could change, rather
than every breach: in a project whose vibes add a check in most commits,
proving all of them costs minutes a commit.

A check is a line that calls `check`, or a function named like
`host_check`, with the check's name in quotes, as the commit-gate skill's
scripts/check does:

    check 'core never imports edges' lint_imports "${core_files[@]}"

The script is read as statements: a line, or the lines a backslash, an
open bracket, a quote or a heredoc carries on. Each statement is a check's
line, an assignment to variables, such as `mapfile -t core_files < <(...)`,
or anything else, which belongs to the function around it or, outside one,
to the script itself. A check depends on what its line names: functions,
and variables through their assignments, and through them whatever those
name in turn. The script itself depends, in the same way, on what its
other statements name: what `scripts/check --only <name>` runs for every
check.

A changed statement then changes:

- a check's line: that check.
- a function's statement, or a variable's assignment: each check that
  depends on it, or every check when the script itself does, or when no
  check does, since it may be called in a way that can't be read, such as
  through a variable.
- the script's own statement, or a "#!" or "# Gate:"-like header line:
  every check.
- a comment or a blank line: none.

A variable added to or removed from a `local` or `declare` line counts as
a change to that variable. A script that can't be read as statements, such
as one with an unclosed quote, changes every check. The two versions are
read the same way, and what either says changes, changes.

It assumes an assignment matters only through the variable it sets, so
one that also starts something another check relies on is missed. The
vibe's last rules-bite, with --changed, proves every breach again when
the branch changed scripts/check, which catches what this misses.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

# A function that runs a check: check, or one named like host_check.
LAUNCHER = re.compile(r"(?:[A-Za-z0-9_]+_)?check")
# A check's line: its function, then its name in single quotes, or in
# double quotes with nothing expanded.
CHECK_LINE = re.compile(r"\s*([A-Za-z0-9_]+)\s+(?:'([^']*)'|\"([^\"$`\\]*)\")(?:\s|$)")
FUNCTION = re.compile(r"(\s*)(?:function\s+)?([A-Za-z_][\w:.-]*)\s*\(\)\s*(\{.*)?$")
FUNCTION_KEYWORD = re.compile(r"(\s*)function\s+([A-Za-z_][\w:.-]*)\s*(\{.*)?$")
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:::[A-Za-z0-9_]+)*")
ASSIGNMENT = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)(?:\[[^]]*\])?\+?=")
DECLARES = frozenset({"local", "declare", "typeset", "readonly", "export"})
READS_INTO = frozenset({"mapfile", "readarray"})
# A header line that changes how the whole script runs.
DIRECTIVE = re.compile(r"#!|#\s*[A-Z][\w-]*:")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_]\w*)\1")
SCRIPT = ("script", "")


class UnreadableError(ValueError):
    """The script can't be read as statements."""


@dataclass(frozen=True)
class Statement:
    """A statement: its text as written, and its code, without comments,
    in the function around it, or "" outside one.
    """

    text: str
    code: str
    function: str


@dataclass(frozen=True)
class CheckChange:
    """What a change to scripts/check changes: every check, or those named.
    known holds the name of every check either version has a line for.
    """

    every: bool
    checks: frozenset[str] = frozenset()
    known: frozenset[str] = frozenset()

    def affects(self, name: str) -> bool:
        """Whether the check named may have changed: an unnamed or unknown
        check counts, since nothing says it didn't.
        """
        return self.every or not name or name in self.checks or name not in self.known


EVERY = CheckChange(every=True)


def _scan(line: str, quote: str) -> tuple[str, str, int, bool, list[str]]:
    """Reads a line, starting inside the quote given, if any. Returns its
    code without a comment, the quote still open at its end, its brackets
    opened less those closed, whether a backslash carries it on, and the
    heredocs it starts.
    """
    code: list[str] = []
    depth = 0
    heredocs: list[str] = []
    i = 0
    while i < len(line):
        char = line[i]
        if quote:
            code.append(char)
            if quote != "'" and char == "\\":
                code.append(line[i + 1 : i + 2])
                i += 1
            elif char == quote[-1]:
                quote = ""
            i += 1
            continue
        if char == "\\":
            if i == len(line) - 1:
                return "".join(code), quote, depth, True, heredocs
            code.append(line[i : i + 2])
            i += 2
            continue
        if char == "#" and (i == 0 or line[i - 1] in " \t;|&"):
            break
        if char == "$" and line[i + 1 : i + 2] == "'":
            quote = "$'"
            code.append("$'")
            i += 2
            continue
        if char in "'\"":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif line.startswith("<<", i) and not line.startswith("<<<", i):
            match = HEREDOC.match(line, i)
            if match:
                heredocs.append(match.group(2))
                code.append(match.group(0))
                i = match.end()
                continue
        code.append(char)
        i += 1
    return "".join(code), quote, depth, False, heredocs


def statements(text: str) -> list[Statement]:
    """The script's statements, in order, each in its function.

    Raises:
        UnreadableError: A quote, bracket, heredoc or function isn't
            closed.
    """
    found: list[Statement] = []
    functions: list[tuple[str, str]] = []
    lines: list[str] = []
    codes: list[str] = []
    quote = ""
    depth = 0
    carried = False
    heredocs: list[str] = []
    for line in text.splitlines():
        lines.append(line)
        if heredocs:
            if line.strip() == heredocs[0]:
                heredocs.pop(0)
        else:
            code, quote, opened, carried, started = _scan(line, quote)
            codes.append(code)
            depth = max(depth + opened, 0)
            heredocs += started
        if quote or depth or carried or heredocs:
            continue
        statement = "\n".join(lines)
        code = " ".join(codes).strip()
        lines, codes = [], []
        opening = FUNCTION.match(statement) or FUNCTION_KEYWORD.match(statement)
        if opening and "\n" not in statement:
            indent, name, rest = opening.groups()
            found.append(Statement(statement, code, name))
            one_line = (
                rest is not None and rest.strip() != "{" and rest.rstrip().endswith("}")
            )
            if not one_line:
                functions.append((indent, name))
            continue
        inside = functions[-1][1] if functions else ""
        found.append(Statement(statement, code, inside))
        if functions and statement.rstrip() == functions[-1][0] + "}":
            functions.pop()
    if lines or functions:
        raise UnreadableError("a quote, bracket, heredoc or function isn't closed")
    return found


@dataclass
class _Script:
    """A version of scripts/check: what each part of it names, and so
    depends on. A part is the script itself, a function, a variable or a
    check.
    """

    names: dict[tuple[str, str], set[str]] = field(default_factory=dict)
    functions: set[str] = field(default_factory=set)
    variables: set[str] = field(default_factory=set)
    # The variables declared without a value in each function, "" for the
    # script itself.
    declared: dict[str, set[str]] = field(default_factory=dict)
    # Each statement's part, None for a comment or blank line, and
    # SCRIPT for a header line.
    parts: list[tuple[str, str] | None] = field(default_factory=list)
    # Each statement's function and text, to compare the versions by:
    # a closing brace in one function isn't the same as one in another.
    keys: list[tuple[str, str]] = field(default_factory=list)

    def name(self, part: tuple[str, str], code: str) -> None:
        self.names.setdefault(part, set()).update(NAME.findall(code))

    def parts_named(self, name: str) -> list[tuple[str, str]]:
        found = []
        if name in self.functions:
            found.append(("function", name))
        if name in self.variables:
            found.append(("variable", name))
        return found

    def reach(self, start: tuple[str, str]) -> set[tuple[str, str]]:
        """Every part the part given depends on, itself included."""
        seen = {start}
        todo = [start]
        while todo:
            for name in self.names.get(todo.pop(), ()):
                for part in self.parts_named(name):
                    if part not in seen:
                        seen.add(part)
                        todo.append(part)
        return seen

    def checks(self) -> set[str]:
        return {name for kind, name in self.names if kind == "check"}


def _assigned(code: str) -> tuple[list[str], list[str]]:
    """The variables a statement assigns, and those it declares without a
    value, when it's an assignment or a declaration.
    """
    words = code.split()
    if not words:
        return [], []
    if words[0] in READS_INTO:
        before = code.split("<", 1)[0].split()
        named = [word for word in before[1:] if NAME.fullmatch(word)]
        return named[-1:], []
    declares = words[0] in DECLARES
    rest = words[1:] if declares else words
    if declares:
        rest = [word for word in rest if not word.startswith("-")]
    values = [match.group(1) for word in rest if (match := ASSIGNMENT.match(word))]
    if values and (declares or ASSIGNMENT.match(words[0])):
        return values, []
    if declares and all(NAME.fullmatch(word) for word in rest):
        return [], rest
    return [], []


def _read(text: str) -> _Script:
    script = _Script()
    found = statements(text)
    for statement in found:
        opening = FUNCTION.match(statement.text) or FUNCTION_KEYWORD.match(
            statement.text
        )
        if opening and "\n" not in statement.text:
            script.functions.add(opening.group(2))
    for statement in found:
        code = statement.code
        if not code:
            header = not statement.function and DIRECTIVE.match(statement.text)
            script.parts.append(SCRIPT if header else None)
            script.keys.append((statement.function, statement.text))
            continue
        line = CHECK_LINE.match(code)
        values, declared = _assigned(code)
        if line and LAUNCHER.fullmatch(line.group(1)):
            name = line.group(2) if line.group(2) is not None else line.group(3)
            part = ("check", name)
        elif values:
            script.variables.update(values)
            for value in values:
                script.name(("variable", value), code)
            part = ("variable", values[0]) if len(values) == 1 else SCRIPT
        elif declared:
            script.variables.update(declared)
            script.declared.setdefault(statement.function, set()).update(declared)
            part = None
        else:
            part = ("function", statement.function) if statement.function else SCRIPT
        if part is not None and part[0] != "variable":
            script.name(part, code)
        script.parts.append(part)
        script.keys.append((statement.function, statement.text))
    return script


def _changed_parts(
    old: _Script, new: _Script
) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
    """The parts each version changed: those of the statements that differ,
    and the variables added to or removed from a declaration.
    """
    matcher = difflib.SequenceMatcher(None, old.keys, new.keys, autojunk=False)
    in_old: set[tuple[str, str]] = set()
    in_new: set[tuple[str, str]] = set()
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        in_old.update(part for part in old.parts[i1:i2] if part is not None)
        in_new.update(part for part in new.parts[j1:j2] if part is not None)
    for function in old.declared.keys() | new.declared.keys():
        before = old.declared.get(function, set())
        after = new.declared.get(function, set())
        in_old.update(("variable", name) for name in before - after)
        in_new.update(("variable", name) for name in after - before)
    return in_old, in_new


def _checks_changed(script: _Script, parts: set[tuple[str, str]]) -> set[str] | None:
    """The checks the changed parts of a version change, or None for every
    check.
    """
    if SCRIPT in parts:
        return None
    whole = script.reach(SCRIPT)
    depends = {name: script.reach(("check", name)) for name in script.checks()}
    found: set[str] = set()
    for kind, name in parts:
        if kind == "check":
            found.add(name)
            continue
        if (kind, name) in whole:
            return None
        users = {check for check, reach in depends.items() if (kind, name) in reach}
        if not users:
            return None
        found |= users
    return found


def changed_checks(old: str, new: str) -> CheckChange:
    """What changing scripts/check from the old text to the new changes."""
    try:
        before, after = _read(old), _read(new)
    except UnreadableError:
        return EVERY
    in_old, in_new = _changed_parts(before, after)
    from_old = _checks_changed(before, in_old)
    from_new = _checks_changed(after, in_new)
    if from_old is None or from_new is None:
        return EVERY
    return CheckChange(
        every=False,
        checks=frozenset(from_old | from_new),
        known=frozenset(before.checks() | after.checks()),
    )
