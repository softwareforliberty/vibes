# Spec: Keep the gate's checks out of the real repository

## Summary

The vibes commit gate's pre-commit hook runs the project's `scripts/check`.
Git runs the hook with environment variables that name the repository and
the index, and every command `scripts/check` runs inherits them
(source: research/git-hook-env.md):

- in a linked worktree, `GIT_DIR` is the worktree's absolute git
  directory, and `GIT_INDEX_FILE` an absolute path;
- in any checkout, `git commit -a` and `git commit <paths>` set
  `GIT_INDEX_FILE` to an absolute temporary index that holds the commit.

So a test that makes a throwaway repository with `git init` in a
temporary directory acts on the real repository instead: in a worktree,
its commits, branches and config go into the real one, and in any checkout
its `git add` can write into the index of the commit being made. On
2026-11-28 the vibes repository's own tests, run by the gate from a
worktree, set `core.bare=true` and `core.hooksPath=.husky` in its config,
created two branches and committed onto the worktree's branch. The vibe
workflow builds batches in worktrees (`.vibes/workers/<k>`), so any project
whose tests run git is at risk.

This task makes the gate run `scripts/check` without those variables, so
the commands it runs find the repository from their working directory, as
they would outside a hook.

## Scope

**In scope:**

- `hooks/lib/commit_gate.sh`: the environment `scripts/check` runs in.
- vibes' own `scripts/check`, before its tests (R10).
- `skills/commit-gate/SKILL.md`: one line on what `scripts/check`'s git
  sees.
- Tests in `tests/hooks/test_commit_gate.py`, and `CHANGELOG.md`.

**Out of scope:**

- `bin/rules-bite --staged`. It must read the index being committed, and
  it already removes git's variables from everything it runs after
  reading it (`lib/rules_bite/cli.py`), so it is left as it is.
- The gate's own git commands, such as its snapshot and `git diff
  --cached` checks: they keep git's environment, so they still see what is
  being committed.
- The commit-msg hook, which runs no project command.
- Releasing a new plugin version: the git hook stubs run the newest vibes
  in the plugin cache, so the fix protects projects once a release with it
  is installed.
- Scrubbing the environment in each project's own tests.

## Definitions

- **Repository variables:** `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`,
  `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY`,
  `GIT_ALTERNATE_OBJECT_DIRECTORIES` and `GIT_NAMESPACE`: the variables
  that point git at a repository, an index or its objects rather than
  letting it find them from the working directory.
- **The checkout's own repository:** the repository git finds from the
  root of the working tree being committed, with no repository variable
  set.

## Requirements

- **R1:** Except as R3 says, the gate runs `scripts/check`, in whatever
  mode, with every repository variable removed from its environment.
  Every other variable, such as `GIT_AUTHOR_NAME`,
  `GIT_CONFIG_PARAMETERS`, `GIT_PREFIX` and `PATH`, is passed on
  unchanged.
- **R2:** `scripts/check` still runs from the root of the working tree
  being committed, as now.
- **R3:** When, with the repository variables removed, git run in that
  root finds no repository, or one whose common git directory differs
  from the one the hook was given, as with a repository used through
  `--git-dir` and `--work-tree`, the gate passes the variables on
  unchanged, as today.
- **R4:** The gate's own git commands, before and after `scripts/check`,
  keep the environment git gave the hook.
- **R5:** In a linked worktree and in a main checkout, when
  `scripts/check` runs `git init` in a new temporary directory and then,
  there, adds a file, commits, creates a branch and sets `core.bare` and
  `core.hooksPath`:
  - the real repository's config, branches, other worktrees' `HEAD`s and
    worktree list are unchanged afterwards;
  - the commit goes ahead, and holds exactly what it would have held
    without those commands;

  for a plain `git commit`, a `git commit -a` and a `git commit <path>`.
- **R6:** In a plain `git commit`, git run in `scripts/check` with no `-C`
  sees the checkout being committed: `git rev-parse --show-toplevel` is
  its root and `git diff --cached --name-only` lists the staged files, in
  a main checkout and in a linked worktree.
- **R7:** In a `git commit -a`, `<paths>`, `--include` or `--only`, git run
  in `scripts/check` reads the checkout's normal index, not the temporary
  one git made for the commit. The user chose this on 2026-11-28 over
  refusing such commits. The files on disk still match the commit, since
  the gate refuses unstaged and untracked changes. In those commits git
  holds the normal index's lock while the hook runs, so a check can't write
  that index: its `git add`, `git stash` or `git update-index` in the
  checkout fails with `index.lock: File exists`.
- **R8:** The commit-gate skill's rules for `scripts/check` say it runs
  without git's repository variables, so git in it finds the checkout's
  own repository, and that in a `-a` or path commit a check reading the
  index sees the normal index, not the commit's, and can't write it.
- **R9:** `CHANGELOG.md` has an entry under `[Unreleased]`, **Fixed**,
  and one under **Changed** for R7 (CONTRIBUTING.md files a change in how
  the gate behaves there). The **Fixed** entry says the gate runs `scripts/check` without git's repository variables,
  so a project's tests that make throwaway repositories can no longer
  change the real repository, or the commit being made. The **Changed**
  entry says that in a `-a` or path commit, git in `scripts/check` now
  reads the checkout's normal index, not the commit's, and can't write it.
- **R10:** vibes' own `scripts/check` removes the repository variables
  before it runs the tests, so they can't act on this repository even when
  an older installed gate passed the variables on. Under the 0.8.0 gate, a
  plain commit in a main checkout gives `GIT_INDEX_FILE=.git/index`, and a
  test's `git worktree add` in a throwaway repository then fails with
  `index file open failed: Not a directory`.

## Interfaces

None. What a user sees is unchanged, apart from R5's damage no longer
happening and R7.

## Quality requirements

None.

## Constraints

- `hooks/lib/commit_gate.sh` is Bash, held to the BASH guide; its tests
  are Python `unittest`, held to the Python guide.
- The tests make their repositories in temporary directories, and run the
  hook as git does, through a real `git commit`, in a linked worktree and
  in a main checkout, since only git sets the variables. Each test removes
  the repository variables from its own environment before it starts, so
  it can't itself act on the vibes repository when the gate runs it.
- The run builds in the main checkout, never a worktree, with plain
  `git commit`s, until the fix is in the installed plugin.

## Assumptions

- Removing `GIT_INDEX_FILE` too, not only `GIT_DIR`: in a `-a` or path
  commit the exported index is absolute in any checkout, and a throwaway
  repository's `git add` would write into it (source:
  research/git-hook-env.md).
- The variables are removed with `env -u`, which macOS and GNU coreutils
  both have, or by unsetting them in a subshell; the builder may use
  either.

## Open questions

None.

## Change log

| Date | Ids | Change | Why |
| --- | --- | --- | --- |
| 2026-11-28 | R10 | Added: vibes' own `scripts/check` drops the repository variables before its tests. | The installed 0.8.0 gate still passes them, and two tests that run `git worktree add` failed under it, blocking the fix's own commit. |
| 2026-11-28 | R9 | Added a **Changed** entry for R7. | CONTRIBUTING.md and the changelog's preamble file a change in gate behaviour under **Changed**; a review found R7 is one. |
