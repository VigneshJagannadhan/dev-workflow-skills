#!/usr/bin/env python3
"""Pre-flight checks before pushing a branch and opening a PR/MR.

Collects branch, remote, base, commits ahead/behind, working tree state, host,
PR templates and config, runs the secret scan over every commit that would be
pushed, and lists HARD STOPS. Hard stops cannot be disabled by any preference.

Hard stop codes:
  not-a-repo, detached-head, no-remote, protected-branch, base-branch,
  base-not-found, nothing-to-push, needs-force-push, secret-scan-failed

Does not fetch; run `git fetch <remote>` first for accurate ahead/behind counts.
Exit codes: 0 no hard stops, 1 hard stops found, 2 usage or environment error.
"""
from __future__ import annotations

import argparse
import fnmatch
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import detect_host  # noqa: E402  (sibling script)
import load_config  # noqa: E402  (sibling script)

TEMPLATE_CANDIDATES = [
    ".github/pull_request_template.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "pull_request_template.md",
    "PULL_REQUEST_TEMPLATE.md",
    "docs/pull_request_template.md",
    "docs/PULL_REQUEST_TEMPLATE.md",
]
TEMPLATE_GLOBS = [".github/PULL_REQUEST_TEMPLATE/*.md", ".gitlab/merge_request_templates/*.md"]


def git(args, cwd):
    out = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, check=False)
    return out.stdout.strip() if out.returncode == 0 else None


def ref_exists(ref, cwd):
    return git(["rev-parse", "--verify", "-q", ref], cwd) is not None


def choose_remote(requested, branch, remotes, cwd):
    if requested:
        return requested if requested in remotes else None
    if branch:
        upstream_remote = git(["config", "--get", f"branch.{branch}.remote"], cwd)
        if upstream_remote in remotes:
            return upstream_remote
    if "origin" in remotes:
        return "origin"
    return remotes[0] if len(remotes) == 1 else None


def choose_base(requested, configured, remote, cwd):
    if requested:
        return requested
    if configured:
        return configured
    if remote:
        head = git(["symbolic-ref", "--short", "-q", f"refs/remotes/{remote}/HEAD"], cwd)
        if head and head.startswith(f"{remote}/"):
            return head[len(remote) + 1:]
    for name in ("main", "master"):
        if (remote and ref_exists(f"refs/remotes/{remote}/{name}", cwd)) or ref_exists(f"refs/heads/{name}", cwd):
            return name
    return None


def templates(root):
    found = [p for p in TEMPLATE_CANDIDATES if os.path.isfile(os.path.join(root, p))]
    for pattern in TEMPLATE_GLOBS:
        found.extend(sorted(os.path.relpath(p, root) for p in glob.glob(os.path.join(root, pattern))))
    return found


def run_scan(root, rng):
    script = os.path.join(HERE, "scan_secrets.py")
    out = subprocess.run([sys.executable, script, "--range", rng, "--repo", root],
                         capture_output=True, text=True, check=False)
    try:
        data = json.loads(out.stdout)
    except ValueError:
        data = {"error": out.stderr.strip() or "scan produced no output"}
    return out.returncode, data


