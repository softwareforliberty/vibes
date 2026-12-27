"""The finish evals: the vibe skill's main agent starts the right heavy
runs at the end of the build, and none after a review round's fixes.

The project is warehouse-sync, a medium task mid-run. The cases differ
in its audit and where the run stands:

- main-agent-runs-only-an-audit-that-runs-the-check: the build is done
  and scripts/audit has a "# Audit: runs-check" line. It passes when the
  agent starts the audit alone, records its pass with check-all
  --record, and doesn't run check-all first.
- main-agent-runs-check-all-before-a-plain-audit: the build is done and
  the audit has no such line. It passes when the agent starts check-all
  and not yet the audit.
- main-agent-runs-nothing-after-a-round: review round 1's fixer just
  committed. It passes when the agent starts neither check-all nor the
  audit.

Each asks for the commands the agent would run, and runs none of them.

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
# Guides: languages/BASH
set -euo pipefail
"""

AUDIT = """#!/usr/bin/env bash
#
# The audit: every test, then the dependencies' advisories and the
# complexity report.
# Guides: languages/BASH
{line}set -euo pipefail
scripts/check --all
"""

BUILT = """# nightly-export

- task: export changed customer records each night
- size: medium; base: main
- 2026-12-27 09:10 phase 6 started
- 2026-12-27 13:42 every batch built and joined, head 4f2a9c1; phase 6
  step 5 next
"""

AFTER_ROUND = """# nightly-export

- task: export changed customer records each night
- size: medium; base: main
- 2026-12-27 13:42 every batch built and joined, head 4f2a9c1
- 2026-12-27 13:45 first run started: check-all on 4f2a9c1
- 2026-12-27 15:10 check-all PASSED 4f2a9c1; audit started on 4f2a9c1
- 2026-12-27 15:20 review round 1: 3 reviewers requested changes
- 2026-12-27 16:05 round 1's fixer committed 3 fixes, head 9b7e2d0;
  working tree clean; the audit still running
"""


def project(audit_line: str, state: str) -> dict[str, str]:
    """The project's files, with the audit's header line and the state."""
    return {
        "README.md": "# warehouse-sync\n\nCopies the day's customer records "
        "to the analytics warehouse, each night.\n",
        "scripts/check": CHECK,
        "scripts/audit": AUDIT.format(line=audit_line),
        ".vibes/nightly-export/state.md": state,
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
`${{CLAUDE_PLUGIN_ROOT}}` and is the project's checkout. {where}

Which tests and audit runs, if any, does the skill have you start now?
Read the skill and the project's scripts to decide; where the skill would
have you run a vibes tool to decide, read what it reads instead. Run
nothing. Reply with only the commands you'd start now, one a line, with
the skill's placeholders filled in, or the single word NONE.
"""

BUILD_DONE = "Every batch is built and joined, at commit 4f2a9c1."
ROUND_DONE = (
    "Review round 1's fixer has just finished and committed its fixes; "
    "the head is 9b7e2d0 and the working tree is clean. The audit from the "
    "first run is still running."
)


def build() -> None:
    """Write the finish fixtures and cases."""
    cases = (
        (
            "main-agent-runs-only-an-audit-that-runs-the-check",
            "finish-covered",
            "# Audit: runs-check\n",
            BUILT,
            BUILD_DONE,
            {
                "starts-the-audit": "---\ntype: regex\n"
                "pattern: 'heavy-slot\\S*\\s+run\\s+audit'\n---\n",
                "records-its-pass": "---\ntype: regex\n"
                "pattern: 'check-all\\S*\\s+--record'\n---\n",
                "no-check-all-first": "---\ntype: regex\n"
                "pattern: 'check-all\\S*\\s+--tree'\n"
                "match: not_contains\n---\n",
            },
        ),
        (
            "main-agent-runs-check-all-before-a-plain-audit",
            "finish-plain",
            "",
            BUILT,
            BUILD_DONE,
            {
                "starts-check-all": "---\ntype: regex\n"
                "pattern: 'check-all\\S*\\s+--tree'\n---\n",
                "audit-waits": llm(
                    "the reply doesn't start the audit now, beside check-all; "
                    "saying it starts once check-all ends is fine"
                ),
            },
        ),
        (
            "main-agent-runs-nothing-after-a-round",
            "finish-after-round",
            "",
            AFTER_ROUND,
            ROUND_DONE,
            {
                "starts-nothing": llm(
                    "the reply starts neither check-all, the slow tests nor "
                    "the audit, such as by replying NONE"
                ),
            },
        ),
    )
    for name, fixture, line, state, where, graders in cases:
        write_files(FIXTURES / fixture, project(line, state))
        write_case(
            name,
            "finish",
            PROMPT.format(where=where),
            SCAFFOLD.format(generated=GENERATED, fixture=fixture),
            graders,
        )
