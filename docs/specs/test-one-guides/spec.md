# Spec: Running only named tests, in every language guide

## Summary

`scripts/test-one` runs only the tests it's given, so an agent working
test-first runs one test in seconds. The commit-gate skill writes it for
each project, but no guide says how its language's test runner picks out
one test, so the skill gives examples only for pytest, cargo and go, and
the other languages rely on the agent already knowing its runner. This
task adds a Testing subsection to every language guide's `tools.md`, and
points the commit-gate skill at it. The agents that set up the gate read
it; so does anyone writing `scripts/test-one` by hand.

## Scope

**In scope:**

- The 40 guides under `guides/languages/`: their `tools.md`, and the
  config files their Testing subsection needs, such as Clojure's
  `deps.edn` and Erlang's `rebar.config`.
- `skills/commit-gate/SKILL.md`, Step 4.
- `guides/README.md`, the `tools.md` contract.
- `README.md`, its paragraph on `scripts/test-one`.
- An eval for the commit-gate skill's changed Step 4, its generator and
  its description in `evals/README.md`, and `CHANGELOG.md`.

**Out of scope:**

- The guides under `guides/data/`, `guides/web/`, `guides/build/` and
  `guides/tools/`. The tools guides' Testing sections prove a config
  test-first, a different job, and are left as they are; the others have
  no test runner of their own.
- Changing `scripts/test-one` in vibes itself, or any project's.
- Coverage and mutation testing, which the guides already cover.

## Definitions

- **Language guide:** a directory under `guides/languages/`.
- **The runner:** the test runner, or the build tool that runs the tests,
  that the guide already uses. It is taken, in order, from the guide's
  existing Testing sections in `idioms.md` and `coding-style.md`, then its
  Coverage and Mutation testing subsections in `tools.md`. A guide that
  uses more than one, such as Gradle and Maven in the Java guide, or EUnit
  and Common Test in the Erlang guide, has more than one runner.
- **A test program:** a program the project builds whose run is the
  tests, such as the `./tests` the C guide's Coverage subsection runs.
- **Named tests:** what `scripts/test-one` is given, as the commit-gate
  skill's Step 4 describes: a test file, one test by name, a module,
  package or directory of tests, or a test program.
- **No-match name:** a name that matches no test, such as a misspelt test
  name.
- **Checked:** run against the real runner, preferably in a container, as
  `guides/README.md` "Checking a guide" requires, and found to do what the
  guide says.

## Requirements

### The Testing subsection

- **R1:** Every language guide's `tools.md` has a `### Testing` subsection
  under `## Code quality`, after `### Mutation testing` and before
  `### Architecture`, the order `guides/README.md` lists them in.
- **R2:** It names each runner. Each runner has a row in the guide's tool
  table whose Category includes `Testing`. A runner already in the table
  gains it, as in `Code quality, Testing`; one that isn't gets a new row.
  Each runner's documentation is listed in the file's Sources section.
- **R3:** For each runner, it gives the exact command that runs:
  - one test file, or, for a test program, one test program;
  - one test by name;
  - a module, package or directory of tests.

  Where the runner can't do one of these, it says so in a sentence and
  gives the nearest it can, such as the whole file for a runner that can't
  pick one test.
- **R4:** It says whether a source file of the code under test can stand
  for its tests, and how. For example, Go's package of that file, or the
  test file the project's naming convention pairs with it. Where the
  language has no such convention, it says so.
- **R5:** Where the language is compiled or built, it gives the command
  that builds only what the named tests need, incrementally, such as one
  test target or one project. Otherwise it says nothing is built.
- **R6:** It gives the command that lists the tests the runner can run,
  for `scripts/test-one` with no argument, or says the runner can't list
  them.
- **R7:** It says what the runner does with a no-match name: its exit
  status and what it prints. Unless that status is already 2 and nothing
  else exits 2, it shows how `scripts/test-one` tells a no-match name from
  a failing test and exits 2 for it, as the commit-gate skill's Step 4
  requires. The detection works for each name given: when several names
  are given and one matches no test, the script exits 2 and names it,
  whether or not the others ran.
- **R8:** It gives the flag or setting that prints a line for each pass
  and each failure in full, where the runner has one, or says the runner's
  default output is the nearest.
