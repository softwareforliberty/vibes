# shellcheck shell=bash
#
# Sets up the environment vibes' tests run in, for scripts/check and
# scripts/test-one.

# Turns commit and tag signing off for every git the tests run, by git's
# environment config, after any entries already set. The tests commit in
# throwaway repositories, and with the user's commit.gpgsign on, gpg fails
# some of those commits when many sign at once. The commit being made keeps
# its signing: its git doesn't see these variables.
test_env::no_signing() {
  local count="${GIT_CONFIG_COUNT:-0}" key
  for key in commit.gpgsign tag.gpgsign; do
    export "GIT_CONFIG_KEY_${count}=${key}" "GIT_CONFIG_VALUE_${count}=false"
    count=$((count + 1))
  done
  export GIT_CONFIG_COUNT="${count}"
}
