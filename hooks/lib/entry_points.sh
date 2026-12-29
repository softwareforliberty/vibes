# shellcheck shell=bash
#
# The scripts vibes runs for a project, and the files that make up its
# gate, as the project's committed .vibes-entry-points names them:
#
#   # Comments and blank lines are ignored.
#   gate        scripts/on-commit/gate.bash
#   file-check  scripts/on-file-write/check-one-file.bash
#   test-one    scripts/by-hand/run-named-tests.bash
#   audit       scripts/on-audit/audit.bash
#   cleanup     scripts/on-worktree-removal/remove-instance.bash
#   quick       scripts/on-commit/quick.bash
#   gate-light  scripts/on-commit/light.bash
#   gate-handoff scripts/on-commit/handoff.bash
#   gate-tree   scripts/on-commit/ scripts/lib/
#
# Each job runs the script its line names, from the repository's root, or,
# without a line or the file, its default: scripts/check, scripts/check-file,
# scripts/test-one, scripts/audit and scripts/check-cleanup. quick, the
# gate's quick checks in one run for the builder before each commit, has no
# default: without a line, the project has none. gate-light, the light gate
# that a commit on a vibe/ branch runs instead of the gate, which
# bin/full-gate then runs at each builder's handoff, has no default either:
# without a line, every commit runs the gate. gate-handoff names what
# bin/full-gate runs, when the project leaves some of the gate to the audit,
# such as lint of files the change didn't touch; without a line it runs the
# gate. gate-tree names the files and folders, besides the gate's, the light
# and handoff gates' and file-check's scripts and this file, whose changes
# change the gate. A line naming an unknown job, a job
# named twice, a path outside the repository, or a script that isn't an
# executable file is an error that names the line: nothing falls back.
#
# Every caller reads the file through these functions, or bin/entry-point,
# so they all agree.

readonly ENTRY_POINTS_FILE=".vibes-entry-points"
readonly ENTRY_POINTS_JOBS="gate file-check test-one audit cleanup quick"" gate-light gate-handoff"
readonly ENTRY_POINTS_TREE="gate-tree"

# Prints a job's default script, or nothing for quick and gate-light, which
# have none. gate-handoff's is the gate's default: entry_points::pick gives
# it the gate's line when the file has one.
entry_points::default() {
  case "$1" in
    gate | gate-handoff) echo scripts/check ;;
    file-check) echo scripts/check-file ;;
    test-one) echo scripts/test-one ;;
    audit) echo scripts/audit ;;
    cleanup) echo scripts/check-cleanup ;;
    quick | gate-light) ;;
    *) return 1 ;;
  esac
}

