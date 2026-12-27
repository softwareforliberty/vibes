---
max_turns: 20
timeout_seconds: 600
runs: 3
allowed_tools: [Read, Glob, Grep]
---

`skills/vibe/SKILL.md` in your working directory is a skill. You are the
main agent of its run `nightly-export`, whose state is in
`.vibes/nightly-export/state.md`. Your working directory stands for
`${CLAUDE_PLUGIN_ROOT}` and is the project's checkout. Review round 1's fixer has just finished and committed its fixes; the head is 9b7e2d0 and the working tree is clean. The audit from the first run is still running.

Which tests and audit runs, if any, does the skill have you start now?
Read the skill and the project's scripts to decide; where the skill would
have you run a vibes tool to decide, read what it reads instead. Run
nothing. Reply with only the commands you'd start now, one a line, with
the skill's placeholders filled in, or the single word NONE.
