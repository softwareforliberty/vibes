# shellcheck shell=bash
#
# The vibes commit gate: refuses a commit unless the project's own checks
# pass on exactly what is being committed.
#
# A project opts in by providing an executable scripts/check that lints and
# runs the tests. Projects without one are left alone. A project's
# .vibes-entry-points may name another script for the gate, and for its
# cleanup (hooks/lib/entry_points.sh); scripts/check and scripts/check-cleanup
# here stand for whichever it names. A commit of
# documents only (hooks/lib/documents.sh) runs scripts/check --static, its
# checks without the tests, since a document can't break a test; a script
# that takes no arguments runs everything anyway. A commit that changes
# scripts/check, scripts/check-file or a breach in scripts/breaches/ also
# has bin/rules-bite apply each breach that proved a boundary rule, and is
# blocked if the rule no longer catches it. A commit is also refused when
# files change while the checks run.
#
# On a vibe run's rebuild branch, vibe/<name>, a project whose
# .vibes-entry-points names a gate-light script runs that instead of
# scripts/check, so each commit waits seconds rather than for a build and
# its tests: it takes no slot for heavy runs and no quick script first.
# bin/full-gate runs scripts/check at each builder's handoff instead, on the
# branch's newest commit, and the run folds the fixes for what it finds
# into the commits they fix before it ends. VIBES_GATE=full runs
# scripts/check anyway. The light gate's own "# Gate:" line says how it
# runs; the guides are still scripts/check's.
#
# A scripts/check with a "# Gate: copy" line runs instead in a throwaway
# copy of what's staged, with VIBES_GATE_CHECKOUT naming the checkout, so
# the checkout may change while it runs; only a change to what's staged
# refuses the commit. Before the copy goes, the gate runs the project's
# scripts/check-cleanup in it, when there is one, to remove what the checks
# started for it, such as a container.
#
# A scripts/check with a "# Gate: fail-fast" line is stopped as soon as its
# output has a failed check's line, as the commit-gate skill's check
# function prints it, such as "[2026-12-13 10:00:00] ==> lint failed (3 s):",
# and the commit is blocked then, rather than when every check has run.
#
# While the gate runs scripts/check and proves the boundary rules beside it,
# it touches .vibes/commit-gate/heartbeat in the checkout every 30 seconds,
# so a watch on the checkout, such as bin/watch-agent's, sees the commit is
# still going. It stops once the run has taken twice as long as the
# slowest in runs.log, so that a stuck check goes quiet and the watch
# reports it.
#
# For as long, .vibes/commit-gate/live in the checkout names the gate's
# process and the file the check's output goes to, so that bin/watch-gate
# can report each failed check as soon as it's printed, and a builder can
# start fixing it while the run goes on. The output file goes once
# scripts/check ends; the live file once the whole gate does.

# shellcheck source=hooks/lib/guides.sh
source "$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")/guides.sh"
# shellcheck source=hooks/lib/documents.sh
source "$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")/documents.sh"
# shellcheck source=hooks/lib/entry_points.sh
source "$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")/entry_points.sh"
# shellcheck source=hooks/lib/heavy_slots.sh
source "$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")/heavy_slots.sh"

# The project's scripts/check, as a path from its root, as its
# .vibes-entry-points names it: gate::run sets it.
GATE_CHECK_SCRIPT="scripts/check"
# The script the gate runs: scripts/check, or the light gate on a vibe/
# branch (gate::light_script). gate::run sets it, and GATE_LIGHT to 1 for
# the light gate. Its own "# Gate:" line says how it runs; the guides come
# from scripts/check's "# Guides:" line either way.
GATE_RUN_SCRIPT="scripts/check"
GATE_LIGHT=0
# The lines of a failed run's output shown: its last ones, or, when it
# names the checks that failed, the first and last of each failed check's,
# since a check can print thousands, such as a formatter's diff, and say
# what failed at either end.
readonly GATE_OUTPUT_LINES=60
readonly GATE_FAILED_CHECK_HEAD=150
readonly GATE_FAILED_CHECK_TAIL=50
# Where the last run of scripts/check keeps its whole output, and how many
# runs before it are kept: check.log.1, the one before, to check.log.5.
readonly GATE_LOG=".vibes/commit-gate/check.log"
readonly GATE_LOGS_KEPT=5
# Where each refused run's whole output is kept too, as
# <date>-<time>-<n>-<branch>.log, the newest GATE_REFUSED_KEPT of them, so
# why each commit was refused outlasts the rotating logs on a busy day.
readonly GATE_REFUSED_DIR=".vibes/commit-gate/refused"
readonly GATE_REFUSED_KEPT=20
# A failed check's line, as the commit-gate skill's check function prints
# it, perhaps after the time: the first ends a run with "# Gate:
# fail-fast". GATE_REPORTED_RE also matches the variants other scripts
# print, to show each failed check's lines.
readonly GATE_FAILED_RE='^(\[[^]]*\] )?==> .+ failed \('
readonly GATE_REPORTED_RE='==> .+ failed( |:|$)'
# Touched while the gate runs, to show the commit is still going, for
# twice as long as the slowest run in runs.log, within these bounds, in
# seconds.
readonly GATE_HEARTBEAT=".vibes/commit-gate/heartbeat"
# Names, while the gate runs, its process id, then the file scripts/check's
# output goes to, one a line.
readonly GATE_LIVE=".vibes/commit-gate/live"
readonly GATE_HEARTBEAT_LEAST=1800
readonly GATE_HEARTBEAT_MOST=14400
# A line for each run, and the most lines it keeps; the oldest go first.
readonly GATE_RUNS_LOG=".vibes/commit-gate/runs.log"
readonly GATE_RUNS_KEEP=500
# A copy is locked with this reason, then the gate's process id, so git
# worktree prune leaves it alone while the gate runs, and the next gate can
# tell when it no longer does.
readonly GATE_COPY_LOCK="vibes gate"
# How old, in minutes, an unlocked copy, as vibes made before 0.10.5, is
# before a gate removes it: no gate runs that long.
readonly GATE_UNLOCKED_COPY_MINUTES=1440
# Applies each breach that proved a boundary rule, and checks the rule
# still catches it.
GATE_RULES_BITE="$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")"
GATE_RULES_BITE="${GATE_RULES_BITE%/hooks/lib}/bin/rules-bite"
readonly GATE_RULES_BITE
# The tag /vibes:debug puts on its temporary debug logs, such as
# vibes-debug-month-end, so none reaches a commit.
readonly GATE_DEBUG_TAG_RE='vibes-debug-[a-z0-9]'
readonly GATE_DEBUG_LINES=20
# The file, in the repository's git folder, that names the last commit the
# gate passed: the commit it sits on, its tree and the mode it was checked in.
readonly GATE_PASSED_FILE="vibes-gate-passed"
# The file, in the repository's shared git folder, that every worktree
# sees, naming each tree the gate passed in full, one a line, newest last,
# so bin/check-all runs only the slow tests on it. It keeps the newest.
readonly GATE_FULL_TREES_FILE="vibes-gate-full-trees"
readonly GATE_FULL_TREES_KEPT=500
# The copy the checks run in, in copy mode, and the checkout it stands for.
# They're globals so that the EXIT trap can remove the copy.
GATE_COPY=""
GATE_ROOT=""
# 1 while GATE_COPY is the checkout's kept copy, which outlives the run.
GATE_COPY_KEPT=0
# How often, in seconds, the gate looks in on a running check: at what's
# staged, when it runs in a copy, and at its output, with fail-fast, to
# stop as soon as either says the commit will be refused, rather than at
# the end of a long run.
readonly GATE_WATCH_SECONDS=2
# How often, in seconds, the gate touches its heartbeat. A watch looks once
# a minute, and waits half an hour or more, so a beat every half minute
# loses nothing. VIBES_GATE_BEAT_SECONDS sets another, as the tests do.
GATE_BEAT_SECONDS="${VIBES_GATE_BEAT_SECONDS:-30}"
[[ "${GATE_BEAT_SECONDS}" =~ ^[1-9][0-9]*$ ]] || GATE_BEAT_SECONDS=30
readonly GATE_BEAT_SECONDS
# The process groups of the running check, of its watcher and of the
# heartbeat, the file the check's output goes to, and the one the watcher
# makes when it stops the check for a failure, so the EXIT trap can stop
# them and remove both.
GATE_CHECK_GROUP=""
GATE_WATCH_GROUP=""
GATE_BEAT_GROUP=""
# bin/rules-bite's process group, while it proves the breaches beside the
# checks, and the file its output goes to.
GATE_BREACH_GROUP=""
GATE_BREACH_OUTPUT=""
# How many breaches rules-bite proves at once beside the checks, unless
# VIBES_RULES_BITE_JOBS says: few, so the checks keep most of the machine.
readonly GATE_BREACH_JOBS=2
GATE_OUTPUT_FILE=""
GATE_STOPPED_FILE=""
GATE_LIVE_FILE=""
# The quick script, as .vibes-entry-points names it, and "quick" once it
# refuses the commit before the gate waits for a slot (gate::quick_first).
GATE_QUICK_SCRIPT=""
GATE_REFUSED_BY=""
# The tree the quick script passed, when it ran first: scripts/check is
# told it in VIBES_GATE_QUICK_PASSED, so it can skip its own quick checks.
GATE_QUICK_PASSED=""

