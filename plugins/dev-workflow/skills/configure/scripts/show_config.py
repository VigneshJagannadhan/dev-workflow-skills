#!/usr/bin/env python3
"""Show every dev-workflow-skills setting: value, where it comes from, and what it does.

Builds on load_config.py (defaults < user < project) and adds, per setting, a
plain description, the accepted values, the skills that read it, and whether a
committed project file is allowed to set it.

Output (stdout, JSON):
  settings          list of {key, group, value, source, default, accepts, usedBy,
                    description, safety, projectScopeAllowed}
  files             {user, userExists, project, projectExists, projectTracked, legacy}
  inRepository      false when run outside a git repository (only user scope is possible)
  defaultScope      "project" in a repository with an untracked (or missing) project file, else "user"
  warnings          problems found while reading the files

Exit codes: 0 ok, 2 invalid config file or usage error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_config  # noqa: E402  (sibling script)

# Presentation order follows this table. Every key in load_config.DEFAULTS needs an entry.
SETTINGS = {
    "branchFormat": {
        "group": "branches",
        "accepts": "text with {slug}, optionally {type} and {ticket}; null for the default",
        "usedBy": ["investigate-bug"],
        "description": "How fix branches are named. null means {type}/{ticket}-{slug}, or {type}/{slug} without a ticket.",
    },
    "baseBranch": {
        "group": "branches",
        "accepts": "a branch name; null for the remote's default branch",
        "usedBy": ["investigate-bug", "open-pr", "pr-review"],
        "description": "Reference branch: fixes branch off it, PRs target it, and reviews compare against it.",
    },
    "askBaseBranch": {
        "group": "branches",
        "accepts": "true or false",
        "usedBy": ["investigate-bug"],
        "description": "Ask which branch to branch each fix off, instead of using baseBranch.",
    },
    "protectedBranches": {
        "group": "branches",
        "accepts": "list of branch names or globs, e.g. release/*",
        "usedBy": ["open-pr"],
        "description": "Branches that are never pushed to. The base branch is always protected as well.",
    },
    "commitAfterFix": {
        "group": "committing",
        "accepts": "ask, auto, or off",
        "usedBy": ["investigate-bug"],
        "description": "After a fix: ask before committing, commit without asking (never pushes), or only show the git commands.",
    },
    "ticketPattern": {
        "group": "committing",
        "accepts": "a Python regex; null to auto-detect; empty text if the project has no tickets",
        "usedBy": ["commit", "open-pr", "investigate-bug"],
        "description": "How ticket IDs look, used to find the ticket in branch names and reports.",
    },
    "ticketRequired": {
        "group": "committing",
        "accepts": "true or false",
        "usedBy": ["commit", "investigate-bug"],
        "description": "Refuse to commit without a ticket reference.",
    },
    "offerHook": {
        "group": "committing",
        "accepts": "true or false",
        "usedBy": ["commit"],
        "description": "Whether the commit skill may offer to install the commit-msg hook that blocks attribution lines.",
    },
    "confirmBeforePush": {
        "group": "pushing",
        "accepts": "true or false",
        "usedBy": ["open-pr"],
        "description": "Ask before pushing. false skips the question only for remotes in confirmedRemotes; hard stops always apply.",
    },
    "confirmedRemotes": {
        "group": "pushing",
        "accepts": "list of remote URLs",
        "usedBy": ["open-pr"],
        "description": "Remotes approved for pushing without asking, when confirmBeforePush is false.",
    },
}


def describe(loaded):
    config, sources, files = loaded["config"], loaded["sources"], loaded["files"]
    tracked = files["projectTracked"]
    order = list(SETTINGS) + [k for k in load_config.DEFAULTS if k not in SETTINGS]
    rows = []
    for key in order:
        meta = SETTINGS.get(key, {})
        safety = key in load_config.SAFETY_KEYS
        rows.append({
            "key": key,
            "group": meta.get("group", "other"),
            "value": config[key],
            "source": sources[key],
            "default": load_config.DEFAULTS[key],
            "accepts": meta.get("accepts", ""),
            "usedBy": meta.get("usedBy", []),
            "description": meta.get("description", ""),
            "safety": safety,
            # A committed project file has its safety keys ignored, so they must be saved per user.
            "projectScopeAllowed": bool(files["project"]) and not (tracked and safety),
        })
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Show every dev-workflow-skills setting with its value, source, and meaning, as JSON."
    )
    parser.add_argument("--repo", default=".", help="path inside the repository (default: current directory)")
    parser.add_argument("--key", action="append", default=[], metavar="KEY", help="show only this key (repeatable)")
    args = parser.parse_args(argv)

    unknown = [k for k in args.key if k not in load_config.DEFAULTS]
    if unknown:
        print(f"error: unknown key(s) {', '.join(unknown)}. Known keys: {', '.join(sorted(load_config.DEFAULTS))}",
              file=sys.stderr)
        return 2
    try:
        loaded = load_config.load(args.repo)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    files = dict(loaded["files"])
    files["userExists"] = os.path.isfile(files["user"])
    files["projectExists"] = bool(files["project"]) and os.path.isfile(files["project"])
    in_repo = files["project"] is not None
    rows = describe(loaded)
    if args.key:
        rows = [r for r in rows if r["key"] in args.key]

    result = {
        "settings": rows,
        "files": files,
        "inRepository": in_repo,
        "defaultScope": "project" if in_repo and not files["projectTracked"] else "user",
        "warnings": loaded["warnings"],
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