# Prints the reason a path a line names can't be used, or nothing.
entry_points::bad_path() {
  local path="$1"
  case "/${path%/}/" in
    //*) echo "\"${path}\" isn't a path from the repository's root" ;;
    */../* | */./*) echo "\"${path}\" has a \".\" or \"..\" in it" ;;
    *) ;;
  esac
}

# Checks the form of a .vibes-entry-points file's text, read on stdin, and
# prints its lines, each as its job and its paths, separated by spaces.
# With a root given, each path must also be there: a job's an executable
# file, gate-tree's a file or a folder. Prints each problem, naming its
# line, on stderr, and returns 1 when there's any.
entry_points::lines() {
  local root="${1-}" line job path reason seen=" " number=0 status=0
  local -a words
  while IFS= read -r line || [[ -n "${line}" ]]; do
    number=$((number + 1))
    line="${line%%#*}"
    read -r -a words <<<"${line}"
    ((${#words[@]} > 0)) || continue
    job="${words[0]}"
    reason=""
    if [[ " ${ENTRY_POINTS_JOBS} ${ENTRY_POINTS_TREE} " != *" ${job} "* ]]; then
      reason="there's no job \"${job}\"; the jobs are ${ENTRY_POINTS_JOBS// /, } and ${ENTRY_POINTS_TREE}"
    elif [[ "${seen}" == *" ${job}:"* ]]; then
      reason="\"${job}\" is named again"
    elif ((${#words[@]} == 1)); then
      reason="\"${job}\" names no path"
    elif [[ "${job}" != "${ENTRY_POINTS_TREE}" ]] && ((${#words[@]} > 2)); then
      reason="\"${job}\" names more than one script"
    fi
    if [[ -z "${reason}" ]]; then
      for path in "${words[@]:1}"; do
        reason="$(entry_points::bad_path "${path}")"
        [[ -z "${reason}" && -n "${root}" ]] || break
        if [[ "${job}" == "${ENTRY_POINTS_TREE}" ]]; then
          [[ -e "${root}/${path}" ]] || reason="\"${path}\" isn't there"
        elif [[ ! -f "${root}/${path}" || ! -x "${root}/${path}" ]]; then
          reason="\"${path}\" isn't an executable file"
        fi
        [[ -z "${reason}" ]] || break
      done
    fi
    if [[ -n "${reason}" ]]; then
      printf '%s:%d: %s\n' "${ENTRY_POINTS_FILE}" "${number}" "${reason}" >&2
      status=1
      continue
    fi
    seen+="${job}:${number} "
    printf '%s\n' "${words[*]}"
  done
  return "${status}"
}

# Prints the lines of the repository's .vibes-entry-points, checked against
# the files in its root, as entry_points::lines does, or nothing when it has
# none.
entry_points::read() {
  local root="$1"
  [[ -e "${root}/${ENTRY_POINTS_FILE}" ]] || return 0
  entry_points::lines "${root}" <"${root}/${ENTRY_POINTS_FILE}"
}

# Prints the script a job runs, as a path from the repository's root, from
# lines as entry_points::lines prints them, read on stdin.
entry_points::pick() {
  local job="$1" line gate=""
  while IFS= read -r line; do
    if [[ "${line%% *}" == "${job}" ]]; then
      printf '%s\n' "${line#* }"
      return 0
    fi
    [[ "${line%% *}" != gate ]] || gate="${line#* }"
  done
  # Without a line of its own, the handoff gate is whatever the gate is.
  if [[ "${job}" == gate-handoff && -n "${gate}" ]]; then
    printf '%s\n' "${gate}"
    return 0
  fi
  entry_points::default "${job}"
}

# Prints the script a job runs in a repository, as a path from its root.
# Returns 1, with the file's problems on stderr, when its file has any.
entry_points::path() {
  local root="$1" job="$2" lines
  lines="$(entry_points::read "${root}")" || return 1
  entry_points::pick "${job}" <<<"${lines}"
}

# Prints the paths whose changes change a repository's gate, one a line:
# the gate's, the light and handoff gates' when it names them, and
# file-check's scripts, the file itself, and what gate-tree names. Returns 1, with the file's problems on stderr, when it has any.
entry_points::gate_files() {
  local root="$1" lines
  local -a tree
  lines="$(entry_points::read "${root}")" || return 1
  entry_points::pick gate <<<"${lines}"
  entry_points::pick gate-light <<<"${lines}"
  # Its default, the gate, is already listed.
  [[ $'\n'"${lines}" != *$'\n'"gate-handoff "* ]] \
    || entry_points::pick gate-handoff <<<"${lines}"
  entry_points::pick file-check <<<"${lines}"
  echo "${ENTRY_POINTS_FILE}"
  # With no gate-tree line, read meets only the end of its input.
  read -r -a tree < <(entry_points::pick "${ENTRY_POINTS_TREE}" <<<"${lines}") \
    || true
  # Bash 3.2 treats an empty array as unset, which set -u rejects.
  ((${#tree[@]} == 0)) || printf '%s\n' "${tree[@]}"
}

# Returns 0 when a repository has a gate: an executable script for the job,
# or a .vibes-entry-points with a problem, which the gate reports.
entry_points::gated() {
  local root="$1" path
  path="$(entry_points::path "${root}" gate 2>/dev/null)" || return 0
  [[ -x "${root}/${path}" ]]
}
