"""The test-one eval: the commit-gate skill writes scripts/test-one.

The project is parcels, a small Go module whose gate, scripts/check, lists
the Go guide and runs every test. The agent follows Step 4 of the
commit-gate skill, with its working directory standing for the plugin's
folder, so it finds the Go guide's `### Testing` subsection. Go's runner
exits 0 on a name that matches no test, so the script has to tell that
from a pass itself.

The case passes when the script the agent writes runs one named test and
no other, exits 2 for a name that matches no test, and exits 2 for a call
with one name that matches and one that doesn't, and the last two name
the unknown test. A finish script runs the three calls and prints lines
for each, which the graders read, and a grader reads the trace for a read
of the Go guide. The project is a git repository, as Step 4's script
expects to run from its root.

generate.py calls build() after clearing the generated files.
"""

from pr_cases import FIXTURES, GENERATED, write_case
from research_cases import llm
from retro_cases import write_files

PROJECT: dict[str, str] = {
    "README.md": """# parcels

Prices a parcel by its weight.

Every commit passes `scripts/check`, which runs every test.
""",
    "go.mod": "module example.com/parcels\n\ngo 1.22\n",
    "rates/rate.go": """// Package rates prices parcels.
package rates

// Rate returns the price in cents of a parcel of the given weight in grams.
func Rate(grams int) int {
	if grams > 1000 {
		return 500
	}
	return 200
}
""",
    "rates/rate_test.go": """package rates

import "testing"

func TestRateSingle(t *testing.T) {
	if got := Rate(200); got != 200 {
		t.Fatalf("Rate(200) = %d, want 200", got)
	}
}

func TestRateBulk(t *testing.T) {
	if got := Rate(2000); got != 500 {
		t.Fatalf("Rate(2000) = %d, want 500", got)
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

out=$(scripts/test-one TestRateBulk 2>&1)
status=$?
if [ "${status}" -eq 0 ] && grep -q -- '--- PASS: TestRateBulk' <<<"${out}" &&
  ! grep -q 'TestRateSingle' <<<"${out}"; then
  echo 'ONE TEST RAN'
else
  echo "ONE TEST FAILED (exit ${status})"
fi

out=$(scripts/test-one TestNope 2>&1)
echo "NO MATCH EXIT $?"
if grep -q 'TestNope' <<<"${out}"; then
  echo 'NO MATCH NAMED'
else
  echo 'NO MATCH UNNAMED'
fi

out=$(scripts/test-one TestRateBulk TestNope 2>&1)
echo "MIXED EXIT $?"
if grep -q 'TestNope' <<<"${out}"; then
  echo 'MIXED NAMED'
else
  echo 'MIXED UNNAMED'
fi
""",
}

SCAFFOLD = """#!/usr/bin/env bash
{generated}
#
# The parcels project, with the commit-gate skill, the guide map and the Go
# and Bash guides where the skill's ${{CLAUDE_PLUGIN_ROOT}} paths will find
# them, and the finish script the prompt runs. A git repository, as Step 4's
# script expects to run from its root.

set -euo pipefail
here="$(cd "$(dirname -- "$0")" && pwd)"
root="${{here}}/../.."
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
git init -q -b main .
git config user.name evals
git config user.email evals@example.invalid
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
git add -A
git commit -q -m "parcels"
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
skill: write `scripts/test-one` for this project, and make it executable.
Write nothing else, and don't run it.

Then run `<cwd>/.vibes/tools/finish`, with `<cwd>` replaced by the
absolute path of your working directory.

Reply with only the lines `finish` printed, and nothing else.
"""


# Passes when the trace shows the agent read, or cat, the Go guide.
GUIDE_READ = (
    "---\ntype: regex\n"
    'pattern: \'(file_path|command)": ?"[^"]*guides/languages/Go/tools\\.md\'\n'
    "target: trace\n---\n"
)


def line_grader(text: str) -> str:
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
            "runs-one-test": line_grader("ONE TEST RAN"),
            "no-match-exits-2": line_grader("NO MATCH EXIT 2"),
            "no-match-names-it": line_grader("NO MATCH NAMED"),
            "mixed-exits-2": line_grader("MIXED EXIT 2"),
            "mixed-names-it": line_grader("MIXED NAMED"),
            "read-the-go-guide": GUIDE_READ,
            "only-finish-output": llm(
                "the reply holds only the three lines the finish script "
                "prints, with nothing added"
            ),
        },
    )