- **R9:** Each command it shows keeps to the commit-gate skill's Step 4:
  it runs with no network, in the same environment as the gate's tests,
  and writes nothing the gate reads, such as pass markers or coverage
  data. The build cache it shares with the gate, such as cargo's `target/`,
  is expected, so builds stay incremental; only a cache that changes which
  tests run or what they report, such as pytest's last-failed cache, is
  turned off. The subsection gives the flags that make it so, such as
  skipping a restore or turning off such a cache, or says none are needed.
- **R10:** The subsection agrees with every Testing section already in the
  guide's `idioms.md` and `coding-style.md`, and with its Coverage and
  Mutation testing subsections: same runner, same test layout.
- **R11:** The subsection says which version of each runner it was
  checked with. Where the guide already states a version, it matches it.
- **R12:** Every command it shows is checked:
  - each R3 command runs exactly the tests it names, and passes;
  - breaking the one test named makes the same command exit non-zero;
  - the R5 command builds, the R6 command lists the tests, and the R7
    detection exits 2 for a no-match name, alone and next to a name that
    matches;
  - each Bash snippet passes shfmt and ShellCheck, set up as
    `guides/languages/BASH/tools.md` says.

  A runner the host can't run is handled as the third assumption says.
- **R13:** A language whose guide tests through another language's
  runner, such as an assembly guide that tests through a C harness, says
  so and gives that runner's commands for its own files.

### Test programs

The C, C++, ObjC, ObjC++, Fortran and COBOL guides test with a test
program the project builds, with no test framework, and the five assembly
guides test through C (R13). The user chose, on 2026-11-28, that these
guides show how a test program picks out one test, rather than adding a
framework or CTest.

For these guides, the runner is the test program. A framework a guide
names only as an example, such as C++'s GoogleTest and Catch2 in its
Mutation testing subsection, isn't a runner. Fortran's `idioms.md` also
names fpm, so fpm is a second runner for the Fortran guide.

- **R19:** Each of these guides shows a test program whose main program
  holds a table of each test's name and the function, procedure or
  paragraph that runs it. With no argument it runs every test. With
  names, it runs only the tests named, in the order given.
- **R20:** Before running any test, the program checks every name it was
  given, and for each it doesn't know prints `unknown test: <name>` to
  standard error and exits 2, running nothing.
- **R21:** With `--list`, the program prints each test's name, one per
  line, and exits 0. `scripts/test-one`'s listing, R24, is built from it.
- **R22:** The program prints a line for each test that passes, and each
  failure in full, and exits 1 when any test fails, so `scripts/test-one`
  can pass its exit status on unchanged. R7's no-match detection is then
  the program's own exit 2. Where the runtime also exits 2 for a crash,
  as gfortran does for a runtime error, the script checks each name
  against the program's `--list` and turns the program's 2 into 1.
- **R23:** The example program is checked as R12 says, in each of these
  languages, built with the guide's own compiler and warning flags, and
  passed by the guide's formatter and linter where it has them. The COBOL
  guide has neither, and says so. The five assembly guides' example is a
  C program, built with the C guide's flags and checked with its
  formatter and linter, linked to a routine built with the assembly
  guide's own assembler and flags. R24 is checked with two test programs:
  every name the listing prints runs, and an unknown program or test
  exits 2.
- **R24:** A project can have several test programs, such as one per
  module, as the Fortran and COBOL guides do. The guide shows how
  `scripts/test-one`:
  - takes `<program>` to run a whole test program, and `<program>:<test>`
    to run one test, passing each test name only to its own program;
  - exits 2, naming it, for a program name the project doesn't build, as
    R7 requires;
  - with no argument, lists every test as `<program>:<test>`, one per
    line, from each program's `--list`. This is the guide's R6 command.

  This holds for a project with one test program too, so the names don't
  change when a second program is added.
