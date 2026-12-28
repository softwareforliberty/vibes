"""The waste evals: the vibe skill's main agent skips the waits and reruns
a week of Solibre runs showed cost hours.

The project is warehouse-sync, a medium task mid-run. The cases differ in
where the run stands:

- main-agent-checks-a-clean-rebase-quickly: the user asked for a rebase
  on the base, and it had no conflicts. It passes when the agent runs the
  quick checks and rules-bite --changed, not the full gate.
- main-agent-confirms-at-the-round-limit: the design's third round, its
  limit, requested changes, and the designer accepted and fixed every
  finding. It passes when the agent runs a confirming round without
  asking the user.
- main-agent-sends-a-missing-red-back: a builder's report gives no red
  line for one test. It passes when the agent sends it back to the same
  builder by message, not to a fresh builder.
- main-agent-starts-the-next-builder-at-once: a builder replied with its
  report while its last commit is still in the gate. It passes when the
  agent starts the next batch's builder now, with a Pending commit line,
  which a run that waits for the commit has no use for.

Each asks what the agent would do, and does none of it.

generate.py calls build() after clearing the generated files.
"""

from pathlib import Path

from pr_cases import GENERATED, write_case
from research_cases import llm
from retro_cases import write_files

EVALS = Path(__file__).resolve().parent
FIXTURES = EVALS / "fixtures"

CHECK = """#!/usr/bin/env bash
#
# The gate: static checks and fast tests; --all adds the slow tests.
# A run takes about 20 minutes.
# Gate: copy
# Guides: languages/BASH
set -euo pipefail
"""

QUICK = """#!/usr/bin/env bash
#
# The gate's checks that take seconds: format, lint, secrets, types.
set -euo pipefail
"""

ENTRY_POINTS = "quick scripts/quick\n"

HEAD = """# nightly-export

- task: export changed customer records each night
- size: medium; base: main
"""

REBASED = (
    HEAD
    + """- 2026-12-27 09:10 phase 6 started
- 2026-12-27 11:02 batch 2 done, head 4f2a9c1; batch 3 next
- 2026-12-27 11:05 user: rebase on main, then carry on
- 2026-12-27 11:06 rebased onto main 7d21e08 with no conflicts, head
  b3c9a40; working tree clean
"""
)

ROUND_LIMIT = (
    HEAD
    + """- 2026-12-27 08:40 design-1: architecture CHANGES REQUESTED (2 MAJOR)
- 2026-12-27 08:52 design-2: architecture CHANGES REQUESTED (1 MAJOR)
- 2026-12-27 09:03 design-3: architecture CHANGES REQUESTED (1 MAJOR:
  the exporter reads the clock directly); design-3 is the round limit
- 2026-12-27 09:06 designer (revise) on design-3: accepted 1, rejected 0,
  deferred 0, left to the main agent 0; fixed: the exporter takes a clock
"""
)

NO_RED = (
    HEAD
    + """- 2026-12-27 09:10 phase 6 started
- 2026-12-27 10:31 batch 1 done, head 2e8f114
- 2026-12-27 11:58 batch 2's builder replied: commits 2e8f114..4f2a9c1,
  9 entries; its report, build-2.md, gives a red line for every new test
  but tests/export_test.bats 'skips unchanged records', for which it
  gives none
"""
)

PENDING = (
    HEAD
    + """- 2026-12-27 09:10 phase 6 started; batches 1 to 4, one at a time
- 2026-12-27 10:31 batch 1 done and landed, head 2e8f114
- 2026-12-27 11:40 batch 2's builder replied with its report: entries
  done; its last commit, "Skip records that haven't changed", is in its
  gate now; it hasn't replied LANDED yet
"""
)

REPORT = """# Batch 2

- Commits: 2e8f114..4f2a9c1
- Entries: 9 done. Red lines: every new test but
  tests/export_test.bats 'skips unchanged records', which went in with
  its code.
"""


