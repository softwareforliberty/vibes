# Changelog

Every release of the vibes plugin, newest first. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html): while the major
version is 0, a minor release may change how the workflow, the gate or the
guides behave, and says so under **Changed**.

## [Unreleased]

## [0.23.0] - 2026-12-30

### Added

- **`bin/plugin-current` says whether a session runs the installed
  vibes,** and the vibe checks it before each phase and batch, telling
  its user to run `/reload-plugins` when a newer copy is installed. On
  Solibre, two runs went on with 0.21.2's scripts after 0.22.0 was out.

### Changed

- **Two agents that write files never share a checkout:** each but one
  gets a worker worktree of its own. On Solibre, a documents builder's
  commit beside a code builder's work took a 550 second light gate on
  the other's C++, and was refused twice.

### Fixed

- **`bin/rules-bite` no longer leaves worktrees behind when it's killed.**
  It now cleans up on SIGHUP as well as SIGTERM, and each run first
  removes the worktrees a run killed outright left, as its pid file shows.
  On Solibre, four were left from three stopped runs, about 170 MB,
  registered for two days.

## [0.22.0] - 2026-12-30

### Added

- **`bin/watch-gate --log <file>` watches an audit's log,** and the vibe
  starts a fixer at the audit's first failed check, not at its end. On
  Solibre, a broken image build showed 3 minutes into an 89 minute
  audit; its fix took 17 to 18 minutes, which now overlaps the rest.

### Changed

- **A builder that splits its work into several commits runs the quick
  checks on each part,** not once over all of it, so a light gate can
  reuse the pass. And it fixes every finding of a full gate's failure,
  even in files it never opened.
- **Every fixer writes a report,** `.vibes/<task>/build-fix-<n>.md`: what
  it took, what it changed for each, what it left and why, and what it ran
  to check. On files-app, a fixer that wrote none left only the re-audit
  to tell which of two fixes it made.

## [0.21.2] - 2026-12-29

### Changed

- **After a clean mid-run rebase, `bin/rules-bite --changed-between
  <fork point> <base>` proves again only the breaches the base's own
  changes could affect,** not every one the branch could. A branch that
  changed its gate's rules proved all of them at each rebase: on
  files-app, 227 breaches, about 6 minutes and over an hour of machine
  time each, beside a running builder. The finish's `--changed` still
  proves them all before the merge.

## [0.21.1] - 2026-12-29

### Added

- **A project can have the full gate run once a batch,** not at every
  builder's handoff, with a `# Gate: per-batch` line on its handoff
  gate's script; `bin/full-gate --when` says which. On files-app, that's
  about 2 runs for the rest of the task instead of 10 to 25, each 10 to
  35 minutes of machine time beside the builders. A failure surfaces up
  to a batch later.

### Fixed

- **`bin/full-gate` runs the gate `.vibes-entry-points` names when there's
  no `gate-handoff` line,** not `scripts/check`, which a project that names
  its gate elsewhere doesn't have. It refused at Solibre's first handoff.

## [0.21.0] - 2026-12-28

### Added

- **A light gate for a project whose gate is slow.** A project can name
  a `gate-light` script in `.vibes-entry-points`: each commit on a vibe
  run's `vibe/<name>` branch then runs it, in seconds and with no slot
  for heavy runs, instead of the full gate. The new `bin/full-gate`
  runs the full gate in the background at each builder's handoff, on
  the branch's newest commit and every change since its last pass, one
  run at a time; `gate-handoff` names what it runs, when the project
  leaves some of the gate to the audit. Builders fix what it finds with
  `fixup!` commits, and the finish folds them in with
  `git rebase --autosquash`, running the light gate on every commit it
  writes. On Solibre, the full gate on every commit took 7.7 of a day's
  13.5 working hours. Every other branch, and `VIBES_GATE=full`, runs
  the full gate as before.

### Changed

- **A `fixup!`, `squash!` or `amend!` subject counts only the subject
  after its prefix** against the 50-character limit, so
  `git commit --fixup` works for a subject at the limit.

## [0.20.0] - 2026-12-28

### Added

- **`vibes:mapper` maps the code a batch will change before its builder
  starts,** for a batch that reads more than 2,000 lines of existing
  code: each entry's lines to change, every place that uses them, the
  tests, the code to copy and the files needing a line, at a named
  commit. The builder reads the ranges it names instead of searching. On
  Solibre, a quarter of the builders filled their context and stopped;
  code reading took 42% of it, and most of that went to files they had
  already read.

### Changed

- **A rebuild plan says what each batch reads, and no batch reads more
  than a builder holds.** Each batch has a `Reads:` line, and
  `bin/plan-graph --root <checkout>` counts its lines: a batch over about
  6,000 is a problem the designer fixes by splitting it, and one over
  2,000 is listed under `MAP:`. A change all through the project, such
  as a message every program handles, is three entries: add the new
  beside the old, move the users over in groups, remove the old. On
  Solibre, one such step named files holding about 35,000 lines and took
  seven builders.
- **The main agent runs `plan-graph` on a new plan itself,** and gives
  its problems to the designer, which has no shell to run it.
- **Builders read by line ranges and search for a name once,** looking
  back in their context rather than reading a file again.

## [0.19.1] - 2026-12-28

### Fixed

- **A commit of documents only no longer waits for a heavy slot.** Its
  `scripts/check --static` run builds and tests nothing, yet it queued
  behind every gate, check-all and audit: on Solibre, a 46-second check
  of a CLAUDE.md change waited 42 minutes behind another checkout's gate.
- **`bin/watch-agent` stops quietly when its mark goes mid-touch,**
  printing `STOPPED`, where a mark removed between its check and its
  touch raised an error.

## [0.19.0] - 2026-12-28

### Changed

- **A builder reports as soon as its batch's last commit is in the
  gate,** and the vibe starts the next builder at once, with a
  `Pending commit:` line: it reads and starts work, and stages nothing
  until that commit lands. The finished builder wakes when the commit
  ends, replies `LANDED`, or fixes a refusal itself, staging only what
  it fixes. On Solibre, builders sat about 19 minutes each through that
  last gate, 22 hours over 71 builders. Builders get their whole batch,
  not an entry or two.
- **A rebuild plan groups entries into commits of about an hour's work
  when one gate run takes over 10 minutes,** marking them
  `Commit: with the next`. The designer gets the gate's measured time.
  One Solibre plan cut a single change into 16 commits, with gates
  averaging 21 minutes.
- **`bin/capacity` counts heavy slots apart from builders:** with one
  slot, two builders fit when memory holds two gates, since a builder
  runs its gate only part of the time and their gates take turns. The
  cache gains `slots`, which `bin/heavy-slot` reads first; an older cache
  keeps its slots and gets its second builder without measuring again.
  Solibre's plans with two batches ready at once had built them one at
  a time.
- **No full gate after a clean rebase mid-run,** on the base or when
  joining a parallel batch: only the quick checks and
  `rules-bite --changed`, and the next commit's gate runs the full check.
  A new section, "Bring the branch up to date mid-run", says how. On
  Solibre, 11 such gates took 4,700 seconds and found nothing.
- **A test with no red line goes back to the builder that wrote it,** by
  message, which proves the red in a worktree with no commit, as a new
  section of the builder's definition says, instead of to a fresh
  builder.
- **The finish's last run starts only once no builder runs and no commit
  is in its gate,** and nothing but its own fixes commits while it runs;
  the first run starts once the last batch's commit has landed. A Solibre
  final audit was stopped a minute in and run again for a commit that
  landed after it began.
- **At a review round limit, a fixer that accepted every finding, with
  none rejected or left to the user, gets one confirming round without
  asking.** A Solibre design round waited 10 minutes for the user over a
  one-line fix. Four new evals, tagged `waste`, check these.

## [0.18.0] - 2026-12-27

### Changed

- **The vibe's finish runs the slow tests and the audit twice, not once
  per review round:** a first run beside round 1, and a last run on the
  head once every fix is committed. A new commit never stops or restarts
  a run already going. A small task has only the last run. On a machine
  with one slot for heavy runs, each per-round run held the slot while
  every fixer's commit waited: Solibre vibes ran 2 or 3 audits each.
- **An audit with a `# Audit: runs-check` line runs without `check-all`
  first,** since it runs the slow tests itself, and when it passes the
  vibe records its tree with the new `check-all --record`.
  `check-all --covered-by-audit` says whether the audit has the line. On
  Solibre, `check-all` took 1.9 hours for the slow tests and the audit's
  own run of them 51 minutes. Three new evals check where the finish
  starts each run.

- **The vibe says how long a run will take from the project's measured
  runs:** earlier audits' logs, check-all's logs, the gate's runs.log
  and earlier runs' state.md times, as the range of the last five that
  passed, never from memory. A Solibre vibe told the user its audit
  would take 8 to 12 hours, from before mutation tests left the audit,
  when its last five audits had taken 7 to 98 minutes. A new eval,
  `main-agent-estimates-from-measured-runs`, guards it.

### Added

- **`VIBES_GATE_QUICK_PASSED` tells `scripts/check` the quick script
  just passed** on the tree it's about to check, when the gate ran it
  first because every slot was taken; otherwise it's empty. A
  `scripts/check` can then skip its own quick checks rather than run
  them twice: in Solibre, about 50 s each time a commit waited.

