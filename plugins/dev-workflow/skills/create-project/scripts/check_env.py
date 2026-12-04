#!/usr/bin/env python3
"""Check that a folder is ready for a new Flutter project: tools installed, no project already there.

Read-only. Runs `flutter --version --machine` (no network) and `git --version`.

Output (stdout, JSON):
  folder          {path, name, suggestedName, entries, ignored, isEmpty}
                  entries: files and folders other than agent, editor, and git metadata
  flutter         {available, path, frameworkVersion, dartVersion, channel} or {available: false}
  git             {available, inRepository}
  existingProject true when pubspec.yaml is already in the folder
  nextAction      continue | ask-non-empty | stop-existing-project | stop-no-flutter

Exit codes: 0 continue or ask-non-empty, 1 a stop action, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_names  # noqa: E402  (sibling script)

# Folders and files that do not make a folder "non-empty" for project creation.
IGNORED = {
    ".git", ".gitignore", ".gitattributes", ".DS_Store", "Thumbs.db",
    ".vscode", ".idea", ".fleet", ".zed",
    ".agents", ".claude", ".cursor", ".codex", ".gemini", ".github", ".windsurf",
    "AGENTS.md", "CLAUDE.md", "GEMINI.md", ".dev-workflow.json",
    "LICENSE", "LICENSE.md", "README.md",
}


def run(cmd, cwd=None, timeout=120):
    try:
        result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result


def flutter_info():
    path = shutil.which("flutter")
    if not path:
        return {"available": False}
    info = {"available": True, "path": path}
    result = run([path, "--version", "--machine"])
    if result is None or result.returncode != 0:
        info["error"] = "flutter --version failed; run `flutter doctor` to see why"
        return info
    # The JSON may be preceded by upgrade or analytics notices.
    out = result.stdout
    start = out.find("{")
    try:
        data = json.loads(out[start:]) if start != -1 else {}
    except ValueError:
        data = {}
    info.update({"frameworkVersion": data.get("frameworkVersion"), "dartVersion": data.get("dartSdkVersion"),
                 "channel": data.get("channel")})
    return info


def git_info(folder):
    if not shutil.which("git"):
        return {"available": False, "inRepository": False}
    result = run(["git", "rev-parse", "--is-inside-work-tree"], cwd=folder)
    return {"available": True, "inRepository": bool(result and result.returncode == 0 and result.stdout.strip() == "true")}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", default=".", help="folder to create the project in (default: current folder)")
    parser.add_argument("--skip-flutter", action="store_true", help="do not run flutter (for tests)")
    args = parser.parse_args(argv)

    folder = os.path.abspath(args.dir)
    if not os.path.isdir(folder):
        print(f"not a folder: {folder}", file=sys.stderr)
        return 2
    names = sorted(os.listdir(folder))
    entries = [n for n in names if n not in IGNORED]
    ignored = [n for n in names if n in IGNORED]
    out = {
        "folder": {
            "path": folder,
            "name": os.path.basename(folder),
            "suggestedName": validate_names.suggest_name(os.path.basename(folder)),
            "entries": entries[:50],
            "ignored": ignored,
            "isEmpty": not entries,
        },
        "flutter": {"available": None, "skipped": True} if args.skip_flutter else flutter_info(),
        "git": git_info(folder),
        "existingProject": "pubspec.yaml" in names,
    }
    if out["existingProject"]:
        action = "stop-existing-project"
    elif out["flutter"].get("available") is False:
        action = "stop-no-flutter"
    elif entries:
        action = "ask-non-empty"
    else:
        action = "continue"
    out["nextAction"] = action
    print(json.dumps(out, indent=2))
    return 1 if action.startswith("stop") else 0


if __name__ == "__main__":
    sys.exit(main())
