#!/usr/bin/env python3
"""Report whether investigate-bug still needs its first-run setup, with suggestions.

The configure skill runs it with --all to get the same suggestions when a
user changes these settings later.

Setup covers three preferences:
  branchFormat    how fix branches are named
  baseBranch      the reference branch fixes branch off (or askBaseBranch to ask each time)
  commitAfterFix  after a fix: "ask" before committing, "auto" commit, or "off" (show commands only)

A preference counts as set once the user or project config file holds it, even
when the saved value equals the default. Suggestions come from the repository
(remote default branch, common base branch names that exist, recent branch
names) and never from the network.

Output fields: needsSetup, nextAction, missing, current, saveScope, suggestions, recentBranches, remote, notes.
nextAction is "ask-and-wait" when setup is needed (ask the user, then stop until
the answers are saved) and "continue" otherwise.
Exit codes: 0 ok, 2 usage or environment error.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_config  # noqa: E402  (sibling script)

COMMON_BASES = ("main", "master", "develop", "development", "dev", "staging", "trunk")
SAMPLE_TICKET = "ABC-123"
SAMPLE_SLUG = "cart-empties-after-login"
BRANCH_FORMATS = (
    ("{type}/{ticket}-{slug}", "default; type first, then ticket"),
    ("{ticket}/{slug}", "ticket first, e.g. AB#123/cart-empties-after-login"),
    ("{type}/{slug}", "no ticket in the name"),
    ("bugfix/{ticket}-{slug}", "fixed prefix instead of the commit type"),
)
COMMIT_MODES = (
    ("ask", "show the commit message and ask before committing (recommended)"),
    ("auto", "commit without asking; still stops on a secret-scan finding or a failed hook; never pushes"),
    ("off", "never commit; show the message and the git commands to run"),
)


def git(args, cwd):
    try:
        out = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def pick_remote(cwd):
    remotes = (git(["remote"], cwd) or "").split()
    if not remotes:
        return None
    return "origin" if "origin" in remotes else remotes[0]


def base_candidates(cwd, remote):
    found, seen = [], set()

    def add(name, source):
        if name and name not in seen:
            seen.add(name)
            found.append({"name": name, "source": source})

    if remote:
        head = git(["symbolic-ref", "--short", f"refs/remotes/{remote}/HEAD"], cwd)
        if head and head.startswith(remote + "/"):
            add(head[len(remote) + 1:], "remote-default")
    for name in COMMON_BASES:
        if remote and git(["rev-parse", "--verify", "--quiet", f"refs/remotes/{remote}/{name}"], cwd) is not None:
            add(name, "remote")
        elif git(["rev-parse", "--verify", "--quiet", f"refs/heads/{name}"], cwd) is not None:
            add(name, "local")
    return found


def recent_branches(cwd, remote, limit=10):
    refs = ["refs/heads"] + ([f"refs/remotes/{remote}"] if remote else [])
    out = git(["for-each-ref", "--sort=-committerdate", "--format=%(refname:short)"] + refs, cwd) or ""
    names, seen = [], set()
    for line in out.splitlines():
        name = line[len(remote) + 1:] if remote and line.startswith(remote + "/") else line
        if name in seen or name == "HEAD" or name == remote or name in COMMON_BASES:
            continue
        seen.add(name)
        names.append(name)
        if len(names) == limit:
            break
    return names


def main(argv=None):
    parser = argparse.ArgumentParser(description="Report investigate-bug first-run setup status and suggestions.")
    parser.add_argument("--all", action="store_true", help="treat every setup item as missing (to reconfigure)")
    parser.add_argument("--repo", default=".", help="path inside the repository")
    args = parser.parse_args(argv)

    if git(["rev-parse", "--is-inside-work-tree"], args.repo) is None:
        print("error: not inside a git repository (or git is not installed)", file=sys.stderr)
        return 2
    try:
        loaded = load_config.load(args.repo)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    config, sources, files = loaded["config"], loaded["sources"], loaded["files"]

    def is_set(*keys):
        return any(sources[k] != "default" for k in keys)

    missing = []
    if args.all or not is_set("branchFormat"):
        missing.append("branchFormat")
    if args.all or not is_set("baseBranch", "askBaseBranch"):
        missing.append("baseBranch")
    if args.all or not is_set("commitAfterFix"):
        missing.append("commitAfterFix")

    notes = list(loaded["warnings"])
    # A committed project file is shared with the team and drops commitAfterFix, so save to the user file.
    save_scope = "user" if files["projectTracked"] else "project"
    if files["projectTracked"]:
        notes.append(f"{files['project']} is committed; save these preferences with --scope user")

    remote = pick_remote(args.repo)
    bases = base_candidates(args.repo, remote)
    if not bases:
        notes.append("no common base branch found; ask the user to name one")

    formats = [{"format": fmt, "example": fmt.replace("{type}", "fix").replace("{ticket}", SAMPLE_TICKET)
                .replace("{slug}", SAMPLE_SLUG), "note": note} for fmt, note in BRANCH_FORMATS]
    result = {
        "needsSetup": bool(missing),
        "nextAction": "ask-and-wait" if missing else "continue",
        "missing": missing,
        "current": {k: config[k] for k in ("branchFormat", "baseBranch", "askBaseBranch", "commitAfterFix")},
        "saveScope": save_scope,
        "suggestions": {
            "branchFormat": formats,
            "baseBranch": bases + [{"name": None, "source": "ask-every-time"}],
            "commitAfterFix": [{"value": v, "meaning": m} for v, m in COMMIT_MODES],
        },
        "recentBranches": recent_branches(args.repo, remote),
        "remote": remote,
        "notes": notes,
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
