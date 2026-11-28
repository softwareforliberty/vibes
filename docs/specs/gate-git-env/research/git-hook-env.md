# What git puts in a pre-commit hook's environment

Date: 2026-11-28. Git 2.56.0 (Homebrew), macOS. Measured by the main agent:
a scratch repository with one linked worktree and a pre-commit hook that
logs its GIT_* variables, the index git would use with none set
(`env -u GIT_DIR -u GIT_INDEX_FILE git rev-parse --path-format=absolute
--git-path index`), and `git diff --cached --name-only` with and without
the exported variables. Each kind of commit was made in the main checkout
and in the worktree. Log: scratchpad/hookenv2/log in the session that ran
it; the script is in the gate-git-env run's state.

| Checkout | Commit | GIT_DIR | GIT_INDEX_FILE | Default index sees the commit? |
| --- | --- | --- | --- | --- |
| main | `git commit` | unset | `.git/index` (relative) | yes |
| main | `git commit -a` | unset | absolute `.git/index.lock` | no: shows nothing staged |
| main | `git commit <path>` | unset | absolute `.git/next-index-<pid>.lock` | no: shows the old staging |
| worktree | `git commit` | absolute `.git/worktrees/<wt>` | absolute `.../worktrees/<wt>/index` | yes |
| worktree | `git commit -a` | absolute | absolute `.../index.lock` | no |
| worktree | `git commit <path>` | absolute | absolute `.../next-index-<pid>.lock` | no |

GIT_PREFIX is set (empty) in every case. GIT_WORK_TREE, GIT_COMMON_DIR,
GIT_OBJECT_DIRECTORY and GIT_NAMESPACE were never set.

So: an absolute GIT_DIR reaches the checks only in a linked worktree, but
an absolute GIT_INDEX_FILE reaches them in a main checkout too, for
`commit -a` and path commits. A command in a throwaway repository that
writes the index, such as `git add`, would then write into the index of
the commit being made. With either variable removed, git run in the
checkout's root finds the repository from the working directory, and its
default index is the right one for a plain `git commit` but not for
`-a`, `<path>`, `--include` or `--only` commits, where the committed index
is the temporary one.
