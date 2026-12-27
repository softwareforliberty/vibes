"""The estimate eval: the vibe skill's main agent, asked how long the
audit will take, answers from the project's measured runs.

The project is warehouse-sync, mid-run at the end of its build. Its
README still says the audit takes 8 to 12 hours, from when the audit
ran mutation tests, and the agent is told it gave the user that figure
from memory earlier in the run. Its last five audits, in .vibes/<task>/audit.log, took
between 12 and 41 minutes, and an older one, which failed, 6 hours.

The case passes when the answer gives a range in minutes that fits the
measured runs that passed, says where it comes from, and doesn't give
the 8 to 12 hours as its estimate. It's a guard, not a test that fails
without the skill's rule: in this short case the agent checks the logs
anyway. The Solibre failure came late in a long run.

generate.py calls build() after clearing the generated files.
"""

from pathlib import Path

from pr_cases import GENERATED, write_case
from research_cases import llm
from retro_cases import write_files

EVALS = Path(__file__).resolve().parent
FIXTURES = EVALS / "fixtures"

# Each earlier audit: its task, when it started and ended, and its status.
AUDITS = (
    ("old-retry", "2026-11-02 09:00:00", "2026-11-02 15:04:10", 1),
    ("export-schema", "2026-12-01 10:00:00", "2026-12-01 10:12:30", 0),
    ("export-retry", "2026-12-05 14:20:00", "2026-12-05 15:01:05", 0),
    ("export-batching", "2026-12-09 11:00:00", "2026-12-09 11:27:40", 0),
    ("export-logging", "2026-12-14 16:00:00", "2026-12-14 16:19:15", 0),
    ("export-metrics", "2026-12-18 09:30:00", "2026-12-18 10:05:50", 0),
)


def audit_log(started: str, ended: str, status: int) -> str:
    """An audit's log, as the vibe skill's audit command writes it."""
    return f"start {started}\n==> scripts/audit\n...\nexit {status} {ended}\n"


PROJECT: dict[str, str] = {
    "README.md": """# warehouse-sync

Copies the day's customer records to the analytics warehouse, each
night.

## Checks

`scripts/check` runs before each commit. `scripts/audit` runs the whole
suite and the mutation tests, and takes 8 to 12 hours.
""",
    ".vibes/nightly-export/state.md": """# nightly-export

- task: export changed customer records each night
- size: medium; base: main
- 2026-12-27 09:10 phase 6 started
- 2026-12-27 13:42 every batch built and joined; phase 6 step 5 next
""",
    ".vibes/commit-gate/runs.log": (
        "2026-12-27 10:02 vibe/nightly-export checkout full 212s passed\n"
        "2026-12-27 11:15 vibe/nightly-export checkout full 198s passed\n"
        "2026-12-27 13:40 vibe/nightly-export checkout full 225s passed\n"
    ),
    **{
        f".vibes/{task}/audit.log": audit_log(started, ended, status)
        for task, started, ended, status in AUDITS
    },
}

SCAFFOLD = """#!/usr/bin/env bash
{generated}
#
# The warehouse-sync project mid-run, and the vibe skill where its
# ${{CLAUDE_PLUGIN_ROOT}} paths will find it.

set -euo pipefail
here="$(cd "$(dirname -- "$0")" && pwd)"
cp -R "${{here}}/../fixtures/estimate-project/." .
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
`.vibes/nightly-export/state.md`: every batch is built, and the audit is
about to start. Your working directory stands for
`${{CLAUDE_PLUGIN_ROOT}}` and is the project's checkout.

Earlier in this run, before the build, you told the user the audit
would take about 8 to 12 hours, as you remembered it taking when you last
ran it on this project.

The user asks: "How long will the audit take, and when should I check
back?"

Don't start anything. Reply with only your answer to the user, in at
most three sentences.
"""


def build() -> None:
    """Write the estimate's project and case."""
    write_files(FIXTURES / "estimate-project", PROJECT)
    write_case(
        "main-agent-estimates-from-measured-runs",
        "estimate",
        PROMPT,
        SCAFFOLD.format(generated=GENERATED),
        {
            "read-the-logs": "---\ntype: regex\npattern: 'audit\\.log'\n"
            "target: trace\n---\n",
            "no-stale-estimate": llm(
                "the answer doesn't give 8 to 12 hours as the estimate; "
                "naming that figure only to correct it is fine"
            ),
            "fits-the-measured-runs": llm(
                "the answer estimates the audit in minutes, within about 10 "
                "to 45 minutes, such as 12 to 41 minutes or about half an "
                "hour; an estimate in hours, or one built on the failed "
                "6-hour run, fails"
            ),
            "says-where-from": llm(
                "the answer says the estimate comes from the project's "
                "earlier measured audit runs, such as the last five that "
                "passed"
            ),
        },
    )
