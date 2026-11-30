#!/usr/bin/env python3
"""Detect the git host (GitHub, GitLab, Bitbucket, other) from a remote URL.

Does not use the network. Reports whether the matching CLI (gh or glab) is on
PATH; it does not check whether that CLI is logged in.

Examples:
  detect_host.py                       # uses remote "origin"
  detect_host.py --remote upstream
  detect_host.py --url git@gitlab.com:group/sub/repo.git
  detect_host.py --base main --head feature/x   # also prints a compare URL

Exit codes: 0 detected (host may be "other"), 1 no such remote, 2 usage or environment error.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from urllib.parse import quote, urlparse

CLI_FOR_HOST = {"github": "gh", "gitlab": "glab"}


def remote_url(remote, cwd="."):
    try:
        out = subprocess.run(
            ["git", "remote", "get-url", remote], cwd=cwd, capture_output=True, text=True, check=False
        )
    except FileNotFoundError:
        raise RuntimeError("git is not installed")
    if out.returncode != 0:
        return None
    return out.stdout.strip()


def parse_url(url):
    """Return (hostname, path) for https, ssh:// and scp-like git URLs."""
    url = url.strip()
    scp = re.match(r"^(?:[\w.-]+@)?([\w.-]+):(?!//)(.+)$", url)
    if scp and "://" not in url:
        hostname, path = scp.group(1), scp.group(2)
    else:
        parsed = urlparse(url)
        hostname, path = parsed.hostname or "", parsed.path
    path = path.strip("/")
    if path.endswith(".git"):
        path = path[: -len(".git")]
    return hostname.lower(), path


def classify(hostname):
    if hostname == "github.com" or "github" in hostname:
        return "github"
    if hostname == "gitlab.com" or "gitlab" in hostname:
        return "gitlab"
    if hostname == "bitbucket.org" or "bitbucket" in hostname:
        return "bitbucket"
    return "other"


def compare_url(host, hostname, path, base, head):
    if not path:
        return None
    web = f"https://{hostname}/{path}"
    if host == "github":
        return f"{web}/compare/{quote(base, safe='')}...{quote(head, safe='')}?expand=1"
    if host == "gitlab":
        return (
            f"{web}/-/merge_requests/new?"
            f"{quote('merge_request[source_branch]')}={quote(head, safe='')}&"
            f"{quote('merge_request[target_branch]')}={quote(base, safe='')}"
        )
    if host == "bitbucket":
        return f"{web}/pull-requests/new?source={quote(head, safe='')}&dest={quote(base, safe='')}"
    return None


def detect(url, base=None, head=None):
    hostname, path = parse_url(url)
    host = classify(hostname)
    # Local paths and file:// remotes have no hostname, so there is no owner/repo to report.
    parts = path.split("/") if path and hostname else []
    cli = CLI_FOR_HOST.get(host)
    result = {
        "host": host,
        "hostname": hostname,
        "url": url,
        "path": path,
        "owner": "/".join(parts[:-1]) if len(parts) > 1 else None,
        "repo": parts[-1] if parts else None,
        "cli": cli,
        "cliAvailable": bool(cli and shutil.which(cli)),
    }
    if base and head:
        result["compareUrl"] = compare_url(host, hostname, path, base, head)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Detect the git host of a remote (no network access).")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--remote", default="origin", help="remote name (default: origin)")
    group.add_argument("--url", help="remote URL to classify instead of reading git config")
    parser.add_argument("--base", help="base branch, to build a compare URL")
    parser.add_argument("--head", help="head branch, to build a compare URL")
    parser.add_argument("--repo", default=".", help="path inside the repository")
    args = parser.parse_args(argv)

    url = args.url
    if not url:
        try:
            url = remote_url(args.remote, args.repo)
        except RuntimeError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if not url:
            print(f"error: remote '{args.remote}' not found (the repository has no such remote, or this is not a git repository)", file=sys.stderr)
            print(json.dumps({"host": "none", "remote": args.remote}))
            return 1
    print(json.dumps(detect(url, args.base, args.head), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
