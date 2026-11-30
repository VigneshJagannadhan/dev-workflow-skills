#!/usr/bin/env python3
"""Build a branch name for a fix from a short summary, a type, and an optional ticket.

Format comes from --format, else branchFormat in config, else:
  "{type}/{ticket}-{slug}" with a ticket, "{type}/{slug}" without one.
Placeholders: {type}, {ticket}, {slug}. A format must contain {slug}.
If the format uses {ticket} and there is no ticket, "{type}/{slug}" is used.

The name is checked with `git check-ref-format --branch`, and the output says
whether a local branch with that name already exists.

Output fields: branch, valid, exists, slug, format, ticket, notes.
Exit codes: 0 valid name, 1 invalid name, 2 usage or environment error.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_config  # noqa: E402  (sibling script)

TYPES = ("fix", "feat", "perf", "refactor", "chore", "docs", "test", "build", "ci", "style", "revert")
DEFAULT_WITH_TICKET = "{type}/{ticket}-{slug}"
DEFAULT_WITHOUT_TICKET = "{type}/{slug}"
# Long enough to say what the fix is about, short enough to type and read in a PR list.
MAX_SLUG = 40


def slugify(text):
    words = re.sub(r"[^a-z0-9]+", " ", text.lower()).split()
    slug = ""
    for word in words:
        candidate = f"{slug}-{word}" if slug else word
        if len(candidate) > MAX_SLUG:
            break
        slug = candidate
    return slug or (words[0][:MAX_SLUG] if words else "")


def git(args, cwd):
    try:
        out = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        raise RuntimeError("git is not installed")
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build and check a branch name for a bug fix.")
    parser.add_argument("--summary", required=True, help="short description, e.g. 'cart empties after login'")
    parser.add_argument("--type", default="fix", choices=TYPES, help="Conventional Commits type (default: fix)")
    parser.add_argument("--ticket", help="ticket ID, e.g. ABC-123 or AB#123")
    parser.add_argument("--format", help="override branchFormat, e.g. '{ticket}/{slug}'")
    parser.add_argument("--repo", default=".", help="path inside the repository")
    args = parser.parse_args(argv)

    notes = []
    fmt = args.format
    if fmt is None:
        try:
            fmt = load_config.load(args.repo)["config"]["branchFormat"]
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    ticket = (args.ticket or "").strip()
    if not fmt:
        fmt = DEFAULT_WITH_TICKET if ticket else DEFAULT_WITHOUT_TICKET
        # "#123" reads badly mid-name and must be quoted in shells; keep the number.
        ticket = ticket.lstrip("#")
    if "{slug}" not in fmt:
        print("error: the format must contain {slug}", file=sys.stderr)
        return 2
    if "{ticket}" in fmt and not ticket:
        notes.append(f"format '{fmt}' needs a ticket and none was given; used '{DEFAULT_WITHOUT_TICKET}'")
        fmt = DEFAULT_WITHOUT_TICKET

    slug = slugify(args.summary)
    if not slug:
        print("error: the summary has no letters or digits to build a name from", file=sys.stderr)
        return 2
    branch = fmt.replace("{type}", args.type).replace("{ticket}", ticket).replace("{slug}", slug)

    try:
        check = git(["check-ref-format", "--branch", branch], args.repo)
        valid = check.returncode == 0
        exists = git(["rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"], args.repo).returncode == 0
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not valid:
        notes.append("git rejects this name; adjust the ticket or format")
    if exists:
        notes.append("a local branch with this name already exists")

    result = {"branch": branch, "valid": valid, "exists": exists, "slug": slug, "format": fmt,
              "ticket": ticket or None, "notes": notes}
    print(json.dumps(result, indent=2))
    return 0 if valid else 1


if __name__ == "__main__":
    sys.exit(main())