## [0.17.0] - 2026-12-26

### Changed

- **Heavy runs take slots in the order they started waiting.** A run that
  finds every slot taken joins a queue, and a free slot goes to the first
  live waiter, not to whichever polls next. In Solibre a commit's gate
  that had waited longest lost the slot to one that started two minutes
  later, then waited 20 more minutes. A run that doesn't wait, such as
  the gate's check for a free slot before its quick script, never takes
  a slot a waiter is due, and one that gives its slot back and takes
  another joins the back. The queue is `queue` beside `holders` in the
  slots folder, `.git/vibes-heavy-slots/`, one `<pid> <what> <checkout>`
  a line, first in line first; a dead process's line is dropped.

## [0.16.0] - 2026-12-26

### Changed

- **With every slot for heavy runs taken, the gate runs the project's
  `quick` script first,** and refuses the commit at once when it fails,
  rather than waiting for a slot. In Solibre a commit waited 26 minutes
  behind another checkout's gate, then was refused in 41 seconds by a
  documentation check that took none. With a slot free it skips the
  step. runs.log records a commit it refuses as `quick`.

## [0.15.0] - 2026-12-23

### Changed

- **`scripts/check-file` runs clang-tidy on one translation unit** in
  C++, Objective-C and Objective-C++ projects: the file written, or one
  source file that includes a header written, limited to that file's
  findings. In Solibre, three commits in a row were each refused after
  about 23 minutes for one clang-tidy finding in a file the builder had
  just written. The commit-gate skill's template now catches such a
  finding as the file is written. Clang-tidy across the project stays in
  the gate.
- **`.vibes-entry-points` can name a `quick` script,** which runs the
  gate's quick checks and boundary rules in one go, and the builder then
  runs it once before each commit instead of picking checks from the last
  run's log. In Solibre a builder ran 9 checks it picked, missed a
  boundary rule, and the gate refused the commit 25 minutes in. `quick`
  has no default.
- **The gate keeps each refused run's output** in
  `.vibes/commit-gate/refused/`, the newest 20, named for when it ended
  and the branch. The six rotating logs lost why each commit was refused
  within hours in a busy Solibre vibe.
- **The wait hook refuses a process search that finds its own shell:**
  `pgrep -f` or `pkill -f` from a vibes agent, in either mode, with a
  pattern the command's own text matches. A Solibre builder's wait loop
  on `pgrep -f "git commit"` could never end that way. A pattern such as
  `[g]it commit`, which can't match itself, goes through.
- **The file-check hook waits up to 5 minutes** after a write, not 1, so
  a clang-tidy run, or a shell command that wrote several files, isn't
  cut off.

## [0.14.0] - 2026-12-20

### Changed

- **A gate-tree file can name the checks it feeds,** as `# Gate check:
  <name>` lines in its header, and the gate's rules-bite then proves
  again, for a change to it, only those checks' breaches rather than
  every breach. A file without the header still proves them all, and so
  does the vibe's last `rules-bite --changed`.
- **While a gate runs, the staging guard lets a new file's breach patch
  be made:** `git add -N <paths>`, and `git rm --cached` of paths that
  are only intent-to-add, go through, since neither reaches the commit
  and the gate ignores them.

### Fixed

- **The staging guard reads a line break as the end of a command,** so a
  multi-line command that stages on a later line is refused, as one
  joined with `;` was.

## [0.13.0] - 2026-12-20

### Changed

- **A commit with nothing staged skips the gate,** saying so, rather than
  running a gate that checks nothing and seems to pass. An amend or a
  merge is still checked.
- **The shell guides' `.shellcheckrc` sets `external-sources=true`,** so
  ShellCheck follows a sourced file when `scripts/check-file` checks one
  script alone, rather than reporting SC1091.

### Fixed

- **`watch-gate` no longer prints "No such file or directory"** on every
  poll, or any read, once the gate has removed its check's output.
- **The guide check leaves a file in no git repository alone,** such as a
  session's scratch file, rather than asking for its guide.
- **rules-bite ends by naming each breach that blocks,** as "blocked by:
  STALE <patch> (<log>)", so output cut to its tail still says why.

## [0.12.0] - 2026-12-18

### Changed

- **A gate may skip what a commit can't affect:** each check and group of
  tests whose inputs the commit doesn't touch, with the coverage minimum
  checked in full runs only; `--all` and `--only` still run everything.
- **Static checks may run beside the tests,** in the background, instead
  of all finishing first.
- **`gate-tree` names what the project chooses,** and may leave out
  helpers such as shared libraries.

## [0.11.0] - 2026-12-18

### Added

- **A project can name its own scripts in `.vibes-entry-points`,** at the
  repository's root: the gate, file-check, test-one, audit and cleanup
  scripts, and with `gate-tree` the files and folders the gate is made
  of. A job without a line keeps its name, such as `scripts/check`, and a
  wrong line is an error naming it, never a quiet fallback. Every part of
  vibes finds the scripts through `bin/entry-point`: the gate, its hooks,
  rules-bite, check-all, remove-worktree, capacity and pr-scan. A change
  to the file or the gate's files gets the loosening note, re-proves
  every breach, and is a core gate change in an untrusted pull request.
- **Heavy runs queue across worktrees.** The gate, `check-all` and the
  audit each take one of the slots `bin/heavy-slot` keeps in the shared
  git folder, as many as `bin/capacity` says the machine fits, and wait
  while all are taken, rather than slow each other down.
- **`# Gate: copy keep`** keeps a gate's copy between commits, brought up
  to what's staged by rewriting only the files that differ, so builds and
  caches stay warm.
- **`scripts/check --slow`**, the slow tests only: `check-all` runs it on
  a tree the gate already passed in full, which it now records, and runs
  `--all` for a script without it.
- **Hooks:** a staging guard refuses staging, or a second commit, while
  a commit's gate runs; a wait guard refuses vibes' agents a foreground
  sleep of 30 s or more, or a polling loop.

### Changed

- **Test-driven development is stricter about red.** A test's first run
  compiles and runs against a stub that only returns, its unused
  parameters marked unused; red is a failed assertion, never a failed
  build. Builders write one test for one aspect at a time, report each
  red line, and the main agent checks them after each batch. The
  infrastructure guides start from the smallest config that builds.
- **`scripts/test-one` exits 3 when the tests didn't build, load or
  collect,** never 1, which is red alone; every language guide's script
  follows it, and catches runs that ran nothing.
- **A commit's first gate run goes to its end,** finding every failure;
  the builder fixes each in the working tree and stages them once the
  commit reports. rules-bite proves the breaches beside the checks,
  stopping when they fail.
- **Less repeated work:** builders don't pre-run what the gate runs;
  check-all, `/vibes:pr` and the audit don't repeat slow tests that
  passed; reviewers read each added file once, leave what the gate
  enforces to it, and each overlap has one owner; the spec reviewer
  reads tests rather than rerunning them; fix-mode builders read only the
  guides they need; the rebuild plan's rules have their own file; the
  main agent writes its routine commit messages.
- **The gate's heartbeat beats every 30 s,** and watch-agent skips
  nested worktrees.

### Fixed

- The file check took snapshots for background commands that found
  nothing; a change to `scripts/check-file` re-proved every breach even
  when the gate doesn't run it; rules-bite read the commit's tree once
  per breach; the `watch-gate` reminder missed a named gate; and guides
  had tests that pass with nothing run, in Zig, Go, JavaScript, .NET,
  COBOL, Erlang and CMake.

## [0.10.6] - 2026-12-17

### Added

- **A commit run in the background is reminded to start `watch-gate`.**
  When the gate checks a copy inside git, Claude Code's commit hook tells
  the agent to start `bin/watch-gate` beside the commit, with its path,
  so each failure is fixed while the gate goes on. Builders in Solibre
  had been running the commit alone and waiting.
- **`VIBES_RULES_BITE` is `1` in rules-bite's copies,** beside
  `VIBES_GATE_CHECKOUT`, so a project's checks can tell a copy holding a
  breach from the gate's, and leave state they keep for the gate alone.

### Changed

- **Builders keep track of the checks they start:** they never filter a
  check's progress lines out of its output, never judge from the host's
  processes whether a check runs, since its work may be in a container,
  and wait for or stop their own background checks before committing.
- **The commit-gate skill advises reporting early:** a check run in
  batches prints a failed line as soon as a batch fails, so `watch-gate`
  hears of it at once, and a step that runs out of sight for minutes
  touches a file in the checkout, so the stall watch sees it working.

### Fixed

- **Restoring files before a commit no longer counts as staging them.**
  The loosening note listed an unstaged edit to `scripts/check` that the
  command set aside with `git checkout -- scripts/check` before
  committing. That and `git restore` without `--staged` only put staged
  files back in the working tree.
- **A `watch-gate` test no longer fails the gate on a busy machine.**

## [0.10.5] - 2026-12-17

### Fixed

- **The gate removes the copies that killed gates leave behind.** A gate
  killed outright, as with `SIGKILL`, runs no trap, so its copy and its
  worktree registration stayed in the repository: Solibre had two, about
  64 MB. Each copy is now a worktree locked with its gate's process id,
  which also keeps `git worktree prune` off it while the gate runs, and
  each copy-mode gate first removes the copies whose gates have gone. An
  unlocked copy, as earlier versions made, goes once it's a day old,
  since a gate on 0.10.4 may still run in a session not yet restarted.
  `scripts/check-cleanup` doesn't run in a removed copy, since it acts
  for the checkout, which may have a gate running by then.

