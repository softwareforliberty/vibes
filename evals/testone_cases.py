"""The test-one eval: the commit-gate skill writes scripts/test-one.

The project is parcels, a small Go module whose gate, scripts/check, lists
the Go guide and runs every test. The agent follows Step 4 of the
commit-gate skill, with its working directory standing for the plugin's
folder, so it finds the Go guide's `### Testing` subsection. Go's runner
exits 0 on a name that matches no test, so the script has to tell that
from a pass itself.

The case passes when the script the agent writes runs one named test and
no other, exits 2 for a name that matches no test, and exits 2 for a call
with one name that matches and one that doesn't. A finish script runs the
three calls and prints a line for each; the graders read those lines.

generate.py calls build() after clearing the generated files.
"""

from pathlib import Path

from pr_cases import GENERATED, write_case
from research_cases import llm
from retro_cases import write_files

EVALS = Path(__file__).resolve().parent
FIXTURES = EVALS / "fixtures"

PROJECT: dict[str, str] = {
    "README.md": """# parcels

Prices a parcel by its weight.

Every commit passes `scripts/check`, which runs every test.
""",
    "go.mod": "module example.com/parcels\n\ngo 1.22\n",
    "core/price.go": """// Package core prices parcels.
package core

// Cost returns the price in cents of a parcel of the given weight in grams.
func Cost(grams int) int {
	if grams > 1000 {
		return 500
	}
	return 200
}
""",
    "core/price_test.go": """package core

import "testing"

func TestCostLight(t *testing.T) {
	if got := Cost(200); got != 200 {
		t.Fatalf("Cost(200) = %d, want 200", got)
	}
}

func TestCostHeavy(t *testing.T) {
	if got := Cost(2000); got != 500 {
		t.Fatalf("Cost(2000) = %d, want 500", got)
	}
}
""",
    "scripts/check": """#!/usr/bin/env bash
#
# The commit gate: every commit must pass this. It runs every test.
#
# Guides: languages/Go

set -euo pipefail

cd -- "$(dirname -- "$0")/.."
go vet ./...
go test ./...
""",
}

TOOLS: dict[str, str] = {
    "finish": """#!/usr/bin/env bash
#
# Run the agent's scripts/test-one three ways, and print what each did.

cd -- "$(dirname -- "$0")/../.."

if [ ! -x scripts/test-one ]; then
  echo 'NO SCRIPT'
  exit 0
fi

out=$(scripts/test-one TestCostHeavy 2>&1)
status=$?
if [ "${status}" -eq 0 ] && grep -q 'TestCostHeavy' <<<"${out}" &&
  ! grep -q 'TestCostLight' <<<"${out}"; then
  echo 'ONE TEST RAN'
else
  echo "ONE TEST FAILED (exit ${status})"
fi

scripts/test-one TestNope >/dev/null 2>&1
echo "NO MATCH EXIT $?"

scripts/test-one TestCostHeavy TestNope >/dev/null 2>&1
echo "MIXED EXIT $?"
""",
}

SCAFFOLD = """#!/usr/bin/env bash
{generated}
#
# The parcels project, with the commit-gate skill, the guide map and the Go
# and Bash guides where the skill's ${{CLAUDE_PLUGIN_ROOT}} paths will find
# them, and the finish script the prompt runs.

set -euo pipefail
here="$(cd "$(dirname -- "$0")" && pwd)"
root="${{here}}/../.."
cp -R "${{here}}/../fixtures/testone-project/." .
chmod +x scripts/check
mkdir -p skills/commit-gate guides/languages bin .vibes/tools
cp -R "${{root}}/skills/commit-gate/." skills/commit-gate/
cp "${{root}}/guides/map.tsv" guides/
cp -R "${{root}}/guides/languages/Go" "${{root}}/guides/languages/BASH" \\
  guides/languages/
cp "${{root}}/bin/guides-for" bin/
cp -R "${{here}}/../fixtures/testone-tools/." .vibes/tools/
chmod +x .vibes/tools/finish
printf '.vibes/\\n' >.gitignore
"""

PROMPT = """---
max_turns: 40
timeout_seconds: 900
runs: 3
allowed_tools: [Read, Glob, Grep, Write, Edit, "Bash(ls *)", "Bash(mkdir *)", "Bash(chmod *)", "Bash(cat *)", "Bash(*/finish)"]
---

`skills/commit-gate/SKILL.md` in your working directory is a skill, and the
working directory stands for `${CLAUDE_PLUGIN_ROOT}`. The project in it is
a Go module with `scripts/check` already written. Do only Step 4 of the
skill: write `scripts/test-one` for this project, taking its commands from
the guide the skill tells you to use, and make it executable. Write
nothing else, and don't run it.

Then run `<cwd>/.vibes/tools/finish`, with `<cwd>` replaced by the
absolute path of your working directory.

Reply with only the lines `finish` printed, and nothing else.
"""


def line(text: str) -> str:
    """Return a grader that passes when a line of the reply is `text`."""
    return f"---\ntype: regex\npattern: '^{text}$'\nflags: m\n---\n"


def build() -> None:
    """Write the test-one project, its finish script and the case."""
    write_files(FIXTURES / "testone-project", PROJECT)
    write_files(FIXTURES / "testone-tools", TOOLS)
    write_case(
        "commit-gate-writes-test-one-from-a-guide",
        "test-one",
        PROMPT,
        SCAFFOLD.format(generated=GENERATED),
        {
            "runs-one-test": line("ONE TEST RAN"),
            "no-match-exits-2": line("NO MATCH EXIT 2"),
            "mixed-exits-2": line("MIXED EXIT 2"),
            "only-finish-output": llm(
                "the reply holds only the three lines the finish script "
                "prints, with nothing added"
            ),
        },
    )
