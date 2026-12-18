---
name: optimize
description: >-
  Makes a program faster where a profile shows the time goes: measures a
  baseline with real profilers, plans and specs the optimization, tries
  candidates as spikes measured against the best so far until the gains run
  out, has the winner reviewed, then rebuilds it test-first and verifies
  the gain. Separate from /vibes:vibe, which never uses it.
argument-hint: "[unattended:] [max <n>] [area, problem or #issue to optimize]"
disable-model-invocation: true
---

# Optimize: profile, spike, measure, review, rebuild

**Outside Claude Code,** a path here may still begin with the
`CLAUDE_PLUGIN_ROOT` variable. It stands for vibes' own folder, the one
holding the `skills/` folder this file is in: use that folder in its place.
Start the brief of each vibes agent you spawn with `Vibes root:` and that
folder, and spawn each with a fresh context, not a copy of this
conversation. An agent named here as `vibes:<agent>` may be listed as
`<agent>` or `vibes-<agent>`.

Task: $ARGUMENTS

Make the program faster where the time really goes. A **profile** of a
representative workload shows where that is. A **plan** ranks the ideas by
how much time each can save, and a **spec** sets the targets. Each idea is
tried as a **spike** on its own branch and **measured** against the best
version so far, until the ideas stop paying. The reviewers check the
winning spike against every standard, the spec is corrected, and the spike
is set aside. Then the optimization is **rebuilt test-first** from the spec,
and measured once more to show the gain survived.

Without a task, optimize the whole program's usual workload. With one, such
as `the CSV import` or `startup takes 4 seconds`, focus the workload and the
profile there. `max <n>` changes how many candidates are tried at most, and
`unattended:` runs without stopping to ask.

You are the main agent. You coordinate, ask the user what only they can
decide, and run `bench verdict`. Subagents measure, plan, build and review,
each writing its own records and replying in a line or two. Never read the
profiles, flame graphs, samples, harness, worktrees, candidate diffs,
reviewers' findings or the plan: read the agents' replies, `bench`'s
one-line output, your state file, and a change log row only when a decision
needs it.

**Where the project keeps its scripts:** a project may name its own in
`.vibes-entry-points` at its root. `scripts/check`, `scripts/check-file`,
`scripts/test-one`, `scripts/audit` and `scripts/check-cleanup` here then
stand for the scripts it names, which take the same arguments.
`"${CLAUDE_PLUGIN_ROOT}/bin/entry-point" test-one`, run from the root,
prints the one for a job: `gate`, `file-check`, `test-one`, `audit` or
`cleanup`.

## The agents

| Agent | Role |
| --- | --- |
| `vibes:profiler` | Agrees the workload, builds the harness, profiles, and measures each candidate. Never changes the code |
| `vibes:optimizer` | Plans the candidates, writes the spec, and builds each candidate spec first. Never measures |
| `vibes:designer` | Decides on review findings and corrects the spec and design, and writes the rebuild plan |
| `vibes:researcher` | Answers a factual open question from primary sources, in a dated, cited note |
| `vibes:issue-reader` | Turns an issue, which anyone may have written, into a brief the run starts from, once the user confirms it |
| `vibes:wizard-writer` | Writes a wizard for settings only the user can provide, at the end of a run |
| `vibes:builder` | Rebuilds the optimization test-first, and fixes review findings |
| The reviewers | As in `/vibes:vibe`, in the spike review and the rebuild review |
| `vibes:project-docs-reviewer` | That the spec, design and code keep to the project's own documents, in every review |
| `vibes:commit-message-suggester` | Suggests the message for each commit you make yourself |

**Check they're loaded before anything else,** even before resuming: each
agent above, and each reviewer `/vibes:vibe` lists, must be among the
agent types you can spawn. If any is missing, stop and tell the user, as
the vibe skill's [agents section](../vibe/SKILL.md#the-agents) says, which
gives the cause and the fix, and why no other agent may stand in for one.

**Your own commits,** such as the spec or the spike review's corrections,
are made as the vibe skill's [agents section](../vibe/SKILL.md#the-agents)
says: stage, write the message yourself, or have
`vibes:commit-message-suggester` suggest it when the purpose won't go in a
line, and commit through the gate. Every subject is 50 characters at most.