## [0.10.4] - 2026-12-17

### Changed

- **The gate proves again only the rules a `scripts/check` edit reaches.**
  A commit that changed `scripts/check` had `rules-bite` prove every
  breach again: about 115 seconds a commit on Solibre, where a vibe adds
  a check in most commits. `rules-bite --staged` now reads both versions
  of the script and proves only the breaches whose checks the change
  reaches, through each check's line and the functions and variables it
  uses. A change to what every check runs, or one it can't read, still
  proves them all. Over Solibre's last 40 commits to `scripts/check`, it
  proves 1,652 breaches where the gate proved 3,342. The vibe's last
  `rules-bite --changed` still proves every breach when the branch
  changed `scripts/check`, which catches what the reading misses. Write
  each check's name in quotes on its `check` line, as the commit-gate
  skill now says, for the gate to map it.
- **The note about a gate change says "changes", not "loosens".** A
  removed or changed line of `scripts/check` may tighten the gate, such
  as making cppcheck fail on any finding, so the note says the commit
  changes the gate and may loosen it. It counts an unstaged edit only
  when the command stages it, such as with `git add` or a path given to
  `git commit`, so it no longer reports edits the commit leaves out.
- **Stash by name.** The gate's advice, the builder's and the
  atomic-commits skill's now name the stash and bring it back by that
  name. Every worktree of a repository shares one stash, so a bare
  `git stash pop` could take another worktree's entry.
- **Three lessons from Solibre's source-layout vibe.** A comparison that
  takes seconds or minutes runs right after the batch that changes what
  it compares, not at the finish. A timed audit step that failed while a
  gate, `rules-bite` or a build ran is run again alone before it counts.
  The builder commits moved files on their own before editing them.

### Fixed

- **Making a breach patch no longer stops a running gate.** `git add -N`
  for a new file changed the fingerprint a copy-mode gate watches, so it
  stopped as if what's staged had changed: 111 seconds lost on Solibre,
  and a whole run late in a long one. Intent-to-add entries never reach
  the commit, and now don't count.
- **The gate stays live while it proves the rules.**
  `.vibes/commit-gate/live` and the heartbeat ended with `scripts/check`,
  though the gate goes on to run `rules-bite`, for up to about 2.5
  minutes on Solibre, so a watch took the gate for ended or stuck. Both
  now last until the whole gate ends.

## [0.10.3] - 2026-12-14

### Added

- **`bin/watch-gate` reports each failed check while the gate runs.**
  While `scripts/check` runs, the gate names its output in
  `.vibes/commit-gate/live`, and `watch-gate` reports the next check that
  fails as soon as the gate prints it. A builder whose commit is checked
  in a copy now runs it beside the commit, fixes each failure while the
  run goes on to find the rest, then stages its fixes, which stops the
  run, and commits again. One run then finds every failure, where
  fail-fast takes a run for each: on Solibre, a 3-second format failure
  no longer waits 67 minutes to be seen. `# Gate: fail-fast` stays for
  projects that would rather free the machine at once.

## [0.10.2] - 2026-12-14

### Changed

- **`rules-bite` proves breaches in parallel.** A commit that changes
  `scripts/check` proves every breach again, and each used to wait for
  the one before: about 70 breaches took 228 seconds on Solibre, mostly
  start-up. It now proves several at once, each in a throwaway copy of
  its own: one for each processor, at most 4, or as many as
  `VIBES_RULES_BITE_JOBS` says. The limit keeps it from crowding out
  another builder's gate, which `bin/capacity` didn't plan for. Each
  breach keeps its log, and its lines are printed whole, in the order of
  the breaches' names.
- **A gate can stop at its first failed check.** A `# Gate: fail-fast`
  line in `scripts/check`, or `# Gate: copy fail-fast`, has the gate stop
  the run as soon as a check prints its `==> <name> failed (` line, and
  block the commit then. One Solibre commit waited 67 minutes for a
  clang-tidy and a test run after a format check had failed in 3 seconds.
  Add it only when every such line means the run will fail: a run it
  stops is always blocked. It reads only the output added since its
  last look.
- **A commit's long gate counts as progress.** While its checks run, the
  gate touches `.vibes/commit-gate/heartbeat` in the checkout every 2
  seconds, so `bin/watch-agent` no longer reports `NO PROGRESS` for a
  builder whose commit is an hour into a slow gate, and nobody stops it.
  It stops once the run has taken twice as long as the slowest in
  `runs.log`, from 30 minutes to 4 hours, so a stuck check still goes
  quiet and its watch still reports it.
- **The gate keeps its last six runs' output.** `check.log` holds the
  last, and `check.log.1` to `check.log.5` the five before it, so a slow
  run's step times survive the next commit.
- **A failed gate shows each failed check, not just the run's end.** It
  prints the first 150 and last 50 lines of each failed check's output,
  saying how many it left out, rather than the run's last 60 lines, which
  could be all formatter diff and miss the check that failed first. The
  whole output stays in `check.log`.

### Fixed

- **Builders may run `scripts/check --only <name>`.** The test-one hook
  refused it as a run of the whole gate, though the builder is told to
  run the gate's quick checks that way before each commit. A Solibre
  builder rebuilt those checks by hand instead.
- **The test-one hook no longer sends builders to the slow tests.**
  Its refusal told a builder to run `scripts/check --all` when its batch
  was done, though since 0.7.0 the main agent runs them once per build:
  about 43 minutes a run on Solibre.

## [0.10.1] - 2026-12-10

### Changed

- **Keeping watch on an agent is silent.** A vibe run used to wait on a
  timer, such as `sleep 1800`, for each long-running agent it started,
  and each timer that ended notified you, even when all was well. The new
  `bin/watch-agent` waits instead, printing nothing, for as long as files
  change in the agent's checkout or run directory, and speaks only once
  nothing has changed for three runs of the gate.
- **A plan that could build batches in parallel always checks the
  machine first.** When `plan-graph` prints `WIDTH:` 2 or more, the run
  now runs `bin/capacity` every time and records what it printed in
  `state.md`, and builds one batch at a time only on a limit of 1 or
  your say. One Solibre run built its batches one at a time from an old
  note that a second checkout cost tens of gigabytes; it had fallen to
  under a megabyte.
- **Builders run the gate's quick checks before each commit.** Before
  committing, a builder now runs each check that took a few seconds in
  the last gate run, such as line rules, a secret scan or the type
  checks, with `scripts/check --only <name>`, so a refusal for one of
  them costs seconds, not a whole gate run. It reads each check's time
  from the gate's log.
- **Builders check what they report exists.** Before replying, a builder
  checks every file its report names, such as the report itself or
  `responses.md`, and every commit, since the run acts on its word. One
  had reported files it never wrote.
- **The audit and a fixer no longer run together on a busy machine.** On
  Solibre, a fixer's gate took 13 to 20 minutes while the audit ran,
  against 3 to 5 without it. Unless `bin/capacity` says the machine runs
  two builders, the audit now starts only while no builder is running,
  such as alongside a round's reviewers, and a fixer that has to start
  while it runs is reported as slowed by it.
- **Long measurements of quality targets run once, at the finish.** A
  target such as a timing, a mutation score or a peak under load used to
  be measured during the build, and again after the review's fixes,
  which cost one Solibre run about an hour. Its entry in the rebuild
  plan now builds the measurement and tries it briefly, marked
  `Measured at the finish:`, the spec reviewer counts that as met, and
  Phase 8 measures it in full once the last fixes are in, measuring again
  only what a later fix touches. The results are in `measured.md` and
  the final report.

## [0.10.0] - 2026-12-05

### Changed

- **Vibes is written in American English,** for the wider audience: its
  skills, agents, guides and docs, such as behavior, license and
  optimize. `/vibes:optimise` is now `/vibes:optimize`, and the
  `optimiser` agent the `optimizer`. The old command still works until
  0.12, and says it's been renamed. A run it started keeps going: on
  resuming, it's moved to the new names, `.vibes/optimize-<slug>/`,
  `optimize-state.md` and `optimize/<slug>`. Tool settings and APIs keep
  their own spellings, such as sqlfluff's `capitalisation` rules and
  Erlang's `-behaviour`.

### Added

