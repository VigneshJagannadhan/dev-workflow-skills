#!/usr/bin/env python3
"""Detect a ticket ID for the current work.

Order:
  1. configured ticketPattern (or --pattern) against --text (a bug report or
     ticket title the user gave), then the branch name
  2. configured ticketPattern against recent commit messages
  3. without a configured pattern: common styles in --text (AB#123, ABC-123,
     Bug #123), then branch styles (ABC-123, AB#123, 123-name, gh-123), then
     Refs/Closes/Fixes footers in recent commits; these results set
     needsConfirmation so the agent asks the user first

ticketPattern "" in config means the project does not use tickets.
If the pattern has a capture group, group 1 is the ticket.

Output fields: status (found | not-found | disabled), ticket, source, footer,
needsConfirmation, branch, pattern, suggestedPattern.
Exit codes: 0 always for a completed lookup (not-found is not an error), 2 usage or environment error.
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

# (name, regex, formatter, pattern to suggest saving)
BRANCH_HEURISTICS = [
    ("azure-boards", re.compile(r"(?i)(?<![A-Za-z0-9])AB#(\d+)"), lambda m: f"AB#{m.group(1)}", r"AB#[0-9]+"),
    ("jira-style", re.compile(r"(?<![A-Za-z0-9])([A-Z][A-Z0-9]{1,9}-\d+)(?![A-Za-z0-9])"),
     lambda m: m.group(1), r"[A-Z][A-Z0-9]+-[0-9]+"),
    ("issue-prefix", re.compile(r"(?i)(?:^|/)(?:gh|issue|issues)[-_]?(\d+)(?![A-Za-z0-9])"),
     lambda m: f"#{m.group(1)}", r"#[0-9]+"),
    ("leading-number", re.compile(r"(?:^|/)(\d+)[-_][A-Za-z]"), lambda m: f"#{m.group(1)}", r"#[0-9]+"),
]
# Styles found in free text such as "Bug #123: crash on login" or "ABC-42 login fails".
TEXT_HEURISTICS = [
    ("azure-boards", re.compile(r"(?i)(?<![A-Za-z0-9])AB#(\d+)"), lambda m: f"AB#{m.group(1)}", r"AB#[0-9]+"),
    ("jira-style", re.compile(r"(?<![A-Za-z0-9])([A-Z][A-Z0-9]{1,9}-\d+)(?![A-Za-z0-9])"),
     lambda m: m.group(1), r"[A-Z][A-Z0-9]+-[0-9]+"),
    ("hash-number", re.compile(r"(?<![A-Za-z0-9&])#(\d+)(?![A-Za-z0-9])"), lambda m: f"#{m.group(1)}", r"#[0-9]+"),
]
# Uppercase tokens that look like ABC-123 but are standards or versions, not tickets.
NOT_TICKETS = {"UTF", "ISO", "SHA", "HTTP", "TLS", "SSL", "RFC", "CVE", "MD", "AES", "RSA", "IPV", "X", "ES", "PEP"}
FOOTER_RE = re.compile(r"(?im)^(?:Refs|Closes|Fixes|Resolves):\s*(\S+)\s*$")
# Recent history is only a hint; 20 commits covers a typical branch without
# reaching far into unrelated older work.
DEFAULT_HISTORY = 20


def git(args, cwd):
    try:
        out = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        raise RuntimeError("git is not installed")
    return out.stdout.strip() if out.returncode == 0 else None


def first_match(rx, text):
    match = rx.search(text or "")
    if not match:
        return None
    return match.group(1) if rx.groups else match.group(0)


def text_heuristic(text):
    for name, rx, fmt, suggest in TEXT_HEURISTICS:
        for match in rx.finditer(text or ""):
            if name == "jira-style" and match.group(1).split("-")[0] in NOT_TICKETS:
                continue
            return name, fmt(match), suggest
    return None


def detect(branch, messages, pattern, text=None):
    result = {"status": "not-found", "ticket": None, "source": None, "needsConfirmation": False,
              "branch": branch, "pattern": pattern, "suggestedPattern": None}
    if pattern == "":
        result["status"] = "disabled"
        return result
    if pattern:
        rx = re.compile(pattern)
        ticket = first_match(rx, text)
        if ticket:
            result.update(status="found", ticket=ticket, source="text")
            return result
        ticket = first_match(rx, branch)
        if ticket:
            result.update(status="found", ticket=ticket, source="branch")
            return result
        for message in messages:
            ticket = first_match(rx, message)
            if ticket:
                result.update(status="found", ticket=ticket, source="history", needsConfirmation=True)
                return result
        return result
    found = text_heuristic(text)
    if found:
        name, ticket, suggest = found
        result.update(status="found", ticket=ticket, source=f"text-heuristic:{name}",
                      needsConfirmation=True, suggestedPattern=suggest)
        return result
    for name, rx, fmt, suggest in BRANCH_HEURISTICS:
        match = rx.search(branch or "")
        if match:
            result.update(status="found", ticket=fmt(match), source=f"branch-heuristic:{name}",
                          needsConfirmation=True, suggestedPattern=suggest)
            return result
    for message in messages:
        match = FOOTER_RE.search(message)
        if match:
            result.update(status="found", ticket=match.group(1), source="history-footer", needsConfirmation=True)
            return result
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Detect a ticket ID from bug report text, the branch name, or recent commits.")
    parser.add_argument("--text", help="bug report or ticket title to search first, e.g. 'Bug #123: crash'")
    parser.add_argument("--branch", help="branch name to inspect (default: current branch)")
    parser.add_argument("--pattern", help="ticket regex (default: ticketPattern from config)")
    parser.add_argument("--history", type=int, default=DEFAULT_HISTORY, help="recent commits to inspect")
    parser.add_argument("--repo", default=".", help="path inside the repository")
    args = parser.parse_args(argv)

    try:
        pattern = args.pattern
        if pattern is None:
            pattern = load_config.load(args.repo)["config"]["ticketPattern"]
        if pattern:
            re.compile(pattern)
        branch = args.branch or git(["symbolic-ref", "--short", "-q", "HEAD"], args.repo) or ""
        raw = git(["log", f"-n{max(args.history, 0)}", "--format=%B%x00"], args.repo) or ""
    except (RuntimeError, ValueError, re.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    messages = [m.strip() for m in raw.split("\x00") if m.strip()]
    result = detect(branch, messages, pattern, args.text)
    result["footer"] = f"Refs: {result['ticket']}" if result["ticket"] else None
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