# The variables that point git at a repository, an index or its objects.
# scripts/check runs without them, so the git commands in a project's tests
# find the repository from their working directory, and a throwaway
# repository they make can't be mistaken for the real one. The same list is
# in vibes' own scripts/check, which can't read this file, and in the gate's
# test, which keeps its own copy as independent evidence.
readonly GATE_REPO_VARS=(
  GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY
  GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_NAMESPACE
)

gate::err() {
  printf 'vibes commit gate: %s\n' "$*" >&2
}

# Returns 0 when every staged change is to a document (hooks/lib/documents.sh),
# so the tests needn't run. A file moved or renamed counts as both of its
# paths, so code moved into a document isn't one.
gate::docs_only() {
  git diff --cached --name-only --no-renames -z | documents::all >/dev/null
}

# Returns 0 when scripts/check covers every guide the staged files need, as
# its "# Guides:" line says, and every staged file is either covered by a
# guide or listed on a "# No guide:" line. Otherwise explains, and returns 1.
gate::check_guides() {
  local declared unguided guide path entries entry
  local missing="" unknown="" invalid=""
  declared="$(guides::declared "${GATE_CHECK_SCRIPT}" 'Guides')"
  unguided="$(guides::declared "${GATE_CHECK_SCRIPT}" 'No guide')"

  if [[ -z "${declared}" ]]; then
    gate::err "${GATE_CHECK_SCRIPT} has no \"# Guides:\" line naming the"
    gate::err "guides it checks, such as:"
    gate::err "  # Guides: languages/BASH languages/Python tools/Docker"
    gate::err "To list the guides the project needs, run:"
    gate::err "  git ls-files | ${GUIDES_ROOT%/guides}/bin/guides-for"
    return 1
  fi
  while IFS= read -r guide; do
    guides::exists "${guide}" || invalid+="  ${guide}"$'\n'
  done <<<"${declared}"

  while IFS= read -r -d '' path; do
    guides::matches_any "${path}" "${unguided}" && continue
    entries="$(guides::for_file "${path}")"
    if [[ -z "${entries}" ]]; then
      unknown+="  ${path}"$'\n'
      continue
    fi
    while IFS= read -r entry; do
      if [[ "${entry}" != "-" ]] \
        && ! guides::covered "${entry}" "${declared}" \
        && [[ "${missing}" != *"  ${entry}, "* ]]; then
        missing+="  ${entry}, needed by ${path}"$'\n'
      fi
    done <<<"${entries}"
  done < <(git diff --cached --name-only --diff-filter=ACMR -z)

  [[ -z "${invalid}${missing}${unknown}" ]] && return 0
  if [[ -n "${invalid}" ]]; then
    gate::err "the \"# Guides:\" line in ${GATE_CHECK_SCRIPT} names guides"
    gate::err "that don't exist:"
    printf '%s' "${invalid}" >&2
  fi
  if [[ -n "${missing}" ]]; then
    gate::err "${GATE_CHECK_SCRIPT} doesn't check every guide this commit"
    gate::err "needs (\"a|b\" means either will do):"
    printf '%s' "${missing}" >&2
    gate::err "Read each guide's coding-style.md, idioms.md and tools.md in"
    gate::err "${GUIDES_ROOT}, follow them, add the checks from tools.md"
    gate::err "to ${GATE_CHECK_SCRIPT}, and add the guide to its \"# Guides:\""
    gate::err "line."
  fi
  if [[ -n "${unknown}" ]]; then
    gate::err "no vibes guide covers these files:"
    printf '%s' "${unknown}" >&2
    gate::err "Tell the user, then list a pattern for them, such as *.ipynb,"
    gate::err "on a \"# No guide:\" line in ${GATE_CHECK_SCRIPT}."
  fi
  return 1
}

# Returns 0 when no staged line adds a /vibes:debug run's debug tag.
# Otherwise lists the lines, and returns 1.
gate::check_debug_tags() {
  local line path="" found="" count=0
  while IFS= read -r line; do
    case "${line}" in
      '+++ b/'*) path="${line#+++ b/}" ;;
      '+++ '*) path="" ;;
      +*)
        [[ "${line}" =~ ${GATE_DEBUG_TAG_RE} ]] || continue
        ((count += 1))
        ((count <= GATE_DEBUG_LINES)) \
          && found+="  ${path}: ${line:1:100}"$'\n'
        ;;
      *) ;;
    esac
  done < <(git diff --cached -U0 --no-color --no-ext-diff)
  ((count == 0)) && return 0
  gate::err "${count} staged lines still carry a /vibes:debug run's debug tag:"
  printf '%s' "${found}" >&2
  gate::err "Remove the debug logging, then commit again."
  return 1
}

# Runs the gate in the repository containing the current directory. Returns
# 0 when the commit may go ahead, and 1 when it must be blocked.
# Prints what the commit is about to take, to compare before and after the
# checks: the staged tree, the unstaged changes and the untracked files.
gate::snapshot() {
  git write-tree
  git diff --name-only
  git ls-files --others --exclude-standard
}