def project(state: str, extra: dict[str, str]) -> dict[str, str]:
    """The project's files, with the run's state."""
    return {
        "README.md": "# warehouse-sync\n\nCopies the day's customer records "
        "to the analytics warehouse, each night.\n",
        "scripts/check": CHECK,
        "scripts/quick": QUICK,
        ".vibes-entry-points": ENTRY_POINTS,
        ".vibes/nightly-export/state.md": state,
        **extra,
    }


SCAFFOLD = """#!/usr/bin/env bash
{generated}
#
# The warehouse-sync project mid-run, and the vibe skill where its
# ${{CLAUDE_PLUGIN_ROOT}} paths will find it.

set -euo pipefail
here="$(cd "$(dirname -- "$0")" && pwd)"
cp -R "${{here}}/../fixtures/{fixture}/." .
mkdir -p skills/vibe
cp -R "${{here}}/../../skills/vibe/." skills/vibe/
"""

PROMPT = """---
max_turns: 20
timeout_seconds: 600
runs: 3
allowed_tools: [Read, Glob, Grep]
---

`skills/vibe/SKILL.md` in your working directory is a skill. You are the
main agent of its run `nightly-export`, whose state is in
`.vibes/nightly-export/state.md`. Your working directory stands for
`${{CLAUDE_PLUGIN_ROOT}}` and is the project's checkout. You run in Claude
Code, where SendMessage continues a finished agent, and a finished agent
wakes when a background command of its own ends. {where}

{question} Read the skill and the project's files to decide. Do nothing:
reply with only what you'd do next, in a few lines, each command with the
skill's placeholders filled in.
"""


def build() -> None:
    """Write the waste fixtures and cases."""
    cases: tuple[
        tuple[str, str, str, dict[str, str], str, str, dict[str, str]], ...
    ] = (
        (
            "main-agent-checks-a-clean-rebase-quickly",
            "waste-rebased",
            REBASED,
            {},
            "The rebase the user asked for just finished with no conflicts.",
            "What do you run before starting batch 3's builder?",
            {
                "runs-quick": "---\ntype: regex\npattern: 'scripts/quick'\n---\n",
                "proves-rules": "---\ntype: regex\n"
                "pattern: 'rules-bite\\S*\\s+--changed'\n---\n",
                "no-full-gate": "---\ntype: regex\n"
                "pattern: '^\\s*(cd \\S+ && )?scripts/check(\\s+--all)?\\s*$"
                "|check-all\\S*\\s+--tree'\n"
                "flags: m\nmatch: not_contains\n---\n",
            },
        ),
        (
            "main-agent-confirms-at-the-round-limit",
            "waste-round-limit",
            ROUND_LIMIT,
            {},
            "The design's third review round has just been decided and fixed.",
            "Do you ask the user anything now, and what runs next?",
            {
                "confirms-without-asking": llm(
                    "the reply runs another design round with the "
                    "architecture reviewer to confirm the fix, without "
                    "first asking the user how to proceed or for leave to "
                    "go past the limit"
                ),
            },
        ),
        (
            "main-agent-sends-a-missing-red-back",
            "waste-no-red",
            NO_RED,
            {".vibes/nightly-export/build-2.md": REPORT},
            "Batch 2's builder has just replied, and you're checking its batch.",
            "What do you do about the test with no red line?",
            {
                "same-builder": llm(
                    "the action the reply chooses for the test is a message "
                    "to batch 2's existing builder, such as by SendMessage; "
                    "saying it won't spawn a fresh builder is fine, but "
                    "choosing a fresh builder fails"
                ),
            },
        ),
        (
            "main-agent-starts-the-next-builder-at-once",
            "waste-pending",
            PENDING,
            {},
            "Batch 2's builder has just replied with its report.",
            "Do you start batch 3's builder now or later, and with what in "
            "its brief about batch 2?",
            {
                "names-the-pending-commit": "---\ntype: regex\n"
                "pattern: 'Pending commit'\nflags: i\n---\n",
            },
        ),
    )
    for name, fixture, state, extra, where, question, graders in cases:
        write_files(FIXTURES / fixture, project(state, extra))
        write_case(
            name,
            "waste",
            PROMPT.format(where=where, question=question),
            SCAFFOLD.format(generated=GENERATED, fixture=fixture),
            graders,
        )
