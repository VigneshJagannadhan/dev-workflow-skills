#!/usr/bin/env python3
"""Validate a commit message or PR title/body: Conventional Commits format and no AI attribution.

Modes:
  (default)            full commit message: header, body, footers, attribution
  --header-only        a single line such as a PR title: header format, length, attribution
  --attribution-only   any text such as a PR body: attribution check only

Input: --file PATH, --message TEXT, or stdin. Lines starting with the git
comment character and everything below the scissors line are ignored, the
same way git cleans up a message.

The attribution patterns must stay identical to the ones in the commit-msg
hook (assets/commit-msg in the commit skill); the test suite checks both
against the same cases.

Exit codes: 0 valid, 1 invalid, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

TYPES = ("feat", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci", "chore", "revert")
MAX_HEADER = 72
WRAP_WARN = 100
ALLOWED_TRAILERS = {"refs", "closes", "fixes", "resolves", "breaking change", "breaking-change"}
PAST_TENSE = {"added", "fixed", "updated", "removed", "changed", "renamed", "moved", "deleted",
              "created", "improved", "refactored", "implemented", "adds", "fixes", "updates", "removes"}

HEADER_RE = re.compile(r"^(?P<type>[A-Za-z]+)(\((?P<scope>[^()\s]+)\))?(?P<bang>!)?: (?P<subject>\S.*)$")
TRAILER_RE = re.compile(r"^(?P<token>(?i:breaking change)|[A-Za-z][A-Za-z0-9-]*)(?P<sep>: | #)(?P<value>.*)$")

# --- attribution patterns (keep in sync with assets/commit-msg) -------------
NB = "[^A-Za-z0-9]"
STRONG = "claude|anthropic|chatgpt|openai|copilot|tabnine|codeium|codewhisperer|deepseek|qwen"
WEAK = "cursor|gemini|codex|aider|windsurf|devin|cody|grok|bard|llama|mistral"
GENERIC = "ai|a\\.i\\.|llm|ai agent|ai assistant|coding agent|coding assistant|language model|chatbot"
ATTRIBUTION_RULES = [
    ("ai-tool-name", "(^|" + NB + ")(" + STRONG + ")(" + NB + "|$)"),
    ("ai-tool-link", "(^|" + NB + ")(claude\\.ai|chatgpt\\.com|chat\\.openai\\.com|gemini\\.google\\.com|"
                     "copilot\\.microsoft\\.com|cursor\\.com|cursor\\.sh|codeium\\.com|windsurf\\.com|"
                     "aider\\.chat|perplexity\\.ai|poe\\.com|phind\\.com|v0\\.dev|bolt\\.new|lovable\\.dev|devin\\.ai)"),
    ("generated-line", "^[^A-Za-z0-9]*generated +(with|by|using)(" + NB + "|$)"),
    ("ai-trailer", "^ *(assisted-by|generated-by|ai-assisted|ai-generated|ai-model|ai-tool|x-ai-[a-z-]*|"
                   "made-with|created-with|written-with) *:"),
    ("ai-co-author", "^ *(co-authored-by|signed-off-by|authored-by|written-by|reviewed-by|helped-by|"
                     "suggested-by|tested-by|acked-by|reported-by) *:.*(^|" + NB + ")(" + STRONG + "|" + WEAK
                     + "|ai|llm|agent|assistant)(" + NB + "|$)"),
    ("ai-attribution-phrase", "(generated|written|created|made|authored|co-authored|coauthored|assisted|"
                              "produced|drafted|paired|pair-programmed) +(with|by|using|via|through|in|from) +"
                              "(the +)?(help +of +)?(an? +)?(" + STRONG + "|" + WEAK + "|" + GENERIC + ")("
                              + NB + "|$)"),
    ("ai-help-phrase", "(with|thanks) +(the +)?(help|assistance|support) +(of|from) +(the +)?(an? +)?("
                       + STRONG + "|" + WEAK + "|" + GENERIC + ")(" + NB + "|$)"),
]
ATTRIBUTION_COMPILED = [(rule, re.compile(rx, re.IGNORECASE)) for rule, rx in ATTRIBUTION_RULES]
# ---------------------------------------------------------------------------


def comment_char():
    try:
        out = subprocess.run(["git", "config", "--get", "core.commentChar"],
                             capture_output=True, text=True, check=False)
        value = out.stdout.strip()
    except FileNotFoundError:
        value = ""
    return value if value and value != "auto" else "#"


def clean(text, cchar):
    lines = []
    scissors = f"{cchar} ------------------------ >8 ------------------------"
    for line in text.splitlines():
        if line.startswith(scissors):
            break
        if line.startswith(cchar):
            continue
        lines.append(line.rstrip())
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    return lines


def find_attribution(lines):
    hits = []
    for number, line in enumerate(lines, 1):
        for rule, rx in ATTRIBUTION_COMPILED:
            if rx.search(line):
                hits.append({"code": "attribution", "rule": rule, "line": number,
                             "message": f"AI/agent attribution is not allowed: {line.strip()[:80]}"})
                break
    return hits


def check_header(header, errors, warnings):
    info = {}
    if len(header) > MAX_HEADER:
        errors.append({"code": "header-too-long", "line": 1,
                       "message": f"header is {len(header)} chars; max {MAX_HEADER}"})
    match = HEADER_RE.match(header)
    if not match:
        errors.append({"code": "header-format", "line": 1,
                       "message": "header must look like 'type(scope)!: subject' (scope and ! optional)"})
        return info
    info = {"type": match.group("type"), "scope": match.group("scope"),
            "breaking": bool(match.group("bang")), "subject": match.group("subject")}
    if info["type"] not in TYPES:
        errors.append({"code": "unknown-type", "line": 1,
                       "message": f"type '{info['type']}' is not one of: {', '.join(TYPES)}"})
    subject = info["subject"]
    if subject.endswith("."):
        errors.append({"code": "subject-period", "line": 1, "message": "subject must not end with a period"})
    first = subject.split()[0].lower() if subject.split() else ""
    if first in PAST_TENSE:
        warnings.append({"code": "subject-mood", "line": 1,
                         "message": f"use the imperative mood ('{first}' looks past tense or third person)"})
    return info


def split_footer(lines):
    """Return (body_lines, footer_lines) where footer is the last paragraph if it is all trailers."""
    if len(lines) < 3:
        return lines[1:], []
    last_blank = max((i for i, l in enumerate(lines) if not l.strip()), default=None)
    if last_blank is None or last_blank == 0:
        return lines[1:], []
    tail = lines[last_blank + 1:]
    if tail and all(TRAILER_RE.match(l) or l.startswith(" ") for l in tail):
        return lines[1:last_blank], tail
    return lines[1:], []


def validate(text, mode, ticket_pattern=None, ticket_required=False, allow_trailers=()):
    errors, warnings, info = [], [], {}
    lines = clean(text, comment_char())
    if not lines:
        return {"valid": False, "errors": [{"code": "empty", "message": "message is empty"}], "warnings": []}

    errors.extend(find_attribution(lines))
    if mode == "attribution-only":
        return {"valid": not errors, "errors": errors, "warnings": warnings}

    if mode == "header-only" and len(lines) > 1:
        errors.append({"code": "multiple-lines", "message": "a title must be a single line"})
    info = check_header(lines[0], errors, warnings)
    if mode == "header-only":
        return {"valid": not errors, "errors": errors, "warnings": warnings, "header": info}

    if len(lines) > 1 and lines[1].strip():
        errors.append({"code": "blank-line", "line": 2, "message": "leave a blank line after the header"})

    body, footer = split_footer(lines)
    allowed = ALLOWED_TRAILERS | {t.lower() for t in allow_trailers}
    has_breaking_footer = False
    for line in footer:
        match = TRAILER_RE.match(line)
        if not match:
            continue
        token = match.group("token")
        if token.lower() in ("breaking change", "breaking-change"):
            has_breaking_footer = True
            if token not in ("BREAKING CHANGE", "BREAKING-CHANGE"):
                errors.append({"code": "breaking-case", "message": "write the footer as 'BREAKING CHANGE:' in capitals"})
        elif token.lower() not in allowed:
            errors.append({"code": "unexpected-trailer",
                           "message": f"trailer '{token}' is not allowed; only the ticket reference "
                                      "(Refs/Closes/Fixes/Resolves) and BREAKING CHANGE"})
    for number, line in enumerate(body, 2):
        if re.match(r"^BREAKING[ -]CHANGE: ", line):
            has_breaking_footer = True
        if len(line) > WRAP_WARN and "://" not in line:
            warnings.append({"code": "body-wrap", "line": number,
                             "message": f"body line is {len(line)} chars; wrap near 72"})
    if info.get("breaking") is False and has_breaking_footer:
        warnings.append({"code": "breaking-marker", "message": "consider adding '!' to the header for a breaking change"})

    if ticket_required:
        if not ticket_pattern:
            errors.append({"code": "ticket-pattern-missing",
                           "message": "ticketRequired is set but no ticketPattern is configured"})
        elif not any(re.search(ticket_pattern, l) for l in footer):
            errors.append({"code": "ticket-missing", "message": "a ticket reference footer (e.g. 'Refs: ABC-123') is required"})

    return {"valid": not errors, "errors": errors, "warnings": warnings, "header": info}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate Conventional Commits format and reject AI attribution.")
    src = parser.add_mutually_exclusive_group()
    src.add_argument("--file", help="read the message from a file")
    src.add_argument("--message", help="message text")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--header-only", action="store_true", help="validate a single-line title")
    mode.add_argument("--attribution-only", action="store_true", help="only check for AI attribution")
    parser.add_argument("--ticket-pattern", help="regex for ticket IDs")
    parser.add_argument("--ticket-required", action="store_true", help="require a ticket footer")
    parser.add_argument("--allow-trailer", action="append", default=[],
                        help="extra trailer token the user explicitly asked for (e.g. Signed-off-by)")
    args = parser.parse_args(argv)

    if args.file:
        try:
            with open(args.file, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    elif args.message is not None:
        text = args.message
    else:
        text = sys.stdin.read()

    mode = "header-only" if args.header_only else "attribution-only" if args.attribution_only else "full"
    if args.ticket_pattern:
        try:
            re.compile(args.ticket_pattern)
        except re.error as exc:
            print(f"error: invalid --ticket-pattern: {exc}", file=sys.stderr)
            return 2
    result = validate(text, mode, args.ticket_pattern, args.ticket_required, args.allow_trailer)
    print(json.dumps(result, indent=2))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