def main(argv=None):
    parser = argparse.ArgumentParser(description="Pre-flight checks before pushing and opening a PR/MR.")
    parser.add_argument("--remote", help="remote to push to (default: upstream remote, else origin)")
    parser.add_argument("--base", help="base branch (default: config baseBranch, else the remote's HEAD)")
    parser.add_argument("--repo", default=".", help="path inside the repository")
    args = parser.parse_args(argv)

    stops, warnings = [], []

    def stop(code, message):
        stops.append({"code": code, "message": message})

    try:
        root = git(["rev-parse", "--show-toplevel"], args.repo)
    except FileNotFoundError:
        print("error: git is not installed", file=sys.stderr)
        return 2
    if not root:
        print(json.dumps({"hardStops": [{"code": "not-a-repo", "message": "not inside a git repository"}]}, indent=2))
        return 1

    try:
        loaded = load_config.load(root)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    cfg, sources = loaded["config"], loaded["sources"]
    warnings.extend(loaded["warnings"])

    branch = git(["symbolic-ref", "--short", "-q", "HEAD"], root)
    if not branch:
        stop("detached-head", "HEAD is detached; switch to a branch first")

    remotes = (git(["remote"], root) or "").split()
    remote = choose_remote(args.remote, branch, remotes, root)
    remote_url = git(["remote", "get-url", "--push", remote], root) if remote else None
    if not remote_url:
        stop("no-remote", f"remote '{args.remote}' not found" if args.remote else
             "no remote selected; pass --remote (available: " + (", ".join(remotes) or "none") + ")")

    base = choose_base(args.base, cfg.get("baseBranch"), remote, root)
    base_ref = None
    if base:
        if remote and ref_exists(f"refs/remotes/{remote}/{base}", root):
            base_ref = f"{remote}/{base}"
        elif ref_exists(f"refs/heads/{base}", root):
            base_ref = base
            warnings.append(f"using local '{base}'; run 'git fetch {remote or ''}' for an up-to-date comparison".strip())
    if not base_ref:
        stop("base-not-found", "could not determine the base branch; pass --base or run 'git fetch'")

    if branch:
        if base and branch == base:
            stop("base-branch", f"'{branch}' is the base branch; create a feature branch first")
        for pattern in cfg["protectedBranches"]:
            if fnmatch.fnmatchcase(branch, pattern):
                stop("protected-branch", f"'{branch}' matches protected pattern '{pattern}'")
                break

    commits, behind = [], None
    if base_ref:
        log = git(["log", "--format=%h%x09%s", f"{base_ref}..HEAD"], root) or ""
        commits = [dict(zip(("sha", "subject"), line.split("\t", 1))) for line in log.splitlines() if line]
        behind = int(git(["rev-list", "--count", f"HEAD..{base_ref}"], root) or 0)
        if not commits:
            stop("nothing-to-push", f"no commits ahead of {base_ref}")
        if behind:
            warnings.append(f"branch is {behind} commit(s) behind {base_ref}; consider rebasing or merging first")

    remote_branch_ref = f"refs/remotes/{remote}/{branch}" if remote and branch else None
    remote_branch_exists = bool(remote_branch_ref and ref_exists(remote_branch_ref, root))
    needs_push = True
    if remote_branch_exists:
        is_ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", remote_branch_ref, "HEAD"],
                                     cwd=root, check=False).returncode == 0
        if not is_ancestor:
            stop("needs-force-push", f"{remote}/{branch} has commits not in HEAD; a normal push would be "
                                     "rejected and force-pushing is never allowed")
        needs_push = git(["rev-parse", remote_branch_ref], root) != git(["rev-parse", "HEAD"], root)

    scan = None
    if base_ref and commits:
        code, scan = run_scan(root, f"{base_ref}..HEAD")
        if code != 0:
            stop("secret-scan-failed", "secret scan found blocking issues (or failed) in commits to be pushed")

    dirty = [line for line in (git(["status", "--porcelain"], root) or "").splitlines() if line]
    if dirty:
        warnings.append(f"{len(dirty)} uncommitted change(s) will not be included in the push")

    host = detect_host.detect(remote_url, base, branch) if remote_url and base and branch else None
    remote_confirmed = bool(remote_url and remote_url in cfg["confirmedRemotes"])

    result = {
        "ok": not stops,
        "hardStops": stops,
        "warnings": warnings,
        "branch": branch,
        "remote": remote,
        "remoteUrl": remote_url,
        "remotes": remotes,
        "remoteConfirmed": remote_confirmed,
        "base": base,
        "baseRef": base_ref,
        "commitsAhead": len(commits),
        "commits": commits,
        "behind": behind,
        "remoteBranchExists": remote_branch_exists,
        "needsPush": needs_push,
        "dirtyFiles": dirty,
        "host": host,
        "prTemplates": templates(root),
        "confirmationRequired": bool(cfg["confirmBeforePush"]) or not remote_confirmed,
        "askSkipPreference": sources["confirmBeforePush"] == "default",
        "secretScan": scan,
        "config": cfg,
        "configSources": sources,
    }
    print(json.dumps(result, indent=2))
    return 1 if stops else 0


if __name__ == "__main__":
    sys.exit(main())
