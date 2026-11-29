#!/usr/bin/env python3
"""Validate skills and plugin manifests against the Agent Skills spec and project rules.

Checks per skill (plugins/git-workflow/skills/<name>/):
  - SKILL.md frontmatter uses only spec fields: name, description, license, compatibility, metadata
  - name: 1-64 chars, a-z 0-9 and single hyphens, equals the directory, no reserved words
  - description: non-empty, at most 200 chars (project rule; spec allows 1024), no XML tags
  - compatibility at most 500 chars; metadata is a string-to-string map
  - metadata.version equals the plugin.json version and carries the release marker comment
  - body under 500 lines; linked and mentioned files exist; references one level deep
  - reference files over 100 lines start with a contents line
  - every script and asset hook is executable and answers --help with exit 0
Checks for manifests: valid JSON, required fields, plugin name equals marketplace entry name,
relative source starts with ./, has no "..", and exists.

Exit codes: 0 all checks pass, 1 problems found, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
SKILLS_DIR = os.path.join(ROOT, "plugins", "git-workflow", "skills")
PLUGIN_MANIFEST = os.path.join(ROOT, "plugins", "git-workflow", ".claude-plugin", "plugin.json")
ALLOWED_FIELDS = {"name", "description", "license", "compatibility", "metadata"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
RESERVED_IN_NAME = ("anthropic", "claude")
MAX_DESCRIPTION = 200  # project rule, stricter than the spec's 1024
MAX_BODY_LINES = 500
TOC_THRESHOLD = 100


def parse_frontmatter(text):
    """Parse the small YAML subset used in SKILL.md frontmatter (scalars plus one nested map)."""
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md must start with '---' frontmatter")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise ValueError("frontmatter is not closed with '---'")
    block, body = text[4:end], text[end + 5:]
    data, current = {}, None
    for number, line in enumerate(block.splitlines(), 2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith((" ", "\t")):
            if current is None or not isinstance(data.get(current), dict):
                raise ValueError(f"line {number}: unexpected indentation")
            key, sep, value = line.strip().partition(":")
            if not sep:
                raise ValueError(f"line {number}: expected 'key: value'")
            data[current][key.strip()] = unquote(strip_comment(value.strip(), number))
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise ValueError(f"line {number}: expected 'key: value'")
        key, value = key.strip(), strip_comment(value.strip(), number)
        if value == "":
            data[key] = {}
            current = key
        else:
            if value[0] not in "'\"" and (": " in value or " #" in value):
                raise ValueError(f"line {number}: quote values containing ': ' or ' #'")
            data[key] = unquote(value)
            current = None
    return data, body


def strip_comment(value, number):
    """Drop a trailing '# comment' after a quoted value, as in: version: "1.0.0" # marker"""
    if not value or value[0] not in "'\"":
        return value
    close = value.find(value[0], 1)
    if close == -1:
        raise ValueError(f"line {number}: unterminated quoted value")
    rest = value[close + 1:].strip()
    if rest and not rest.startswith("#"):
        raise ValueError(f"line {number}: unexpected text after quoted value")
    return value[:close + 1]


def unquote(value):
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1]
    return value


