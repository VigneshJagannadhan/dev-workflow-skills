#!/usr/bin/env python3
"""Validate a Flutter project name and bundle id, suggest fixes, and show what flutter create derives.

flutter create --org <org> --project-name <name> gives different ids per platform:
  Android, Linux:  <org>.<name>             e.g. com.acme.shop_app
  iOS, macOS:      <org>.<camelCaseName>    e.g. com.acme.shopApp
This script reports those defaults and whether set_bundle_id.py is needed to make
every platform use the requested bundle id.

Output (stdout, JSON):
  name            {value, valid, errors, suggestion}            (with --name or --suggest-from)
  bundleId        {value, valid, errors, warnings, org}          (with --bundle-id)
  flutterDefaults {org, android, apple}                          (with --name and --bundle-id or --org)
  needsBundleIdEdit  true when the flutter create defaults differ from --bundle-id

Exit codes: 0 everything given is valid, 1 something is invalid, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

# Dart reserved words, built-in identifiers, and contextual keywords. flutter create
# rejects reserved words; avoiding the rest keeps imports and generated code clean.
DART_KEYWORDS = {
    "abstract", "as", "assert", "async", "await", "base", "break", "case", "catch", "class",
    "const", "continue", "covariant", "default", "deferred", "do", "dynamic", "else", "enum",
    "export", "extends", "extension", "external", "factory", "false", "final", "finally", "for",
    "function", "get", "hide", "if", "implements", "import", "in", "interface", "is", "late",
    "library", "mixin", "new", "null", "of", "on", "operator", "part", "required", "rethrow",
    "return", "sealed", "set", "show", "static", "super", "switch", "sync", "this", "throw",
    "true", "try", "type", "typedef", "var", "void", "when", "while", "with", "yield",
}
# Names that clash with the SDK or common dependencies (a package cannot depend on itself).
# Not exhaustive: flutter create is the final check.
CLASHING_PACKAGES = {
    "flutter", "flutter_test", "flutter_driver", "flutter_localizations", "flutter_web_plugins",
    "integration_test", "test", "sky_engine", "args", "async", "collection", "http", "io",
    "material", "meta", "path", "characters", "vector_math", "dio", "provider", "bloc",
    "flutter_bloc", "riverpod", "flutter_riverpod", "get", "go_router", "intl",
}
# Java and Kotlin hard keywords break the generated MainActivity package line.
JVM_KEYWORDS = {
    "abstract", "as", "assert", "boolean", "break", "byte", "case", "catch", "char", "class",
    "const", "continue", "default", "do", "double", "else", "enum", "extends", "false", "final",
    "finally", "float", "for", "fun", "goto", "if", "implements", "import", "in", "instanceof",
    "int", "interface", "is", "long", "native", "new", "null", "object", "package", "private",
    "protected", "public", "return", "short", "static", "strictfp", "super", "switch",
    "synchronized", "this", "throw", "throws", "transient", "true", "try", "typealias", "typeof",
    "val", "var", "void", "volatile", "when", "while",
}
NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
SEGMENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]*$")
PLACEHOLDER_ORGS = ("com.example", "org.example", "com.test", "com.mycompany", "com.company")


def suggest_name(text):
    """Turn free text or a folder name into a valid Dart package name."""
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text.strip())
    name = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    name = re.sub(r"_+", "_", name)
    if not name:
        return "my_app"
    if not name[0].isalpha():
        name = "app_" + name
    if name in DART_KEYWORDS or name in CLASHING_PACKAGES:
        name += "_app"
    return name


def check_name(name):
    errors = []
    if not NAME_RE.match(name):
        errors.append("use lowercase letters, digits and underscores, starting with a letter")
    if name in DART_KEYWORDS:
        errors.append(f"'{name}' is a Dart keyword")
    if name in CLASHING_PACKAGES:
        errors.append(f"'{name}' clashes with an SDK or common package name")
    if len(name) > 64:
        errors.append("keep it under 64 characters")
    return {"value": name, "valid": not errors, "errors": errors,
            "suggestion": None if not errors else suggest_name(name)}


def camel_case(name):
    """Port of flutter_tools camelCase() plus the disallowed-character strip used for Apple ids.

    Checked against flutter create 3.44: my__app -> myApp, ab_c -> abc, shop_app_2 -> shopApp2.
    """
    index = name.find("_")
    while index != -1 and index < len(name) - 2:
        name = name[:index] + name[index + 1:index + 2].upper() + name[index + 2:]
        index = name.find("_", index)
    return re.sub(r"[^A-Za-z0-9.\-]+", "", name)


def check_bundle_id(bundle_id):
    """A bundle id valid on every platform: letters and digits per segment, at least two segments."""
    errors, warnings = [], []
    segments = bundle_id.split(".")
    if len(segments) < 2:
        errors.append("use reverse-domain form with at least two parts, e.g. com.acme.shopapp")
    for seg in segments:
        if not seg:
            errors.append("empty part (two dots in a row, or a leading or trailing dot)")
        elif "_" in seg:
            errors.append(f"'{seg}': underscores are not allowed in iOS and macOS bundle ids")
        elif "-" in seg:
            errors.append(f"'{seg}': hyphens are not allowed in Android application ids")
        elif not SEGMENT_RE.match(seg):
            errors.append(f"'{seg}': each part must start with a letter and contain only letters and digits")
        elif seg.lower() in JVM_KEYWORDS:
            errors.append(f"'{seg}' is a Java or Kotlin keyword and breaks the Android package")
    if len(bundle_id) > 155:
        errors.append("keep it under 155 characters")
    lowered = bundle_id.lower()
    if any(lowered == org or lowered.startswith(org + ".") for org in PLACEHOLDER_ORGS):
        warnings.append("placeholder organization: Google Play rejects com.example ids and stores expect a domain you control")
    if bundle_id != lowered:
        warnings.append("uppercase letters: allowed, but lowercase ids avoid case-sensitivity mistakes")
    org = ".".join(segments[:-1]) if len(segments) >= 2 else None
    return {"value": bundle_id, "valid": not errors, "errors": errors, "warnings": warnings, "org": org}


def flutter_defaults(org, name):
    return {"org": org, "android": f"{org}.{name}", "apple": f"{org}.{camel_case(name)}"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog="examples:\n"
                                            "  validate_names.py --suggest-from 'Shop App'\n"
                                            "  validate_names.py --name shop_app --bundle-id com.acme.shopapp\n"
                                            "  validate_names.py --name shop_app --org com.acme")
    parser.add_argument("--name", help="Dart package name for the project, e.g. shop_app")
    parser.add_argument("--suggest-from", metavar="TEXT", help="folder name or app title to derive a project name from")
    parser.add_argument("--bundle-id", help="bundle id to use on every platform, e.g. com.acme.shopapp")
    parser.add_argument("--org", help="organization prefix for flutter create, e.g. com.acme")
    args = parser.parse_args(argv)
    if not (args.name or args.suggest_from or args.bundle_id or args.org):
        parser.error("give at least one of --name, --suggest-from, --bundle-id, --org")

    out, valid = {}, True
    name = args.name
    if args.suggest_from and not name:
        name = suggest_name(args.suggest_from)
    if name:
        out["name"] = check_name(name)
        valid &= out["name"]["valid"]

    org = args.org
    if args.bundle_id:
        out["bundleId"] = check_bundle_id(args.bundle_id)
        valid &= out["bundleId"]["valid"]
        org = org or out["bundleId"]["org"]
    elif args.org:
        org_check = check_bundle_id(args.org + ".app")
        if not org_check["valid"]:
            out["org"] = {"value": args.org, "valid": False, "errors": org_check["errors"]}
            valid = False

    if name and org and out.get("name", {}).get("valid"):
        out["flutterDefaults"] = flutter_defaults(org, name)
        if args.bundle_id:
            d = out["flutterDefaults"]
            out["needsBundleIdEdit"] = not (d["android"] == args.bundle_id == d["apple"])

    print(json.dumps(out, indent=2))
    return 0 if valid else 1


if __name__ == "__main__":
    sys.exit(main())