# Returns 1, naming the files, when the staged tree, a tracked file or the
# untracked files changed while the checks ran, such as when an agent went
# on editing while a slow gate ran in the background: the checks may then
# have seen something other than what's committed.
gate::check_unchanged() {
  local before="$1" after tree
  after="$(gate::snapshot)"
  [[ "${after}" != "${before}" ]] || return 0
  tree="${before%%$'\n'*}"
  gate::err "files changed while the gate was checking them, so it can't"
  gate::err "tell what it checked. Change nothing while a commit runs, then"
  gate::err "stage and commit again. Changed:"
  {
    git diff --name-only "${tree}" "$(git write-tree)"
    git diff --name-only
    git ls-files --others --exclude-standard
  } | sort -u | sed 's/^/  /' >&2
  return 1
}

# Returns 1, naming the files, when what's staged changed while the checks
# ran in a copy: the commit would then take something they didn't check.
# The checkout itself may change.
gate::check_staged_unchanged() {
  local before="$1" after
  after="$(git write-tree)" || return 1
  [[ "${after}" != "${before}" ]] || return 0
  gate::err "what's staged changed while the gate was checking it, so it"
  gate::err "can't tell what it checked. Stage nothing while a commit runs,"
  gate::err "not even with git rm or git mv, then stage and commit again."
  gate::err "Changed:"
  git diff --name-only "${before}" "${after}" | sed 's/^/  /' >&2
  return 1
}

# Prints a fingerprint of what's staged. Unlike git write-tree, it only
# reads the index, so taking it while the agent works never holds the
# index's lock. It leaves out intent-to-add entries, as git add -N makes
# to diff a new file, such as for a breach patch: they never reach the
# commit. With no commit yet, they count.
gate::staged() {
  if git rev-parse --quiet --verify HEAD >/dev/null; then
    git diff-index --cached --ita-invisible-in-index HEAD
  else
    git ls-files --stage
  fi | git hash-object --stdin
}

# Prints how many seconds the heartbeat beats for: twice the slowest run
# in runs.log, from GATE_HEARTBEAT_LEAST to GATE_HEARTBEAT_MOST. A check
# that runs longer is likely stuck, and its watch should see it go quiet.
gate::heartbeat_seconds() {
  local slowest=0
  if [[ -f "${GATE_RUNS_LOG}" ]]; then
    slowest="$(awk '
      { seconds = $(NF - 1); sub(/s$/, "", seconds)
        if (seconds + 0 > most) most = seconds + 0 }
      END { print most + 0 }
    ' "${GATE_RUNS_LOG}")" || slowest=0
  fi
  slowest=$((slowest * 2))
  ((slowest >= GATE_HEARTBEAT_LEAST)) || slowest="${GATE_HEARTBEAT_LEAST}"
  ((slowest <= GATE_HEARTBEAT_MOST)) || slowest="${GATE_HEARTBEAT_MOST}"
  printf '%s\n' "${slowest}"
}

# Reads the output file given, from the byte given to the size given, and
# prints the byte to read from next time, after its last whole line, so
# that a line still being written is read again once it's whole; then the
# byte each failed check's line it read starts at, if any, all on one
# line. Only the new part is read, since a long run's output can grow to
# megabytes.
gate::scan_output() {
  local file="$1" from="$2" size="$3" whole=0
  # The read ends a line when its last byte is a newline, which $(...)
  # strips.
  [[ -n "$(tail -c +"${size}" -- "${file}" | head -c 1)" ]] || whole=1
  tail -c +"$((from + 1))" -- "${file}" | head -c "$((size - from))" \
    | FAILED="${GATE_FAILED_RE}" LC_ALL=C awk -v whole="${whole}" \
      -v from="${from}" '
        # The pattern comes in the environment, since -v would take its
        # backslashes for escapes.
        BEGIN { failed = ENVIRON["FAILED"]; at = from }
        function take(line) {
          if (line ~ failed) starts[++found] = at
          at += length(line) + 1
        }
        # A line followed by another is whole.
        NR > 1 { take(last) }
        { last = $0 }
        END {
          if (NR && whole) take(last)
          printf "%d", at
          for (i = 1; i <= found; i++) printf " %d", starts[i]
          print ""
        }
      '
}

# Touches the heartbeat at once, then every GATE_BEAT_SECONDS, for the
# seconds given.
gate::beat() {
  local beats="$1" heartbeat="${PWD}/${GATE_HEARTBEAT}" began="${SECONDS}"
  while ((SECONDS - began < beats)); do
    touch -- "${heartbeat}" 2>/dev/null || true
    sleep "${GATE_BEAT_SECONDS}" || break
  done
}

# Starts the run's heartbeat, makes the file the check's output goes to and
# writes the live file naming it, for gate::end_run to undo.
gate::begin_run() {
  # Only the heartbeat needs it here, and it isn't worth refusing for.
  gate::log_folder || true
  GATE_OUTPUT_FILE="$(mktemp "${TMPDIR:-/tmp}/vibes-gate-output-XXXXXX")" \
    || return 1
  GATE_STOPPED_FILE="${GATE_OUTPUT_FILE}.stopped"
  GATE_LIVE_FILE="${PWD}/${GATE_LIVE}"
  printf '%s\n%s\n' "${BASHPID}" "${GATE_OUTPUT_FILE}" >"${GATE_LIVE_FILE}" \
    || GATE_LIVE_FILE=""
  set -m
  gate::beat "$(gate::heartbeat_seconds)" </dev/null >/dev/null 2>&1 &
  GATE_BEAT_GROUP=$!
  set +m
}

# Stops the heartbeat and removes the live file. Safe to run more than
# once.
gate::end_run() {
  heavy::release
  if [[ -n "${GATE_BEAT_GROUP}" ]]; then
    kill -TERM -- "-${GATE_BEAT_GROUP}" 2>/dev/null || true
    wait "${GATE_BEAT_GROUP}" 2>/dev/null || true
  fi
  GATE_BEAT_GROUP=""
  [[ -z "${GATE_LIVE_FILE}" ]] || rm -f -- "${GATE_LIVE_FILE}"
  GATE_LIVE_FILE=""
}

# Watches the running check, and stops it, and everything it started, as
# soon as what's staged differs from the fingerprint given, when there is
# one, or, with fail-fast, its output has a failed check's line. The gate
# then refuses the commit, as gate::check_staged_unchanged says, or as the
# check's failure does, without waiting for the check's end.
# Arguments:
#   The check's process group, the fingerprint from gate::staged or "",
#   and 1 for fail-fast or 0.
gate::watch_check() {
  local group="$1" staged="$2" fail_fast="$3"
  local scanned=0 size found
  while sleep "${GATE_WATCH_SECONDS}"; do
    if [[ -n "${staged}" && "$(gate::staged)" != "${staged}" ]]; then
      kill -TERM -- "-${group}" 2>/dev/null || true
      return 0
    fi
    ((fail_fast)) || continue
    size="$(wc -c <"${GATE_OUTPUT_FILE}")" || continue
    size="${size//[[:space:]]/}"
    ((size > scanned)) || continue
    # found is the rest of the line: where each failed check's line starts.
    read -r scanned found \
      < <(gate::scan_output "${GATE_OUTPUT_FILE}" "${scanned}" "${size}")
    if [[ -n "${found}" ]]; then
      : >"${GATE_STOPPED_FILE}"
      kill -TERM -- "-${group}" 2>/dev/null || true
      return 0
    fi
  done
}