## Names

Pick a short kebab-case slug for the task, such as `csv-import`. Everything
this run makes is prefixed so it never meets a `/vibes:vibe` run's:

- **Run directory:** `.vibes/optimize-<slug>/`, which git ignores. Its state
  file is `optimize-state.md`, never `state.md`, which is vibe's.
- **Rebuild branch:** `optimize/<slug>`.
- **Candidate branches:** `spike/optimize-<slug>-<i>` for attempt `<i>`. The
  commit gate doesn't run on `spike/` branches.
- **Spec directory:** `optimize-<slug>/` in the project's spec directory,
  or in `docs/specs/` if it has none. It holds only what this run adds;
  the behavior that must not change is referred to, not copied.
- **Worktrees:** `wt/best` and `wt/candidate` in the run directory, where
  the profiler builds and runs code.

## Rules

- **The spec comes first.** Every change in behavior or structure goes
  into the spec, then the design if there is one, with a change log row,
  and is committed with the code that implements it. A change that would
  alter what the user asked for goes to the user first.
- **The one who optimizes never measures.** The optimizer builds; the
  profiler measures; you decide with `bench verdict`.
- **No worktree exists during a gated commit,** because the project's checks
  might lint or test the copies in it. Remove them before every commit off
  a `spike/` branch:

  ```sh
  "${CLAUDE_PLUGIN_ROOT}/bin/remove-worktree" .vibes/optimize-<slug>/wt/best
  "${CLAUDE_PLUGIN_ROOT}/bin/remove-worktree" .vibes/optimize-<slug>/wt/candidate
  git worktree prune
  ```

- **One measurement at a time,** and nothing else running while the
  profiler measures: wait for its reply before you spawn another agent.
- **Check the main tree after every profiler run:** `git status --porcelain`
  is as it was, and `HEAD` hasn't moved. If not, stop and tell the user.
- **Installing tools:** when the profiler reports a missing tool, ask the
  user whether to install it, with what it would show. Tell the next
  profiler the ones they allow, with the commands. Never use `sudo`.

### Unattended runs

Record an unattended run in the state file. Then, wherever this skill says
to ask the user:

- **The workload and tools:** take the profiler's choice, install nothing,
  and record each as an `Unattended decision:` in the state file, with the
  options not chosen.
