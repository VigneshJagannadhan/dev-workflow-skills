#!/usr/bin/env python3
"""Write keys to the user or project dev-workflow-skills config file.

Only run this after the user has agreed to save a preference.

Examples:
  save_config.py --scope project --set confirmBeforePush=false
  save_config.py --scope user --set 'ticketPattern="[A-Z]+-[0-9]+"'
  save_config.py --scope project --add confirmedRemotes=git@github.com:owner/repo.git
  save_config.py --scope user --unset baseBranch

--set values are parsed as JSON when possible, otherwise taken as a string.
The project file is never staged or committed; the output says whether it is
git-ignored and, if not, gives the repository's local exclude file
(.git/info/exclude) so the agent can offer to ignore it without editing the
tracked .gitignore.

If only a file with the old name exists (git-workflow-skills/config.json or
.git-workflow.json), its keys are carried into the new file and the output
names the old file in "migratedFrom" so the user can delete it.

Exit codes: 0 saved, 1 invalid key or value, 2 usage or environment error.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_config  # noqa: E402  (sibling script)

LIST_KEYS = ("protectedBranches", "confirmedRemotes")


def parse_value(raw):
    try:
        return json.loads(raw)
    except ValueError:
        return raw


def split_pair(pair, flag):
    if "=" not in pair:
        raise ValueError(f"{flag} expects key=value, got '{pair}'")
    key, raw = pair.split("=", 1)
    key = key.strip()
    if key not in load_config.TYPES:
        raise ValueError(f"unknown key '{key}'. Known keys: {', '.join(sorted(load_config.TYPES))}")
    return key, raw


def atomic_write(path, data):
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description="Save dev-workflow-skills preferences (user or project scope).")
    parser.add_argument("--scope", choices=("user", "project"), required=True)
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="set a key (JSON value)")
    parser.add_argument("--add", action="append", default=[], metavar="KEY=VALUE", help="append to a list key")
    parser.add_argument("--unset", action="append", default=[], metavar="KEY", help="remove a key")
    parser.add_argument("--repo", default=".", help="path inside the repository (project scope)")
    args = parser.parse_args(argv)

    if not (args.set or args.add or args.unset):
        parser.error("nothing to do: give --set, --add or --unset")

    if args.scope == "user":
        path = load_config.user_config_path()
        legacy = load_config.legacy_user_config_path()
    else:
        root = load_config.repo_root(args.repo)
        if not root:
            print("error: project scope needs a git repository", file=sys.stderr)
            return 2
        path = os.path.join(root, load_config.PROJECT_FILE)
        legacy = os.path.join(root, load_config.LEGACY_PROJECT_FILE)

    source, migrated_from = load_config.pick(path, legacy)
    data = {}
    if os.path.isfile(source):
        try:
            data = load_config.read_json(source)
        except (ValueError, OSError) as exc:
            print(f"error: cannot read {source}: {exc}", file=sys.stderr)
            return 2
        if not isinstance(data, dict):
            print(f"error: {source} must contain a JSON object", file=sys.stderr)
            return 2

    dropped = []
    if migrated_from and args.scope == "project":
        # A committed old-name file has its safety keys ignored on load. Copying them
        # into the new, untracked file would turn them on, so leave them behind.
        root = os.path.dirname(path)
        tracked = load_config.git(["ls-files", "--error-unmatch", load_config.LEGACY_PROJECT_FILE], root) is not None
        if tracked:
            dropped = [key for key in load_config.SAFETY_KEYS if key in data]
            for key in dropped:
                del data[key]

    try:
        for pair in args.set:
            key, raw = split_pair(pair, "--set")
            data[key] = parse_value(raw)
        for pair in args.add:
            key, raw = split_pair(pair, "--add")
            if key not in LIST_KEYS:
                raise ValueError(f"--add only works for list keys: {', '.join(LIST_KEYS)}")
            current = data.get(key, list(load_config.DEFAULTS[key]))
            if raw not in current:
                current.append(raw)
            data[key] = current
        for key in args.unset:
            if key not in load_config.TYPES:
                raise ValueError(f"unknown key '{key}'")
            data.pop(key, None)
        warnings = []
        clean = load_config.validate(data, path, warnings)
        if warnings:
            raise ValueError("; ".join(warnings))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    atomic_write(path, clean)
    result = {"saved": path, "scope": args.scope, "config": clean}
    if migrated_from:
        result["migratedFrom"] = migrated_from
        result["migrationNote"] = (
            f"Preferences from {migrated_from} (old name) were copied to {path}. "
            "The old file is no longer read and can be deleted."
        )
        if dropped:
            result["droppedKeys"] = dropped
            result["migrationNote"] += (
                f" The old file is committed to the repository, so its {', '.join(dropped)} "
                "settings were not copied."
            )
    if args.scope == "project":
        root = os.path.dirname(path)
        ignored = subprocess.run(
            ["git", "check-ignore", "-q", load_config.PROJECT_FILE], cwd=root, check=False
        ).returncode == 0
        result["gitignored"] = ignored
        if not ignored:
            # The local exclude file ignores the config on this machine only, so a
            # shared repository's tracked .gitignore is never changed.
            out = subprocess.run(
                ["git", "rev-parse", "--path-format=absolute", "--git-path", "info/exclude"],
                cwd=root, capture_output=True, text=True, check=False,
            )
            exclude = out.stdout.strip() if out.returncode == 0 else None
            result["excludeFile"] = exclude
            where = exclude or ".git/info/exclude"
            result["suggestion"] = (
                f"Add '{load_config.PROJECT_FILE}' to {where} so it is never committed. "
                "This ignores it on this machine only and leaves the tracked .gitignore unchanged."
            )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
