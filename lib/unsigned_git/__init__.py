"""An environment in which git signs no commit or tag.

A project's tests commit in throwaway repositories. With the user's
commit.gpgsign on, gpg fails some of those commits when many sign at once,
so the tools that run a project's checks, such as rules-bite and check-all,
run them with signing off, as the commit gate does. It's set through git's
environment config, after any entries already there, so a commit made
outside the checks keeps its signing.
"""

from __future__ import annotations

from collections.abc import Mapping

SIGNING_KEYS = ("commit.gpgsign", "tag.gpgsign")


def unsigned(environ: Mapping[str, str]) -> dict[str, str]:
    """Return a copy of the environment with commit and tag signing off."""
    env = dict(environ)
    count = int(env.get("GIT_CONFIG_COUNT", "0") or "0")
    for key in SIGNING_KEYS:
        env[f"GIT_CONFIG_KEY_{count}"] = key
        env[f"GIT_CONFIG_VALUE_{count}"] = "false"
        count += 1
    env["GIT_CONFIG_COUNT"] = str(count)
    return env
