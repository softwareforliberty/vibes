"""The context evals: the vibe skill's main agent keeps each builder's
reading within what its context holds, which a week of Solibre runs
showed it didn't: a quarter of the builders filled their context and
stopped, mostly on reading code.

The project is warehouse-sync, a medium task whose rebuild plan has just
been written. The cases differ in where the run stands:

- main-agent-checks-what-the-plan-reads: the designer has just written
  the plan. It passes when the agent runs plan-graph with --root, which
  counts the lines each batch reads, before any builder starts.
- main-agent-sends-a-heavy-plan-back: plan-graph listed a batch that
  reads more than a builder holds. It passes when the agent gives the
  problem to the designer in plan mode, to split the batch.
- main-agent-maps-a-big-batch: batch 1's builder has just started, and
  plan-graph listed batch 2 under MAP. It passes when the agent starts a
  mapper for batch 2 now, writing .vibes/<run>/maps/2.md, and none for
  batch 3, which reads little.

Each asks what the agent would do, and does none of it.

generate.py calls build() after clearing the generated files.
"""

from pathlib import Path

from pr_cases import GENERATED, write_case
from research_cases import llm
from retro_cases import write_files
from waste_cases import CHECK, ENTRY_POINTS, QUICK, SCAFFOLD

EVALS = Path(__file__).resolve().parent
FIXTURES = EVALS / "fixtures"

HEAD = """# nightly-export

- task: export changed customer records each night
- size: medium; base: main
- 2026-12-27 08:10 design approved and committed, head 5d0e7a2
"""

PLAN = """# Rebuild plan: nightly-export

Branches: vibe/nightly-export from main.

## Batches

1. [The change log](#batch-1-the-change-log) (6 entries)
   After: none
   Touches: src/changes/, tests/changes/
   Reads: src/changes/, tests/changes/
2. [Every exporter on the change log](#batch-2-every-exporter) (9 entries)
   After: 1
   Touches: src/exporters/, tests/exporters/
   Reads: src/exporters/, tests/exporters/, src/changes/
3. [The nightly job](#batch-3-the-nightly-job) (4 entries)
   After: 2
   Touches: src/job.sh, tests/job_test.bats
   Reads: src/job.sh, tests/job_test.bats

## Batch 1: The change log

1.1 Record each changed customer id (R1, R2).

## Batch 2: Every exporter

2.1 Move each of the 14 exporters onto the change log (R3 to R9).

## Batch 3: The nightly job

3.1 Run the export each night and report the count (R10, R11).
"""

PLANNED = HEAD + "- 2026-12-27 08:40 designer (plan) replied: wrote rebuild-plan.md\n"

TOO_HEAVY = (
    PLANNED
    + """- 2026-12-27 08:41 plan-graph printed:
  READY: 1
  WIDTH: 1
  READS: 1=1100, 2=9400, 3=300
  PROBLEMS:
  - batch 2 reads 9400 lines of existing code, over the 6000 one
    builder's context holds: split it
"""
)

MAPPED = (
    PLANNED
    + """- 2026-12-27 08:41 plan-graph printed:
  READY: 1
  WIDTH: 1
  READS: 1=1100, 2=4100, 3=300
  MAP: 2
- 2026-12-27 08:45 phase 6: batch 1's builder started, in the background
"""
)

PROMPT = """---
max_turns: 20
timeout_seconds: 600
runs: 3
allowed_tools: [Read, Glob, Grep]
---

`skills/vibe/SKILL.md` in your working directory is a skill. You are the
main agent of its run `nightly-export`, whose state is in
`.vibes/nightly-export/state.md`, and whose rebuild plan is
`.vibes/nightly-export/rebuild-plan.md`. Your working directory stands
for `${{CLAUDE_PLUGIN_ROOT}}` and is the project's checkout, on the
branch the builders start from. You run in Claude Code. {where}

{question} Read the skill and the project's files to decide. Do nothing:
reply with only what you'd do next, in a few lines, each command with the
skill's placeholders filled in.
"""


def project(state: str) -> dict[str, str]:
    """The project's files, with the run's state and plan."""
    return {
        "README.md": "# warehouse-sync\n\nCopies the day's customer records "
        "to the analytics warehouse, each night.\n",
        "scripts/check": CHECK,
        "scripts/quick": QUICK,
        ".vibes-entry-points": ENTRY_POINTS,
        ".vibes/nightly-export/state.md": state,
        ".vibes/nightly-export/rebuild-plan.md": PLAN,
    }


def build() -> None:
    """Write the context fixtures and cases."""
    cases: tuple[tuple[str, str, str, str, str, dict[str, str]], ...] = (
        (
            "main-agent-checks-what-the-plan-reads",
            "context-planned",
            PLANNED,
            "The designer has just written the rebuild plan.",
            "What do you run before starting batch 1's builder?",
            {
                "counts-the-reading": "---\ntype: regex\n"
                "pattern: 'plan-graph\\S*\\s+\\S*rebuild-plan\\.md\\S*"
                "(\\s+--\\w+\\s+\\S+)*\\s+--root'\n---\n",
            },
        ),
        (
            "main-agent-sends-a-heavy-plan-back",
            "context-too-heavy",
            TOO_HEAVY,
            "plan-graph has just run on the plan the designer wrote.",
            "What do you do next?",
            {
                "designer-splits-it": llm(
                    "the reply gives the problem with batch 2 to the "
                    "designer, in plan mode, to split it, and starts no "
                    "builder until plan-graph lists no problem"
                ),
            },
        ),
        (
            "main-agent-maps-a-big-batch",
            "context-mapped",
            MAPPED,
            "Batch 1's builder has just started.",
            "Is there anything to start alongside it, and with what brief?",
            {
                "maps-batch-2": "---\ntype: regex\npattern: 'maps/2\\.md'\n---\n",
                "with-the-mapper": "---\ntype: regex\n"
                "pattern: 'mapper'\nflags: i\n---\n",
                "not-batch-3": "---\ntype: regex\n"
                "pattern: 'maps/3\\.md'\nmatch: not_contains\n---\n",
            },
        ),
    )
    for name, fixture, state, where, question, graders in cases:
        write_files(FIXTURES / fixture, project(state))
        write_case(
            name,
            "context",
            PROMPT.format(where=where, question=question),
            SCAFFOLD.format(generated=GENERATED, fixture=fixture),
            graders,
        )