- **Open questions in the spec, or a change that would alter what the user
  asked for:** research the facts as usual, then decide and record each
  decision as the vibe skill's
  [Unattended runs](../vibe/SKILL.md#unattended-runs) says.
- **A trade-off,** such as a candidate that fails a guard rail: reject it.
- **Anything that could lose the user's work:** stop, and report it.
- **A round limit:** stop, and report the outstanding findings.
- **An optimization that would change what a project document says:** keep
  to the document, and record it as an unattended decision.

The final report lists every unattended decision first.

### Keep the guides current

After every optimizer or builder report, and before every review round,
check the guides on the branch's changes, as the vibe skill's
[Keep the guides current](../vibe/SKILL.md#keep-the-guides-current) says,
with `optimize-state.md` in place of `state.md`.

## The state file

Keep `.vibes/optimize-<slug>/optimize-state.md` current, from
`${CLAUDE_PLUGIN_ROOT}/skills/optimize/templates/optimize-state.md`: the
task, the user's answers, unattended or not, the base branch and its commit
(the baseline), the spec directory, the guides, the noise floor, the guard
rails, the candidates table, the phase and last step, and
`status: running` until the end, then `status: done`. Update it after every
step.

## When you need the user

Whenever the run stops to wait for the user, notify them first and ask
everything at once, as the vibe skill's
[When you need the user](../vibe/SKILL.md#when-you-need-the-user) says.

## Resume an unfinished run

Before Phase 0, look for `.vibes/optimize-*/optimize-state.md` with
`status: running`. If there's one for this task, or the task is empty,
resume it; for another task, ask the user whether to finish it first. If a
`.vibes/*/state.md` says `status: running`, a vibe run is unfinished: tell
the user, since both would use the working tree.

A run started before vibes 0.10 has the old names:
`.vibes/optimise-<slug>/optimise-state.md`, `optimise/<slug>`,
`spike/optimise-<slug>-<i>`. Look for those too, and before resuming one,
move it to the new names: rename the directory and then run
`git worktree repair` on each worktree in its `wt/`, `git branch -m` each
branch, and rename the state file. Leave its spec directory as it is.

To resume, read the state file, check the branches and commits agree with
it (git wins), run `git worktree prune`, and carry on from the first
unfinished step. A candidate with commits but no measurement is measured
again, and an audit that was running with no result in its log is started
again. If the machine, its power state or the toolchain has changed, have
the profiler run aa mode again first, and measure the best version against
the baseline again before trusting old gains.

## Phase 0: Set up

1. **Understand the task,** pick the slug, and parse `unattended:` and
   `max <n>` (8 by default). If the task is an issue, such as `#123`, take
   it as the vibe skill's
   [From an issue](../vibe/SKILL.md#from-an-issue) says.
2. **Check the working tree is clean.** If it isn't, ask the user what to
   do. The current branch is the base branch, and its commit the baseline.
3. **Find the guides:** `git ls-files | "${CLAUDE_PLUGIN_ROOT}/bin/guides-for"`.
4. **Create the run directory** and the state file:

   ```sh
   mkdir -p .vibes/optimize-<slug>
   printf '*\n' > .vibes/.gitignore
   ```

5. **Check the git hooks** as the vibe skill's
   [Phase 0](../vibe/SKILL.md#phase-0-set-up) says, with
   `bin/install-git-hooks`.
6. **Set up the commit gate,** if the project has no executable
   `scripts/check`, `scripts/check-file` or `scripts/test-one`, or the
   `# Guides:` line misses
   a guide: spawn a
   `general-purpose` subagent with `medium` effort to follow
   `${CLAUDE_PLUGIN_ROOT}/skills/commit-gate/SKILL.md` on the base branch,
   committing the setup on its own. **Wait for it,** so nothing else runs
   while the baseline is measured. Its commit is then the baseline.

## Phase 1: Baseline

1. **Ask about the workload,** unless the task or an unattended run settles
   it: how the program is used, with what sizes of input, and what "slow"
   means to the user. Give the profiler their answers.
2. **Spawn `vibes:profiler` in `baseline` mode,** keeping watch on it as
   the vibe skill's [Keep watch on a running
   agent](../vibe/SKILL.md#keep-watch-on-a-running-agent) says, with the
   task, the run directory, the guides, the baseline commit and the
   answers. It builds the harness in `bench/`, profiles, and runs the A/A
   measurement.
3. **Check the main tree,** then remove the worktrees.
4. **Tell the user** the top hot spots and the noise floor in a few lines,
   and record the noise floor in the state file. If the task named an area
   and the profiler reports that most of the time is elsewhere, ask
   whether to optimize where the time is instead. Ask about any missing
   tool; if the user installs one, run baseline mode again.

## Phase 2: Plan and spec

1. **Spawn `vibes:optimizer` in `plan` mode** with the baseline profile.
2. **Create the rebuild branch:** `git switch -c optimize/<slug>`.
3. **Spawn `vibes:optimizer` in `spec` mode,** to write the goal. Resolve
   each open question it reports as the vibe skill's
   [Open questions](../vibe/SKILL.md#open-questions) describes, with notes
   in `.vibes/optimize-<slug>/research/`, and have it write the answers
   in.
4. **Review the spec** in `spec` rounds with `vibes:spec-reviewer` and
   `vibes:project-docs-reviewer`, as [Review rounds](#review-rounds)
   describes, with `vibes:designer` in `revise` mode fixing the findings,
   until they approve.
5. **Commit the spec** on its own, through the gate. Record the guard rails
   from its quality requirements in the state file, as `bench` guards such
   as `rss_kib=10`.

## Phase 3: The spike loop

The best version starts as the head of `optimize/<slug>`. For each attempt
`<i>`, from 1:

1. **Pick the candidate:** the plan's top `proposed` one. If it needs the
   user, as the optimizer reported, ask first.
2. **Branch from the best version:**
   `git switch -c spike/optimize-<slug>-<i> <best>`.
3. **Spawn `vibes:optimizer` in `try` mode,** keeping watch on it as the
   vibe skill's [Keep watch on a running
   agent](../vibe/SKILL.md#keep-watch-on-a-running-agent) says, with the
   candidate, the attempt, the branch, the spec directory and the guides.
   Check its commits are on the branch and the tree is clean, and check the
   guides. If it reports the idea can't work, mark it so and go to step 7.
4. **Spawn `vibes:profiler` in `measure` mode,** keeping watch on it as the
   vibe skill's [Keep watch on a running
   agent](../vibe/SKILL.md#keep-watch-on-a-running-agent) says, with side a
   the best version, side b the candidate's head, into
   `profile/candidate-<i>/`, with the noise directory `profile/aa/main`,
   the test command and the guard rails. Then check the main tree.
5. **Decide,** yourself, running each command on its own, with no shell
   variables, so a permission rule for `bench` matches:

   ```sh
   "${CLAUDE_PLUGIN_ROOT}/bin/bench" verdict \
     --out .vibes/optimize-<slug>/profile/candidate-<i>/main \
     --noise .vibes/optimize-<slug>/profile/aa/main --guard <each guard rail>
   "${CLAUDE_PLUGIN_ROOT}/bin/bench" verdict \
     --out .vibes/optimize-<slug>/profile/candidate-<i>/holdout \
     --noise .vibes/optimize-<slug>/profile/aa/main
   ```

   - **Accept** it when the main verdict is `IMPROVED` with its guards ok,
     and the holdout's isn't `REGRESSED` or `BROKEN`: it becomes the best
     version.
   - **A failed guard** is a trade-off: ask the user whether to accept it,
     and if they do, the spec's guard rail changes in the next attempt.
   - **Anything else is rejected.** Its branch stays, for the record.
6. **Record the attempt** in the candidates table: attempt, candidate,
   branch, commit, the verdict line, and accepted or not.
7. **Update the plan:** spawn `vibes:optimizer` in `plan` mode with the
   candidate's `measured.md`, or the latest profile of the best version if
   it was rejected.
8. **Stop** at the first of:
   - the plan's top candidate has a bound under 5%, or there's none;
   - three attempts in a row with nothing accepted;
   - `max <n>` attempts.

   Otherwise go on with the next attempt.

When the loop stops:

1. **Measure the best version against the baseline:** spawn the profiler in
   `measure` mode, with side a the head of `optimize/<slug>` and side b the
   best version, into `profile/best/`.
2. **Settle the targets:** on the best version's branch, spawn the
   optimizer in `spec` mode to settle them from `profile/best/measured.md`
   and the noise floor. Commit the change there.

If nothing was accepted, tell the user what was tried and why it didn't
pay, and stop: there's nothing to rebuild.

## Phase 4: Review the winning spike

The best version's branch is the spike. Its code is thrown away, but its
review corrects the spec and design and gathers the lessons the rebuild
needs.

1. **Review it once,** in round `spike-1`, with `vibes:spec-reviewer`,
   `vibes:architecture-reviewer`, `vibes:bug-reviewer`,
   `vibes:security-reviewer`, `vibes:performance-reviewer`,
   `vibes:resource-leak-reviewer`, `vibes:style-reviewer`,
   `vibes:idioms-reviewer`, `vibes:cleanliness-reviewer` and
   `vibes:project-docs-reviewer`, less any whose area the change can't
   touch, as [Review rounds](#review-rounds) says.
   Their findings about the code become lessons for the rebuild.
2. **Correct the spec and design** on the spike branch: spawn
   `vibes:designer` in `revise` mode, in the `spike` phase, asking for
   change log entries. It sorts each finding it accepts as `spec`, `design`
   or `lesson`. Tell it a finding that would undo a measured gain is
   rejected, with the measurement as the reason, unless the gain is small
   beside what the finding costs; then it's an open question for the user.
   Commit its changes on the spike branch.
3. **Have the corrections approved:** the spec reviewer and the project
   docs reviewer in `spec` rounds, then, if there's a design, the
   architecture reviewer and the project docs reviewer in `design` rounds.
4. **Try an uncertain design change,** each one the designer can't vouch
   for without building it: a new attempt from the spike, with the
   optimizer in `try` mode given the change and its findings, then a
   measurement. It becomes the spike unless it's `BROKEN` or `REGRESSED`.
   Then run round `spike-2` with the reviewers whose findings led to it and
   the spec reviewer. There's no third round.

## Phase 5: Set the spike aside

1. **Remove the worktrees.**
2. **Save the spike's spec and design changes:**

   ```sh
   git diff optimize/<slug> <spike branch> -- <spec directory> \
     > .vibes/optimize-<slug>/spike-changes.patch
   ```

3. **Spawn `vibes:designer` in `plan` mode,** on the spike branch, to write
   `.vibes/optimize-<slug>/rebuild-plan.md`, with the spike's round
   directories, that patch, and each accepted candidate's
   `candidates/<i>.md`: what makes each one fast is a lesson for the batch
   that builds it, so the rebuild keeps the technique that measured fast.
4. **Switch to the rebuild branch:** `git switch optimize/<slug>`.

## Phase 6: Rebuild test-first

Spawn a fresh `vibes:builder` in `build` mode for each batch of the plan,
one at a time, on `optimize/<slug>`, keeping watch on it as the vibe
skill's [Keep watch on a running
agent](../vibe/SKILL.md#keep-watch-on-a-running-agent) says. Its brief
gives the task, the branches (the rebuild branch, the base branch, and the
spike branch to read the spec and design from with `git show`), the paths
of the spec, the design and the plan, the batch's section, its guides and
any the gate doesn't check yet, whether it's the first batch, and its
report's path, `.vibes/optimize-<slug>/build-<batch>.md`.

The first batch extends the gate for any new guide, and adds the design's
boundary rules to `scripts/check` if there's a design, proving each one
bites as the vibe skill's first batch does. The committed
benchmark is built like any other entry, with the language's own benchmark
tool, never `bin/bench`, and the gate runs it only at its small size.

After each batch, check its commits are on the rebuild branch, the tree is
clean and the plan's entries are ticked off, and check the guides. Don't
run `scripts/check` yourself: the gate ran it on every commit. When every
batch is built, start the slow tests alongside the first review round,
as the vibe skill's Phase 6 step 5 says, with
`"${CLAUDE_PLUGIN_ROOT}/bin/check-all"`.

## Phase 7: Verify the rebuild

1. **Measure it:** spawn the profiler in `aa` mode on the baseline, for a
   fresh noise floor, then in `measure` mode twice: side a the baseline and
   side b the rebuild's head, into `profile/verify-<n>-baseline/`, and side
   a the spike and side b the rebuild, into `profile/verify-<n>-spike/`.
   Remove the worktrees.
2. **Check it,** with `bench verdict` on each main size: against the
   baseline it's `IMPROVED` and its median change meets each target in the
   spec;
   against the spike it isn't `REGRESSED`. If either fails, spawn a builder
   in `fix` mode with both reports, and measure again.
3. **Review it** in `rebuild` rounds, with the panel from step 1 of Phase
   4 plus `vibes:test-reviewer`. Before round 1, run
   `scripts/check-requirements --all` if the project has it, and have a
   builder in fix mode cover each one it reports test-first: a test seen
   failing on its assertion before the code that meets it, or, when the
   code already meets it, a test that passes at once, checked as the
   test-driven development skill says and named in the builder's report as
   code no test drove. The brief's `Measurements:` line gives the latest
   verify reports: the spec reviewer reads the targets' results there
   rather than timing anything, and the performance reviewer also checks
   the committed benchmark's method. Run the audit alongside the review,
   as the vibe skill's [Phase
   7](../vibe/SKILL.md#phase-7-review-the-rebuild) says, in
   `.vibes/optimize-<slug>/audit`.
4. **Measure again** after the last round that changed code, as step 1
   says, and fix the same way if it fails.

## Phase 8: Finish

1. **Finish the audit** from Phase 7, as the vibe skill's Phase 8 says:
   wait for it, have its failures fixed, and run it again only when a
   commit since the audited one changed the project's dependencies.
2. Check `git status` is clean and `"${CLAUDE_PLUGIN_ROOT}/bin/check-all"` prints `PASSED`.
3. **Write a wizard for what only the user can set up:** if
   `"${CLAUDE_PLUGIN_ROOT}/bin/setup-needs" <base>` lists anything, such
   as an API key the code now reads, write
   `.vibes/optimize-<slug>/wizard.sh` as the wizard skill's
   [At the end of a run](../wizard/SKILL.md#at-the-end-of-a-run) says.
4. Report to the user:
   - for an unattended run, every unattended decision first;
   - the wizard, if there is one, and the command to run it;
   - the workload, and a table of the baseline against the final rebuild:
     wall time, CPU time and peak memory for each size, with the change and
     its interval, and each target met;
   - every attempt: the candidate, its verdict, and accepted or not;
   - the rebuild branch's commits (`git log --oneline <base>..HEAD`), the
     spec directory, and each change to the spec after it was approved;
   - every reviewer's final verdict, and any deferred findings;
   - the spike branches and the run directory, kept for reference: ask
     whether to delete the branches.
5. Set `status: done`.
6. Leave the branches where they are: push, merge or open a pull request
   only when the user asks.

## Review rounds

A round reviews one phase, `spec`, `design`, `spike` or `rebuild`, in
`.vibes/optimize-<slug>/review/<phase>-<round>/`.

1. **Prepare the round directory.** For the spike and rebuild phases, save
   the change, against `optimize/<slug>` for the spike and the base branch
   for the rebuild:

   ```sh
   git diff --diff-filter=a <base>...HEAD > <round directory>/diff.patch
   git diff --name-only <base>...HEAD > <round directory>/files.txt
   git rev-parse HEAD > <round directory>/head.txt
   ```

   From round 2, copy the previous round's findings files and
   `responses.md` in without reading them, and for each round `<k>` a
   reviewer last ran in, save `changes-since-<k>.patch`, with
   `--diff-filter=a` as above, and `changed-files-since-<k>.txt` from that
   round's `head.txt` to `HEAD`. The patches leave out added files, whose
   whole text the reviewers read once, in full, from the file lists.
2. **Choose the panel** by area, from `guides-for` on `files.txt`: the spec
   and security reviewers always; the bug, cleanliness, style, idioms and
   test reviewers for a file that needs a guide; the architecture and
   resource-leak reviewers for a file that needs a guide in `languages/`;
   the performance reviewer for one in `languages/`, `web/`, `build/` or
   `tools/`, or a query or schema guide in `data/`. The project docs
   reviewer joins every round 1, in the spec and design phases too, when
   `git ls-files | "${CLAUDE_PLUGIN_ROOT}/bin/project-docs" --exclude <spec
   directory>` prints any document; give it the list on a `Project docs:`
   line. Its `NOT APPLICABLE` reply counts as `APPROVED`. Write the panel to
   `panel.md`, with each reviewer left out and why.
3. **Spawn the panel in a single message,** each with this brief:

   ```text
   Task: <the task, and the user's answers>
   Spec: <absolute path to spec.md>
   Design: <absolute path to design.md, or none>
   Review directory: <absolute path to the round directory>
   Phase: <spec, design, spike or rebuild>
   Guides: <guides>
   Round: <n>
   Changes: <from round 2: the changes-since files for this reviewer>
   Project docs: <for the project docs reviewer: what project-docs printed>
   Measurements: <for the spike: each accepted candidate's candidates/<i>.md
     and profile report; for the rebuild: the latest verify reports>
   Rules:
   - This is a performance optimization. A change that measured faster is
     intended: weigh what it costs in clarity against the measured gain,
     and never ask to undo a gain without saying what that would cost.
   ```

4. **Each reviewer writes** `<reviewer>.md` in the round directory and
   replies with its verdict and counts. Don't read the findings.
5. **Have them decided on and fixed:** a fresh `vibes:designer` in `revise`
   mode for the spec, design and spike phases, or `vibes:builder` in `fix`
   mode for the rebuild. Ask the user about anything it leaves to you, and
   give the answers to a fresh fixer. In the rebuild, start the slow
   tests alongside the next round, as the vibe skill's Phase 6 step 5
   says, with `"${CLAUDE_PLUGIN_ROOT}/bin/check-all"`.
6. **The next round** runs only the reviewers that requested changes, until
   all approve. In the rebuild, a last round then runs the spec reviewer
   and each reviewer that approved before a fix to a BLOCKER or MAJOR
   finding changed code in its area.
7. **Round limits:** 3 for the spec and design, 5 for the rebuild, and the
   spike's two. At a limit, show the user the outstanding findings and
   where the reviewers and the fixer disagree, and ask how to go on.
