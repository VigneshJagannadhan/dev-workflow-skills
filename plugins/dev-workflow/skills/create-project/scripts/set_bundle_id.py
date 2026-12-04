#!/usr/bin/env python3
"""Set one bundle id on every platform of a freshly created Flutter project.

Edits only the lines that hold the id, in the platform folders that exist:
  android  app/build.gradle(.kts) namespace and applicationId; MainActivity package
           line, and moves MainActivity into the matching folder
  ios      Runner.xcodeproj/project.pbxproj PRODUCT_BUNDLE_IDENTIFIER (app and RunnerTests)
  macos    Runner/Configs/AppInfo.xcconfig and project.pbxproj (RunnerTests)
  linux    CMakeLists.txt APPLICATION_ID
Web and Windows have no bundle id. Running it again with the same id changes nothing.

Output (stdout, JSON):
  bundleId   the id applied
  changes    list of {file, from, to} (moves have "moved": true)
  skipped    platforms not present or with nothing to change
  dryRun     true when --dry-run was given (nothing written)

Exit codes: 0 ok, 1 invalid bundle id or an expected line was not found, 2 not a Flutter project or usage error.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_names  # noqa: E402  (sibling script)


class Problem(Exception):
    pass


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def write(path, text, dry_run):
    if not dry_run:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)


def rel(root, path):
    return os.path.relpath(path, root).replace(os.sep, "/")


def android(root, new_id, dry_run, changes, skipped):
    app = os.path.join(root, "android", "app")
    if not os.path.isdir(app):
        skipped.append("android")
        return
    gradle = next((p for p in (os.path.join(app, "build.gradle.kts"), os.path.join(app, "build.gradle"))
                   if os.path.isfile(p)), None)
    if not gradle:
        raise Problem("android/app has no build.gradle(.kts)")
    text = read(gradle)
    old_ids = set()
    for key in ("namespace", "applicationId"):
        # Kotlin DSL: key = "x"; Groovy: key "x" or key = 'x'
        pattern = re.compile(r'(\b%s\s*=?\s*)(["\'])([^"\']+)\2' % key)
        match = pattern.search(text)
        if not match:
            raise Problem(f"{rel(root, gradle)}: no {key} line found")
        old_ids.add(match.group(3))
        if match.group(3) != new_id:
            changes.append({"file": rel(root, gradle), "from": f"{key} {match.group(3)}", "to": f"{key} {new_id}"})
            text = text[:match.start(3)] + new_id + text[match.end(3):]
    write(gradle, text, dry_run)

    activities = []
    for lang, ext in (("kotlin", "kt"), ("java", "java")):
        activities += glob.glob(os.path.join(app, "src", "main", lang, "**", f"MainActivity.{ext}"), recursive=True)
    if not activities:
        raise Problem("android/app/src/main has no MainActivity.kt or MainActivity.java")
    if len(activities) > 1:
        raise Problem("more than one MainActivity found; set the package by hand")
    activity = activities[0]
    source = read(activity)
    match = re.search(r"^package\s+([\w.]+);?", source, re.M)
    if not match:
        raise Problem(f"{rel(root, activity)}: no package line found")
    if match.group(1) != new_id:
        changes.append({"file": rel(root, activity), "from": f"package {match.group(1)}", "to": f"package {new_id}"})
        source = source[:match.start(1)] + new_id + source[match.end(1):]
    lang_dir = activity.split(os.sep + "src" + os.sep + "main" + os.sep, 1)[1].split(os.sep, 1)[0]
    lang_root = os.path.join(app, "src", "main", lang_dir)
    target = os.path.join(lang_root, *new_id.split("."), os.path.basename(activity))
    if os.path.normpath(target) != os.path.normpath(activity):
        if os.path.exists(target):
            raise Problem(f"{rel(root, target)} already exists")
        changes.append({"file": rel(root, activity), "from": rel(root, activity), "to": rel(root, target), "moved": True})
        if not dry_run:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            write(target, source, dry_run)
            os.remove(activity)
            # Remove the old package folders if they are now empty.
            folder = os.path.dirname(activity)
            while os.path.normpath(folder) != os.path.normpath(lang_root) and not os.listdir(folder):
                os.rmdir(folder)
                folder = os.path.dirname(folder)
    else:
        write(activity, source, dry_run)


def pbxproj(root, path, new_id, dry_run, changes, app_id_required):
    """Replace PRODUCT_BUNDLE_IDENTIFIER values: <old> and <old>.RunnerTests."""
    text = read(path)
    pattern = re.compile(r"(PRODUCT_BUNDLE_IDENTIFIER = )([^;\s]+)(;)")
    values = [m.group(2) for m in pattern.finditer(text)]
    if not values:
        raise Problem(f"{rel(root, path)}: no PRODUCT_BUNDLE_IDENTIFIER found")
    app_ids = {v for v in values if not v.endswith(".RunnerTests")}
    test_ids = {v[:-len(".RunnerTests")] for v in values if v.endswith(".RunnerTests")}
    bases = app_ids | test_ids
    if len(bases) != 1:
        raise Problem(f"{rel(root, path)}: found several bundle ids ({', '.join(sorted(bases))}); "
                      "the project may have flavors, set them by hand")
    if app_id_required and not app_ids:
        raise Problem(f"{rel(root, path)}: no app PRODUCT_BUNDLE_IDENTIFIER found")
    old = bases.pop()
    if old == new_id:
        return
    text = pattern.sub(lambda m: m.group(1) + (new_id + m.group(2)[len(old):]) + m.group(3), text)
    changes.append({"file": rel(root, path), "from": old, "to": new_id})
    write(path, text, dry_run)


def ios(root, new_id, dry_run, changes, skipped):
    path = os.path.join(root, "ios", "Runner.xcodeproj", "project.pbxproj")
    if not os.path.isfile(path):
        skipped.append("ios")
        return
    pbxproj(root, path, new_id, dry_run, changes, app_id_required=True)


def macos(root, new_id, dry_run, changes, skipped):
    config = os.path.join(root, "macos", "Runner", "Configs", "AppInfo.xcconfig")
    if not os.path.isfile(config):
        skipped.append("macos")
        return
    text = read(config)
    match = re.search(r"^(PRODUCT_BUNDLE_IDENTIFIER = )(\S+)$", text, re.M)
    if not match:
        raise Problem(f"{rel(root, config)}: no PRODUCT_BUNDLE_IDENTIFIER line found")
    if match.group(2) != new_id:
        changes.append({"file": rel(root, config), "from": match.group(2), "to": new_id})
        write(config, text[:match.start(2)] + new_id + text[match.end(2):], dry_run)
    project = os.path.join(root, "macos", "Runner.xcodeproj", "project.pbxproj")
    if os.path.isfile(project):
        pbxproj(root, project, new_id, dry_run, changes, app_id_required=False)


def linux(root, new_id, dry_run, changes, skipped):
    path = os.path.join(root, "linux", "CMakeLists.txt")
    if not os.path.isfile(path):
        skipped.append("linux")
        return
    text = read(path)
    match = re.search(r'(set\(APPLICATION_ID ")([^"]+)("\))', text)
    if not match:
        raise Problem(f"{rel(root, path)}: no APPLICATION_ID line found")
    if match.group(2) != new_id:
        changes.append({"file": rel(root, path), "from": match.group(2), "to": new_id})
        write(path, text[:match.start(2)] + new_id + text[match.end(2):], dry_run)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog="example:\n  set_bundle_id.py --bundle-id com.acme.shopapp --dry-run")
    parser.add_argument("--bundle-id", required=True, help="id for every platform, e.g. com.acme.shopapp")
    parser.add_argument("--project-dir", default=".", help="Flutter project root (default: current folder)")
    parser.add_argument("--dry-run", action="store_true", help="report the changes without writing them")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.project_dir)
    if not os.path.isfile(os.path.join(root, "pubspec.yaml")):
        print(f"{root} is not a Flutter project (no pubspec.yaml)", file=sys.stderr)
        return 2
    check = validate_names.check_bundle_id(args.bundle_id)
    if not check["valid"]:
        print(json.dumps({"bundleId": args.bundle_id, "errors": check["errors"]}, indent=2))
        return 1

    changes, skipped = [], []
    try:
        # Validate every platform before writing any of them, so a failure leaves nothing half-changed.
        for dry in ((True, False) if not args.dry_run else (True,)):
            changes, skipped = [], []
            for step in (android, ios, macos, linux):
                step(root, args.bundle_id, dry, changes, skipped)
    except Problem as exc:
        print(json.dumps({"bundleId": args.bundle_id, "error": str(exc), "changes": changes}, indent=2))
        print(str(exc), file=sys.stderr)
        return 1

    print(json.dumps({"bundleId": args.bundle_id, "changes": changes, "skipped": skipped,
                      "warnings": check["warnings"], "dryRun": args.dry_run}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
