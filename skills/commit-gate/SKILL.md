---
name: commit-gate
description: >-
  Sets up the vibes commit gate in a project: writes scripts/check (format,
  lint and the fast tests, with the slow ones under --all), scripts/check-file (each file's format and lint, as
  it's written), scripts/test-one (only the tests named, while you work) and
  scripts/audit from the guides' tools.md, and installs
  the git hook so no commit lands unless every check passes. Use when
  starting the vibe workflow in a project, or when asked to add a commit gate.
---

# Commit Gate

**Outside Claude Code,** a path here may still begin with the
`CLAUDE_PLUGIN_ROOT` variable. It stands for vibes' own folder, the one
holding the `skills/` folder this file is in: use that folder in its place.
Start the brief of each vibes agent you spawn with `Vibes root:` and that
folder, and spawn each with a fresh context, not a copy of this
conversation. An agent named here as `vibes:<agent>` may be listed as
`<agent>` or `vibes-<agent>`.

The commit gate refuses any commit unless the project's checks pass on
exactly what's being committed. It's enforced in two places, which share the
same logic:

- **Claude Code:** the vibes plugin's `PreToolUse` hook runs it before every
  `git commit` the agent makes.
- **Git:** `hooks/git_pre_commit` and `hooks/git_commit_msg` in this repo,
  run through the project's pre-commit and commit-msg hooks, run it for
  every commit, including commits made by people and by other agents.

A third hook catches the small mistakes earlier: after each file an agent
writes, the plugin's `PostToolUse` hook runs `scripts/check-file` on it,
which formats the file and shows the agent any lint problems at once,
rather than at the commit. It skips `spike/*` branches and the spiker,
whose code is thrown away, and files git ignores.

The scripts this skill writes have the names it gives them, such as
`scripts/check`, unless the project keeps them elsewhere and says where, as
[Naming the scripts](#naming-the-scripts) says. Every name here then stands
for the script the project names.

## What the gate does

1. It does nothing in projects without an executable `scripts/check`, so
   installing the plugin never blocks unrelated projects.
2. It runs no checks on `spike/*` branches, where the vibe workflow's
   throwaway spikes live, but still checks the subject's length.
3. It blocks the commit when there are unstaged changes or untracked files,
   because the checks would then test something other than the commit,
   unless it checks a copy, which holds only what's staged.
4. It blocks the commit when a staged file needs a guide that the
   `# Guides:` line in `scripts/check` doesn't name, or when no guide
   covers a staged file and no `# No guide:` line lists it. So a project
   that starts using a new language or tool midway, such as a C++ project
   that adds a Python script or a Dockerfile, can't commit those files
   until the gate checks them too.
5. It runs `scripts/check` and blocks the commit if it fails, showing the
   first 150 and last 50 lines of each failed check's output, from its
   `==> <name> failed` line, or the run's last 60 lines when no line
   names one. It keeps all of it in `.vibes/commit-gate/check.log`, and
   the five runs before in `check.log.1` to `check.log.5`, newest first.
   Each refused run's output is kept too, in
   `.vibes/commit-gate/refused/<date>-<time>-<n>-<branch>.log`, the
   newest 20, so why each commit was refused outlasts the rotating logs.
   Each run adds a line to `.vibes/commit-gate/runs.log`, with when it
   ended, the branch, whether it checked a copy or the checkout, full,
   static, `light` (the light gate, as
   [A light gate for a slow gate](#a-light-gate-for-a-slow-gate) says),
   `handoff` (`bin/full-gate`) or `quick` (refused by the quick script
   before a slot was free), its seconds and whether it passed.
   It blocks the commit too when a file changes while the checks run,
   unless they run in a copy, as [Checking a copy](#checking-a-copy) says.
   For a commit of documents only, such as a spec, it runs
   `scripts/check --static`, without the tests, since a document can't
   break a test. A document is a Markdown, reStructuredText, AsciiDoc or
   Org file, or a license file: `LICENSE`, `COPYING`, `NOTICE`, `AUTHORS`
   or `CONTRIBUTORS` in capitals, with or without a suffix such as
   `-MPL` or `.txt`, REUSE's `LICENSES/*.txt`, and its `.license` notes.
   Test data, such as a Markdown fixture under `tests/`, isn't a
   document, and nor is code moved or renamed into one. It doesn't run it again for the very commit it just
   passed, on the same parent, with the same staged files, in the same
   mode, as when a retry follows a refused commit message: git runs the
   gate before it reads the message.
6. It blocks a commit whose subject is longer than 50 characters, before
   running anything else, and, in a project that checks its spelling, one
   whose message typos finds misspelled, as [Spelling](#spelling) says.
7. It blocks a commit that adds a line carrying a `/vibes:debug` run's
   debug tag, such as `vibes-debug-month-end`, so no temporary debug log
   reaches a fix.
8. In Claude Code it also blocks `git commit -a`, `--all`, `--no-verify` and
   `-n`. Each change is staged deliberately, and the gate is never bypassed.
9. In Claude Code it tells the agent about a commit that may loosen the
   gate itself: one that deletes `scripts/check` or `scripts/check-file`, makes
   either not executable, removes or changes a line of either so that a
   word of it is lost, such as a check, an option or a guide, or lets a
   failure pass, such as with `|| true`, `set +e` or an early `exit`.
   The agent says so in its report. A removed line may tighten the gate
   instead, so the note says the commit changes the gate. It counts only
   what the commit takes: an unstaged edit only when the command stages
   it, such as with `git add` or a path. It never asks the user or
   refuses the commit, so an unattended run keeps going. Extending the
   gate keeps every word, and so does rewrapping a command, so neither is
   mentioned.

## Step 1: find the guides

List the guides the project needs, for its languages, formats and tools
alike:

```sh
git ls-files | "${CLAUDE_PLUGIN_ROOT}/bin/guides-for"
```

It reads `${CLAUDE_PLUGIN_ROOT}/guides/map.tsv`. An entry such as
`languages/C|languages/C++` means either guide will do: pick the one the
project uses. A file listed as `no guide:` has no vibes guide: tell the
user, and list a pattern for it on the `# No guide:` line in Step 2.
`scripts/check` is itself a Bash script, so the project always needs
`languages/BASH`.

For each guide, read its `tools.md` in `${CLAUDE_PLUGIN_ROOT}/guides/`. Its
tool table, config files and commands are what the scripts will run.

Install each tool from the source its project publishes, which the tool
table links to, such as its own package registry or releases page. A
package elsewhere under the same name, such as a Python package for a tool
published on npm, may be a stranger's: don't install it unless the tool's
own project links to it. When a tool can't be installed from its own
source, leave it out of the scripts and tell the user.

## Step 2: write scripts/check

`scripts/check` is the gate. It runs on every commit, so it holds everything
that's **local and reasonably fast**. It runs the static checks first, then
the tests:

- **Formatting,** in check mode only. It never rewrites files.
- **Linting and type checking,** with warnings treated as errors.
- **Spelling,** with typos, as [Spelling](#spelling) says.
- **Static security checks that run locally,** such as the guide's
  security linter and Opengrep rules from `tools.md`.
- **Architecture tests,** from the Architecture section of `tools.md`, that
  enforce the dependency rules between the project's layers, and each
  component's entry points. When the project has a design document, such
  as the `design.md` the vibe workflow writes, the rules come from it.
- **Requirement markers,** when the project keeps specs with requirement
  ids, such as the vibe workflow's. Copy
  `${CLAUDE_PLUGIN_ROOT}/skills/commit-gate/templates/check-requirements`
  to `scripts/check-requirements`. In `scripts/check`, it fails when a test's
  `Covers:` comment names a requirement its spec doesn't have, or one the
  spec marks as removed. Requirements without a test yet are allowed here,
  because a test-first build adds them one commit at a time.
- **The fast tests,** with the coverage minimum from `tools.md`: every
  test but the slow ones, or only those the commit can affect, as
  [Skipping what a commit can't affect](#skipping-what-a-commit-cant-affect)
  says.

**What git sees in `scripts/check`.** The gate runs it without git's
repository variables (`GIT_DIR`, `GIT_INDEX_FILE` and the like), so git in
it finds the checkout's own repository, and a test that makes a throwaway
repository can't change the real one or the commit. In a plain commit, git
in it sees the commit's staged files. In a `git commit -a` or path commit, a
check that reads the index sees the checkout's normal index, not the
commit's, and can't write it: git holds its lock while the hook runs. So a
check must not pick its files from `git diff --cached` or the index: in
such a commit it would find nothing and check nothing. List the tracked
files and read them from disk instead, which matches the commit, since the
gate refuses unstaged and untracked changes, or checks a copy that holds
only what's staged. Git in it signs no commit or
tag, through `GIT_CONFIG_COUNT` entries after any already set: with the
user's `commit.gpgsign` on, gpg fails some of a test suite's throwaway
commits when many sign at once. The commit being made is still signed.
`bin/check-all` and `bin/rules-bite` run it the same way.

**The slow tests** run only with `scripts/check --all`, which the vibe
workflow runs alongside each review round of a rebuild and before it
finishes, through vibes' `bin/check-all`, which skips a tree that
already passed; `scripts/audit` runs it too. A test is slow when it takes more than
about ten seconds, or needs a virtual machine, an emulator, a container or
a browser, such as a boot or smoke test. Mark them with the test runner's
own mechanism, such as a pytest marker, an ignored Rust test run with
`--ignored`, Go's `testing.Short`, a ctest label or a directory of their
own. The fast tests should take a few minutes at most, since every commit
waits for them.

`scripts/check` takes one optional mode:

| Run as | Runs | Used by |
| --- | --- | --- |
| `scripts/check` | The static checks, then the fast tests | The gate, on every commit |
| `scripts/check --static` | The static checks | The gate, on a commit of documents only |
| `scripts/check --all` | The static checks, then every test | `bin/check-all`, alongside a rebuild's first review round and at the finish; `scripts/audit` |
| `scripts/check --slow` | The slow tests only | `bin/check-all`, on files the gate already passed in full, so the static checks and fast tests don't run twice |
| `scripts/check --only <name>` | The one check named, as its `check` line names it, and only the setup that check needs | `bin/rules-bite`, to prove a boundary rule again in seconds rather than with every check |

With `--only`, the script exits 2 when no check has that name, so
rules-bite knows to run every check instead, as it does for a script
without `--only`. A script without `--slow` exits 2 for it too, and
`bin/check-all` then runs `--all`. Skip whatever only the other checks need, such as
building an image or starting a container for a check that reads files on
the host: that's most of what `--only` saves.

Write each check's name in quotes on its `check` line, or on a wrapper's
named like `host_check`, not in a variable, and give the files a check
reads a variable of their own, set just before it. On a commit that
changes `scripts/check`, the gate reads which checks the change reaches,
through their lines and the functions and variables they use, and proves
again only those checks' boundary rules. A change to what every check
runs, such as the `check` function or the option parsing, proves them
all.

### Spelling

[typos](https://github.com/crate-ci/typos) (MIT or Apache-2.0) checks
the spelling of every file git doesn't ignore: code, comments, docs and
configs. It knows common misspellings and, with a locale, the other
Englishes' spellings, and rarely flags a correct word. Write
`_typos.toml` at the root:

```toml
# Spelling, checked by typos in American English.

[files]
# Dot files, such as linters' configs, are the project's too.
ignore-hidden = false
extend-exclude = [".git/"]

[default]
locale = "en-us"
```

- **Write American English,** for the widest audience, unless the
  project's own docs already say it writes another, such as British: then
  set `locale` to match, `en-gb`, `en-ca` or `en-au`, and tell the user.
- **Run it as `typos --format brief`,** with no files named. It walks the
  tree itself, skipping what `.gitignore` names, about 20 times faster
  than with every file given as an argument.
- **Allow a word only where it's a name.** A tool's setting or an API
  spelled another way, such as sqlfluff's `capitalisation.keywords`
  rule, goes in `[default]`'s `extend-ignore-re` as a pattern of the name
  in its context. A format's or directive's name that's also a
  misspelling, such as `edn`, goes in `[default.extend-words]`. Never
  allow a common word everywhere: that hides it where it's wrong.
- **Leave out what the project doesn't write,** with `extend-exclude`:
  vendored and generated files, past release notes, and test data
  misspelled on purpose.
- **Install it as the project's other tools are,** with its version
  pinned: `brew install typos-cli`, `cargo install typos-cli`,
  `pip install typos` or a release binary. Where the checks run in a
  container, install it on the host too: the commit-msg hook that Step 6
  installs checks each commit message with it, once `_typos.toml` exists.
  Without typos there, the hook says the message went unchecked and lets
  the commit through.
- **On a project with existing text,** `typos -w` fixes what it finds.
  Read its diff before committing, and put back any name it changed, such
  as a setting, an API or a file pattern, allowing it as above.

Architecture rules and requirement markers count as static checks when
they don't run the tests. Put an architecture rule that is itself a test
with the fast tests. If the project's tests read its documents, such as
doctests in `README.md`, run them under `--static` too.

Rules for the script:

- It's an executable Bash script that follows
  `${CLAUDE_PLUGIN_ROOT}/guides/languages/BASH/coding-style.md`, runs from
  the repository root, and exits non-zero when any check fails.
- **It fails fast.** It runs every static check even after one fails, so
  one commit attempt shows every problem, but if any failed it stops
  there, without running the tests: they're the slow part, and the commit
  is blocked anyway. A gate may instead run static checks in the
  background beside the tests, so the slowest of them doesn't hold the
  tests back; it still fails when any of them fails.
- **Each check prints its full output only when it fails.** Agents read
  every line the gate prints, on every commit, so a passing check's output
  is wasted. The skeleton's `check` function holds each check's output
  back until it knows the result.
- **Each check is timed.** It prints a line with the date and time before
  it starts, and one with the time and its seconds when it ends, whether
  it passes or fails, so any log of the run shows when each step ran and
  how long it took, and a step that hangs shows when it started. Solibre's
  audit once ran for over six hours with no times anywhere, so nobody
  could say which step took them. A check run in the background prints
  its start line when it starts and its end line when it ends.
  `scripts/audit` does the same.
- It needs no network access, and nothing outside the project's own
  development dependencies.
- **Name the guides it checks** on a `# Guides:` line, and the files no
  guide covers on a `# No guide:` line, as patterns from `map.tsv`'s rules.
  Either line can repeat. The gate reads them, and blocks a commit that
  needs a guide the gate doesn't check.
- Copy each tool's config file from the guide's directory in `guides/` into
  the project, and adjust paths to the project's layout.
- It passes on a project with no tests yet. Some test runners fail when they
  find no tests, such as pytest, which exits with status 5. Treat only that
  status as a pass, with a comment saying why, so the check enforces itself
  from the first test on. Never add a placeholder test that checks nothing.

A skeleton to start from:

```bash
#!/usr/bin/env bash
#
# Run the pre-commit checks: formatting, lint and types, then the tests.
#
# Usage: scripts/check [--static | --all | --slow | --only <name>]
#   --static       the static checks only, for a commit of documents
#   --all          the slow tests too
#   --slow         the slow tests only, for files the gate already passed
#   --only <name>  the one check named; exits 2 when there's none
#
# Guides: languages/BASH languages/Python
# No guide: *.ipynb

set -euo pipefail

failed=()
# The one check to run, with --only, and whether it ran.
only=''
ran_only=0

# Prints the date and time, for the lines before and after each check.
now() {
  date '+%F %T'
}

# Runs one check, printing its output only when it fails, between a line
# with the time it started and one with the time and its seconds.
check() {
  local name="$1" output started="${SECONDS}" status=0
  shift
  if [[ -n "${only}" ]]; then
    [[ "${name}" == "${only}" ]] || return 0
    ran_only=1
  fi
  printf '[%s] start: %s\n' "$(now)" "${name}"
  output="$("$@" 2>&1)" || status=$?
  if ((status == 0)); then
    printf '[%s] ok: %s (%d s)\n' "$(now)" "${name}" "$((SECONDS - started))"
  else
    printf '[%s] ==> %s failed (%d s):\n%s\n' "$(now)" "${name}" \
      "$((SECONDS - started))" "${output}"
    failed+=("${name}")
  fi
}

# Prints the failed checks and exits, when any failed.
stop_if_failed() {
  if ((${#failed[@]} > 0)); then
    printf 'Failed: %s\n' "${failed[*]}" >&2
    exit 1
  fi
}

usage() {
  printf 'Usage: scripts/check [--static | --all | --slow | --only <name>]\n' >&2
  exit 2
}

main() {
  local mode="${1:-}"
  case "${mode}" in
    '' | --static | --all | --slow) (($# <= 1)) || usage ;;
    --only)
      (($# == 2)) && [[ -n "$2" ]] || usage
      # Every check can be the one named, the slow tests too.
      only="$2"
      mode=--all
      ;;
    *) usage ;;
  esac
  cd -- "$(git rev-parse --show-toplevel)"

  # --slow runs only the slow tests, on files the gate passed already.
  if [[ "${mode}" != --slow ]]; then
    # The static checks, one line each, using the commands from each
    # guide's tools.md.
    check 'shell format' shfmt -d scripts/
    check 'shell lint' shellcheck scripts/check scripts/check-file \
      scripts/audit scripts/check-requirements
    check 'requirements' scripts/check-requirements docs/specs/*/spec.md \
      -- tests
    check 'format' ruff format --check .
    check 'lint' ruff check .
    check 'types' mypy .
    # The tests are the slow part, so they run only when the rest pass.
    stop_if_failed
    [[ "${mode}" != --static ]] || exit 0

    check 'tests' coverage run -m pytest -m 'not slow'
    check 'coverage' coverage report
  fi
  if [[ "${mode}" == --all || "${mode}" == --slow ]]; then
    check 'slow tests' pytest -m slow
  fi
  stop_if_failed
  if [[ -n "${only}" ]] && ((!ran_only)); then
    printf 'no check named %s\n' "${only}" >&2
    exit 2
  fi
}

main "$@"
```

## Step 3: write scripts/check-file

`scripts/check-file` runs the **per-file** checks from `scripts/check` on
the files it's given, as paths from the repository root. The plugin's hook
runs it on each file an agent writes, so it must take a second or two,
or, for one translation unit's clang-tidy, under a minute:

- **Formatting,** in rewrite mode, such as `ruff format <file>` or
  `shfmt -w <file>`. Unlike `scripts/check`, it fixes the formatting rather
  than reporting it.
- **Linting** of that file, with the same config and the same
  warnings-as-errors as `scripts/check`. It reports problems and never
  rewrites the code to fix them.
- **Spelling,** with `typos --force-exclude --format brief -- <file>`, on
  every file, whatever its kind. `--force-exclude` applies
  `_typos.toml`'s exclusions to a file named.
- **clang-tidy on one translation unit,** for C++, Objective-C and
  Objective-C++: the source file written, or, for a header, one source
  file that includes it, with `--header-filter` limited to that header,
  using the gate's `.clang-tidy` and compilation database. That takes
  seconds to a minute, where across a whole project clang-tidy takes the
  longest of any check, and a finding the gate is first to report costs a
  whole gate run. Skip a file the database has no command for yet, or a
  header no source file includes, and skip them all when there's no
  database: the gate lints them.
- **Nothing that needs the whole project:** no type checker, tests,
  coverage or architecture tests, and no clang-tidy beyond the one
  translation unit. Changing one file can break another, such as a header
  every app includes, so those stay with `scripts/check`, which runs them
  on every commit.
- A file no check covers passes. It prints nothing when every check
  passes, and each failing check's output otherwise, and exits non-zero
  when any fails.
- It follows the same rules as `scripts/check`: Bash, run from the
  repository root, no network.

A skeleton to start from:

```bash
#!/usr/bin/env bash
#
# Format and lint the files given, as each one is written. The per-file
# checks from scripts/check; formatting is rewritten, not reported.

set -euo pipefail

failed=0

# Runs one check, printing its output only when it fails.
check() {
  local output
  if ! output="$("$@" 2>&1)"; then
    printf '==> %s failed:\n%s\n' "$*" "${output}"
    failed=1
  fi
}

main() {
  cd -- "$(git rev-parse --show-toplevel)"
  local path
  for path in "$@"; do
    case "${path}" in
      *.py)
        check ruff format --quiet -- "${path}"
        check ruff check --quiet -- "${path}"
        ;;
      *.sh | scripts/*)
        check shfmt -w -- "${path}"
        check shellcheck -- "${path}"
        ;;
      *) ;;
    esac
  done
  exit "${failed}"
}

main "$@"
```

For C++, add a case that formats the file and lints one translation unit,
with the compilation database in `build/`:

```bash
# Prints the source file to lint for the file given: the file itself, or
# for a header, the first source file that includes it, if the database
# has a command for it.
translation_unit() {
  local path="$1" source
  case "${path}" in
    *.h | *.hh | *.hpp)
      source="$(git grep -l -F -e "/${path##*/}\"" -e "\"${path##*/}\"" \
        -- '*.cc' '*.cpp' | while IFS= read -r candidate; do
        grep -q -F -- "/${candidate}\"" build/compile_commands.json \
          && printf '%s\n' "${candidate}" && break
      done)" || true
      ;;
    *) source="${path}" ;;
  esac
  [[ -n "${source}" ]] || return 0
  grep -q -F -- "/${source}\"" build/compile_commands.json || return 0
  printf '%s\n' "${source}"
}

# Lints the translation unit for the file given, reporting only the
# file's own findings.
tidy_one() {
  local path="$1" source
  [[ -f build/compile_commands.json ]] || return 0
  source="$(translation_unit "${path}")"
  [[ -n "${source}" ]] || return 0
  check clang-tidy --quiet -p build \
    --header-filter="${path//./\\.}$" "${source}"
}
```

```bash
      *.cc | *.cpp | *.h | *.hh | *.hpp)
        check clang-format -i -- "${path}"
        tidy_one "${path}"
        ;;
```

## Step 4: write scripts/test-one

`scripts/test-one` runs **only the tests it's given**, so an agent working
test-first runs the test it's writing in seconds, not the whole suite.
The TDD skill and the builder use it for every red and green run; the
gate runs the fast tests before each commit.

- **Take the commands from each language guide's `### Testing`
  subsection** for each language the project tests in (find it in the
  guide's `tools.md`, under Code quality). It gives the runner's command for
  one file, one test and a directory, how to build only what they need, how
  to list tests, how to tell a no-match name from a failing test, so the
  script exits 2 for it, and how to tell tests that didn't build, load or
  collect from tests that ran and failed, so it exits 3 for those.
- **A tools guide's tests,** such as Docker's, Nix's or OpenTofu's, check
  a whole image, flake or module, not named functions. There, an argument
  names the smallest part the guide's Testing section can run on its own:
  one check of `scripts/test-image`, as `<image> <check>`, one of a
  flake's `checks`, built with `nix build .#checks.<system>.<name>`, or
  one `.tftest.hcl` file, with `tofu test -filter`. The exit statuses are
  the same: 1 only when a check ran and failed, 3 when the image, flake
  or module didn't build.
- **Each argument names a test** the way the project's runner does: a test
  file, a test function where the runner can pick one (`pytest`'s
  `path::name`, `cargo test <name>`, `go test -run <name> ./pkg`), a
  module or package, or a test program. Where the runner can, a source
  file of the code under test stands for the tests of that file.
- **It builds only what those tests need,** incrementally, in the same
  environment the gate's tests run in, such as its container and caches.
  It writes nothing the gate reads, such as pass markers or coverage data,
  so a run never changes what the next commit's gate does.
- **It runs them quietly,** a line for a pass and each failure in full.
  Its exit status says which of four things happened, so red can't be
  mistaken for anything else:
  - **0:** every test named ran and passed.
  - **1:** a test ran and its assertion failed. This, and only this, is
    red.
  - **2:** a name it can't place, which it names. Nothing ran.
  - **3:** the tests didn't build, load or collect: a compile or link
    error, an import of a name that doesn't exist, a missing module or
    function. It says so, with the build's output, and that this isn't
    red: the stub the test calls isn't finished.

  With no argument, it lists what it can run.
- **It runs them unsigned,** as the gate runs `scripts/check`: it sets
  `commit.gpgsign` and `tag.gpgsign` to `false` through `GIT_CONFIG_COUNT`
  entries, after any already set, so a test's throwaway commits don't
  fail to sign.
- It follows the same rules as `scripts/check`: Bash, run from the
  repository root, no network.

A skeleton to start from, for a Python project:

```bash
#!/usr/bin/env bash
#
# Run only the tests given, while you work: test files, test functions
# (path::name) or folders. The gate runs every test before each commit.

set -euo pipefail

# Turns commit and tag signing off for git in the tests, as the gate does,
# after any git config entries already in the environment.
unsigned() {
  local count="${GIT_CONFIG_COUNT:-0}" key
  for key in commit.gpgsign tag.gpgsign; do
    export "GIT_CONFIG_KEY_${count}=${key}" "GIT_CONFIG_VALUE_${count}=false"
    count=$((count + 1))
  done
  export GIT_CONFIG_COUNT="${count}"
}

# Prints the tests for an argument: a source file under src/ stands for
# tests/test_<name>.py, and anything else is passed on as it is.
target() {
  local arg="$1" name
  if [[ "${arg}" == src/*.py ]]; then
    name="${arg##*/}"
    printf 'tests/test_%s\n' "${name}"
  else
    printf '%s\n' "${arg}"
  fi
}

main() {
  local arg status=0
  local -a targets=()
  cd -- "$(git rev-parse --show-toplevel)"
  unsigned
  if (($# == 0)); then
    pytest --collect-only -q
    return
  fi
  for arg in "$@"; do
    targets+=("$(target "${arg}")")
  done
  pytest -q -p no:cacheprovider -- "${targets[@]}" || status=$?
  case "${status}" in
    0 | 1) exit "${status}" ;;
    4 | 5) exit 2 ;; # A name matches no test; pytest names it above.
    2)
      # A test file that doesn't import, such as one naming code with no
      # stub yet, or an interrupted run.
      echo "test-one: the tests didn't collect, so this isn't red:" \
        "finish the stub they call" >&2
      exit 3
      ;;
    *) exit "${status}" ;;
  esac
}

main "$@"
```

## Step 5: write scripts/audit

`scripts/audit` holds the checks that are **slow or need the network**, such
as dependency vulnerability scans (OSV-Scanner and the guide's own audit
tool), gitleaks over the full history, the complexity and duplication
reports (lizard, jscpd), and mutation testing from the Mutation testing
section of each guide's `tools.md`, which shows whether the tests would
catch small changes to the code. It also runs
`scripts/check-requirements --all`, which fails when any requirement in a
spec has no test that names it, and `scripts/check --all`, for the slow
tests. It follows the same rules as
`scripts/check`. The vibe workflow runs it before finishing a task, and CI
should run it too.

**Skip the slow tests when they already passed on the same files.** The
vibe runs `scripts/check --all` through `bin/check-all` first, and starts
the audit only once that has ended, on the same commit. It then sets
`VIBES_CHECK_ALL_PASSED` to the tree that passed. When that's the tree of
`HEAD` (`git rev-parse 'HEAD^{tree}'`) and `git status --porcelain` is
empty, the audit reports the step as passed without running it. Here
`check` is the audit's own function that runs one step and records its
result, as `scripts/check` has:

```bash
if [[ -n "${VIBES_CHECK_ALL_PASSED:-}" \
  && "${VIBES_CHECK_ALL_PASSED}" == "$(git rev-parse 'HEAD^{tree}')" \
  && -z "$(git status --porcelain)" ]]; then
  printf '[%s] ok: slow tests (already passed on this tree)\n' "$(now)"
else
  check 'slow tests' scripts/check --all
fi
```

Anywhere else, such as in CI, it isn't set, and the audit runs them. A
project whose slow tests take most of an hour runs them once a task
instead of twice.

**Or say the audit runs them itself.** A `# Audit: runs-check` line in
the audit's header, beside its `# Guides:` line, says it always runs
`scripts/check --all`, or the project's own equivalent of every check
and test, and fails when any fails. The vibe then runs the audit alone,
without `bin/check-all` first, and when it passes records its tree with
`bin/check-all --record`, so the slow tests count as passed on those
files. Add it when the audit's run of the slow tests is the faster one,
such as when it reuses the project's own records of tests that passed.
On Solibre, `check-all` took 1.9 hours for the slow tests, and the
audit's own run of them 51 minutes. Without the line, the vibe runs
`check-all` and then the audit, as above.

The vibe workflow runs both `scripts/audit` and `scripts/check --all` in a
fresh worktree of the repository, beside the checkout, so the review's
commits don't change what they check. Both must pass there: fetch
anything they need that isn't in git, such as vendored sources, or share
it in a way that doesn't depend on which checkout runs them, such as by
naming it after its own version, not the checkout's folder.

## Step 6: install the hooks

1. Make the scripts executable, then run `scripts/check --all` on the current
   state of the project. Fix or report any failures before going on: a gate
   that already fails can't tell new problems from old ones.
   Then prove each check bites: break it once on purpose, such as with a
   misformatted line, a lint error, a failing test or a forbidden import,
   run `scripts/check`, and see that check fail. Put each breach in a new
   throwaway file, such as a test file whose one test fails, never in an
   edit to an existing test or code, and delete it before the next. A check that can't fail, because its pattern matches no files
   or its tool found nothing to check, looks just like one that passes:
   fix it before you install the hooks. Keep the breach of each
   architecture test, the layers and the entry points, as
   `scripts/breaches/<rule>.patch`, as the builder's instructions
   describe, so `bin/rules-bite` and the gate can prove it again whenever
   the checks, or the files its header's `Reads:` line names, change.
2. Install the git hooks:

   ```sh
   "${CLAUDE_PLUGIN_ROOT}/bin/install-git-hooks"
   ```

   It writes a small stub for each hook, not a link, that runs the hook
   from the newest vibes installed, so updates apply and removing an old
   version's folder breaks nothing; with no vibes installed, it refuses
   the commit. Never link the hooks into `${CLAUDE_PLUGIN_ROOT}`: that's
   one version's folder, and git skips a hook whose link no longer
   resolves, without a word. It replaces vibes' own hooks, and leaves any
   other hook alone: if it reports one, ask the user before running it
   again with `--replace`. If it reports that `core.hooksPath` is set,
   tell the user that their hook manager needs to run the vibes hooks.
3. Commit `scripts/check`, `scripts/check-file`, `scripts/test-one`,
   `scripts/audit`,
   `scripts/check-requirements` if the project has specs, the tool
   config files, and `.vibes-entry-points` if the project names its
   scripts, in one commit. The gate runs on that commit too.

## Naming the scripts

A project that lays out `scripts/` its own way, such as by when each
script runs, names its scripts in `.vibes-entry-points`, committed at the
root of the repository, next to `.vibes-tracker`. Each line names a job
and the script for it, as a path from the root; blank lines and `#`
comments are ignored:

```text
# The scripts vibes runs, and the rest of the gate.
gate        scripts/on-commit/gate.bash
file-check  scripts/on-file-write/check-one-file.bash
test-one    scripts/by-hand/run-named-tests.bash
audit       scripts/on-audit/audit.bash
cleanup     scripts/on-worktree-removal/remove-instance.bash
quick       scripts/on-commit/quick.bash
gate-light  scripts/on-commit/light.bash
gate-handoff scripts/on-commit/handoff.bash
gate-tree   scripts/on-commit/ scripts/lib/
```

A job without a line keeps its name here: `gate` is `scripts/check`,
`file-check` `scripts/check-file`, `test-one` `scripts/test-one`, `audit`
`scripts/audit` and `cleanup` `scripts/check-cleanup`. `quick` has no
default: it names a script that runs, in one go and in seconds, every
check of the gate that's quick, such as formatting, the line rules and
the boundary rules, over what differs from `HEAD`, and the builder runs it
before each commit instead of picking checks from the last run's log.
The gate runs it too, first, when every slot for heavy runs is taken, as
[Sharing the machine](#sharing-the-machine) says, and when it passes,
the gate runs `scripts/check` with `VIBES_GATE_QUICK_PASSED` set to the
tree it passed, the tree of what's staged; otherwise it's empty. Have
`scripts/check` skip the checks the quick script runs when that's the
tree it checks, `git write-tree` in the gate's copy or checkout, so they
don't run twice. Name one when the gate has such a mode, such as a script that runs
`exec scripts/on-commit/gate.bash --only quick "$@"`. `gate-light` and
`gate-handoff` are for a slow gate, as
[A light gate for a slow gate](#a-light-gate-for-a-slow-gate) says:
`gate-light` has no default, and `gate-handoff`'s is the gate's script.
Without the file,
every job does, so write it only for a project whose scripts are
elsewhere. Each script takes the same arguments and prints the same lines
as this skill says of the one it stands for. `gate-tree` names the files
and folders of the gate, besides its own script, whose change should count
as a change to the gate: a change to any of them, as to the gate's script,
the light and handoff gates', `file-check`'s or the file itself, is a
change to the gate. The loosening
note covers it, and `bin/rules-bite` proves every breach again. The project
chooses what it names: it may leave out helpers, such as shared libraries
or a rule engine whose breaches name it on their `Reads:` lines, so that
routine edits to them don't re-prove every breach.

A `gate-tree` file that feeds only some checks, such as one step file
for each check, can name them in its header, the comment lines at its
top, one a line:

```bash
#!/usr/bin/env bash
# Gate check: c++ lint
```

The gate's `bin/rules-bite --staged` then proves again, for a change to
that file, only the breaches of the checks it names, by their `Check:`
line or the name in `Fails with:`. A file without the header, such as a
library every step sources, and a change that adds, drops or renames a
check in the header, still prove every breach; and the vibe's last
`rules-bite --changed` proves every one, which catches a header that
names too few.

Every part of vibes reads the file the same way, through
`"${CLAUDE_PLUGIN_ROOT}/bin/entry-point" <job>`, which prints the job's
script; an agent runs it from the root to find, for example, the
project's test-one. The gate reads the file from what's being committed:
a commit that moves the gate and changes the file to match is checked
with the gate where the commit puts it. A line that names an unknown job,
names a job twice, or names a path outside the repository, or a script
that isn't an executable file, or a `gate-tree` path that isn't there, is
an error that names the line, and the gate refuses every commit until
it's fixed: nothing falls back to the name here.

## Skipping what a commit can't affect

A gate may skip each check, and each group of tests, whose inputs the
commit doesn't touch, so a commit pays only for what it can change. This
is a speed-up, not a loosening:

- **Each check names its inputs:** the files it reads, as path patterns,
  with its own step's script. A check whose inputs the commit doesn't touch
  prints that it skipped, with its name, and passes.
- **Tests may be chosen by what the change touches,** such as only the
  tests of the tools a commit changes and of those that use them, with
  every test run when a file they all share changes.
- **The coverage minimum may be checked in full runs only,** when the gate
  runs a subset of the tests and a subset's coverage would mislead.
- **`--all` and `--only` run everything they name,** never skipping by
  path, so `bin/check-all`, the audit and `bin/rules-bite` see every check.

## A light gate for a slow gate

When the gate takes more than about ten minutes, because it builds and
runs tests no commit can skip, a vibe run spends much of its day waiting
on it: on Solibre, 7.7 of 13.5 working hours, with 15 to 38 minutes a
run. Such a project can name a light gate as `gate-light` in
`.vibes-entry-points`. Each commit on a vibe run's rebuild branch,
`vibe/<name>`, then runs it instead of `scripts/check`:

- **It builds and tests nothing:** formatting, every linter over the
  files that differ from `HEAD`, the boundary rules and the like, in
  seconds. It takes no slot for heavy runs. Its own `# Gate:` line says
  how it runs, such as in a copy; the guides are still those on
  `scripts/check`'s `# Guides:` line, and the subject, spelling,
  debug-tag and breach checks run as on any commit.
- **The full gate runs at each builder's handoff** instead:
  `"${CLAUDE_PLUGIN_ROOT}/bin/full-gate" --since <commit>` runs it in a
  copy on the branch's newest commit, with every change since the last
  commit it passed as the change it checks, while the next builder
  works. Only one runs at a time. It runs the script `gate-handoff`
  names, or the gate's: name one to leave to the audit what later work
  doesn't build on, such as lint of files that include a changed header
  but weren't changed, or fuzz builds, when the audit runs them. A
  `# Gate: per-batch` line on that script has it run once each batch of
  the rebuild plan has landed instead, for a machine the builders need
  most of: a failure then surfaces up to a batch later.
- **Its failures are fixed by `fixup!` commits,** and before the run
  ends, `git rebase --autosquash`, with the light gate on every commit it
  writes, folds each into the commit it fixes, so each commit that
  reaches the base holds its fixes and passes the light gate, and the
  head passes the full gate and the audit.

The trade: a build or test failure outside the tests a builder ran is
found at the next handoff, 15 to 40 minutes after its commit, not at
it; and the commits between are no longer each proven to build and pass
their tests, which only bisecting needs. Every other branch, and any
commit with `VIBES_GATE=full` set, runs `scripts/check` as before.

## When the gate is older than this skill

A project whose gate has `scripts/check` but no `scripts/check-file` or no
`scripts/test-one` was set up before the steps above. Bring it up to date in
one commit: write whichever is missing, `scripts/check-file` as Step 3 says and
`scripts/test-one` as Step 4 says, or make an existing `scripts/test-one` run
its tests unsigned, as Step 4 says; make `scripts/check` fail fast, with its
static checks before its tests; add its `--static`, `--all`, `--slow` and `--only`
modes; add the spelling check, as [Spelling](#spelling) says, to
`scripts/check` and `scripts/check-file`; and move its slow tests under `--all`, telling the user which tests
moved. Keep every check it already has. Then install the hooks again as Step
6 says, which turns links to a plugin version's folder into stubs and adds a
missing `commit-msg` hook. A script that ignores its arguments still works
with the gate meanwhile: it runs everything every time. One without
`--only` works with rules-bite too, which then runs every check for each
breach.

## When the project needs a new guide

When a change adds a kind of file the gate doesn't check yet, such as the
first Dockerfile, the gate blocks the commit and names the guide. Then:

1. Read the guide's `coding-style.md`, `idioms.md` and `tools.md`, and make
   the new files follow them.
2. Add the checks from its `tools.md` to `scripts/check` (and
   `scripts/audit`), and its formatter and linter to `scripts/check-file`,
   copy its config files, and add the guide to the `# Guides:` line.
3. Run `scripts/check`, fix what it finds, and commit the gate change on
   its own, before the files that need it.

## Checking a copy

By default the gate runs `scripts/check` in the checkout, so nothing may change
there until the commit ends, and an agent waits out every gate. A
`# Gate: copy` line in `scripts/check` has the gate run it in a throwaway
worktree of what's staged instead: HEAD, with the commit's files staged. The
agent can then go on with its next change while the gate runs; only staging
something refuses the commit, which `git rm` and `git mv` do too. The gate
looks at what's staged every 2 seconds and stops the check, and everything it
started, as soon as that changes, rather than refusing at the end of a long
run. Unstaged changes and untracked files stay in the
checkout, out of the copy, so the gate doesn't refuse them, unless
`scripts/check` itself differs from what's staged: the gate reads its lines in
the checkout, so it then checks the checkout. Add the line when the checks need
nothing but the tracked files and tools outside the checkout. A copy has none
of the checkout's ignored files, such as `node_modules/`, a build folder or
`.vibes/`, so a check that needs them would start cold or fail.

`# Gate: copy keep` keeps the copy between commits instead, one for each
checkout, in the temporary folder, and brings it up to what's staged by
rewriting only the files that differ. What its checks build stays there,
ignored files included, so incremental builds and tools' caches stay
warm, and its unchanged files keep their times. Add `keep` when a cold
build costs minutes and the project's build notices a changed or deleted
source on its own, as make, CMake and cargo do: a build that trusts what's
already built could pass on a stale object. The checks' containers or
volumes, named after `VIBES_GATE_CHECKOUT`, stay with it, so
`scripts/check-cleanup` doesn't run between commits. A gate that finds the
kept copy in use by another gate checks a throwaway copy of its own, and
one killed while using it leaves it for the next gate to remove and make
again. The agent can
only go on while the gate runs inside git, so install the git hooks, as Step 6
says: without them, Claude Code's own hook runs the gate before the commit
starts, and the agent waits.

In a copy, `VIBES_GATE_CHECKOUT` names the checkout the copy stands for.
A check that names what it starts after the checkout's folder, such as a
container or a volume, or reads state kept there, can use it. Anything it
shares with the checkout must stay correct while the agent goes on
working there, such as running `scripts/test-one` at the same time.
`bin/rules-bite` sets it too, for the checks and the cleanup in its own
throwaway copies, whatever the gate's mode, so proving a rule again can
use what the checkout already built rather than starting cold. There it
also sets `VIBES_RULES_BITE` to `1`, so a check that keeps state for the
gate's copy, such as a mark of what its last run built, can leave that
state alone in a copy holding a breach. It proves
several breaches at once, each in a copy of its own, all standing for
the same checkout: one for each processor, at most 4, or as many as
`VIBES_RULES_BITE_JOBS` says, which `1` sets to one at a time. In the
gate it starts beside the checks, rather than after them, two at a time
unless `VIBES_RULES_BITE_JOBS` says, so the checks keep most of the
machine, and it's stopped as soon as the checks fail. Each copy
holds a breach, code broken on purpose, so anything shared must keep
nothing built from it that a later run would take for the real code:
key what's built by its sources' content, or rebuild what a copy built
from content that differs, as the gate's copy needs anyway.

When `scripts/check` starts something that outlives it, such as a
container named after the folder it runs in, add an executable
`scripts/check-cleanup` that removes it. The gate runs it in the copy, with
the same `VIBES_GATE_CHECKOUT`, just before it removes the copy.
`bin/rules-bite` runs it in each of its own throwaway copies too, and
`bin/remove-worktree` in each worktree the skills remove, such as the
audit's and the slow tests'. Its failure is reported, but never blocks the
commit.

A gate killed outright, as with `SIGKILL`, can't remove its copy. Each
copy is a git worktree locked with the gate's process id, so the next
copy-mode gate in the repository removes the copies whose gates have gone,
and their registrations. It doesn't run `scripts/check-cleanup` in them,
since that acts for the checkout, which may have a gate running by then,
so what such a copy's checks started stays until the project's own
cleanup finds it.

## Seeing each failure as it comes

By default the gate waits for `scripts/check` to end, so a format check
that fails in seconds is reported only once every check after it has run,
which on a slow project can be an hour. While it runs, until it has also
proved the boundary rules, the gate names the run's output in
`.vibes/commit-gate/live` in the checkout, and
`bin/watch-gate` reports each check that fails as soon as its line, as
the `check` function in [Step 2](#step-2-write-scriptscheck) prints it,
appears, such as `[2026-12-13 10:00:00] ==> lint failed (3 s):`, with the
check's output. When the gate checks a copy, as
[Checking a copy](#checking-a-copy) says, the agent that committed can
fix each failure in the working tree while the run goes on to find the
rest. The run goes to its end, so one run finds every failure: staging
anything before it ends would stop it, and Claude Code's staging guard
refuses that. Once the commit reports, the agent stages the fixes and
commits again, so a commit takes two runs, not one for each failure. The builder works this way, and when an
agent runs a commit in the background, Claude Code's commit hook reminds
it to start `watch-gate` beside it.

`watch-gate` hears of a failure only from that line, which the `check`
function prints once a check ends. A check that runs in batches, such as
a linter run on one group of files after another, would be reported only
once its last batch ends, which can be many minutes after the first one
failed. Have such a check print a line of the same form as soon as a batch
fails, followed by that batch's output, and go on with the rest.

## Sharing the machine

The gate's checks, `bin/check-all`'s slow tests and the audit are the
heavy runs: two at once on a machine that fits one can take three times
as long each. Each takes one of the slots `bin/heavy-slot` keeps in the
repository's shared git folder, as many as `.vibes/capacity.json`'s
`slots`, from `bin/capacity`, or `VIBES_HEAVY_SLOTS` says: in a cache
from before it counted slots, its `builders`. With one slot, `bin/capacity`
may still allow two builders, since a builder runs its gate only part of
the time, and their gates take turns. A run
that finds them all taken joins a queue and waits, and says which runs
hold them and which wait ahead of it. Slots go to waiters in the order
they came: a run that comes later, or doesn't wait, never takes a slot a
waiter ahead of it is due. A run that gives its slot back between steps
and takes one again joins the back. The queue is the file `queue` beside
`holders` in the slots folder, one `<pid> <what> <checkout>` a line, in
order; a dead process's line is dropped. A
commit of documents only, which runs `scripts/check --static`, takes no
slot and never waits: it builds and tests nothing, and on Solibre one
waited 42 minutes behind another checkout's gate for a 46-second check. A
commit's gate waits live and beating, so `bin/watch-gate` and a watch on
the checkout know it's there. Before a commit's gate waits, it runs the
project's `quick` script, when `.vibes-entry-points` names one, in the
copy or the checkout it checks, and refuses the commit at once when that
fails, so a commit a check of seconds would refuse doesn't wait many
minutes for a slot first. With a slot free, it skips that step, since the
full run starts at once. A run started inside one that holds a slot,
such as an audit's own `check-all`, runs in its slot. With no capacity
measured and no `VIBES_HEAVY_SLOTS`, nothing waits. `scripts/test-one`
takes no slot: a single test is light, and runs beside anything.

## Stopping at the first failure

A `# Gate: fail-fast` line in `scripts/check` has the gate stop it, and
everything it started, as soon as its output has a failed check's line,
and block the commit then, without waiting for the agent. It looks every
2 seconds. A run stopped that way is always blocked, whatever it exits
with, and the checks after the failure don't run, so the next run may
find more. It goes with `copy` on one line, as in `# Gate: copy fail-fast`.

Watching each failure as it comes, above, usually serves better: one run
finds every failure while the agent fixes them, where fail-fast takes a
run for each. Add the line when the machine matters more, as when several
builders share it, and a run that will be refused should give up its
processors at once.

Add it only when every such line means `scripts/check` will fail. A
script that prints the lines of steps inside a check whether the check
passes or not, such as a boot it retries, might print one for a step whose
check still passes, and the gate would then refuse a commit that should go
through.

While the gate runs, in the checkout or a copy, from the start of
`scripts/check` to the end of proving the boundary rules, it touches
`.vibes/commit-gate/heartbeat` in the checkout every 30 seconds, so a watch
on the checkout, such as the vibe skill's, sees a long commit is still
going. It stops once the run has taken twice as long as the slowest in
`runs.log`, at least 30 minutes and at most 4 hours, so a check that's
stuck goes quiet, and the watch reports it.

That heartbeat covers only the gate. A check run outside it, such as
`scripts/check --only <name>`, may change nothing in the checkout for
many minutes while its work runs somewhere else, such as in a container,
and the watch would report the agent stuck. When a step can run that
long out of sight, have `scripts/check` touch a file in the checkout,
such as one in an ignored `build/` folder, every minute while it runs.

## Rules for every commit

- Commit through the gate every time: never bypass it with `--no-verify`,
  `-n` or by deleting the hook.
- When the gate blocks a commit, fix the cause and commit again. Don't weaken
  a check or a test to get past it. Skipping what a commit can't affect, as
  [above](#skipping-what-a-commit-cant-affect), isn't weakening it.
- Extend the gate by adding: a new check, a new file to an existing one, a
  guide to the `# Guides:` line. When an existing check truly has to change,
  change it, and say in your report what you changed and why.
- To commit part of the working tree, stash the rest first, as the
  [atomic commits](../atomic-commits/SKILL.md) skill describes.
