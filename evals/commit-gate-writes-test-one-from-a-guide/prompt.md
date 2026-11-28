---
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