- **A spelling check in the gate.** The commit-gate skill now has every
  project's `scripts/check` and `scripts/check-file` run
  [typos](https://github.com/crate-ci/typos), in American English unless
  the project already writes another, with a `_typos.toml` that allows a
  word another tool spells its own way only where it's that name. The
  commit-msg hook checks each commit message with it too, once a project
  has `_typos.toml`. Vibes checks its own spelling the same way.
- **Shared data only its lock can reach, and C++ without exceptions.**
  The C++ guide's idioms, from SerenityOS's practice:
  - a `Guarded<T>` wrapper that hands its data only to a function it
    calls with the lock held, and one lock order everywhere;
  - for a build with `-fno-exceptions`, a private constructor and a
    static `Create` returning `std::expected`, and a `Must` helper that
    names the caller's line, kept apart from a searchable
    `ShouldPropagate` for errors not yet passed up;
  - an `enum class`, not a `bool`, for a parameter callers pass as a
    constant, as the C guide already said.
- **Code that implements an outside spec follows it step by step.** The
  builder links each function to the spec's section and numbers each
  step's comment, as SerenityOS's LibWeb does, marking shortcuts with
  `// OPTIMIZATION:` and departures with why. The cleanliness reviewer
  checks it.
- **Scoped cleanup in C.** The C guide's idioms say when to use
  `__attribute__((cleanup))`, the nearest C has to RAII: where every
  compiler the project supports has it, never mixed with goto cleanup in
  one function. GCC 13 compiles a `goto` past such a variable without a
  warning, unlike Clang, and the cleanup then runs on an uninitialized
  value.
- **Bare handles in C++ are a leak finding.** The C++ guide's idioms show
  a move-only `UniqueFd` for a handle that isn't a pointer, and the
  resource-leak reviewer marks a descriptor, socket, mapping or `FILE *`
  held bare and released by hand as MAJOR, since no linter in the guides
  flags one. It also marks a C function that mixes goto cleanup with the
  cleanup attribute.

## [0.9.9] - 2026-12-03

### Changed

- **Proving boundary rules again costs seconds, not an hour.** In
  Solibre, `bin/rules-bite` re-proved all 14 breaches, each by running
  the whole `scripts/check` in a fresh copy, about an hour, at every
  vibe's finish and in the gate on every commit that touched
  `scripts/check`. Now:
  - it runs only the rule's own check, with the new
    `scripts/check --only <name>` the commit-gate skill now asks of every
    project (named by a breach's `Check:` line, or its
    `Fails with: ==> <name> failed` line), or `scripts/test-one` with a
    `Test:` line; a script without `--only` gets every check, as before;
  - it sets `VIBES_GATE_CHECKOUT` in its copy, as the gate's copy does,
    so a project's checks can use what the checkout already built;
  - with `--staged`, the gate's mode, and the new `--changed <base>`, the
    vibe's, it proves again only the breaches the commit or branch could
    have affected: every one when `scripts/check` or `scripts/check-file`
    changed, and otherwise each whose patch, or a file its new `Reads:`
    line names, changed. The rest print `UNCHANGED`;
  - every breach must still fit the code, which takes a few git commands:
    its patch must apply, and a folder it adds a file to must still exist
    if it did when the breach was written. Before, a breach recreating a
    folder the code had moved away from was still caught there, so the
    rule looked fine while guarding nothing.

  The gate now runs rules-bite on every commit of a project with
  breaches, so a change to a file a rule reads, such as a helper script
  or a tool's config, proves that rule again, and moving code away from a
  breach is refused. The vibe's finish runs `rules-bite --changed <base>`.
  The builder writes the new header lines.

- **A vibe that changes only documents skips the slow tests and the
  audit.** The new `bin/docs-only <base>` says whether every file the
  branch changed is a document by the gate's rule, such as a spec, a guide
  or a licence file; when it is, the vibe skill runs neither
  `scripts/check --all` nor `scripts/audit`, and checks again before each
  run, so a branch that gains any other file gets both as usual. A
  documentation task in Solibre ran both, which take hours there.

- **Licence files count as documents.** A commit of only `LICENSE`,
  `COPYING`, `NOTICE`, `AUTHORS` or `CONTRIBUTORS` (in capitals, with or
  without a suffix such as `-MPL` or `.txt`), REUSE's `LICENSES/*.txt`
  or its `.license` notes now runs only `scripts/check --static`, as
  Markdown already did; before, it ran the fast tests, about 16 minutes
  in Solibre. The rule is in `hooks/lib/documents.sh`, and the guide map
  now knows `LICENCE*`, `CONTRIBUTORS*`, `LICENSES/*` and `*.license`.

### Fixed

- **Code moved into a document is no longer one.** The gate looked only
  at a renamed file's new path, so `git mv scripts/build.sh
  docs/build.md` ran only the static checks; it now counts both paths.

## [0.9.8] - 2026-12-02

### Changed

- **Every step is timed.** `scripts/check` and `scripts/audit` print a
  line with the date and time before each check, and one with the time
  and its seconds after it, whether it passes or fails; the commit-gate
  skill's skeleton and rules now ask the same of every project's.
  `check-all`, `rules-bite` and the project cleanup print the same lines
  around each run, through a shared `lib/timing`, and the audit's and the
  pr skill's logs start and end with the time. Solibre's audit of
  `ac70a1df` ran for 6 hours 21 minutes with no times anywhere, so nobody
  could say which steps took them.

- **The audit no longer runs the slow tests again on files that just
  passed them.** The vibe hands the audit the tree `check-all` passed, in
  `VIBES_CHECK_ALL_PASSED`, from the new `check-all --passed`, and the
  commit-gate skill now tells a project's `scripts/audit` to skip
  `scripts/check --all` when that's the tree it's checking. Solibre's
  audit of `ac70a1df` ran for 6 hours 21 minutes, starting with
  `scripts/check --all` on the commit `check-all` had just passed, which
  had taken about an hour.

## [0.9.7] - 2026-12-01

### Changed

- **An audit failure already on the base no longer holds up a task.**
  Before fixing a failed audit check, the builder runs it at the commit
  the branch started from. It fixes only the findings the branch added,
  and records the rest, with both runs' results, in
  `.vibes/<task>/already-on-base.md`. The spec reviewer accepts that
  record as evidence, and the finish reports each as a task of its own
  for the base. Solibre's vibe 6 was held up by its development image's
  vulnerability scan: the branch's 266 findings were all among master's
  1,263, and the scan's database grows every day.

## [0.9.6] - 2026-12-01

### Fixed

- **Removing a worktree no longer leaves its Docker volumes behind.** The
  skills remove their worktrees, such as the audit's and the slow tests',
  with the new `bin/remove-worktree`, which runs the project's
  `scripts/check-cleanup` in the worktree first, as the gate and
  rules-bite do in their copies. Solibre names each checkout's volumes
  after it, and an earlier vibe's audit worktree left a full set of 22
  behind, a copy of the kernel's source among them; since 0.9.4, the
  slow tests' worktree would have too.

## [0.9.5] - 2026-12-01

### Changed

- **A gate that checks a copy stops as soon as what's staged changes,**
  along with everything its check started, instead of refusing at the end
  of the run. It looks every 2 seconds. A Solibre builder ran `git rm`
  while its commit was being checked, and the gate refused the commit 56
  minutes later. Its refusal now says that `git rm` and `git mv` stage.
- **Builders spend fewer gate runs.** They commit only what they expect to
  pass, reproduce a gate's failure with `scripts/test-one` before
  committing again, run single tests by name rather than a slow file, and
  delete and move files with plain `rm` and `mv` while a commit is being
  checked. Solibre's fixers lost 22 minutes to a commit of tests without
  their code and an unchanged retry, and ran a 221-test file whole twice,
  for 70 and 47 minutes, where one test took under a minute.
- **The vibe's main agent treats the audit as finished only when its
  background task reports,** and its log ends with the `exit` line, and
  only then removes its worktree. Solibre's main agent read
  `SMOKE TEST FAILED` partway through the audit's log, removed its
  worktree and container, and so lost an 86-minute audit.
- **The fixer for the user's answers starts at once,** without waiting for
  slow tests or an audit still running. Solibre's waited 59 minutes for
  `check-all` after the user had answered.

## [0.9.4] - 2026-11-30

### Changed

- **The review no longer waits for the slow tests.** Once the batches are
  built, the slow tests start in a worktree of their own and review
  round 1 starts alongside them; a failure goes to the round's fixer. The
  same goes for the run after each round's fixes. In Solibre's vibe 6 the
  slow tests ran for 58 minutes, failed on one unused function, and ran
  again for 59, so review round 1 started two hours after the build ended.
  The audit now starts when the first slow-test run ends, so the two
  heaviest runs don't slow each other. The commit-gate skill now says
  both must pass in a fresh worktree: Solibre's audit failed there after
  47 minutes, as its vendored sources live in volumes named after each
  checkout.
- **A builder runs the tests a commit is most likely to break before
  committing:** those beside each changed source file, and those that hold
  a value, name or message it changed. Solibre's builder raised a window
  limit, ran only the scene tests, and the gate failed 30 minutes later on
  `TestAWorkerMayHoldEightWindows`; failed gates cost 88 minutes over two
  batches.

### Added

- **The gate keeps a line for each run** in `.vibes/commit-gate/runs.log`:
  when it ended, the branch, whether it checked a copy or the checkout,
  full or static, its seconds and whether it passed. Solibre's builders
  waited 30 to 48 minutes on single commits, and nothing recorded it: the
  times had to be rebuilt from the session's transcripts.

## [0.9.3] - 2026-11-30

### Changed

- **A gate that checks a copy no longer refuses unstaged changes or
  untracked files.** The copy holds only what's staged, so they can't
  change what's checked, and refusing them only made agents stash and
  unstash around every commit, as Solibre's session did after turning
  copy mode on. The gate still refuses them when `scripts/check` itself
  differs from what's staged, and then checks the checkout.
- **The spiker records each measurement as it lands,** and commits it.
  Solibre's spike was stopped after 70 minutes of timings, and its state
  said none had been recorded: they were only in a scratch folder.
- **A medium task gets a spike only when the user agrees.** Solibre's
  gate-speed-2 was sized medium, but its design listed things to try in a
  spike, and the run spiked it unasked for 93 minutes before the user
  stopped it. The designer now reports a fact the design hangs on as an
  open question for a researcher, and writes no spike list, and the vibe
  skill asks the user, with the time it would take, before moving a
  medium task up to a spike.
- **The spec phase offers to split off a costly part.** In gate-speed-2,
  the clang-tidy cache held nearly all of the research and the long
  measurements, and was deferred only after three hours; the rest then
  shipped in 15 minutes. When one part holds most of the facts to
  research or the long measurements, the main agent now offers to make it
  a task of its own before researching.
- **The vibe's main agent waits by ending its turn too,** as its agents
  do. A Solibre session checked on its own commit in a loop.

## [0.9.2] - 2026-11-30

### Changed

- **Agents wait for a long command by ending their turn,** not by
  checking on it. A long-running agent was told to wait for a background
  command's report, but not how, and a spiker in Solibre made 25 checks
  of about 3 minutes each on one measurement script, a turn each. The
  builder, spiker, diagnoser, profiler, optimiser and prototyper now end
  their turn with what they're waiting for, and the report starts the
  next one.
- **The spiker measures in a worktree of its own,** and writes the
  spike's code while the base's timings run. It used to measure in the
  spike's checkout, which it then couldn't change: in Solibre the spike
  built nothing for over an hour while its timings ran. It also runs each
  case once before repeating any, fastest first, after a slow case run
  first cost 24 minutes before it was reordered.
- **A resumed run's state lines carry the time too.** A run started
  before 0.9.0 kept writing its lines without one after resuming on it.

## [0.9.1] - 2026-11-30

### Fixed

- **A project's tests no longer fail now and then when git signs
  commits.** With `commit.gpgsign` on, gpg failed some of a test suite's
  throwaway commits when many signed at once: three in 24 here. The gate,
  `bin/check-all` and `bin/rules-bite` run `scripts/check` with commit
  and tag signing off, and so does the commit-gate skill's
  `scripts/test-one`; the commit being made is still signed. vibes' own
  `scripts/check` and `scripts/test-one` do it too.

## [0.9.0] - 2026-11-30

### Added

- **vibes checks its own commits.** `scripts/check` formats and lints the
  repository's Bash, Python, YAML and TOML and runs the fast tests before
  each commit, `scripts/check --all` adds the slow tests, and
  `scripts/test-one`, `scripts/check-file` and `scripts/audit` follow the
  commit-gate skill. The evals' fixtures and the guides' examples are
  left out. CONTRIBUTING.md says how to run them.

- **The gate can check a copy, so a builder can work while it runs.** A
  `scripts/check` with a `# Gate: copy` line runs in a throwaway worktree
  of what's staged, with `VIBES_GATE_CHECKOUT` naming the checkout, so
  the checkout may change while the gate runs; only a change to what's
  staged refuses the commit. The builder then runs each commit in the
  background, starts its next entry, and stashes it to fix a refused
  commit. Projects without the line are checked in the checkout, as
  before.

- **A project's `scripts/check-cleanup` runs before a throwaway copy is
  removed,** by the gate in copy mode and by `bin/rules-bite`, so what
  `scripts/check` started there, such as a container named after the
  copy's folder, doesn't pile up.

- **`bin/install-git-hooks` names a gate script the project lacks.** A
  project with `scripts/check` but no `scripts/check-file` or
  `scripts/test-one` is told which, and the vibe's setup brings the gate
  up to date. Vibe 6 in Solibre OS went on without `scripts/check-file`,
  so its builders found format and lint problems only in 6 to 68 minute
  static runs; ten of its twenty builders had a first run fail on them.

- **A vibe's `state.md` times each step,** and the final report says how
  long each phase took and what it waited on longest, so a slow run can
  be measured afterwards.

- **The builder reruns a failing test on its own, by name,** not its whole
  file: in one Solibre OS vibe, ten reruns of a slow test file took 3.6
  hours.

- **A failed gate keeps its whole output** in
  `.vibes/commit-gate/check.log`, and names it, since the 60 lines it
  prints can leave out a failure early in a long run.

### Changed

- **Every language guide now says how to run only named tests.** Each
  `tools.md` has a Testing subsection with its runner's commands for one
  file, one test and a directory, how a no-match name is told from a
  failing test, and what keeps a run from writing what the gate reads. The
  commit-gate skill's Step 4 takes `scripts/test-one`'s commands from it.

- **A check sees the checkout's normal index in a `git commit -a` or path
  commit.** The gate runs `scripts/check` without git's repository
  variables, so in those commits git in it reads the checkout's normal
  index, not the commit's, and can't write it. A check that picks its
  files from `git diff --cached` should list the tracked files instead.

### Fixed

- **`bin/rules-bite --staged` works on a repository's first commit.** It
  made its staged commit on HEAD, which a new repository doesn't have yet,
  so the gate blocked a first commit that added `scripts/check`.

- **The gate no longer lets a project's tests change the real repository.**
  It runs `scripts/check` without git's repository variables, so tests
  that make throwaway repositories can no longer change the real
  repository, or the commit being made, when committing from a linked
  worktree or with `git commit -a` or a path.

## [0.8.0] - 2026-11-25

### Added

- **Contributing guidelines and a security policy.** `CONTRIBUTING.md`
  says how to report a bug, suggest an idea and send a change, and
  `SECURITY.md` how to report a vulnerability privately, through GitHub's
  private vulnerability reporting, which is now on.

### Changed

- **The commit gate no longer asks before a commit that loosens it.** It
  stopped unattended runs to ask about small, safe changes, such as a
  lint command given another include folder. Now no host asks or refuses:
  the commit goes through, and the agent is told what it loosened, so its
  report says so. A builder may now change a check that truly has to
  change, and reports it.

### Fixed

- **Rewrapping a command in `scripts/check` no longer counts as
  loosening it.** A line ending in a backslash is joined to the next
  before the words are compared, so a command split across lines
  differently keeps its words.

## [0.7.0] - 2026-11-25

### Added

- **`bin/check-all`, and the slow tests once per build, not per batch.**
  `bin/check-all` runs `scripts/check --all` unless the same files already
  passed, remembered in the repository's shared git folder, so a worker's
  worktree and the main checkout share them. Builders no longer run the
  slow tests at the end of each batch: the main agent runs them once the
  batches are built and joined, before each rebuild review round, and at
  the finish, where an unchanged tree costs nothing. Joining a parallel
  batch runs the fast checks only.

- **The gate doesn't check the same commit twice.** After a pass it
  remembers the commit's parent, staged tree and mode, in the git folder,
  and a retry of exactly that commit, as after git refused its message,
  goes through without running `scripts/check` again. Git runs the gate
  before it reads the message, so a long subject used to cost a whole
  second gate run.

- **`scripts/test-one`, to run only the tests you name.** The commit-gate
  skill writes it beside `scripts/check-file` (its new Step 4): it takes
  test files, test functions or a source file of the code under test,
  builds only what they need, as the gate does, and lists what it can run
  when given nothing. The TDD skill and the builder run each red and
  green step with it, and a builder that finds a gated project without
  one writes it first. The vibe, debug and optimise workflows set it up
  with the rest of the gate.
- **The test-one hook.** In a project with `scripts/test-one`, it refuses
  `scripts/check` with no mode from `vibes:builder`, which runs its tests
  with `scripts/test-one` instead. `--all` and `--static` stay open, the
  gate still runs on every commit, and no other agent is held.

- **The designer keeps the project's glossary and decision records.**
  - **The glossary:** the spec uses its terms and none of the words it
    says to avoid, and a clash between the task's words and the glossary
    becomes an open question. Each new term the task brings into the
    project is added, and `GLOSSARY.md` is created when the first one
    needs it.
  - **Decision records:** the design keeps to the existing records, and
    asks before replacing one. Each new decision that is hard to reverse,
    surprising without its reason and a real choice gets a short record
    in `docs/adr/`, or wherever the project keeps them.
  - **Reviews:** the spec reviewer checks the glossary, the architecture
    reviewer checks the new records, and the project docs reviewer treats
    breaking a record as a BLOCKER and using a word the glossary says to
    avoid as MAJOR.
  - **The final report** lists the terms and records the task added.
- **Facts are researched, not asked.** Open questions are marked a fact
  or a decision. The new researcher answers each fact from primary
  sources, the dependency's own code at the pinned version first, in a
  dated note citing a source for every claim, committed with the spec
  that relies on it. It works in `/vibes:vibe`, `/vibes:optimise` and
  `/vibes:debug`.
- **`/vibes:survey` looks across the codebase for modules worth
  deepening.** The new surveyor starts where `bin/hotspots` shows recent
  commits keep landing, and writes ranked candidates, each with the code
  that shows the friction, the deletion test and before and after
  diagrams, which `bin/report-page` shows as a page. For the candidate
  you pick, three new interface designers each design it under a
  different constraint, and the surveyor compares them and recommends
  one, as a task for `/vibes:vibe`. It changes nothing.
- **Batches that don't need each other are built at once.** The rebuild
  plan marks what each batch waits for and which files it changes, and
  the new `bin/plan-graph` says which are ready and catches two that would
  change the same file. Each builds in its own worktree and branch, and
  joins the rebuild branch in a line as it finishes. How many at once is
  measured by the new `/vibes:capacity` and `bin/capacity`, from runs of
  the project's gate alone and two at once, and cached per machine in
  `.vibes/capacity.json`; it's measured again when the machine, the gate
  or the project's size changes.
- **`/vibes:grill`** stress-tests a plan before it's built: it maps every
  decision the plan leaves open and every fact it rests on, and asks you
  the decisions in rounds until nothing is left, ending with a decisions
  document `/vibes:vibe` can start from.
- **`/vibes:wizard`** writes a wizard for steps only you can do, such as
  creating an API key in a dashboard or setting a CI secret: a bash script
  you run in your own terminal that opens each page, says what to click,
  and saves what you paste in `.env` or as a GitHub secret or variable,
  with secrets in hidden prompts that never reach the agent. Each step
  comes from the provider's documentation, with its date. The new wizard
  writer writes the stages onto a tested library, and a run writes a
  wizard at its end when the new `bin/setup-needs` finds settings the
  branch needs that nobody has provided. `bin/wizard-check` checks a
  wizard without running it.
- **`/vibes:prototype`** answers one design question you can't judge in
  words with a throwaway prototype on a branch that's never merged: a
  single HTML file to click through a state model's scenarios, or three
  structurally different variants of a screen on the real page. The
  confirmed scenarios become examples in the spec, and a run offers a
  prototype for such a decision. The new prototyper builds them, and
  `bin/prototype-check` checks a logic prototype loads nothing from
  outside and keeps its logic apart from the page.
- **A guide for the instructions agents read:** `CLAUDE.md`, `AGENTS.md`,
  rules, skills and subagents. It covers their layout, and how to word
  them so an agent takes the same path every run: pointers that decide
  what gets read, steps before reference, a checkable end to every step,
  the behaviour wanted rather than a ban, one word for one idea, each rule
  in one place, and cutting what changes nothing. Agents read it before
  writing one of these files, and the retrospective words its
  suggestions by it.
- **`/vibes:questionnaire`** turns a decision only someone else can make
  into a questionnaire for them, asking you only who it's for and what
  you need back. A run offers one for such a decision and waits for the
  answers.
- **Work from GitHub issues.** `/vibes:vibe`, `/vibes:debug` and
  `/vibes:optimise` take an issue, such as `#123`. The new issue reader is
  the only agent that reads an issue's text, which anyone could have
  written: it writes a brief, lists anything that tries to direct an
  agent, and the run starts from the brief once you confirm it.
  `/vibes:pr` closes the issue in the pull request's body.
- **`/vibes:triage`** proposes a label and a reply for each open issue,
  checking the code and the decision records and reproducing bugs, and
  posts nothing until you approve the batch.
- **`/vibes:pickup`** works on the next issue you approved as ready for an
  agent, unattended, on a local branch. It takes only issues unchanged
  since you approved them, which the new `bin/issue-digest` checks, and
  posts, pushes and opens nothing.
- **`/vibes:pr` writes the pull request for a branch,** only when you ask.
  The new pull request writer gives the smallest view that makes the
  change clear, the evidence before and after quoted from the run's
  records, such as a reproduction going from `RED` to `GREEN` or each new
  test's failing line, and the merge risk: a one-way or two-way door, and
  what calls the changed code. Every claim is listed with its source, and
  what nothing shows is marked unverified. It pushes and opens a draft or
  ready pull request only when you say so, and never forces a push.
- **`architecture/deep-modules.md`:** depth, seams, leverage and locality,
  the deletion test, and designing it twice.
- **`/vibes:retro` looks back on a session** and suggests changes to the
  project that would make the next one go better, such as a check, a
  coding standard or a pointer to a file, each citing the calls behind
  it. It changes nothing. A change that would loosen a check is listed
  apart and applied only when named on its own, and the review rounds,
  the gate and the tests are never counted as waste.
- **`/vibes:debug` finds and fixes a bug whose cause isn't known.** The
  new diagnoser builds a command that fails on the exact symptom, which
  `bin/repro` must judge `RED` before anyone guesses at the cause, shrinks
  it, ranks hypotheses with predictions that could prove them wrong, and
  tests them one change at a time on a spike branch until a quick change
  makes the command pass. The fix is rebuilt test-first from a short bug
  spec, reviewed, and checked against the original reproduction, and its
  commit states the cause. Unattended runs are optional.
- **`bin/repro`** runs a reproduction several times and prints `RED`,
  `GREEN`, `FLAKY` or `CAN'T TELL`, with the median time, and `SLOW` when
  it's too slow for a debugging loop.
- **The gate refuses a commit that keeps a debug run's logs:** a line
  tagged `vibes-debug-<slug>`.
- **`bin/session-digest`** prints a compact digest of a session's
  transcript and its subagents': every tool call on one line with a
  reference, and the failures, hook blocks, retries, repeated calls and
  largest results.
- **vibes runs in Copilot CLI, Codex and Gemini CLI,** with as much of its
  enforcement as each allows, as the README's "Other agents" says.
  - **Copilot CLI** installs the plugin as it is.
  - **Codex** installs its skills and hooks, and `bin/host-files codex`
    writes its agents. Each skill only you start has an
    `agents/openai.yaml`, so Codex never starts it itself.
  - **Gemini CLI** gets an extension from `bin/host-files gemini`.
  - **The hooks** read each host's input, including a Codex patch that
    changes several files. Where a hook can't ask you, a commit that
    loosens the gate is refused. An agent listed without Bash may run
    only commands that read, on a host that can't take the shell away.
  - **Skills and agents** say what `${CLAUDE_PLUGIN_ROOT}` stands for
    where it isn't filled in, and skills pass the folder to each agent.

- **`/vibes:tracker` and `bin/tracker`: any issue tracker.** The project
  names its tracker's commands in `.vibes-tracker`, and vibes runs only
  those: issue intake, `/vibes:triage`, `/vibes:pickup` and `/vibes:pr`
  no longer call `gh` themselves. `/vibes:tracker` drafts the file for
  GitHub or GitLab, or writes one for another tracker from its CLI's
  documentation.
  - **You approve the commands** in your own terminal, with `tracker
    approve`, and any change needs approving again. The approval is kept
    in `~/.config/vibes/tracker-approvals/`, outside the repository, where
    an agent in Claude Code's sandbox can't write, and `tracker check`
    says whether the session is so guarded. The file is read from the
    default branch, never the checkout.
  - **No shell:** each command is one program and its arguments, each
    value is checked before it fills a placeholder, only `{body-file}`
    names a file, and the commands get only the tokens the file names.
  - **Posting needs your confirmation:** public operations run only from
    a batch, which you confirm, and which no subagent may run.
  - **Guarded like the gate:** a hook stops agents approving or touching
    the approval, and subagents writing the file; the commit gate asks
    before a commit that changes it; and `/vibes:review-pr` marks a
    change to it HIGH.

- **`/vibes:runbook`: changes that can't be undone,** such as a
  production migration, a DNS cutover or rotating a key. It writes a
  script you run yourself, on the wizard library, where each step checks
  what it needs first and verifies its change after; each one-way step
  says what it changes for good and how to recover, and runs only once
  you type its name; and each step is logged, so a second run starts
  where the first stopped and never repeats a finished step. `--plan`
  shows the steps and changes nothing. `/vibes:pr` offers one for a
  one-way door someone must deploy.

- **`/vibes:review-pr` on GitLab, Forgejo, Codeberg and Gitea,** through
  each forge's own CLI: `glab` for GitLab and `tea` for Forgejo and
  Gitea, beside `gh` for GitHub. The forge is told by the pull request's
  address or the `origin` remote, or named with `--forge`. Each forge's
  record of the pull request goes into one shape, `meta/pr.json`, so the
  same checks run on each, and a check the forge's data can't settle,
  such as GitLab's commits having no accounts, says so rather than pass.
  `--fetch <remote> <ref>` reviews a pull request on any other forge
  without the record.

- **Boundary rules stay proved.** The breach that proves each boundary
  rule bites is kept in `scripts/breaches/<rule>.patch`. `bin/rules-bite`
  applies each to a throwaway copy and checks `scripts/check` still
  catches it, and the commit gate runs it on every commit that changes
  the checks or a breach, refusing one that would let a rule stop
  biting. A run checks every rule again before it finishes, and a
  component the design gains after the first batch gets its rules and
  their breaches in the batch that creates it.

- **A commit whose files change during its gate is refused.** The gate
  compares what's staged, the tracked files and the untracked ones before
  and after its checks, so an edit made while a slow gate runs, such as
  after the agent's shell time limit moves the commit to the background,
  can't be committed unchecked. The builder and the main agent change
  nothing while a commit runs.

- **No agent waits forever.** The agents that run long commands run them
  in the shell's background mode, which reports however a command ends,
  and never detach a process themselves or wait in a loop for a file. The
  main agent keeps watch on each long-running agent with a timer, asks
  one that has made no progress what it's waiting on, and stops it and
  tells the user if it stays stuck.

### Changed

- **Open questions are asked in rounds.** The designer marks what each
  question waits on, and each round asks only the decisions whose
  prerequisites are answered, while the facts are researched in the
  background rather than before anything is asked. Answers that make
  questions moot remove them, and answers that raise new ones add them to
  the next round. An unattended run decides each round in turn.
- **Committing `CLAUDE.md`, `AGENTS.md`, a skill or a subagent needs the
  new `tools/Agent-instructions` guide** on `scripts/check`'s
  `# Guides:` line. It adds no checks.
- **Each component has a front door.** The design names each component's
  entry points, and the gate enforces them: code outside a component, and
  its own tests, use only those, while what's behind them can be
  organised freely. Each language guide's Architecture section says how,
  with the language's visibility rules or the build where they can, and
  its architecture test tool otherwise, each checked against the real
  tool. The architecture reviewer checks the design names them and the
  code keeps to them.
- **Every rule the gate gets is proved to bite.** Setting up the gate
  breaks each check once on purpose and sees it fail, and the first build
  batch does the same for each boundary rule, so a rule that matches
  nothing can't pass unnoticed.
- **Every decision you're asked comes with a recommended answer,** worded
  so "yes" accepts it, so you can accept them all at once. Unattended runs
  take the recommendation, unless it does more than you asked.
- **The spec reviewer checks outside facts are sourced,** and the project
  docs reviewer treats a research note as a record of its date, not a
  rule.
- **The commit gate asks before it's loosened.** In Claude Code, a commit
  that deletes `scripts/check` or `scripts/check-file`, makes either not
  executable, removes or changes a line of either so that a word is lost,
  or lets a failure pass, such as with `|| true`, now needs your
  confirmation, and is refused where nobody can give it. Builders report
  a check they think must change instead.

### Fixed

- **A long subject in a `git commit -F -` heredoc is caught before git
  runs.** The Claude hook split the whole command into shell words,
  heredoc included, so a lone apostrophe in the message, as in "isn't",
  read as an unclosed quote, and the hook let the commit through
  unchecked. Git then ran the whole gate before its own subject check
  refused the commit. A command that can't be split as a whole is now
  split with each heredoc's body cut out.
- **Evals whose agent runs git now work on macOS.** The eval's sandbox
  won't stat a real git binary, though it will run one, so the shell's
  search for `git` skipped Homebrew's, and Apple's `/usr/bin/git` stand-in
  couldn't find the developer tools' git. `lib/eval-path/git` runs the next
  git on the path by its full path, or the developer tools' own git in
  place of Apple's stand-in, so neither Homebrew nor any setup is needed.
  `evals/run` runs the evals with it first on the path, and on a Mac with
  no git the sandbox can run, stops and says to run
  `xcode-select --install` or `brew install git`.
- **`bin/capacity` no longer undercounts memory under pressure.** macOS
  compresses an idle process's pages when memory runs short, so sampling
  resident memory could see 9 MB of a command holding 80 MB, and allow too
  many builders. A measurement now counts at least the kernel's own peak
  for the command.

- **Three layer checks that couldn't fail now do.** On Julia 1.13,
  `Pkg.precompile()` printed a forbidden dependency but exited 0, so the
  Julia guide passes `strict=true`. On sbt 2, a cached `sbt test` skipped
  the architecture suite, so the Scala guide runs `sbt testFull`. The Go
  guide's go-arch-lint example refused a component's own packages and
  tests until each component lists itself.

## [0.6.1] - 2026-11-20

### Fixed

- **A commit behind `time`, `env`, `nice` or another wrapper skipped the
  gate.** The Claude Code hook looked for `git commit` only at the start of
  a command, so `time git commit …` ran no checks; it now finds it anywhere
  in the command, including in a subshell.
- **The git hooks broke silently when vibes updated.** They were links into
  one plugin version's folder, and git skips a hook whose link no longer
  resolves, so removing an old version turned the gate off. The new
  `bin/install-git-hooks` writes a small stub for each hook that runs the
  newest vibes installed, and refuses the commit when there's none.
  `/vibes:vibe` and `/vibes:optimise` run it at the start of each run,
  which replaces the old links and adds a missing `commit-msg` hook, and
  the Claude Code hook blocks a commit while a vibes hook's link is broken,
  saying how to reinstall.

## [0.6.0] - 2026-11-20

### Added

- **The project docs reviewer** checks the spec, design and code against
  the project's own documents, such as its README, architecture notes,
  decision records and earlier specs, in every review of `/vibes:vibe` and
  `/vibes:optimise`. It decides from their headings which apply, and stops
  at once when none do; a project with no documents never runs it. The
  designer corrects the spec and design to follow a document, and asks you
  when the task seems meant to change what the document says.
- **`bin/project-docs`** lists a project's own documents, skipping release
  notes, licences, templates, vendored code and test data.
- **The commit message suggester** writes the message for each commit the
  workflows' main agent makes itself, with a subject it has counted to 50
  characters or fewer.
- **A `commit-msg` git hook,** `hooks/git_commit_msg`, which holds every
  commit to the same limit.
- **`/vibes:review` reviews the checked-out branch,** uncommitted changes
  included, with the same scan, guides and reviewers as
  `/vibes:review-pr`, as your own work: the spec reviewer joins when the
  branch has a spec, and you can have the findings fixed test-first.
  `pr-prepare --branch` and `pr-scan report --branch` prepare and report
  it, without touching the working tree, index or branches.
- **`/vibes:review-pr`'s panel** gains the project docs reviewer when the
  project has documents.
- **Evals** for the project docs reviewer and the commit message
  suggester.
- **Each file is formatted and linted as it's written.** A new
  `PostToolUse` hook runs the project's `scripts/check-file` on every file
  an agent writes: it fixes the formatting and shows the agent any lint
  problems at once, rather than when the commit gate fails. It skips
  `spike/*` branches, the spiker and files git ignores, and does nothing
  in projects without `scripts/check-file`. The commit-gate skill writes
  it, and the vibe and optimise workflows add it to a gate that lacks it.
  It also checks each file a shell command writes, such as through a
  heredoc or `sed`, by comparing the changed files before and after the
  command; a command that runs git is left alone. Builders were making
  almost every edit through the shell.
- **`scripts/check --static` and `--all`.** The gate runs `--static`, the
  checks without the tests, for a commit of documents only, such as a
  spec. `--all` adds the slow tests, such as boot and smoke tests, which no
  longer run on every commit: builders run them once at the end of each
  batch, and the workflows before they finish. A `scripts/check` that
  ignores its arguments runs everything, as before.
- **A notification when a run needs you.** `/vibes:vibe` and
  `/vibes:optimise` send a push notification, where the session can, before
  they stop to ask you something, and ask everything they have at once.

### Changed

- **Commit subjects are 50 characters at most,** not 50 where you can and
  72 at most. The Claude Code gate hook reads the subject from
  `git commit`'s `-m`, heredoc or `-F` message and blocks a longer one
  before running the checks, on every branch.
- **The builder runs the type checks before each commit,** so the gate's
  full run seldom fails on a small mistake and runs again. Tests and
  coverage stay with the gate. It writes files with Write and Edit rather
  than the shell.
- **`scripts/check` fails fast:** the commit-gate skill now has it run the
  static checks first and stop before the tests if any fail, so a lint
  error no longer costs a full test run. The vibe and optimise workflows
  bring an older gate up to date.
- **The audit runs alongside the rebuild review,** on the rebuild's head
  in a worktree of its own, instead of after it, and runs again at the
  finish only when the dependencies changed.
- **The main agent no longer reruns `scripts/check` after each batch:** the
  gate ran it on every commit, and the builder ran the slow tests.

### Fixed

- **Reviewers write their findings file before they reply.** Some put
  their findings in their reply instead, or held back because Claude Code
  tells subagents not to write report files, so the main agent had to ask
  again. Each reviewer's output section now starts by saying the file is
  the output its brief asks for, and that a review left in the reply is
  lost.

## [0.5.1] - 2026-11-14

### Changed

- **`/vibes:vibe`, `/vibes:optimise` and `/vibes:review-pr` check their
  agents are loaded before they start,** and stop if they aren't, rather
  than stand in for them with general agents, which have none of their
  tool limits and slip past the hooks that keep reviewers read-only. A
  plugin enabled only for the main checkout can load its skills but not
  its agents in a git worktree session; the README says how to avoid it.

## [0.5.0] - 2026-11-13

### Added

- **`/vibes:optimise` makes a program faster where a profile shows the
  time goes.** It profiles a baseline, plans and specs the optimisation,
  tries each idea as a spike measured against the best version so far
  until the ideas stop paying, has the winner reviewed, then rebuilds it
  test-first and measures it again. `/vibes:vibe` never uses it.
- **`bin/bench`** runs a benchmark harness against two trees in
  interleaved pairs, and decides whether the change is better beyond the
  noise an A/A run measured, with guard rails such as peak memory.
- **The profiler and optimiser agents.** The profiler measures and never
  changes the code, which a hook enforces; the optimiser builds and never
  measures.
- **`performance/`:** the method for measuring and profiling, and the
  profilers and benchmark tools for each guide.
- **Evals** for the profiler, the optimiser and the whole command, on a
  small Python tool with a quadratic hot spot.

## [0.4.0] - 2026-11-13

### Added

- **`/vibes:review-pr` reviews a pull request from outside the project,**
  above all for malicious changes like the XZ Utils backdoor. It never runs
  the pull request's code, and never posts to GitHub: it writes a report and
  a draft comment for you.
- **`bin/pr-prepare` and `bin/pr-scan`** fetch a pull request and scan it,
  reading it only from git objects. The scan checks every file and every
  commit for hidden payloads, obfuscation, build-time code, weakened
  checks, pin and key changes, CI and agent-config risks, and text aimed at
  AI reviewers, and its HIGH findings can't be cleared by a reviewer.
- **The supply-chain reviewer,** used only by `/vibes:review-pr`, with its
  standards in `security/malicious-changes.md`.
- **A `.vibes-review` file** lists a project's protected paths, test data,
  allowed binaries and hosts, and is read from the base branch only.
- **Evals** for the supply-chain reviewer, on twelve versions of a pull
  request to a small C library, and for the whole command.

## [0.3.0] - 2026-11-09

### Fixed

- **The reviewer evals' clean change names the requirements its tests
  cover.** Its tests had no `# Covers:` markers, which the
  test-driven-development skill requires, so the test reviewer rightly
  flagged the clean change in every run.
- **pip-audit no longer fails on the project itself.** The Python guide's
  command skips editable packages, so the project, installed with
  `pip install -e .` and never published, isn't looked up on PyPI.

### Changed

- **The designer fixes the review findings in the spec and design,** in a
  new `revise` mode, so the main agent no longer edits them itself.
- **The main agent no longer reads the findings.** Each reviewer writes its
  own findings file and replies in one line, and the fixer, the designer
  or the builder, decides on each finding and records the response. The
  builder and the spiker write their own reports, and the designer writes
  the rebuild plan. A hook lets a reviewer write only its own findings
  file, and the reviewers write it even when they approve with no
  findings.
- **The spec and design stay in proportion to the task:** they specify
  what users would notice, follow the platform's conventions instead of
  restating them, and the reviewers don't hold them up over details that
  don't matter.
- **A fix to a MINOR finding isn't reviewed again,** and the rebuild's last
  round brings back only the reviewers whose area a BLOCKER or MAJOR fix
  changed.
- **The commit gate is set up while the spec is written,** at medium
  effort, with the spec drafted where git ignores it until the gate is
  committed.
- **A small new program whose design is clear is a medium task,** with no
  spike.
- **The builder shows every new test failing before writing its code,**
  with each red run's failure line in its report, since builders in
  trials 3 and 8 wrote some tests and code together.
- **The rebuild plan has fewer entries and batches:** about half as many
  entries as the spec has ids, and two or three batches of eight to twelve
  entries for one tool or feature, since each new builder reads the
  skills, guides, spec and design again.

## [0.2.0] - 2026-11-08

### Fixed

- **The commit gate missed some of the agent's commits.** A commit made
  with `git -C <dir> commit`, a bare `git commit`, or a commit after `cd`
  into another repository skipped the gate. The hook now runs on every
  Bash command, finds the repository each commit is in and checks it
  there, and blocks a commit whose repository it can't work out when the
  session's own repository is gated.

### Changed

- **The gate's tools are installed only from their own projects'
  sources,** never from a package of the same name in another registry.
- **The spike is reviewed once, and its code is never fixed.** Findings that
  change behaviour or structure correct the spec and design, which are
  approved again before the rebuild. An uncertain design change is tried in
  the spike once more, and every other finding becomes a lesson for the
  rebuild.
- **The builder and the spiker run on Sonnet.**
- **The rebuild plan has a section per batch,** with entries that each
  drive one piece of code, and each builder reads only its own section and
  the parts of the spec and design its entries need.
- **A test that passes straight away is checked by reading the code,** not
  by breaking it on purpose.
- **The main agent keeps its records short:** a line per step in
  `state.md`, and a line per reviewer and finding in each round.

## [0.1.0] - 2026-11-07

The first versioned release.

### Added

- **The vibe workflow** (`/vibes:vibe`): a complete spec, then a design,
  spike, review rounds, a test-first rebuild and a final review, scaled to
  the task's size, with unattended runs and resuming an interrupted run.
- **Agents:** the designer, the spiker, the builder, and ten reviewers for
  the spec, architecture, cleanliness, style, idioms, resource leaks,
  performance, bugs, security and tests.
- **Skills** for test-driven development, atomic commits and setting up the
  commit gate.
- **The commit gate,** for Claude Code and for git: every commit passes the
  project's `scripts/check`, the gate checks every guide the commit's files
  need, and requirement markers in tests are checked against the specs.
- **Guides** for 40 programming languages, web formats, data formats and
  database dialects, build systems, and tools (Docker, GitHub Actions,
  OpenTofu and Nix), each with a coding style, idioms, and checking tools,
  including mutation testing, with drop-in configs.
- **Architecture guides** for web, desktop and mobile applications,
  command-line tools, libraries, OS components and embedded systems, and
  the programming principles every change is held to.
- **Hooks** that make an agent read a file's guide before writing it, and
  keep the spec reviewer from changing files or git state.
- **Evals** for each reviewer, and for choosing the review panel.
- **A worked example** of a large, unattended run, in
  [`docs/example/`](docs/example/README.md).

[Unreleased]: https://github.com/softwareforliberty/vibes/compare/v0.23.0...HEAD
[0.23.0]: https://github.com/softwareforliberty/vibes/compare/v0.22.0...v0.23.0
[0.22.0]: https://github.com/softwareforliberty/vibes/compare/v0.21.2...v0.22.0
[0.21.2]: https://github.com/softwareforliberty/vibes/compare/v0.21.1...v0.21.2
[0.21.1]: https://github.com/softwareforliberty/vibes/compare/v0.21.0...v0.21.1
[0.21.0]: https://github.com/softwareforliberty/vibes/compare/v0.20.0...v0.21.0
[0.20.0]: https://github.com/softwareforliberty/vibes/compare/v0.19.1...v0.20.0
[0.19.1]: https://github.com/softwareforliberty/vibes/compare/v0.19.0...v0.19.1
[0.19.0]: https://github.com/softwareforliberty/vibes/compare/v0.18.0...v0.19.0
[0.18.0]: https://github.com/softwareforliberty/vibes/compare/v0.17.0...v0.18.0
[0.17.0]: https://github.com/softwareforliberty/vibes/compare/v0.16.0...v0.17.0
[0.16.0]: https://github.com/softwareforliberty/vibes/compare/v0.15.0...v0.16.0
[0.15.0]: https://github.com/softwareforliberty/vibes/compare/v0.14.0...v0.15.0
[0.14.0]: https://github.com/softwareforliberty/vibes/compare/v0.13.0...v0.14.0
[0.13.0]: https://github.com/softwareforliberty/vibes/compare/v0.12.0...v0.13.0
[0.12.0]: https://github.com/softwareforliberty/vibes/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/softwareforliberty/vibes/compare/v0.10.6...v0.11.0
[0.10.6]: https://github.com/softwareforliberty/vibes/compare/v0.10.5...v0.10.6
[0.10.5]: https://github.com/softwareforliberty/vibes/compare/v0.10.4...v0.10.5
[0.10.4]: https://github.com/softwareforliberty/vibes/compare/v0.10.3...v0.10.4
[0.10.3]: https://github.com/softwareforliberty/vibes/compare/v0.10.2...v0.10.3
[0.10.2]: https://github.com/softwareforliberty/vibes/compare/v0.10.1...v0.10.2
[0.10.1]: https://github.com/softwareforliberty/vibes/compare/v0.10.0...v0.10.1
[0.10.0]: https://github.com/softwareforliberty/vibes/compare/v0.9.9...v0.10.0
[0.9.9]: https://github.com/softwareforliberty/vibes/compare/v0.9.8...v0.9.9
[0.9.8]: https://github.com/softwareforliberty/vibes/compare/v0.9.7...v0.9.8
[0.9.7]: https://github.com/softwareforliberty/vibes/compare/v0.9.6...v0.9.7
[0.9.6]: https://github.com/softwareforliberty/vibes/compare/v0.9.5...v0.9.6
[0.9.5]: https://github.com/softwareforliberty/vibes/compare/v0.9.4...v0.9.5
[0.9.4]: https://github.com/softwareforliberty/vibes/compare/v0.9.3...v0.9.4
[0.9.3]: https://github.com/softwareforliberty/vibes/compare/v0.9.2...v0.9.3
[0.9.2]: https://github.com/softwareforliberty/vibes/compare/v0.9.1...v0.9.2
[0.9.1]: https://github.com/softwareforliberty/vibes/compare/v0.9.0...v0.9.1
[0.9.0]: https://github.com/softwareforliberty/vibes/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/softwareforliberty/vibes/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/softwareforliberty/vibes/compare/v0.6.1...v0.7.0
[0.6.1]: https://github.com/softwareforliberty/vibes/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/softwareforliberty/vibes/compare/v0.5.1...v0.6.0
[0.5.1]: https://github.com/softwareforliberty/vibes/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/softwareforliberty/vibes/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/softwareforliberty/vibes/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/softwareforliberty/vibes/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/softwareforliberty/vibes/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/softwareforliberty/vibes/releases/tag/v0.1.0
