# shellcheck shell=bash
#
# Heavy runs, the commit gate's checks, bin/check-all's slow tests and an
# audit, share the machine with every worktree of the repository. Each
# takes one of a few slots, kept in the repository's shared git folder,
# and waits while all are taken, so runs queue rather than slow each other
# down. There are as many slots as VIBES_HEAVY_SLOTS says, or as builders
# as the main checkout's .vibes/capacity.json, from bin/capacity, says the
# machine fits; with neither, runs don't wait. A run started inside one
# that holds a slot, such as an audit's own check-all, runs in its slot:
# VIBES_HEAVY_SLOT names the holder's process.
#
# The holders are listed in a file, one "<pid> <what> <checkout>" a line,
# changed only while holding a lock made with mkdir, held for a moment.

readonly HEAVY_DIR="vibes-heavy-slots"
# How often, in seconds, a waiting run looks for a free slot;
# VIBES_HEAVY_POLL_SECONDS sets another, as the tests do.
HEAVY_POLL_SECONDS="${VIBES_HEAVY_POLL_SECONDS:-5}"
[[ "${HEAVY_POLL_SECONDS}" =~ ^[0-9]+(\.[0-9]+)?$ ]] || HEAVY_POLL_SECONDS=5
readonly HEAVY_POLL_SECONDS
# A lock older than this, in seconds, was left by a process that died
# while holding it: it's taken for gone.
readonly HEAVY_LOCK_STALE_SECONDS=30

# The process holding this run's slot, while it holds one.
HEAVY_HOLDER=""

# Prints the repository's shared folder for the slots.
heavy::dir() {
  local common
  common="$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" \
    || return 1
  printf '%s/%s\n' "${common}" "${HEAVY_DIR}"
}

# Prints how many slots there are, or nothing when runs don't wait.
heavy::count() {
  local common main capacity builders
  if [[ "${VIBES_HEAVY_SLOTS:-}" =~ ^[1-9][0-9]*$ ]]; then
    printf '%s\n' "${VIBES_HEAVY_SLOTS}"
    return 0
  fi
  command -v python3 >/dev/null || return 0
  common="$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" \
    || return 0
  main="$(dirname -- "${common}")"
  for capacity in "${main}/.vibes/capacity.json" \
    "$(git rev-parse --show-toplevel 2>/dev/null)/.vibes/capacity.json"; do
    [[ -f "${capacity}" ]] || continue
    builders="$(python3 -I -S -c '
import json, sys
try:
    print(int(json.load(open(sys.argv[1])).get("builders") or 0))
except (OSError, ValueError, TypeError, AttributeError):
    print(0)
' "${capacity}")"
    if ((builders > 0)); then
      printf '%s\n' "${builders}"
    fi
    return 0
  done
}

# Takes the lock on the holders' file, waiting a moment while another
# process has it. One held longer than HEAVY_LOCK_STALE_SECONDS was left
# by a process that died holding it, so it's taken over.
heavy::lock() {
  local dir="$1" tries=0
  until mkdir -- "${dir}/lock" 2>/dev/null; do
    tries=$((tries + 1))
    if ((tries > HEAVY_LOCK_STALE_SECONDS * 10)); then
      rmdir -- "${dir}/lock" 2>/dev/null || true
      tries=0
      continue
    fi
    sleep 0.1
  done
}

heavy::unlock() {
  rmdir -- "$1/lock" 2>/dev/null || true
}

# Returns 0 when a process is running.
heavy::alive() {
  # ps, not kill -0, which fails on another user's process.
  ps -p "$1" >/dev/null 2>&1
}

# Rewrites the holders' file without dead processes, and the holder given,
# when there's one. Run with the lock held.
heavy::prune() {
  local dir="$1" drop="${2:-}" pid rest kept=""
  [[ -f "${dir}/holders" ]] || return 0
  while read -r pid rest; do
    [[ -n "${pid}" && "${pid}" != "${drop}" ]] || continue
    heavy::alive "${pid}" || continue
    kept+="${pid} ${rest}"$'\n'
  done <"${dir}/holders"
  printf '%s' "${kept}" >"${dir}/holders"
}

# Prints how many slots there are and their folder, made if need be, as
# "<count> <folder>", or nothing when this run needn't take one: runs
# don't wait, this run holds one already, or it runs inside a run that
# holds one.
heavy::setup() {
  local count dir
  [[ -z "${HEAVY_HOLDER}" ]] || return 0
  count="$(heavy::count)"
  [[ -n "${count}" ]] || return 0
  dir="$(heavy::dir)" || return 0
  mkdir -p -- "${dir}" || return 0
  if [[ -n "${VIBES_HEAVY_SLOT:-}" ]] && heavy::alive "${VIBES_HEAVY_SLOT}" \
    && grep -q "^${VIBES_HEAVY_SLOT} " "${dir}/holders" 2>/dev/null; then
    return 0
  fi
  printf '%s %s\n' "${count}" "${dir}"
}

# Takes one of the count of slots given in the folder given, for the run
# named, when one is free. Returns 1, with the lock on the holders' file
# still held, when every slot is taken, so the caller can read the file
# as it stands before it unlocks it.
heavy::take() {
  local what="$1" count="$2" dir="$3" holders=0
  heavy::lock "${dir}"
  heavy::prune "${dir}"
  [[ ! -f "${dir}/holders" ]] || holders="$(wc -l <"${dir}/holders")"
  ((holders < count)) || return 1
  printf '%s %s %s\n' "${BASHPID}" "${what}" "${PWD}" >>"${dir}/holders"
  heavy::unlock "${dir}"
  HEAVY_HOLDER="${BASHPID}"
  export VIBES_HEAVY_SLOT="${BASHPID}"
}

# Takes a slot for a heavy run, named by what, waiting while every slot is
# taken. Says once, on stderr, what it's waiting for. Does nothing when
# runs don't wait, or this run holds a slot or is inside one that does.
heavy::acquire() {
  local what="$1" setup count dir said=0 began="${SECONDS}"
  setup="$(heavy::setup)"
  [[ -n "${setup}" ]] || return 0
  read -r count dir <<<"${setup}"
  until heavy::take "${what}" "${count}" "${dir}"; do
    if ((! said)); then
      printf 'vibes: %s waits for one of %d slots for heavy runs, held by:\n' \
        "${what}" "${count}" >&2
      sed 's/^/  /' "${dir}/holders" >&2
      said=1
    fi
    heavy::unlock "${dir}"
    sleep "${HEAVY_POLL_SECONDS}"
  done
  ((! said)) || printf 'vibes: %s has a slot after %d s\n' \
    "${what}" "$((SECONDS - began))" >&2
}

# Takes a slot for a heavy run, named by what, as heavy::acquire does, but
# never waits: returns 1, holding nothing, when every slot is taken.
heavy::try_acquire() {
  local what="$1" setup count dir
  setup="$(heavy::setup)"
  [[ -n "${setup}" ]] || return 0
  read -r count dir <<<"${setup}"
  heavy::take "${what}" "${count}" "${dir}" && return 0
  heavy::unlock "${dir}"
  return 1
}

# Gives back the slot heavy::acquire took. Safe to run more than once.
heavy::release() {
  local dir
  [[ -n "${HEAVY_HOLDER}" ]] || return 0
  if dir="$(heavy::dir)"; then
    heavy::lock "${dir}"
    heavy::prune "${dir}" "${HEAVY_HOLDER}"
    heavy::unlock "${dir}"
  fi
  HEAVY_HOLDER=""
}
