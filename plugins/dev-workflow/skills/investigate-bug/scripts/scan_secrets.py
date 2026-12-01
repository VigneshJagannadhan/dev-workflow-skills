#!/usr/bin/env python3
"""Scan staged changes, a commit range, or a diff file for secrets and sensitive files.

Modes (pick one; --staged is the default):
  --staged              staged changes (what the next commit will contain)
  --range BASE..HEAD    every commit in the range, one by one, so a secret added
                        and later removed is still caught (it would still be pushed)
  --diff-file PATH      a unified diff saved to a file ("-" reads stdin)

Findings with severity "block" make the scan fail. Excerpts are redacted; the
full secret is never printed. Use --allow PATH only after the user confirms a
finding in that file is a false positive or intended.

Exit codes: 0 no blocking findings, 1 blocking findings, 2 usage or environment error.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys

# 5 MiB: large enough for typical icons and fixtures, small enough to catch
# accidental build outputs, archives, and media committed by mistake.
DEFAULT_MAX_BINARY_BYTES = 5 * 1024 * 1024

ENV_ALLOWED_SUFFIXES = (".example", ".sample", ".template", ".dist", ".defaults")

# (rule, glob on basename, severity)
SENSITIVE_NAMES = [
    ("private-key-file", "id_rsa", "block"),
    ("private-key-file", "id_dsa", "block"),
    ("private-key-file", "id_ecdsa", "block"),
    ("private-key-file", "id_ed25519", "block"),
    ("key-or-cert-file", "*.pem", "block"),
    ("key-or-cert-file", "*.key", "block"),
    ("key-or-cert-file", "*.p12", "block"),
    ("key-or-cert-file", "*.pfx", "block"),
    ("key-or-cert-file", "*.ppk", "block"),
    ("keystore-file", "*.jks", "block"),
    ("keystore-file", "*.keystore", "block"),
    ("password-database", "*.kdbx", "block"),
    ("credentials-file", "credentials", "block"),
    ("credentials-file", "credentials.json", "block"),
    ("credentials-file", "*-credentials.json", "block"),
    ("credentials-file", "client_secret*.json", "block"),
    ("credentials-file", "service-account*.json", "block"),
    ("credentials-file", "secrets.json", "block"),
    ("credentials-file", "secrets.yml", "block"),
    ("credentials-file", "secrets.yaml", "block"),
    ("credentials-file", ".netrc", "block"),
    ("credentials-file", "_netrc", "block"),
    ("credentials-file", ".pgpass", "block"),
    ("credentials-file", ".htpasswd", "block"),
    ("terraform-state", "*.tfstate", "block"),
    ("terraform-state", "*.tfstate.backup", "block"),
    ("package-registry-config", ".pypirc", "warn"),
    ("terraform-vars", "*.tfvars", "warn"),
]

CONTENT_RULES = [
    ("private-key", "block", r"-----BEGIN ((RSA|DSA|EC|OPENSSH|PGP|ENCRYPTED) )?PRIVATE KEY( BLOCK)?-----"),
    ("aws-access-key-id", "block", r"(?<![A-Z0-9])(AKIA|ASIA)[0-9A-Z]{16}(?![A-Z0-9])"),
    ("aws-secret-access-key", "block", r"(?i)aws_secret_access_key\s*[:=]\s*['\"]?[A-Za-z0-9/+=]{40}"),
    ("github-token", "block", r"(?<![A-Za-z0-9_])(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}(?![A-Za-z0-9])"),
    ("github-fine-grained-token", "block", r"(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{22,}"),
    ("gitlab-token", "block", r"(?<![A-Za-z0-9_])glpat-[A-Za-z0-9_-]{20,}"),
    ("slack-token", "block", r"(?<![A-Za-z0-9])xox[abposr]-[A-Za-z0-9-]{10,}"),
    ("slack-webhook", "block", r"https://hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]+"),
    ("stripe-live-key", "block", r"(?<![A-Za-z0-9])(sk|rk)_live_[A-Za-z0-9]{20,}"),
    ("google-api-key", "block", r"(?<![A-Za-z0-9])AIza[0-9A-Za-z_-]{35}"),
    ("llm-provider-api-key", "block", r"(?<![A-Za-z0-9])sk-(proj-|ant-[a-z0-9]+-)?[A-Za-z0-9_-]{32,}"),
    ("npm-token", "block", r"(?<![A-Za-z0-9])npm_[A-Za-z0-9]{36}(?![A-Za-z0-9])"),
    ("npmrc-auth-token", "block", r"_authToken\s*=\s*(?!\$\{)[^\s]{8,}"),
    ("sendgrid-key", "block", r"(?<![A-Za-z0-9])SG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}"),
    ("jwt", "warn", r"(?<![A-Za-z0-9])eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ("url-with-password", "warn", r"[a-z][a-z0-9+.-]*://[^\s:/@]+:([^\s@/]{3,})@"),
    (
        "hardcoded-credential",
        "warn",
        r"(?i)(password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)"
        r"['\"]?\s*[:=]\s*['\"]([^'\"\s]{8,})['\"]",
    ),
]

PLACEHOLDER_HINTS = (
    "${", "{{", "<", "xxx", "changeme", "example", "dummy", "placeholder", "your_", "your-",
    "process.env", "os.environ", "getenv", "redacted", "password", "secret", "fake",
)

COMPILED = [(rule, sev, re.compile(rx)) for rule, sev, rx in CONTENT_RULES]


def run_git(args, cwd="."):
    try:
        out = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, errors="replace", check=False)
    except FileNotFoundError:
        raise RuntimeError("git is not installed")
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or f"git {' '.join(args)} failed")
    return out.stdout


def redact(value):
    value = value.strip()
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}...({len(value)} chars)"


def unquote_path(path):
    path = path.strip()
    if len(path) >= 2 and path.startswith('"') and path.endswith('"'):
        path = path[1:-1].encode("utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8", "replace")
    return path


def name_findings(path):
    base = os.path.basename(path)
    found = []
    lower = base.lower()
    if lower == ".env" or (lower.startswith(".env.") and not lower.endswith(ENV_ALLOWED_SUFFIXES)):
        found.append(("env-file", "block"))
    for rule, pattern, severity in SENSITIVE_NAMES:
        if fnmatch.fnmatch(lower, pattern):
            found.append((rule, severity))
            break
    return found


def looks_like_placeholder(secret):
    lowered = secret.lower()
    return any(hint in lowered for hint in PLACEHOLDER_HINTS)


def content_findings(line):
    found = []
    for rule, severity, rx in COMPILED:
        match = rx.search(line)
        if not match:
            continue
        secret = match.group(match.lastindex) if rule in ("hardcoded-credential", "url-with-password") else match.group(0)
        if severity == "warn" and looks_like_placeholder(secret):
            continue
        found.append((rule, severity, redact(secret)))
    return found


class Scanner:
    def __init__(self, mode, repo, max_binary):
        self.mode = mode
        self.repo = repo
        self.max_binary = max_binary
        self.findings = []
        self.files = set()
        self.added_lines = 0

    def add(self, path, rule, severity, line=None, excerpt=None, commit=None):
        item = {"file": path, "rule": rule, "severity": severity}
        if line is not None:
            item["line"] = line
        if excerpt:
            item["excerpt"] = excerpt
        if commit:
            item["commit"] = commit[:12]
        if item not in self.findings:
            self.findings.append(item)

    def blob_size(self, path, commit):
        if self.mode == "diff-file":
            return None
        spec = f"{commit}:{path}" if commit else f":{path}"
        try:
            return int(run_git(["cat-file", "-s", spec], self.repo).strip())
        except (RuntimeError, ValueError):
            return None

    def check_binary(self, path, commit):
        size = self.blob_size(path, commit)
        if size is None:
            self.add(path, "binary-file-size-unknown", "warn", commit=commit)
        elif size > self.max_binary:
            self.add(path, "large-binary", "block", excerpt=f"{size} bytes", commit=commit)

    def parse(self, diff_text):
        commit = None
        path = None
        deleted = False
        new_line = 0
        for raw in diff_text.splitlines():
            if raw.startswith("commit:"):
                commit = raw[len("commit:"):].strip()
                continue
            if raw.startswith("diff --git "):
                path, deleted, new_line = None, False, 0
                match = re.match(r'^diff --git (?:"?a/)(.+?)"? (?:"?b/)(.+?)"?$', raw)
                if match:
                    path = unquote_path(match.group(2))
                continue
            if raw.startswith("deleted file mode"):
                deleted = True
                continue
            if raw.startswith("+++ "):
                target = raw[4:]
                if target.strip() == "/dev/null":
                    deleted = True
                else:
                    target = unquote_path(target)
                    path = target[2:] if target.startswith("b/") else target
                if path and not deleted:
                    self.files.add(path)
                    for rule, severity in name_findings(path):
                        self.add(path, rule, severity, commit=commit)
                continue
            if raw.startswith("Binary files ") or raw.startswith("GIT binary patch"):
                if path and not deleted and not raw.endswith("and /dev/null differ"):
                    self.files.add(path)
                    for rule, severity in name_findings(path):
                        self.add(path, rule, severity, commit=commit)
                    self.check_binary(path, commit)
                continue
            if raw.startswith("@@"):
                match = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", raw)
                new_line = int(match.group(1)) if match else 0
                continue
            if raw.startswith("+") and not raw.startswith("+++") and path and not deleted:
                self.added_lines += 1
                for rule, severity, excerpt in content_findings(raw[1:]):
                    self.add(path, rule, severity, line=new_line, excerpt=excerpt, commit=commit)
                new_line += 1
            elif raw.startswith(" "):
                new_line += 1


DIFF_FLAGS = ["--no-color", "--no-ext-diff", "--no-textconv", "-U0", "-M"]


def collect(args):
    if args.diff_file:
        if args.diff_file == "-":
            return sys.stdin.read()
        with open(args.diff_file, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    if args.range:
        if ".." not in args.range:
            raise ValueError("--range must look like BASE..HEAD")
        return run_git(["-c", "core.quotePath=false", "log", "-p", "--format=commit:%H", "--reverse"]
                       + DIFF_FLAGS + [args.range], args.repo)
    return run_git(["-c", "core.quotePath=false", "diff", "--staged"] + DIFF_FLAGS, args.repo)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Scan changes for secrets, sensitive files and large binaries.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--staged", action="store_true", help="scan staged changes (default)")
    mode.add_argument("--range", metavar="BASE..HEAD", help="scan every commit in a range")
    mode.add_argument("--diff-file", metavar="PATH", help='scan a unified diff file ("-" for stdin)')
    parser.add_argument("--allow", action="append", default=[], metavar="PATH",
                        help="treat findings in this file as accepted (only after the user confirms)")
    parser.add_argument("--max-binary-bytes", type=int, default=DEFAULT_MAX_BINARY_BYTES,
                        help=f"block binaries larger than this (default {DEFAULT_MAX_BINARY_BYTES})")
    parser.add_argument("--repo", default=".", help="path inside the repository")
    args = parser.parse_args(argv)

    mode_name = "diff-file" if args.diff_file else ("range" if args.range else "staged")
    try:
        text = collect(args)
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    scanner = Scanner(mode_name, args.repo, args.max_binary_bytes)
    scanner.parse(text)

    allowed_paths = {os.path.normpath(p) for p in args.allow}
    active, allowed = [], []
    for item in scanner.findings:
        (allowed if os.path.normpath(item["file"]) in allowed_paths else active).append(item)
    blocked = any(item["severity"] == "block" for item in active)

    result = {
        "mode": mode_name,
        "scanned": {"files": len(scanner.files), "addedLines": scanner.added_lines},
        "blocked": blocked,
        "findings": active,
        "allowed": allowed,
    }
    print(json.dumps(result, indent=2))
    if blocked:
        print("blocked: sensitive content found; see findings", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