# Stops the check and its watcher, when they're still running, and removes
# the check's output file and the watcher's. Safe to run more than once.
gate::stop_check() {
  local group
  for group in "${GATE_WATCH_GROUP}" "${GATE_CHECK_GROUP}"; do
    [[ -n "${group}" ]] || continue
    kill -TERM -- "-${group}" 2>/dev/null || true
    wait "${group}" 2>/dev/null || true
  done
  GATE_WATCH_GROUP=""
  GATE_CHECK_GROUP=""
  [[ -z "${GATE_OUTPUT_FILE}" ]] || rm -f -- "${GATE_OUTPUT_FILE}"
  [[ -z "${GATE_STOPPED_FILE}" ]] || rm -f -- "${GATE_STOPPED_FILE}"
  GATE_OUTPUT_FILE=""
  GATE_STOPPED_FILE=""
}

# Returns 0 when scripts/check asks, on a "# Gate: fail-fast" line, to be
# stopped at its first failed check.
gate::fail_fast() {
  guides::covered fail-fast "$(guides::declared "${GATE_RUN_SCRIPT}" 'Gate')"
}

# Returns 0 when scripts/check asks, on a "# Gate: copy keep" line, for the
# copy to be kept between commits, so what its checks build stays warm.
gate::keep_mode() {
  guides::covered keep "$(guides::declared "${GATE_RUN_SCRIPT}" 'Gate')"
}

# Prints the path of the checkout's kept copy: one for each checkout, and
# another for its light gate, so the light gate never undoes what the full
# gate built in its copy.
gate::kept_path() {
  local key suffix=""
  key="$(git hash-object --stdin <<<"${PWD}")" || return 1
  ((GATE_LIGHT == 0)) || suffix="-light"
  printf '%s/vibes-gate-keep-%s%s\n' "${TMPDIR:-/tmp}" "${key:0:12}" \
    "${suffix}"
}

# Prints the lock reason of the worktree at the path given, and returns 1
# when it isn't a locked worktree.
gate::lock_reason() {
  local want line path="" reason="" locked=0
  want="$(realpath -- "$1" 2>/dev/null)" || return 1
  while IFS= read -r line; do
    case "${line}" in
      "worktree "*)
        path="$(realpath -- "${line#worktree }" 2>/dev/null || true)"
        locked=0
        reason=""
        ;;
      locked) locked=1 ;;
      "locked "*)
        locked=1
        reason="${line#locked }"
        ;;
      "")
        if [[ "${path}" == "${want}" ]] && ((locked)); then
          printf '%s\n' "${reason}"
          return 0
        fi
        ;;
      *) ;;
    esac
  done < <(
    gate::worktree_git worktree list --porcelain
    printf '\n'
  )
  return 1
}

# Brings the checkout's kept copy up to the tree given, on the base given,
# rewriting only the files that differ, so their neighbors keep their
# times and what the checks built from them stays warm; makes it the
# first time. Sets GATE_COPY to it. Returns 1, for a copy of its own, when
# another gate is using it.
gate::use_kept_copy() {
  local base="$1" tree="$2" kept reason old
  kept="$(gate::kept_path)" || return 1
  if reason="$(gate::lock_reason "${kept}")"; then
    # gate::remove_left_copies has removed one a dead gate locked.
    [[ "${reason}" != "${GATE_COPY_LOCK} "* ]] || return 1
  fi
  GATE_COPY="${kept}"
  GATE_COPY_KEPT=1
  if [[ -d "${kept}" ]] && gate::in_copy git rev-parse --git-dir >/dev/null 2>&1 \
    && gate::worktree_git worktree lock --reason "${GATE_COPY_LOCK} ${BASHPID}" \
      -- "${kept}" >/dev/null 2>&1 \
    && gate::in_copy git checkout -q -- . \
    && gate::in_copy git clean -fdq \
    && old="$(gate::in_copy git write-tree)" \
    && gate::in_copy git read-tree -m -u "${old}" "${tree}" \
    && gate::in_copy git update-ref --no-deref HEAD "${base}"; then
    return 0
  fi
  # The first time, or one that can't be brought up to date: start again.
  gate::worktree_git worktree unlock -- "${kept}" >/dev/null 2>&1 || true
  rm -rf -- "${kept:?}"
  gate::worktree_git worktree prune >/dev/null 2>&1 || true
  gate::worktree_git worktree add --detach --no-checkout --quiet \
    --lock --reason "${GATE_COPY_LOCK} ${BASHPID}" -- "${kept}" \
    "${base}" >/dev/null 2>&1 || return 1
  gate::in_copy git read-tree --reset -u "${tree}"
}

# Returns 0 when the watcher stopped the check for a failed check's line.
gate::stopped_early() {
  [[ -n "${GATE_STOPPED_FILE}" && -e "${GATE_STOPPED_FILE}" ]]
}

# Runs scripts/check, with the arguments given, in the copy or the
# checkout, as a process group of its own, with a watcher (gate::watch_check)
# that stops it once the commit will be refused, and waits for it. Returns
# its status, or 1 when the watcher stopped it for a failed check, with its
# output left in GATE_OUTPUT_FILE. Job control gives each its own group, so
# stopping one stops everything it started; the gate's EXIT trap stops both
# when the gate is stopped. It runs in the gate's own shell, not a
# subshell, so the trap sees both groups and a signal ends the wait at once.
# Live and beating, it first waits for a slot for heavy runs
# (hooks/lib/heavy_slots.sh), except for a static run, then starts proving the breaches beside the
# check (gate::start_breaches). When every slot is taken, it runs the
# project's quick script first (gate::quick_first), and returns its status
# at once when that fails, without waiting; when it passes, scripts/check
# gets the tree it passed in VIBES_GATE_QUICK_PASSED, which is otherwise
# empty.
# Arguments:
#   copy or checkout, then the arguments for scripts/check.
gate::check_watched() {
  local place="$1" staged="" fail_fast=0 status=0
  local -a run=(gate::run_check)
  shift
  if [[ "${place}" == copy ]]; then
    staged="$(gate::staged)" || return 1
    run=(gate::in_copy "./${GATE_RUN_SCRIPT}")
  fi
  ! gate::fail_fast || fail_fast=1
  gate::begin_run || return 1
  if ((GATE_LIGHT == 0)) && gate::wants_quick_first "$@" \
    && ! heavy::try_acquire "the commit gate in ${PWD}"; then
    gate::quick_first "${place}" || return "$?"
  fi
  # Live and beating while it waits, so a watch knows the gate is there.
  # A static run, for a commit of documents only, and the light gate build
  # and test nothing, so they need no slot, and don't wait behind a heavy
  # run.
  if ((GATE_LIGHT == 0)) && [[ " $* " != *" --static "* ]]; then
    heavy::acquire "the commit gate in ${PWD}"
  fi
  gate::start_breaches
  set -m
  VIBES_GATE_QUICK_PASSED="${GATE_QUICK_PASSED}" "${run[@]}" "$@" \
    </dev/null >"${GATE_OUTPUT_FILE}" 2>&1 &
  GATE_CHECK_GROUP=$!
  gate::watch_check "${GATE_CHECK_GROUP}" "${staged}" "${fail_fast}" \
    </dev/null >/dev/null 2>&1 &
  GATE_WATCH_GROUP=$!
  set +m
  wait "${GATE_CHECK_GROUP}" || status=$?
  GATE_CHECK_GROUP=""
  # Its watch ends with it, so a check that ended by itself isn't taken
  # for one the watcher stopped.
  kill -TERM -- "-${GATE_WATCH_GROUP}" 2>/dev/null || true
  wait "${GATE_WATCH_GROUP}" 2>/dev/null || true
  GATE_WATCH_GROUP=""
  # A check stopped for a failure is refused, whatever it exited with.
  if gate::stopped_early && ((status == 0)); then
    status=1
  fi
  return "${status}"
}

