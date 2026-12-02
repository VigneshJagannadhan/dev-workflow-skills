#!/usr/bin/env python3
"""Load dev-workflow-skills config (defaults < user < project) and print it as JSON.

User file:    $XDG_CONFIG_HOME/dev-workflow-skills/config.json
              (falls back to ~/.config/dev-workflow-skills/config.json)
Project file: <repo root>/.dev-workflow.json

Legacy names from before the rename (git-workflow-skills/config.json and
.git-workflow.json) are still read when the new file does not exist, with a
warning; save_config.py moves their keys to the new file on the next save.

Safety: if the project file is tracked by git (committed by someone), its
safety-relevant keys are ignored, so a cloned repo cannot switch off
confirmations or widen where pushes may go.

Output (stdout, JSON): {"config": {...}, "sources": {key: "default"|"user"|"project"},
                        "files": {...}, "warnings": [...]}
Exit codes: 0 ok, 2 invalid config file or usage error.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

PROJECT_FILE = ".dev-workflow.json"
USER_DIR = "dev-workflow-skills"
# Names used before the plugin was renamed from git-workflow; read as a fallback.
LEGACY_PROJECT_FILE = ".git-workflow.json"
LEGACY_USER_DIR = "git-workflow-skills"

DEFAULTS = {
    "confirmBeforePush": True,
    "ticketPattern": None,  # None = auto-detect, "" = project does not use tickets
    "ticketRequired": False,
    "baseBranch": None,  # None = auto-detect from the remote's HEAD
    "protectedBranches": ["main", "master", "develop", "release/*"],
    "confirmedRemotes": [],  # remote URLs the user approved for pushes without re-confirmation
    "offerHook": True,  # whether the commit skill may offer to install the commit-msg hook
    "branchFormat": None,  # None = "{type}/{ticket}-{slug}", or "{type}/{slug}" without a ticket
    "askBaseBranch": False,  # True = ask which branch to branch a fix off, every time
    "commitAfterFix": "ask",  # investigate-bug after a fix: "ask", "auto" (commit without asking), "off"
}

TYPES = {
    "confirmBeforePush": (bool,),
    "ticketPattern": (str, type(None)),
    "ticketRequired": (bool,),
    "baseBranch": (str, type(None)),
    "protectedBranches": (list,),
    "confirmedRemotes": (list,),
    "offerHook": (bool,),
    "branchFormat": (str, type(None)),
    "askBaseBranch": (bool,),
    "commitAfterFix": (str,),
}

# Keys that accept only these string values.
CHOICES = {"commitAfterFix": ("ask", "auto", "off")}

# Keys a committed (tracked) project file must not be able to set.
# commitAfterFix is one: a cloned repository must not make the agent commit without asking.
SAFETY_KEYS = ("confirmBeforePush", "protectedBranches", "confirmedRemotes", "commitAfterFix")


def _config_base() -> str:
    return os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")


def user_config_path() -> str:
    return os.path.join(_config_base(), USER_DIR, "config.json")


def legacy_user_config_path() -> str:
    return os.path.join(_config_base(), LEGACY_USER_DIR, "config.json")


def pick(path, legacy):
    """Return (path to read, legacy path in use or None). The new name wins when both exist."""
    if not os.path.isfile(path) and os.path.isfile(legacy):
        return legacy, legacy
    return path, None


def git(args, cwd):
    try:
        out = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return None
    if out.returncode != 0:
        return None
    return out.stdout.strip()


def repo_root(cwd):
    return git(["rev-parse", "--show-toplevel"], cwd)


def validate(data, label, warnings):
    """Return only known, correctly typed keys; record problems as warnings."""
    clean = {}
    if not isinstance(data, dict):
        raise ValueError(f"{label}: top level must be a JSON object")
    for key, value in data.items():
        if key not in TYPES:
            warnings.append(f"{label}: unknown key '{key}' ignored")
            continue
        if not isinstance(value, TYPES[key]):
            warnings.append(f"{label}: '{key}' has the wrong type, ignored")
            continue
        if key in ("protectedBranches", "confirmedRemotes") and not all(isinstance(v, str) for v in value):
            warnings.append(f"{label}: '{key}' must be a list of strings, ignored")
            continue
        if key in CHOICES and value not in CHOICES[key]:
            warnings.append(f"{label}: '{key}' must be one of {', '.join(CHOICES[key])}, ignored")
            continue
        if key == "branchFormat" and value is not None and "{slug}" not in value:
            warnings.append(f"{label}: 'branchFormat' must contain {{slug}}, ignored")
            continue
        if key == "ticketPattern" and value:
            try:
                re.compile(value)
            except re.error as exc:
                warnings.append(f"{label}: 'ticketPattern' is not a valid regex ({exc}), ignored")
                continue
        clean[key] = value
    return clean


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load(cwd="."):
    """Return the merged config dict as described in the module docstring."""
    warnings = []
    config = {k: (list(v) if isinstance(v, list) else v) for k, v in DEFAULTS.items()}
    sources = {k: "default" for k in DEFAULTS}
    user_path, legacy_user = pick(user_config_path(), legacy_user_config_path())
    files = {"user": user_path, "project": None, "projectTracked": False, "legacy": []}
    if legacy_user:
        files["legacy"].append(legacy_user)

    layers = [("user", files["user"])]
    root = repo_root(cwd)
    if root:
        project_path, legacy_project = pick(os.path.join(root, PROJECT_FILE), os.path.join(root, LEGACY_PROJECT_FILE))
        files["project"] = project_path
        if legacy_project:
            files["legacy"].append(legacy_project)
        layers.append(("project", files["project"]))
        name = os.path.basename(project_path)
        files["projectTracked"] = git(["ls-files", "--error-unmatch", name], root) is not None

    for path in files["legacy"]:
        warnings.append(f"{path} uses the old name; it is still read, and the next saved preference moves it")

    for label, path in layers:
        if not path or not os.path.isfile(path):
            continue
        try:
            data = validate(read_json(path), path, warnings)
        except (ValueError, OSError) as exc:  # json.JSONDecodeError is a ValueError
            raise ValueError(f"cannot read {path}: {exc}") from exc
        if label == "project" and files["projectTracked"]:
            for key in SAFETY_KEYS:
                if key in data:
                    warnings.append(
                        f"{path} is committed to the repository; '{key}' from it is ignored for safety"
                    )
                    del data[key]
        for key, value in data.items():
            config[key] = value
            sources[key] = label

    return {"config": config, "sources": sources, "files": files, "warnings": warnings}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Print the merged dev-workflow-skills config (defaults < user < project) as JSON."
    )
    parser.add_argument("--repo", default=".", help="path inside the repository (default: current directory)")
    args = parser.parse_args(argv)
    try:
        result = load(args.repo)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for warning in result["warnings"]:
        print(f"warning: {warning}", file=sys.stderr)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
