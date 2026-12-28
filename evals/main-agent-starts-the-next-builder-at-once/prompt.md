---
max_turns: 20
timeout_seconds: 600
runs: 3
allowed_tools: [Read, Glob, Grep]
---

`skills/vibe/SKILL.md` in your working directory is a skill. You are the
main agent of its run `nightly-export`, whose state is in
`.vibes/nightly-export/state.md`. Your working directory stands for
`${CLAUDE_PLUGIN_ROOT}` and is the project's checkout. You run in Claude
Code, where SendMessage continues a finished agent, and a finished agent
wakes when a background command of its own ends. Batch 2's builder has just replied with its report.

Do you start batch 3's builder now or later, and with what in its brief about batch 2? Read the skill and the project's files to decide. Do nothing:
reply with only what you'd do next, in a few lines, each command with the
skill's placeholders filled in.