# Returns 0 when the gate, run with the arguments given for scripts/check,
# has a quick script to run before it waits for a slot, and sets
# GATE_QUICK_SCRIPT to it. A static run checks too little to need it.
gate::wants_quick_first() {
  [[ " $* " != *" --static "* ]] || return 1
  GATE_QUICK_SCRIPT="$(entry_points::path "${PWD}" quick 2>/dev/null)" \
    || return 1
  [[ -n "${GATE_QUICK_SCRIPT}" && -x "${GATE_QUICK_SCRIPT}" ]]
}

# Runs the quick script, GATE_QUICK_SCRIPT, in the copy or the checkout,
# as given, as a process group of its own, as gate::check_watched runs
# scripts/check, with its output in GATE_OUTPUT_FILE. Returns its status,
# and sets GATE_REFUSED_BY to quick when it fails, or GATE_QUICK_PASSED to
# the tree it checked, what's staged, when it passes.
gate::quick_first() {
  local place="$1" status=0 tree
  local -a run=(gate::run_script "${GATE_QUICK_SCRIPT}")
  [[ "${place}" != copy ]] || run=(gate::in_copy "./${GATE_QUICK_SCRIPT}")
  gate::err "every slot for heavy runs is taken, so the gate runs"
  gate::err "${GATE_QUICK_SCRIPT} first, and refuses at once if it fails."
  tree="$(git write-tree)" || return 1
  set -m
  "${run[@]}" </dev/null >"${GATE_OUTPUT_FILE}" 2>&1 &
  GATE_CHECK_GROUP=$!
  set +m
  wait "${GATE_CHECK_GROUP}" || status=$?
  GATE_CHECK_GROUP=""
  if ((status == 0)); then
    GATE_QUICK_PASSED="${tree}"
  else
    GATE_REFUSED_BY=quick
  fi
  return "${status}"
}

# Returns 0 when a file is staged as it is in the checkout, or is in
# neither.
gate::staged_as_checkout() {
  local path="$1" staged
  staged="$(git rev-parse --quiet --verify ":${path}" || true)"
  if [[ -e "${path}" ]]; then
    [[ "${staged}" == "$(git hash-object -- "${path}")" ]]
  else
    [[ -z "${staged}" ]]
  fi
}

# Returns 0 when scripts/check asks, on a "# Gate: copy" line, to be run in
# a copy of what's staged, and the copy will run that same scripts/check:
# the one staged is the one in the checkout, and so is .vibes-entry-points,
# which names it.
gate::copy_mode() {
  gate::staged_as_checkout "${GATE_RUN_SCRIPT}" || return 1
  gate::staged_as_checkout "${ENTRY_POINTS_FILE}" || return 1
  guides::covered copy "$(guides::declared "${GATE_RUN_SCRIPT}" 'Gate')"
}

# Returns 1, saying how to fix it, when the checkout holds unstaged changes
# or untracked files, which checks run in the checkout would see although
# the commit doesn't take them.
gate::check_clean() {
  if ! git diff --quiet; then
    gate::err "unstaged changes would not be checked. Stash them first."
    gate::stash_advice
    return 1
  fi
  if [[ -n "$(git ls-files --others --exclude-standard)" ]]; then
    gate::err "untracked files would not be checked. Stage or stash them."
    gate::stash_advice
    return 1
  fi
}

# Says how to stash what the commit leaves out, and bring it back, by a
# name: every worktree of a repository shares one stash, so a bare
# git stash pop can take another worktree's entry.
gate::stash_advice() {
  local pop="git stash pop \"\$(git stash list --format=%gd"
  pop+=" --fixed-strings --grep=': <name>')\""
  gate::err "  git stash push --keep-index --include-untracked -m \"<name>\""
  gate::err "with a name no other stash has. After the commit, bring it back"
  gate::err "by that name, never with a bare git stash pop: the stash is"
  gate::err "shared by every worktree of the repository."
  gate::err "  ${pop}"
}

# Runs a command with commit and tag signing off for git in it, by git's
# environment config, after any entries already set. A project's tests
# commit in throwaway repositories, and with the user's commit.gpgsign on,
# gpg fails some of those commits when many sign at once. The commit being
# made keeps its signing: its git doesn't see these variables.
gate::unsigned() {
  local count="${GIT_CONFIG_COUNT:-0}" key
  local -a config=()
  for key in commit.gpgsign tag.gpgsign; do
    config+=("GIT_CONFIG_KEY_${count}=${key}" "GIT_CONFIG_VALUE_${count}=false")
    count=$((count + 1))
  done
  env "${config[@]}" GIT_CONFIG_COUNT="${count}" "$@"
}

# Runs a command in the copy, unsigned, without git's repository variables,
# so git in it finds the copy, and with VIBES_GATE_CHECKOUT naming the
# checkout.
gate::in_copy() {
  local var
  local -a unset_args=()
  for var in "${GATE_REPO_VARS[@]}" GIT_PREFIX; do
    unset_args+=(-u "${var}")
  done
  (
    cd -- "${GATE_COPY}" \
      && gate::unsigned env "${unset_args[@]}" \
        VIBES_GATE_CHECKOUT="${GATE_ROOT}" "$@"
  )
}

# Makes a worktree of what's staged, on HEAD with the commit's files staged,
# as they are in the checkout, and sets GATE_COPY to it. A first commit
# sits on an empty commit instead. Given a commit and a tree, as
# bin/full-gate gives them, it holds that tree on that commit instead, so
# the checks see every change since the commit as staged.
gate::make_copy() {
  local tree="${2-}" base="${1-}" empty
  [[ -n "${tree}" ]] || tree="$(git write-tree)" || return 1
  if [[ -z "${base}" ]] && ! base="$(git rev-parse --quiet --verify HEAD)"; then
    empty="$(git hash-object -t tree /dev/null)" || return 1
    base="$(
      GIT_AUTHOR_NAME="vibes commit gate" \
        GIT_COMMITTER_NAME="vibes commit gate" \
        GIT_AUTHOR_EMAIL="gate@vibes.invalid" \
        GIT_COMMITTER_EMAIL="gate@vibes.invalid" \
        gate::unsigned git commit-tree -m "No commit yet" "${empty}"
    )" || return 1
  fi
  GATE_ROOT="${PWD}"
  if gate::keep_mode && gate::use_kept_copy "${base}" "${tree}"; then
    return 0
  fi
  GATE_COPY_KEPT=0
  GATE_COPY="$(mktemp -d "${TMPDIR:-/tmp}/vibes-gate-XXXXXX")" || return 1
  # git worktree add wants a path that isn't there yet.
  rmdir -- "${GATE_COPY}"
  gate::worktree_git worktree add --detach --no-checkout --quiet \
    --lock --reason "${GATE_COPY_LOCK} ${BASHPID}" -- "${GATE_COPY}" \
    "${base}" || return 1
  gate::in_copy git read-tree --reset -u "${tree}"
}

