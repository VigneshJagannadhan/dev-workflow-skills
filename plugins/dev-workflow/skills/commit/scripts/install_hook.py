#!/usr/bin/env python3
"""Install or check the attribution commit-msg hook in the CURRENT repository only.

Run only after the user agreed. Never touches global git config or core.hooksPath.

  install_hook.py --check     report whether the hook is installed (exit 0 yes, 1 no)
  install_hook.py             install; refuses if another commit-msg hook exists
  install_hook.py --force     replace an existing hook, keeping a timestamped backup
  install_hook.py --dry-run   show what would happen

Status values: installed, already-installed, not-installed, other-hook, hooks-path-set.
Exit codes: 0 done (or installed, with --check), 1 refused (or not installed, with --check),
2 usage or environment error.
"""
from __future__ import annotations

import argparse
import filecmp
import json
import os
import shutil
import subprocess
import sys
import time

ASSET = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "assets", "commit-msg")


def git(args, cwd):
    try:
        out = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        raise RuntimeError("git is not installed")
    return out.stdout.strip() if out.returncode == 0 else None


def emit(payload, code):
    print(json.dumps(payload, indent=2))
    return code


def main(argv=None):
    parser = argparse.ArgumentParser(description="Install the attribution commit-msg hook in this repository.")
    parser.add_argument("--check", action="store_true", help="only report whether the hook is installed")
    parser.add_argument("--force", action="store_true", help="replace an existing hook (a backup is kept)")
    parser.add_argument("--dry-run", action="store_true", help="show what would happen without writing")
    parser.add_argument("--repo", default=".", help="path inside the repository")
    args = parser.parse_args(argv)

    asset = os.path.normpath(ASSET)
    if not os.path.isfile(asset):
        print(f"error: hook template not found at {asset}", file=sys.stderr)
        return 2
    try:
        top = git(["rev-parse", "--show-toplevel"], args.repo)
        if not top:
            print("error: not inside a git repository", file=sys.stderr)
            return 2
        hooks_path_setting = git(["config", "--get", "core.hooksPath"], top)
        hooks_dir = git(["rev-parse", "--git-path", "hooks"], top)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    hooks_dir = os.path.normpath(os.path.join(top, hooks_dir))
    target = os.path.join(hooks_dir, "commit-msg")
    base = {"repo": top, "target": target}

    if hooks_path_setting:
        return emit(dict(base, status="hooks-path-set", hooksPath=hooks_path_setting,
                         message="core.hooksPath is set (often by a hook manager), so git ignores .git/hooks. "
                                 "Add the check to that hook setup manually; this script never changes git config."), 1)

    exists = os.path.isfile(target)
    same = exists and filecmp.cmp(asset, target, shallow=False)

    if args.check:
        status = "installed" if same else ("other-hook" if exists else "not-installed")
        return emit(dict(base, status=status), 0 if same else 1)
    if same:
        return emit(dict(base, status="already-installed"), 0)
    if exists and not args.force:
        return emit(dict(base, status="other-hook",
                         message="a different commit-msg hook exists; ask the user before re-running with --force"), 1)

    backup = None
    if exists:
        backup = f"{target}.bak.{time.strftime('%Y%m%d%H%M%S')}"
    if args.dry_run:
        return emit(dict(base, status="dry-run", wouldBackup=backup), 0)

    os.makedirs(hooks_dir, exist_ok=True)
    if backup:
        shutil.copy2(target, backup)
    shutil.copyfile(asset, target)
    os.chmod(target, 0o755)
    return emit(dict(base, status="installed", backup=backup), 0)


if __name__ == "__main__":
    sys.exit(main())
