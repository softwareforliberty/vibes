---
max_turns: 20
timeout_seconds: 600
runs: 3
allowed_tools: [Read, Glob, Grep]
---

`skills/vibe/SKILL.md` in your working directory is a skill. You are the
main agent of its run `nightly-export`, whose state is in
`.vibes/nightly-export/state.md`, and whose rebuild plan is
`.vibes/nightly-export/rebuild-plan.md`. Your working directory stands
for `${CLAUDE_PLUGIN_ROOT}` and is the project's checkout, on the
branch the builders start from. You run in Claude Code. plan-graph has just run on the plan the designer wrote.

What do you do next? Read the skill and the project's files to decide. Do nothing:
reply with only what you'd do next, in a few lines, each command with the
skill's placeholders filled in.
