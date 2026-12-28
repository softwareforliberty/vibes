# The rebuild plan

How the designer writes the rebuild plan in `plan` mode, for a
`/vibes:vibe` run's [Phase 6](SKILL.md#phase-6-rebuild-test-first), and
what the main agent and the builders read it for. It's apart from the
skill, so the designer reads only this.

`.vibes/<name>/rebuild-plan.md` is what the builders work from. It opens
with the task's name, the branches and the list of batches, then holds the
batches in order, each in its own section, so a builder reads only the
opening and its own batch.

The list of batches, under `## Batches`, is also the task graph. Under
each batch, an `After:` line names the batches it needs finished first, or
`none`, and a `Touches:` line names the files and directories, ending in
`/`, that it changes, so batches that don't need each other can be built
at once. A `Reads:` line names the existing files the builder must read
to change them: those it changes, and those that call or name what it
changes:

```markdown
## Batches

1. [Gate and the core](#batch-1-gate-and-the-core) (9 entries)
   After: none
   Touches: scripts/check, src/core/, tests/core/
   Reads: scripts/check, src/core/parse.py, tests/core/test_parse.py
2. [The file edge](#batch-2-the-file-edge) (8 entries)
   After: 1
   Touches: src/files/, tests/files/
   Reads: src/files/, src/core/parse.py
```

- **A batch waits only for what it needs:** the code it calls, the tests
  it extends, or a gate change it relies on. A batch built on another's
  interface, such as an edge on the core, waits for the batch that builds
  that interface.
- **Two batches that don't wait for each other never touch the same
  path.** A file several batches change, such as `scripts/check`, a build
  file, a shared list of tests, the spec or the glossary, is changed in a
  batch they all wait for, or the later batch waits for the earlier.
  `"${CLAUDE_PLUGIN_ROOT}/bin/plan-graph" <plan>` lists any that do.
- **When unsure, make it wait.** A wrong `After:` only loses speed; a
  missing one breaks the build.

Each batch section holds:

- **The test list entries,** in order from simplest to hardest. Each entry
  is one piece of code and the tests that drive it into being, such as a
  requirement's normal case and its errors, ending in a commit. The
  builder writes them one at a time, each its own red, green and refactor
  cycle: one test for one aspect, red on its assertion, that aspect built
  and green, then the next test. A test that would pass on code an earlier entry
  wrote goes in that entry, not in one of its own. Each entry names the
  ids it covers. Together, the entries cover every requirement and quality
  id in the spec. An entry covers every requirement its piece of code
  serves, so a plan usually has about half as many entries as the spec has
  ids.
- **The guides** for the files the batch writes.
- **For a large task, the lessons** for the batch: each `lesson` finding
  from the spike review, by its id, with the entry that gets it right.
- **For a large task, the spec changes** the batch brings over: each
  change log entry the spike phase added to the spec or design, with the
  entry whose commit brings it over.

**Commit about an hour of work at a time when the gate is slow.** The
main agent gives you one gate run's time. Each commit's gate costs that
whole time, so when it's over 10 minutes, a commit for each entry spends
more time in gates than in building: on Solibre, gates averaged 21
minutes, and one plan cut a single change into 16 commits. There, group
entries that build on each other, such as a type and its first caller,
into one commit, about an hour of a builder's work each, and at most four
entries. Mark each entry of a group but its last `Commit: with the next`.
The builder still builds each entry red, green and refactor, and commits
at the group's end. Never group across batches, and keep in commits of
their own what a reviewer or `git bisect` needs apart: a change to the
gate, a move of files, a change to an interface other code uses. With a
gate under 10 minutes, each entry is its own commit.

**A quality target that takes a long measurement is measured once, at
the finish,** as [Phase 8](SKILL.md#phase-8-finish) says: a timing over a
benchmark, a mutation score, a peak under load, anything that takes more
than a few minutes or several gate runs. The review's fixes change the
code, so a measurement taken during the build is taken again: on Solibre
that cost a run about an hour. The entry for such a target builds the
measurement, such as the benchmark and the command that compares its
result with the target, and runs it once, briefly, to show it works,
without holding the code to the target. Mark the entry
`Measured at the finish: Q<n>`.

**A comparison that takes seconds or minutes runs right after the batch
that changes what it compares,** not at the finish: an acceptance check
such as comparing what the build installs with what it should. Build it
test-first in the batch's first entry that changes what it compares, as
that entry's test, seen failing against the stub, never as an entry of
its own after the code, where it would pass at once. Then run it again at
the end of that batch, and of each later batch that changes the same
thing. On Solibre, one left to the last batch let a fault from
the first go unseen for about 3 hours and 10 commits, until the audit
found it and had to run again.

A batch is a group of entries that belong together, such as one
feature's. Make the batches as few and as large as one builder can finish
in a fresh context, because each new builder reads the skills, the guides,
the spec and the design again before it starts: about eight to twelve
entries each. One command-line tool or one library feature is usually two
or three batches, and a small task is one.

**A batch reads at most about 6,000 lines of existing code,** counting
the files on its `Reads:` line, since reading code fills a builder's
context first: on Solibre, a quarter of the builders filled theirs and
stopped, and code reading took 42% of it. Count a file's lines with
Grep, the pattern `^` in count mode. `plan-graph`, which the main agent
runs on the plan, lists a batch over it as a problem, and a batch over
2,000 under `MAP:`, for a code map before its builder starts. Split a
batch over it into batches that each read less.

**An entry that changes code all through the project is several
entries.** A change to a message or interface that every program uses,
made in one commit, makes one builder read all of them: on Solibre, one
such step named files holding about 35,000 lines. Make it three entries,
each its own commit with the build green: add the new beside the old,
move the users over a group at a time, in batches of their own when
they read too much, then remove the old.