- **R25:** The Fortran guide gives fpm's commands too, from fpm's
  documentation (https://fpm.fortran-lang.org/), at the fpm version R11
  pins: `fpm test <program>` for one test program, `fpm test <program>
  -- <test>` to pass test names to it, and `fpm test --list` for the test
  programs, then `fpm test <program> -- --list` for each one's tests, to
  build R24's listing.

### The rest of vibes

- **R14:** The commit-gate skill's Step 4 tells the agent to take the
  commands from the `### Testing` subsection of each language guide the
  project tests in. It keeps its inline examples (pytest's `path::name`,
  `cargo test <name>`, `go test -run <name> ./pkg`) and its Python
  skeleton.
- **R15:** `guides/README.md`'s `tools.md` contract says, in a few lines,
  what a language guide's Testing subsection holds: R2 to R9 and R11;
  for a guide whose tests are a program it builds, the R19 to R22 and R24
  program; and, for a guide that tests through another language, that it
  says so (R13). It
  says this is the language guides' Testing subsection, apart from the
  tools guides' Testing section, which it keeps as it is.
- **R16:** `README.md`'s paragraph on `scripts/test-one` says each
  language guide's `tools.md` says how its runner runs only named tests.
- **R17:** An eval checks that the commit-gate skill writes a
  `scripts/test-one` from a guide's Testing subsection, for a language
  other than Python whose runner exits 0 on a no-match name. It checks the
  script runs one named test, exits 2 on a no-match name, and exits 2 for
  a call with one name that matches and one that doesn't. The eval is
  written through a generator module under `evals/`, run with
  `python3 evals/generate.py`, and described in `evals/README.md` with its
  tag and the `--allow-tools` it needs.
- **R18:** `CHANGELOG.md` has an entry under `[Unreleased]`, **Changed**,
  saying every language guide now says how to run only named tests.

## Interfaces

The subsection's shape, in each `tools.md`:

```markdown
### Testing

<Each runner, linked, the version it was checked with, and one line on how
the guide's tests are laid out.>

<R3: the commands, in one code block per runner, one per line, each with a
comment.>

<R4 to R9: a short paragraph or list item each.>
```

## Quality requirements

- **Q1:** Each subsection is at most 40 lines for each runner it covers,
  not counting R19's example test program.
  Its prose wraps at 79 columns, as `guides/README.md` requires, and its
  code follows the guide's own column limit.

## Constraints

- Guides follow `guides/README.md`'s rules for every guide: free and open
  source tools only, the version checked pinned, plain words and British
  spelling.
- `scripts/check` leaves `guides/*/*/*` unchecked, so the gate doesn't
  check the commands; R12 is checked by the builder and the reviewers.
- The work runs in the worktree
  `/Users/reecefowell/Projects/my-foss/vibes-test-one`, on
  `vibe/test-one-guides` from `master`.

## Assumptions

- The subsection goes into the guide's `tools.md`, not a new file, because
  `guides/README.md` already lists Testing among the Code quality
  subsections. Not chosen: a separate `testing.md` per guide.
- The 40 language guides are in scope; the tools guides' Testing sections
  are about proving a config first, and are left as they are.
- A runner that can't be run in a container on this machine, such as
  MASM's, which needs Windows, is checked as far as the host allows, and
  the subsection says what wasn't run. Not chosen: leaving the guide out.

## Open questions

None.

## Change log

| Date | Ids | Change | Why |
| --- | --- | --- | --- |
| 2026-11-29 | Scope | Added the config files the Testing subsection needs. | The build changed Clojure's `deps.edn` and Erlang's `rebar.config` to back R3 and R9. |
| 2026-11-29 | Q1 | Prose wraps at 79 columns, code at the guide's own limit. | ObjC and ObjC++ code keeps to their 100-column ColumnLimit, as `guides/README.md` requires of every example. |
| 2026-11-29 | R22 | A runtime that exits 2 for a crash has the script map it to 1. | A gfortran runtime error exits 2, which read as a no-match name (R7). |
| 2026-11-29 | R12, R25 | Zig's `build.zig` option and filters, and fpm's displayed forms and `check_names` step, stay unrun, and each subsection says so. | The user decided not to fetch Zig or fpm to run them, as the third assumption allows. |
| 2026-11-29 | R12 | Clojure keeps Cognitect's test-runner, v0.5.1 from May 2022, as an accepted exception to the two-year release rule, and its note says so. | The user decided to keep it: it runs plain `clojure.test` with the Clojure CLI and needs nothing else installed. |
