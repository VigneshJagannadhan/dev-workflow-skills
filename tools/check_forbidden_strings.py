#!/usr/bin/env python3
"""Fail if attribution strings, long dashes, or secrets appear where they should not.

- Case-sensitive attribution strings are allowed only in ALLOWED_ATTRIBUTION files
  (the README compatibility note, the attribution test cases, and this file).
- Em and en dashes are not allowed anywhere (house style: plain hyphens).
- Secret patterns from shared/scripts/scan_secrets.py must not match any line.

Exit codes: 0 clean, 1 problems found.
"""
from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
sys.path.insert(0, os.path.join(ROOT, "shared", "scripts"))
import scan_secrets  # noqa: E402

ATTRIBUTION_STRINGS = ("Claude", "Anthropic", "Co-authored-by")
ALLOWED_ATTRIBUTION = {
    "README.md",
    "tests/fixtures/attribution-cases.txt",
    "tools/check_forbidden_strings.py",
}
DASHES = (chr(0x2014), chr(0x2013))  # em dash, en dash
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}


def iter_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = os.path.join(dirpath, name)
            yield os.path.relpath(path, ROOT).replace(os.sep, "/"), path


def main(argv=None):
    argparse.ArgumentParser(description="Check the repo for attribution strings, long dashes and secrets.").parse_args(argv)
    problems = []
    for rel, path in iter_files():
        try:
            with open(path, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(lines, 1):
            if rel not in ALLOWED_ATTRIBUTION:
                for word in ATTRIBUTION_STRINGS:
                    if word in line:
                        problems.append(f"{rel}:{number}: contains '{word}'")
            if any(d in line for d in DASHES):
                problems.append(f"{rel}:{number}: contains an em or en dash")
            for rule, severity, _ in scan_secrets.content_findings(line):
                if severity == "block":
                    problems.append(f"{rel}:{number}: possible secret ({rule})")
    for item in problems:
        print(f"FAIL {item}")
    if problems:
        return 1
    print("no forbidden strings, long dashes, or secrets found")
    return 0


if __name__ == "__main__":
    sys.exit(main())