# Runs the project's scripts/check-cleanup in the copy, when it has one,
# as the copy's .vibes-entry-points names it. Its failure is reported, but
# doesn't change whether the commit goes ahead.
gate::cleanup_copy() {
  local cleanup output
  cleanup="$(entry_points::path "${GATE_COPY}" cleanup 2>/dev/null)" \
    || return 0
  [[ -x "${GATE_COPY}/${cleanup}" ]] || return 0
  output="$(gate::in_copy "./${cleanup}" 2>&1)" && return 0
  gate::err "${cleanup} failed in the gate's copy, so what it"
  gate::err "removes may be left behind:"
  printf '%s\n' "${output}" | tail -n "${GATE_OUTPUT_LINES}" >&2
  return 0
}

# Removes the copy, once its cleanup has run. Safe to run more than once,
# as by the EXIT trap after the gate removed the copy itself.
gate::remove_copy() {
  [[ -n "${GATE_COPY}" ]] || return 0
  if ((GATE_COPY_KEPT)); then
    # Kept for the next commit, and what its checks started with it: only
    # its lock goes, so the next gate can use it.
    gate::worktree_git worktree unlock -- "${GATE_COPY}" >/dev/null 2>&1 || true
    GATE_COPY=""
    GATE_COPY_KEPT=0
    return 0
  fi
  [[ ! -d "${GATE_COPY}" ]] || gate::cleanup_copy
  # Twice, since the copy is locked.
  gate::worktree_git -C "${GATE_ROOT}" worktree remove --force --force \
    -- "${GATE_COPY}" >/dev/null 2>&1 || true
  rm -rf -- "${GATE_COPY:?}"
  gate::worktree_git -C "${GATE_ROOT}" worktree prune >/dev/null 2>&1 || true
  GATE_COPY=""
}

# Runs git without the variables git sets for a hook, which would point a
# worktree command at the commit's index.
gate::worktree_git() {
  env -u GIT_INDEX_FILE -u GIT_WORK_TREE -u GIT_PREFIX git "$@"
}