def check_skill(skill_dir, problems, plugin_version=None):
    name = os.path.basename(skill_dir)
    path = os.path.join(skill_dir, "SKILL.md")

    def problem(message):
        problems.append(f"{os.path.relpath(path, ROOT)}: {message}")

    if not os.path.isfile(path):
        problem("missing SKILL.md")
        return
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    try:
        meta, body = parse_frontmatter(text)
    except ValueError as exc:
        problem(str(exc))
        return

    extra = set(meta) - ALLOWED_FIELDS
    if extra:
        problem(f"fields not allowed: {', '.join(sorted(extra))}")
    for field in ("name", "description"):
        if not meta.get(field):
            problem(f"missing required field '{field}'")
    skill_name = meta.get("name", "")
    if skill_name:
        if len(skill_name) > 64 or not NAME_RE.match(skill_name):
            problem("name must be 1-64 chars of a-z, 0-9 and single hyphens, not starting or ending with '-'")
        if skill_name != name:
            problem(f"name '{skill_name}' must equal directory name '{name}'")
        if any(word in skill_name for word in RESERVED_IN_NAME):
            problem("name contains a reserved word")
    description = meta.get("description", "")
    if isinstance(description, str) and description:
        if len(description) > MAX_DESCRIPTION:
            problem(f"description is {len(description)} chars; project limit is {MAX_DESCRIPTION}")
        if re.search(r"<[A-Za-z/][^>]*>", description):
            problem("description must not contain XML tags")
        if re.match(r"(?i)^(i|you|we)\b", description):
            problem("description should be written in third person")
    compat = meta.get("compatibility")
    if compat is not None and (not isinstance(compat, str) or not 1 <= len(compat) <= 500):
        problem("compatibility must be 1-500 characters")
    metadata = meta.get("metadata")
    if metadata is not None and not (isinstance(metadata, dict) and all(isinstance(v, str) for v in metadata.values())):
        problem("metadata must be a map of string keys to string values")
    elif isinstance(metadata, dict) and "version" in metadata:
        # Releases bump plugin.json and every SKILL.md together; catch drift here.
        if plugin_version and metadata["version"] != plugin_version:
            problem(f"metadata.version {metadata['version']} differs from plugin.json version {plugin_version}")
        if not re.search(r"(?m)^\s+version:.*x-release-please-version", text.split("\n---\n", 1)[0]):
            problem("metadata.version line needs a '# x-release-please-version' comment so releases update it")

    body_lines = body.count("\n") + 1
    if body_lines >= MAX_BODY_LINES:
        problem(f"body has {body_lines} lines; keep it under {MAX_BODY_LINES}")

    mentioned = set(re.findall(r"\]\(((?:references|scripts|assets)/[^)\s#]+)\)", body))
    mentioned |= set(re.findall(r"(?<![\w/.])((?:references|scripts|assets)/[A-Za-z0-9_.-]+)", body))
    for rel in sorted(mentioned):
        if not os.path.exists(os.path.join(skill_dir, rel)):
            problem(f"references missing file '{rel}'")

    refs_dir = os.path.join(skill_dir, "references")
    if os.path.isdir(refs_dir):
        for entry in sorted(os.listdir(refs_dir)):
            full = os.path.join(refs_dir, entry)
            if os.path.isdir(full):
                problem(f"references/{entry} is a directory; keep references one level deep")
                continue
            with open(full, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            if len(lines) > TOC_THRESHOLD and not any(l.lower().startswith(("contents", "## contents")) for l in lines[:10]):
                problem(f"references/{entry} has {len(lines)} lines; add a contents line at the top")

    executables = []
    scripts_dir = os.path.join(skill_dir, "scripts")
    if os.path.isdir(scripts_dir):
        executables += [os.path.join(scripts_dir, f) for f in sorted(os.listdir(scripts_dir))
                        if not f.startswith(".") and f != "__pycache__"]
    hook = os.path.join(skill_dir, "assets", "commit-msg")
    if os.path.isfile(hook):
        executables.append(hook)
    for script in executables:
        rel = os.path.relpath(script, ROOT)
        if not os.access(script, os.X_OK):
            problems.append(f"{rel}: not executable")
            continue
        result = subprocess.run([script, "--help"], capture_output=True, text=True, check=False)
        if result.returncode != 0 or not result.stdout.strip():
            problems.append(f"{rel}: '--help' must print usage and exit 0 (got {result.returncode})")


def load_json(path, problems):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        problems.append(f"{os.path.relpath(path, ROOT)}: {exc}")
        return None


def check_manifests(problems):
    market_path = os.path.join(ROOT, ".claude-plugin", "marketplace.json")
    market = load_json(market_path, problems)
    if not isinstance(market, dict):
        return
    for field in ("name", "owner", "plugins"):
        if field not in market:
            problems.append(f"marketplace.json: missing '{field}'")
    if not isinstance(market.get("owner"), dict) or not market["owner"].get("name"):
        problems.append("marketplace.json: owner.name is required")
    for entry in market.get("plugins", []):
        source = entry.get("source")
        if not isinstance(source, str) or not source.startswith("./") or ".." in source:
            problems.append(f"marketplace.json: plugin '{entry.get('name')}' needs a relative source starting with ./")
            continue
        plugin_dir = os.path.normpath(os.path.join(ROOT, source))
        manifest = load_json(os.path.join(plugin_dir, ".claude-plugin", "plugin.json"), problems)
        if not isinstance(manifest, dict):
            continue
        if manifest.get("name") != entry.get("name"):
            problems.append(f"plugin name '{manifest.get('name')}' differs from marketplace entry '{entry.get('name')}'")
        if "version" in entry and "version" in manifest:
            problems.append("set version in plugin.json only (plugin.json wins over the marketplace entry)")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate skills and plugin manifests.")
    parser.parse_args(argv)
    problems = []
    plugin = load_json(PLUGIN_MANIFEST, problems)
    plugin_version = plugin.get("version") if isinstance(plugin, dict) else None
    for entry in sorted(os.listdir(SKILLS_DIR)):
        full = os.path.join(SKILLS_DIR, entry)
        if os.path.isdir(full):
            check_skill(full, problems, plugin_version)
    check_manifests(problems)
    for item in problems:
        print(f"FAIL {item}")
    if problems:
        return 1
    print("all skill and manifest checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
