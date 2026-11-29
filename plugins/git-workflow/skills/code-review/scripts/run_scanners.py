#!/usr/bin/env python3
"""Run gitleaks and semgrep locally, if installed, and merge their findings.

Never fails because a tool is missing: each tool reports available/ran/skipped.
No network: semgrep runs only with a local rules file (registry configs such
as "auto" or "p/..." download rules and are refused), with metrics and
version checks off.

Note: config files inside the scanned directory (.gitleaks.toml, .semgrep.yml)
come from the code under review and could hide findings; results are advisory.

  run_scanners.py --path .
  run_scanners.py --path src --semgrep-config ~/rules/semgrep.yml

Exit codes: 0 completed (findings or not), 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

# Large repositories can take a few minutes to scan; 5 minutes per tool keeps a
# review responsive while covering typical projects.
TOOL_TIMEOUT_SECONDS = 300
LOCAL_SEMGREP_CONFIGS = (".semgrep.yml", ".semgrep.yaml", ".semgrep")


def run(cmd, cwd=None):
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=TOOL_TIMEOUT_SECONDS, check=False)
    except subprocess.TimeoutExpired:
        return None


def run_gitleaks(path):
    info = {"available": bool(shutil.which("gitleaks")), "ran": False}
    if not info["available"]:
        info["skipped"] = "gitleaks is not installed"
        return info, []
    with tempfile.TemporaryDirectory() as tmp:
        report = os.path.join(tmp, "gitleaks.json")
        common = ["--report-format", "json", "--report-path", report, "--redact", "--no-banner", "--exit-code", "0"]
        attempts = [["gitleaks", "dir", path] + common,  # gitleaks 8.19+
                    ["gitleaks", "detect", "--no-git", "--source", path] + common]  # older 8.x
        result = None
        for cmd in attempts:
            result = run(cmd)
            if result is not None and result.returncode == 0 and os.path.isfile(report):
                break
        if result is None:
            info["error"] = f"timed out after {TOOL_TIMEOUT_SECONDS}s"
            return info, []
        if not os.path.isfile(report):
            info["error"] = (result.stderr or result.stdout).strip()[:500]
            return info, []
        info["ran"] = True
        try:
            with open(report, encoding="utf-8") as fh:
                raw = json.load(fh) or []
        except ValueError as exc:
            info["error"] = f"could not parse report: {exc}"
            return info, []
    findings = [{"tool": "gitleaks", "file": item.get("File"), "line": item.get("StartLine"),
                 "rule": item.get("RuleID"), "message": item.get("Description"), "severity": "high"}
                for item in raw]
    return info, findings


def run_semgrep(path, config):
    info = {"available": bool(shutil.which("semgrep")), "ran": False}
    if not info["available"]:
        info["skipped"] = "semgrep is not installed"
        return info, []
    if config is None:
        for name in LOCAL_SEMGREP_CONFIGS:
            candidate = os.path.join(path, name)
            if os.path.exists(candidate):
                config = candidate
                break
    if config is None:
        info["skipped"] = ("no local semgrep rules found; registry rules (e.g. --config auto) need network "
                           "access, so the user should run that themselves if they accept it")
        return info, []
    if not os.path.exists(config):
        info["skipped"] = f"semgrep config '{config}' is not a local file or directory"
        return info, []
    result = run(["semgrep", "scan", "--config", config, "--json", "--metrics", "off",
                  "--disable-version-check", "--quiet", path])
    if result is None:
        info["error"] = f"timed out after {TOOL_TIMEOUT_SECONDS}s"
        return info, []
    try:
        data = json.loads(result.stdout or "{}")
    except ValueError:
        info["error"] = (result.stderr or "no JSON output").strip()[:500]
        return info, []
    info["ran"] = True
    info["config"] = config
    findings = [{"tool": "semgrep", "file": r.get("path"), "line": (r.get("start") or {}).get("line"),
                 "rule": r.get("check_id"), "message": (r.get("extra") or {}).get("message"),
                 "severity": str((r.get("extra") or {}).get("severity", "")).lower() or None}
                for r in data.get("results", [])]
    return info, findings


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run gitleaks and semgrep if installed; merge findings as JSON.")
    parser.add_argument("--path", default=".", help="directory to scan (default: current directory)")
    parser.add_argument("--semgrep-config", help="local semgrep rules file or directory")
    args = parser.parse_args(argv)

    if not os.path.isdir(args.path):
        print(f"error: {args.path} is not a directory", file=sys.stderr)
        return 2
    gl_info, gl = run_gitleaks(args.path)
    sg_info, sg = run_semgrep(args.path, args.semgrep_config)
    result = {"path": os.path.abspath(args.path), "tools": {"gitleaks": gl_info, "semgrep": sg_info},
              "findings": gl + sg}
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