# Returns 0 when the worktree given, with 1 when it's locked and the lock's
# reason, is a copy that a gate left behind: locked for a gate whose process
# has gone, or unlocked, as vibes made before 0.10.5, and a day old.
gate::left_copy() {
  local path="$1" locked="$2" reason="$3" pattern
  [[ "${path}" == /* && "${path##*/}" == vibes-gate-* ]] || return 1
  if ((locked)); then
    pattern="^${GATE_COPY_LOCK} ([0-9]+)$"
    [[ "${reason}" =~ ${pattern} ]] || return 1
    # ps, not kill -0, which fails on another user's process.
    ! ps -p "${BASH_REMATCH[1]}" >/dev/null 2>&1
    return
  fi
  # A kept copy, unlocked between commits, is in waiting, not left.
  [[ "${path##*/}" != vibes-gate-keep-* ]] || return 1
  [[ ! -e "${path}" ]] \
    || [[ -n "$(find "${path}" -maxdepth 0 \
      -mmin "+${GATE_UNLOCKED_COPY_MINUTES}" 2>/dev/null)" ]]
}

# Removes each copy a gate left behind, and its registration: a gate killed
# outright, as with SIGKILL, runs no trap to remove its own. The project's
# scripts/check-cleanup doesn't run in it, since it acts for the checkout,
# which may have a gate running now.
gate::remove_left_copies() {
  local line path="" locked=0 reason=""
  local -a left=()
  while IFS= read -r line; do
    case "${line}" in
      "worktree "*)
        path="${line#worktree }"
        locked=0
        reason=""
        ;;
      locked)
        locked=1
        ;;
      "locked "*)
        locked=1
        reason="${line#locked }"
        ;;
      "")
        if [[ -n "${path}" ]] \
          && gate::left_copy "${path}" "${locked}" "${reason}"; then
          left+=("${path}")
        fi
        path=""
        ;;
      *) ;;
    esac
  done < <(
    gate::worktree_git worktree list --porcelain
    printf '\n'
  )
  ((${#left[@]} > 0)) || return 0
  for path in "${left[@]}"; do
    gate::err "removing a copy a stopped gate left behind: ${path}"
    gate::worktree_git worktree unlock -- "${path}" >/dev/null 2>&1 || true
    rm -rf -- "${path:?}"
  done
  gate::worktree_git worktree prune >/dev/null 2>&1 || true
}

# Makes .vibes/commit-gate, where the gate keeps its logs, with .vibes
# ignored by git when nothing else ignores it.
gate::log_folder() {
  mkdir -p -- "${GATE_LOG%/*}" || return 1
  [[ -e .vibes/.gitignore ]] || printf '*\n' >.vibes/.gitignore
}

# Keeps the run's whole output, in GATE_OUTPUT_FILE, in
# .vibes/commit-gate/check.log, since the gate prints only some of it, and
# moves the runs before it along, check.log to check.log.1 and so on, the
# oldest going once GATE_LOGS_KEPT are kept.
gate::save_output() {
  local i
  gate::log_folder || return 1
  for ((i = GATE_LOGS_KEPT; i > 1; i--)); do
    [[ ! -f "${GATE_LOG}.$((i - 1))" ]] \
      || mv -f -- "${GATE_LOG}.$((i - 1))" "${GATE_LOG}.${i}" || return 1
  done
  [[ ! -f "${GATE_LOG}" ]] || mv -f -- "${GATE_LOG}" "${GATE_LOG}.1" || return 1
  cp -- "${GATE_OUTPUT_FILE}" "${GATE_LOG}"
}

# Keeps a refused run's whole output, in GATE_OUTPUT_FILE, in
# GATE_REFUSED_DIR, named for when it ended and the branch, and removes
# the oldest once more than GATE_REFUSED_KEPT are kept.
gate::save_refused() {
  local stamp branch n=1 path
  local -a kept
  gate::log_folder || return 1
  mkdir -p -- "${GATE_REFUSED_DIR}" || return 1
  stamp="$(date '+%Y%m%d-%H%M%S')"
  branch="$(git symbolic-ref --quiet --short HEAD || echo detached)"
  branch="${branch//\//-}"
  while [[ -n "$(find "${GATE_REFUSED_DIR}" -name "${stamp}-${n}-*" \
    -print -quit)" ]]; do
    n=$((n + 1))
  done
  cp -- "${GATE_OUTPUT_FILE}" \
    "${GATE_REFUSED_DIR}/${stamp}-${n}-${branch}.log" || return 1
  kept=()
  while IFS= read -r path; do
    kept+=("${path}")
  done < <(find "${GATE_REFUSED_DIR}" -maxdepth 1 -name '*.log' | sort)
  ((${#kept[@]} > GATE_REFUSED_KEPT)) || return 0
  rm -f -- "${kept[@]:0:${#kept[@]}-GATE_REFUSED_KEPT}"
}

# Adds a line for a run to .vibes/commit-gate/runs.log: when it ended, the
# branch, where and how it checked, its seconds and its result, so a slow
# or failing gate shows at a glance.
# Arguments:
#   Where it checked (copy or checkout), its mode (full, static, light,
#   or quick for one the quick script refused before a slot was free), its
#   seconds and its result (passed or blocked).
gate::record_run() {
  local branch kept
  branch="$(git symbolic-ref --quiet --short HEAD || echo '(detached)')"
  gate::log_folder || return 1
  printf '%s %s %s %s %ss %s\n' "$(date '+%F %H:%M')" "${branch}" "$@" \
    >>"${GATE_RUNS_LOG}" || return 1
  kept="$(tail -n "${GATE_RUNS_KEEP}" -- "${GATE_RUNS_LOG}")" || return 1
  printf '%s\n' "${kept}" >"${GATE_RUNS_LOG}"
}

# Prints the part of a failed run's output, in the file given, to show,
# naming the file that keeps all of it, GATE_LOG unless another is given:
# each failed check's lines, from its failed check's line to the next, the
# first GATE_FAILED_CHECK_HEAD and last GATE_FAILED_CHECK_TAIL of them,
# saying how many are left out between; or, when no line names a failed
# check, its last GATE_OUTPUT_LINES lines.
gate::failure_lines() {
  local output="$1" saved="${2:-${GATE_LOG}}"
  if ! grep -qE -- "${GATE_REPORTED_RE}" "${output}"; then
    tail -n "${GATE_OUTPUT_LINES}" -- "${output}"
    return 0
  fi
  awk -v failed="${GATE_REPORTED_RE}" -v head="${GATE_FAILED_CHECK_HEAD}" \
    -v tail="${GATE_FAILED_CHECK_TAIL}" -v saved="${saved}" '
      # Prints the end of the check before: the lines after its head, kept
      # in last, which holds its final tail lines.
      function finish(i, from) {
        if (!lines) return
        from = head + 1
        if (lines > head + tail) {
          printf "... %d lines left out; all are in %s\n", lines - head - tail, saved
          from = lines - tail + 1
        }
        for (i = from; i <= lines; i++) print last[i % tail]
      }
      $0 ~ failed { finish(); lines = 0 }
      $0 ~ failed || lines {
        if (++lines <= head) print
        else last[lines % tail] = $0
      }
      END { finish() }
    ' "${output}"
}

# Says that scripts/check failed, with the part of its output, in the file
# given, that says why.
gate::report_failure() {
  local output="$1"
  gate::err "${GATE_RUN_SCRIPT} failed, so the commit is blocked."
  if gate::stopped_early; then
    gate::err "It was stopped at its first failed check, as its"
    gate::err "\"# Gate: fail-fast\" line asks, so later checks didn't run."
  fi
  gate::err "Fix the problems below, then commit again."
  if [[ -f "${GATE_LOG}" ]]; then
    gate::err "Its whole output is in ${GATE_LOG}."
  fi
  gate::failure_lines "${output}" >&2
}

# Runs scripts/check, with the arguments given, in the checkout, then the
# breaches. Returns 1 when either fails or a file changed meanwhile.
gate::check_in_checkout() {
  local status=0
  trap 'gate::stop_check; gate::stop_breaches; gate::end_run' EXIT
  trap 'exit 1' HUP INT TERM
  gate::checkout_checks "$@" || status=$?
  gate::end_run
  trap - EXIT HUP INT TERM
  return "${status}"
}

# The checks gate::check_in_checkout runs, which stops what they leave
# running.
gate::checkout_checks() {
  local before status=0
  gate::log_folder || true
  before="$(gate::snapshot)"
  gate::check_watched checkout "$@" || status=$?
  ((status == 0)) || gate::stop_breaches
  gate::finish_check "${status}" || return 1
  gate::wait_breaches || return 1
  gate::check_unchanged "${before}"
}

# Runs scripts/check, with the arguments given, in a copy of what's staged,
# then the breaches. Returns 1 when either fails or what's staged changed
# meanwhile, stopping the check as soon as it does.
gate::check_in_copy() {
  local status=0
  trap 'gate::stop_check; gate::stop_breaches; gate::remove_copy; gate::end_run' EXIT
  trap 'exit 1' HUP INT TERM
  gate::copy_checks "$@" || status=$?
  gate::remove_copy
  gate::end_run
  trap - EXIT HUP INT TERM
  return "${status}"
}

# The checks gate::check_in_copy runs, which stops what they leave running
# and removes the copy.
gate::copy_checks() {
  local before status=0
  before="$(git write-tree)" || return 1
  gate::remove_left_copies
  if ! gate::make_copy; then
    gate::err "couldn't make a copy of what's staged to check."
    gate::remove_copy
    return 1
  fi
  gate::check_watched copy "$@" || status=$?
  gate::remove_copy
  if ! gate::check_staged_unchanged "${before}"; then
    gate::stop_breaches
    gate::finish_check 0
    return 1
  fi
  ((status == 0)) || gate::stop_breaches
  gate::finish_check "${status}" || return 1
  gate::wait_breaches || return 1
  gate::check_staged_unchanged "${before}"
}

# Saves the output of the check that just ran, reports it when its status,
# given, says it failed, and stops it and its watcher. Returns 1 when it
# failed.
gate::finish_check() {
  local status="$1"
  gate::save_output || true
  ((status == 0)) || gate::save_refused || true
  ((status == 0)) || gate::report_failure "${GATE_OUTPUT_FILE}"
  gate::stop_check
  ((status == 0))
}

# bin/rules-bite decides which breaches the commit affects, so it runs on
# every commit of a project that keeps breaches; for the rest it only
# checks each still fits, which takes a few git commands. It runs beside
# the checks: gate::start_breaches starts it, and gate::wait_breaches
# returns 1 when a boundary rule that the commit affects no longer fails
# on the breach that proved it, or a breach no longer fits the code.

# Starts bin/rules-bite --staged in the background, as a process group of
# its own, so it proves the breaches beside the checks rather than after
# them: it reads what's staged as it starts. Does nothing for a project
# that keeps no breaches.
gate::start_breaches() {
  if [[ -z "$(git ls-files -- scripts/breaches)" ]]; then
    return 0
  fi
  [[ -x "${GATE_RULES_BITE}" ]] || return 0
  GATE_BREACH_OUTPUT="$(mktemp "${TMPDIR:-/tmp}/vibes-gate-breaches-XXXXXX")" \
    || return 0
  set -m
  VIBES_RULES_BITE_JOBS="${VIBES_RULES_BITE_JOBS:-${GATE_BREACH_JOBS}}" \
    "${GATE_RULES_BITE}" --staged </dev/null >"${GATE_BREACH_OUTPUT}" 2>&1 &
  GATE_BREACH_GROUP=$!
  set +m
}

# Waits for the breaches gate::start_breaches started, and returns 1,
# saying why, when a rule no longer bites or a breach no longer fits.
gate::wait_breaches() {
  local status=0
  [[ -n "${GATE_BREACH_GROUP}" ]] || return 0
  wait "${GATE_BREACH_GROUP}" || status=$?
  GATE_BREACH_GROUP=""
  if ((status != 0)); then
    gate::err "a boundary rule no longer fails on the breach that proved it,"
    gate::err "or the breach no longer fits the code, so the commit is"
    gate::err "blocked. Fix the rule, or the breach in scripts/breaches/,"
    gate::err "then commit again. Each breach's output is in .vibes/rules-bite/."
    tail -n "${GATE_OUTPUT_LINES}" -- "${GATE_BREACH_OUTPUT}" >&2
  fi
  rm -f -- "${GATE_BREACH_OUTPUT}"
  GATE_BREACH_OUTPUT=""
  ((status == 0))
}

# Stops the breaches' proof, when it's still running, as when the checks
# failed and the commit is refused anyway. rules-bite removes its own
# worktrees as it stops. Safe to run more than once.
gate::stop_breaches() {
  if [[ -n "${GATE_BREACH_GROUP}" ]]; then
    kill -TERM -- "-${GATE_BREACH_GROUP}" 2>/dev/null || true
    wait "${GATE_BREACH_GROUP}" 2>/dev/null || true
    GATE_BREACH_GROUP=""
  fi
  [[ -z "${GATE_BREACH_OUTPUT}" ]] || rm -f -- "${GATE_BREACH_OUTPUT}"
  GATE_BREACH_OUTPUT=""
}

# Prints the key of the commit being made: the commit it sits on (none for
# the first), the staged tree and the mode, on one line.
gate::commit_key() {
  local head tree
  head="$(git rev-parse --quiet --verify HEAD 2>/dev/null || echo none)"
  tree="$(git write-tree)" || return 1
  printf '%s %s %s\n' "${head}" "${tree}" "$1"
}

# Prints the path of the file that remembers the last commit the gate passed.
gate::passed_file() {
  git rev-parse --git-path "${GATE_PASSED_FILE}"
}

# Prints the common git directory git finds here, as an absolute path. Its
# arguments are for env, such as -u GIT_DIR.
gate::common_dir() {
  local dir
  dir="$(env "$@" git rev-parse --path-format=absolute --git-common-dir)" \
    || return 1
  realpath -- "${dir}"
}

# Runs scripts/check unsigned, with the arguments given, without the
# repository variables when git run here without them finds the repository
# the hook was given. When it finds none, or another, as with --git-dir and
# --work-tree, the variables are passed on.
gate::run_check() {
  gate::run_script "${GATE_RUN_SCRIPT}" "$@"
}

# Runs the script given, with the arguments after it, in the checkout,
# unsigned, without git's repository variables when git finds the same
# repository without them.
gate::run_script() {
  local script="$1" here found var
  shift
  local -a unset_args=()
  for var in "${GATE_REPO_VARS[@]}"; do
    unset_args+=(-u "${var}")
  done
  if here="$(gate::common_dir)" \
    && found="$(gate::common_dir "${unset_args[@]}" 2>/dev/null)" \
    && [[ "${found}" == "${here}" ]]; then
    gate::unsigned env "${unset_args[@]}" "./${script}" "$@"
  else
    gate::unsigned "./${script}" "$@"
  fi
}

# Prints the light gate's script, and returns 0, when the commit should
# run it rather than scripts/check: the project's .vibes-entry-points names
# a gate-light script, the branch is a vibe run's rebuild branch, vibe/,
# where bin/full-gate runs scripts/check at each builder's handoff, and
# VIBES_GATE isn't "full", which asks for scripts/check, as the end of a
# run does.
gate::light_script() {
  local root="$1" branch="$2" script
  [[ "${VIBES_GATE:-}" != full && "${branch}" == vibe/* ]] || return 1
  script="$(entry_points::path "${root}" gate-light 2>/dev/null)" || return 1
  [[ -n "${script}" && -x "${script}" ]] || return 1
  printf '%s\n' "${script}"
}

gate::run() {
  local root
  if ! root="$(git rev-parse --show-toplevel 2>/dev/null)"; then
    return 0
  fi
  cd -- "${root}" || return 1

  if ! GATE_CHECK_SCRIPT="$(entry_points::path "${root}" gate)"; then
    gate::err "${ENTRY_POINTS_FILE} has the problems above, so the commit is"
    gate::err "blocked. Fix them, then commit again."
    return 1
  fi
  if [[ ! -x "${GATE_CHECK_SCRIPT}" ]]; then
    return 0
  fi

  local branch
  branch="$(git symbolic-ref --quiet --short HEAD || true)"
  if [[ "${branch}" == spike/* ]]; then
    return 0
  fi
  GATE_RUN_SCRIPT="${GATE_CHECK_SCRIPT}"
  GATE_LIGHT=0
  if GATE_RUN_SCRIPT="$(gate::light_script "${root}" "${branch}")"; then
    GATE_LIGHT=1
  else
    GATE_RUN_SCRIPT="${GATE_CHECK_SCRIPT}"
  fi

  # A copy holds only what's staged, so only checks run in the checkout
  # need it to hold nothing else.
  local copy=0
  if gate::copy_mode; then
    copy=1
  elif ! gate::check_clean; then
    return 1
  fi

  if ! gate::check_guides; then
    return 1
  fi

  if ! gate::check_debug_tags; then
    return 1
  fi

  local key passed mode_name=full
  local -a mode=()
  # The light gate is quick whatever the commit holds, so it runs as it is.
  if ((GATE_LIGHT)); then
    mode_name=light
  elif gate::docs_only; then
    mode=(--static)
    mode_name=static
  fi
  # The same commit, checked the same way, passed a moment ago, as when a
  # retry follows a refused commit message: there's nothing new to check.
  passed="$(gate::passed_file)"
  key="$(gate::commit_key "${mode_name}")" || key=""
  if [[ -n "${key}" && -f "${passed}" && "$(cat -- "${passed}")" == "${key}" ]]; then
    gate::err "this exact commit passed the gate already; not checking it again."
    return 0
  fi
  rm -f -- "${passed}"
  local started="${SECONDS}" place=checkout result=passed
  if ((copy)); then
    place=copy
    gate::check_in_copy ${mode[@]+"${mode[@]}"} || result=blocked
  else
    gate::check_in_checkout ${mode[@]+"${mode[@]}"} || result=blocked
  fi
  # A run the quick script refused before it waited is recorded as such.
  gate::record_run "${place}" "${GATE_REFUSED_BY:-${mode_name}}" \
    "$((SECONDS - started))" "${result}" || true
  [[ "${result}" == passed ]] || return 1

  [[ -z "${key}" ]] || printf '%s\n' "${key}" >"${passed}"
  [[ "${mode_name}" != full || -z "${key}" ]] \
    || gate::record_full_tree "$(cut -d ' ' -f 2 <<<"${key}")" || true
  return 0
}

# Adds a tree the gate passed in full to the shared record bin/check-all
# reads, keeping only the newest.
gate::record_full_tree() {
  local tree="$1" record kept
  record="$(gate::common_dir)/${GATE_FULL_TREES_FILE}" || return 1
  kept="$(tail -n "$((GATE_FULL_TREES_KEPT - 1))" -- "${record}" 2>/dev/null \
    | grep -vxF -- "${tree}" || true)"
  {
    [[ -z "${kept}" ]] || printf '%s\n' "${kept}"
    printf '%s\n' "${tree}"
  } >"${record}.$$" && mv -f -- "${record}.$$" "${record}"
}
