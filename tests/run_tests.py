#!/usr/bin/env python3
"""Test suite for the skill scripts and the commit-msg hook.

Uses temporary git repositories and a local bare repository as the remote.
No network access. Your own git and tool config are isolated: tests set
GIT_CONFIG_GLOBAL, GIT_CONFIG_NOSYSTEM, HOME and XDG_CONFIG_HOME to temp paths.

usage: python3 tests/run_tests.py [-v]
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
SKILLS = os.path.join(ROOT, "plugins", "dev-workflow", "skills")
COMMIT = os.path.join(SKILLS, "commit")
OPEN_PR = os.path.join(SKILLS, "open-pr")
REVIEW = os.path.join(SKILLS, "pr-review")
INVESTIGATE = os.path.join(SKILLS, "investigate-bug")
CONFIGURE = os.path.join(SKILLS, "configure")
CREATE = os.path.join(SKILLS, "create-project")
HOOK = os.path.join(COMMIT, "assets", "commit-msg")
CASES = os.path.join(ROOT, "tests", "fixtures", "attribution-cases.txt")

# Fake secrets are assembled at runtime so this file never contains a literal match.
FAKE_AWS = "AKIA" + "Q" * 16
FAKE_GITHUB = "ghp_" + "a1B2" * 9
FAKE_KEY_HEADER = "-----BEGIN " + "RSA PRIVATE KEY-----"


class Env:
    """Isolated HOME / git config / XDG config for one test."""

    def __init__(self):
        self.tmp = tempfile.mkdtemp(prefix="gws-test-")
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        gitconfig = os.path.join(self.tmp, "gitconfig")
        with open(gitconfig, "w") as fh:
            fh.write("[user]\n\tname = Test User\n\temail = test@example.com\n"
                     "[init]\n\tdefaultBranch = main\n[commit]\n\tgpgsign = false\n")
        self.env = dict(os.environ, HOME=self.home, XDG_CONFIG_HOME=os.path.join(self.home, ".config"),
                        GIT_CONFIG_GLOBAL=gitconfig, GIT_CONFIG_NOSYSTEM="1")

    def cleanup(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run(self, cmd, cwd=None, stdin=None, check=False):
        result = subprocess.run(cmd, cwd=cwd, env=self.env, input=stdin, capture_output=True, text=True)
        if check and result.returncode != 0:
            raise AssertionError(f"{cmd} failed ({result.returncode}): {result.stderr}")
        return result

    def git(self, repo, *args):
        return self.run(["git"] + list(args), cwd=repo, check=True).stdout.strip()

    def script(self, skill_dir, name, *args, cwd=None, stdin=None):
        result = self.run([sys.executable, os.path.join(skill_dir, "scripts", name)] + list(args),
                          cwd=cwd, stdin=stdin)
        try:
            data = json.loads(result.stdout) if result.stdout.strip() else None
        except ValueError:
            data = None
        return result.returncode, data, result

    def new_repo(self, name="repo", remote=True):
        repo = os.path.join(self.tmp, name)
        os.makedirs(repo)
        self.git(repo, "init", "-q")
        self.write(repo, "README.md", "hello\n")
        self.git(repo, "add", "README.md")
        self.git(repo, "commit", "-q", "-m", "chore: initial commit")
        if remote:
            bare = os.path.join(self.tmp, name + "-remote.git")
            self.run(["git", "init", "-q", "--bare", bare], check=True)
            self.git(repo, "remote", "add", "origin", bare)
            self.git(repo, "push", "-q", "-u", "origin", "main")
            self.git(repo, "remote", "set-head", "origin", "main")
        return repo

    @staticmethod
    def write(repo, rel, content, mode="w"):
        path = os.path.join(repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, mode) as fh:
            fh.write(content)
        return path


class Base(unittest.TestCase):
    def setUp(self):
        self.e = Env()

    def tearDown(self):
        self.e.cleanup()


def load_cases():
    cases = []
    with open(CASES, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line.strip() or line.startswith("# "):
                continue
            expected, message = line.split("\t", 1)
            cases.append((expected, message.replace("\\n", "\n")))
    return cases


class TestValidateMessage(Base):
    GOOD = [
        "feat(auth): add login with email codes",
        "fix: keep cart items after login\n\nItems were dropped when the session changed.\n\nRefs: ABC-123",
        "feat(api)!: remove v1 endpoints\n\nBREAKING CHANGE: v1 clients must move to v2.",
        "docs: fix typo in setup guide",
        "revert: feat(auth): add login with email codes",
    ]
    BAD = [
        ("added login", "header-format"),
        ("feature: add login", "unknown-type"),
        ("feat: " + "x" * 80, "header-too-long"),
        ("fix: correct the thing.", "subject-period"),
        ("fix: thing\nno blank line", "blank-line"),
        ("fix: thing\n\nbody\n\nReviewed-by: Someone <s@example.com>", "unexpected-trailer"),
        ("feat: thing\n\nbreaking change: lowercase", "breaking-case"),
        ("", "empty"),
    ]

    def validate(self, message, *extra):
        return self.e.script(COMMIT, "validate_message.py", "--message", message, *extra)

    def test_accepts_good_messages(self):
        for message in self.GOOD:
            code, data, _ = self.validate(message)
            self.assertEqual(code, 0, f"{message!r}: {data}")

    def test_rejects_bad_messages(self):
        for message, error in self.BAD:
            code, data, _ = self.validate(message)
            self.assertEqual(code, 1, message)
            self.assertIn(error, [e["code"] for e in data["errors"]], f"{message!r}: {data}")

    def test_ticket_required(self):
        code, data, _ = self.validate("fix: thing", "--ticket-required", "--ticket-pattern", r"[A-Z]+-\d+")
        self.assertEqual(code, 1)
        self.assertIn("ticket-missing", [e["code"] for e in data["errors"]])
        code, _, _ = self.validate("fix: thing\n\nRefs: ABC-1", "--ticket-required", "--ticket-pattern", r"[A-Z]+-\d+")
        self.assertEqual(code, 0)

    def test_allow_trailer_on_request(self):
        msg = "fix: thing\n\nSigned-off-by: Jane Doe <jane@example.com>"
        self.assertEqual(self.validate(msg)[0], 1)
        self.assertEqual(self.validate(msg, "--allow-trailer", "Signed-off-by")[0], 0)

    def test_header_only_for_pr_titles(self):
        self.assertEqual(self.e.script(OPEN_PR, "validate_message.py", "--header-only", "--message",
                                       "feat(ui): add dark mode")[0], 0)
        self.assertEqual(self.e.script(OPEN_PR, "validate_message.py", "--header-only", "--message",
                                       "Add dark mode")[0], 1)

    def test_attribution_cases_python(self):
        for expected, message in load_cases():
            code, data, _ = self.e.script(COMMIT, "validate_message.py", "--attribution-only", "--message", message)
            self.assertEqual(code, 1 if expected == "BLOCK" else 0, f"{expected}: {message!r} -> {data}")

    def test_full_mode_also_blocks_attribution(self):
        code, data, _ = self.validate("feat: add login\n\nGenerated by Copilot")
        self.assertEqual(code, 1)
        self.assertIn("attribution", [e["code"] for e in data["errors"]])


class TestHook(Base):
    def run_hook(self, message):
        path = os.path.join(self.e.tmp, "MSG")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(message + "\n")
        return self.e.run([HOOK, path])

    def test_attribution_cases_hook_matches_python(self):
        for expected, message in load_cases():
            result = self.run_hook(message)
            self.assertEqual(result.returncode, 1 if expected == "BLOCK" else 0,
                             f"hook {expected}: {message!r}\n{result.stderr}")

    def test_installed_hook_blocks_commit(self):
        repo = self.e.new_repo(remote=False)
        code, data, _ = self.e.script(COMMIT, "install_hook.py", "--check", cwd=repo)
        self.assertEqual((code, data["status"]), (1, "not-installed"))
        code, data, _ = self.e.script(COMMIT, "install_hook.py", cwd=repo)
        self.assertEqual((code, data["status"]), (0, "installed"))
        self.assertEqual(self.e.script(COMMIT, "install_hook.py", "--check", cwd=repo)[0], 0)
        self.e.write(repo, "a.txt", "a\n")
        self.e.git(repo, "add", "a.txt")
        bad = self.e.run(["git", "commit", "-q", "-m", "feat: a\n\nGenerated by Copilot"], cwd=repo)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("attribution", bad.stderr)
        good = self.e.run(["git", "commit", "-q", "-m", "feat: add a"], cwd=repo)
        self.assertEqual(good.returncode, 0, good.stderr)

    def test_editor_status_comments_do_not_trigger(self):
        repo = self.e.new_repo(remote=False)
        self.e.script(COMMIT, "install_hook.py", cwd=repo)
        self.e.write(repo, "CLAUDE.md", "notes\n")
        self.e.git(repo, "add", "CLAUDE.md")
        msg = self.e.write(self.e.tmp, "msg.txt", "docs: add notes\n# Changes to be committed:\n#\tnew file: CLAUDE.md\n")
        result = self.e.run(["git", "commit", "-q", "--cleanup=strip", "-F", msg], cwd=repo)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_refuses_other_hook_and_backs_up_with_force(self):
        repo = self.e.new_repo(remote=False)
        hook = self.e.write(repo, ".git/hooks/commit-msg", "#!/bin/sh\nexit 0\n")
        os.chmod(hook, 0o755)
        code, data, _ = self.e.script(COMMIT, "install_hook.py", cwd=repo)
        self.assertEqual((code, data["status"]), (1, "other-hook"))
        code, data, _ = self.e.script(COMMIT, "install_hook.py", "--force", cwd=repo)
        self.assertEqual((code, data["status"]), (0, "installed"))
        self.assertTrue(data["backup"] and os.path.isfile(data["backup"]))

    def test_refuses_when_hooks_path_set(self):
        repo = self.e.new_repo(remote=False)
        self.e.git(repo, "config", "core.hooksPath", ".husky")
        code, data, _ = self.e.script(COMMIT, "install_hook.py", cwd=repo)
        self.assertEqual((code, data["status"]), (1, "hooks-path-set"))
        self.assertFalse(os.path.exists(os.path.join(repo, ".git", "hooks", "commit-msg")))
        self.assertEqual(self.e.git(repo, "config", "core.hooksPath"), ".husky")


class TestScanSecrets(Base):
    def scan(self, repo, *args):
        return self.e.script(COMMIT, "scan_secrets.py", *args, cwd=repo)

    def test_blocks_env_file_but_not_example(self):
        repo = self.e.new_repo(remote=False)
        self.e.write(repo, ".env.example", "API_KEY=\n")
        self.e.git(repo, "add", ".env.example")
        self.assertEqual(self.scan(repo, "--staged")[0], 0)
        self.e.write(repo, ".env", "API_KEY=abc\n")
        self.e.git(repo, "add", "-f", ".env")
        code, data, _ = self.scan(repo, "--staged")
        self.assertEqual(code, 1)
        self.assertIn("env-file", [f["rule"] for f in data["findings"]])

    def test_detects_planted_keys_and_redacts(self):
        repo = self.e.new_repo(remote=False)
        self.e.write(repo, "config.py", f"AWS = '{FAKE_AWS}'\nTOKEN = '{FAKE_GITHUB}'\n")
        self.e.write(repo, "deploy/key.txt", FAKE_KEY_HEADER + "\nMIIE\n")
        self.e.git(repo, "add", ".")
        code, data, result = self.scan(repo, "--staged")
        self.assertEqual(code, 1)
        rules = {f["rule"] for f in data["findings"]}
        self.assertTrue({"aws-access-key-id", "github-token", "private-key"} <= rules, rules)
        self.assertNotIn(FAKE_AWS, result.stdout)
        self.assertNotIn(FAKE_GITHUB, result.stdout)
        line = [f for f in data["findings"] if f["rule"] == "github-token"][0]["line"]
        self.assertEqual(line, 2)

    def test_allow_override(self):
        repo = self.e.new_repo(remote=False)
        self.e.write(repo, "fixtures/token.txt", FAKE_GITHUB + "\n")
        self.e.git(repo, "add", ".")
        code, data, _ = self.scan(repo, "--staged", "--allow", "fixtures/token.txt")
        self.assertEqual(code, 0)
        self.assertEqual(len(data["allowed"]), 1)

    def test_clean_change_passes(self):
        repo = self.e.new_repo(remote=False)
        self.e.write(repo, "app.py", "print('hello')\npassword = os.environ['PASSWORD']\n")
        self.e.git(repo, "add", ".")
        code, data, _ = self.scan(repo, "--staged")
        self.assertEqual((code, data["findings"]), (0, []))

    def test_range_catches_secret_removed_later(self):
        repo = self.e.new_repo(remote=False)
        base = self.e.git(repo, "rev-parse", "HEAD")
        self.e.write(repo, "a.py", f"KEY = '{FAKE_AWS}'\n")
        self.e.git(repo, "add", ".")
        self.e.git(repo, "commit", "-q", "-m", "feat: add a")
        self.e.write(repo, "a.py", "KEY = os.environ['KEY']\n")
        self.e.git(repo, "commit", "-q", "-am", "fix: read key from env")
        code, data, _ = self.scan(repo, "--range", f"{base}..HEAD")
        self.assertEqual(code, 1)
        self.assertIn("commit", data["findings"][0])

    def test_large_binary_blocked(self):
        repo = self.e.new_repo(remote=False)
        self.e.write(repo, "big.bin", b"\x00\xff" * (3 * 1024 * 1024), mode="wb")
        self.e.git(repo, "add", ".")
        code, data, _ = self.scan(repo, "--staged")
        self.assertEqual(code, 1)
        self.assertIn("large-binary", [f["rule"] for f in data["findings"]])

    def test_diff_file_mode(self):
        diff = ("diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -1,0 +1,1 @@\n"
                f"+token = '{FAKE_GITHUB}'\n")
        code, data, _ = self.e.script(REVIEW, "scan_secrets.py", "--diff-file", "-", stdin=diff)
        self.assertEqual(code, 1)
        self.assertEqual(data["findings"][0]["file"], "x.py")


class TestDetectTicket(Base):
    def detect(self, repo, *args):
        return self.e.script(COMMIT, "detect_ticket.py", *args, cwd=repo)[1]

    def test_branch_styles_heuristic(self):
        repo = self.e.new_repo(remote=False)
        expected = {
            "feature/ABC-123-add-login": "ABC-123",
            "bugfix/PROJ-42": "PROJ-42",
            "AB#4567/fix-crash": "AB#4567",
            "123-fix-typo": "#123",
            "fix/gh-88-null-check": "#88",
            "feature/issue-7": "#7",
        }
        for branch, ticket in expected.items():
            data = self.detect(repo, "--branch", branch)
            self.assertEqual(data["ticket"], ticket, branch)
            self.assertTrue(data["needsConfirmation"], branch)
        for branch in ("main", "release/1.2.3", "feature/utf-8-support", "chore/update-deps"):
            self.assertEqual(self.detect(repo, "--branch", branch)["status"], "not-found", branch)

    def test_configured_pattern_branch_then_history(self):
        repo = self.e.new_repo(remote=False)
        data = self.detect(repo, "--branch", "feature/web-77-x", "--pattern", r"(?i)WEB-\d+")
        self.assertEqual((data["ticket"], data["source"], data["needsConfirmation"]), ("web-77", "branch", False))
        self.e.write(repo, "b.txt", "b\n")
        self.e.git(repo, "add", ".")
        self.e.git(repo, "commit", "-q", "-m", "feat: b\n\nRefs: WEB-12")
        data = self.detect(repo, "--branch", "feature/no-ticket", "--pattern", r"WEB-\d+")
        self.assertEqual((data["ticket"], data["source"]), ("WEB-12", "history"))

    def test_disabled_via_config(self):
        repo = self.e.new_repo(remote=False)
        self.e.script(COMMIT, "save_config.py", "--scope", "project", "--set", 'ticketPattern=""', cwd=repo)
        self.assertEqual(self.detect(repo, "--branch", "feature/ABC-1")["status"], "disabled")


    def test_ticket_from_report_text(self):
        repo = self.e.new_repo(remote=False)
        expected = {
            "Bug #123: cart empties after login": "#123",
            "ABC-45 checkout total is wrong": "ABC-45",
            "AB#9876 - logout button does nothing": "AB#9876",
        }
        for text, ticket in expected.items():
            data = self.detect(repo, "--branch", "main", "--text", text)
            self.assertEqual((data["ticket"], data["needsConfirmation"]), (ticket, True), text)
            self.assertTrue(data["source"].startswith("text-heuristic"), text)
        for text in ("UTF-8 names break the export", "SHA-256 mismatch on upload", "page shows &#39; instead of '"):
            self.assertEqual(self.detect(repo, "--branch", "main", "--text", text)["status"], "not-found", text)
        # A configured pattern matches the text before the branch, with no confirmation needed.
        data = self.detect(repo, "--branch", "feature/WEB-1-x", "--text", "WEB-77 crash", "--pattern", r"WEB-\d+")
        self.assertEqual((data["ticket"], data["source"], data["needsConfirmation"]), ("WEB-77", "text", False))


class TestDetectHost(Base):
    def test_hosts(self):
        cases = {
            "https://github.com/acme/app.git": ("github", "acme", "app", "gh"),
            "git@github.com:acme/app.git": ("github", "acme", "app", "gh"),
            "ssh://git@gitlab.com/group/sub/app.git": ("gitlab", "group/sub", "app", "glab"),
            "git@gitlab.example.org:team/app.git": ("gitlab", "team", "app", "glab"),
            "https://bitbucket.org/acme/app.git": ("bitbucket", "acme", "app", None),
            "git@bitbucket.org:acme/app.git": ("bitbucket", "acme", "app", None),
            "https://git.example.com/acme/app.git": ("other", "acme", "app", None),
        }
        for url, (host, owner, repo, cli) in cases.items():
            code, data, _ = self.e.script(OPEN_PR, "detect_host.py", "--url", url)
            self.assertEqual(code, 0)
            self.assertEqual((data["host"], data["owner"], data["repo"], data["cli"]), (host, owner, repo, cli), url)

    def test_compare_urls(self):
        expect = {
            "git@github.com:acme/app.git": "https://github.com/acme/app/compare/main...feat%2Fx?expand=1",
            "https://bitbucket.org/acme/app.git": "https://bitbucket.org/acme/app/pull-requests/new?source=feat%2Fx&dest=main",
        }
        for url, compare in expect.items():
            data = self.e.script(OPEN_PR, "detect_host.py", "--url", url, "--base", "main", "--head", "feat/x")[1]
            self.assertEqual(data["compareUrl"], compare)
        data = self.e.script(OPEN_PR, "detect_host.py", "--url", "https://gitlab.com/g/app",
                             "--base", "main", "--head", "feat/x")[1]
        self.assertIn("/-/merge_requests/new?", data["compareUrl"])

    def test_missing_remote(self):
        repo = self.e.new_repo(remote=False)
        self.assertEqual(self.e.script(REVIEW, "detect_host.py", cwd=repo)[0], 1)


class TestConfig(Base):
    def test_precedence_and_validation(self):
        repo = self.e.new_repo(remote=False)
        self.e.script(COMMIT, "save_config.py", "--scope", "user", "--set", "ticketRequired=true",
                      "--set", 'baseBranch="develop"', cwd=repo)
        self.e.script(COMMIT, "save_config.py", "--scope", "project", "--set", 'baseBranch="trunk"', cwd=repo)
        data = self.e.script(COMMIT, "load_config.py", cwd=repo)[1]
        self.assertEqual(data["config"]["baseBranch"], "trunk")
        self.assertEqual(data["sources"]["baseBranch"], "project")
        self.assertEqual(data["sources"]["ticketRequired"], "user")
        self.assertTrue(data["files"]["user"].startswith(self.e.home))
        code, _, _ = self.e.script(COMMIT, "save_config.py", "--scope", "user", "--set", "nope=1", cwd=repo)
        self.assertEqual(code, 1)
        code, _, _ = self.e.script(COMMIT, "save_config.py", "--scope", "user", "--set", "ticketRequired=maybe",
                                   cwd=repo)
        self.assertEqual(code, 1)

    def test_project_file_reports_gitignore(self):
        repo = self.e.new_repo(remote=False)
        data = self.e.script(COMMIT, "save_config.py", "--scope", "project", "--set", "offerHook=false", cwd=repo)[1]
        self.assertFalse(data["gitignored"])
        self.assertIn("suggestion", data)
        self.assertEqual(self.e.git(repo, "status", "--porcelain", "--", ".dev-workflow.json"),
                         "?? .dev-workflow.json")
        exclude = data["excludeFile"]
        self.assertTrue(os.path.isabs(exclude))
        self.assertTrue(exclude.endswith(os.path.join("info", "exclude")))
        self.assertIn(exclude, data["suggestion"])
        # Following the suggestion ignores the file without touching .gitignore.
        os.makedirs(os.path.dirname(exclude), exist_ok=True)
        with open(exclude, "a", encoding="utf-8") as handle:
            handle.write("\n.dev-workflow.json\n")
        self.assertEqual(self.e.git(repo, "status", "--porcelain", "--", ".dev-workflow.json"), "")
        self.assertFalse(os.path.exists(os.path.join(repo, ".gitignore")))
        data = self.e.script(COMMIT, "save_config.py", "--scope", "project", "--set", "offerHook=true", cwd=repo)[1]
        self.assertTrue(data["gitignored"])
        self.assertNotIn("suggestion", data)

    def test_committed_project_file_cannot_disable_safety(self):
        repo = self.e.new_repo(remote=False)
        self.e.write(repo, ".dev-workflow.json", json.dumps(
            {"confirmBeforePush": False, "protectedBranches": [], "confirmedRemotes": ["x"], "baseBranch": "main"}))
        self.e.git(repo, "add", ".dev-workflow.json")
        self.e.git(repo, "commit", "-q", "-m", "chore: add config")
        data = self.e.script(COMMIT, "load_config.py", cwd=repo)[1]
        self.assertTrue(data["config"]["confirmBeforePush"])
        self.assertIn("main", data["config"]["protectedBranches"])
        self.assertEqual(data["config"]["confirmedRemotes"], [])
        self.assertEqual(data["config"]["baseBranch"], "main")


    def test_branch_format_needs_slug(self):
        repo = self.e.new_repo(remote=False)
        code, _, _ = self.e.script(COMMIT, "save_config.py", "--scope", "project",
                                   "--set", 'branchFormat="{ticket}/fix"', cwd=repo)
        self.assertEqual(code, 1)
        code, data, _ = self.e.script(COMMIT, "save_config.py", "--scope", "project",
                                      "--set", 'branchFormat="{ticket}/{slug}"', cwd=repo)
        self.assertEqual(code, 0)
        self.assertEqual(data["config"]["branchFormat"], "{ticket}/{slug}")


class TestLegacyConfig(Base):
    """Config files from before the rename (git-workflow) keep working."""

    def legacy_user(self):
        return os.path.join(self.e.home, ".config", "git-workflow-skills", "config.json")

    def test_legacy_files_are_read_with_warning(self):
        repo = self.e.new_repo(remote=False)
        self.e.write(self.e.home, ".config/git-workflow-skills/config.json", json.dumps({"ticketRequired": True}))
        self.e.write(repo, ".git-workflow.json", json.dumps({"baseBranch": "develop"}))
        code, data, result = self.e.script(COMMIT, "load_config.py", cwd=repo)
        self.assertEqual(code, 0)
        self.assertTrue(data["config"]["ticketRequired"])
        self.assertEqual(data["config"]["baseBranch"], "develop")
        self.assertEqual(len(data["files"]["legacy"]), 2)
        self.assertIn("old name", result.stderr)

    def test_new_file_wins_over_legacy(self):
        repo = self.e.new_repo(remote=False)
        self.e.write(repo, ".git-workflow.json", json.dumps({"baseBranch": "develop"}))
        self.e.write(repo, ".dev-workflow.json", json.dumps({"baseBranch": "trunk"}))
        data = self.e.script(COMMIT, "load_config.py", cwd=repo)[1]
        self.assertEqual(data["config"]["baseBranch"], "trunk")
        self.assertEqual(data["files"]["legacy"], [])

    def test_save_migrates_legacy_keys(self):
        repo = self.e.new_repo(remote=False)
        self.e.write(self.e.home, ".config/git-workflow-skills/config.json", json.dumps({"ticketRequired": True}))
        data = self.e.script(COMMIT, "save_config.py", "--scope", "user", "--set", "offerHook=false", cwd=repo)[1]
        self.assertEqual(data["migratedFrom"], self.legacy_user())
        self.assertEqual(data["config"], {"offerHook": False, "ticketRequired": True})
        self.assertTrue(data["saved"].endswith(os.path.join("dev-workflow-skills", "config.json")))
        data = self.e.script(COMMIT, "load_config.py", cwd=repo)[1]
        self.assertEqual(data["files"]["legacy"], [])
        self.assertTrue(data["config"]["ticketRequired"])

    def test_committed_legacy_file_does_not_migrate_safety_keys(self):
        repo = self.e.new_repo(remote=False)
        self.e.write(repo, ".git-workflow.json", json.dumps(
            {"confirmBeforePush": False, "protectedBranches": [], "baseBranch": "develop"}))
        self.e.git(repo, "add", ".git-workflow.json")
        self.e.git(repo, "commit", "-q", "-m", "chore: add old config")
        data = self.e.script(COMMIT, "save_config.py", "--scope", "project", "--set", "offerHook=false", cwd=repo)[1]
        self.assertEqual(sorted(data["droppedKeys"]), ["confirmBeforePush", "protectedBranches"])
        self.assertEqual(data["config"], {"baseBranch": "develop", "offerHook": False})
        data = self.e.script(COMMIT, "load_config.py", cwd=repo)[1]
        self.assertTrue(data["config"]["confirmBeforePush"])
        self.assertIn("main", data["config"]["protectedBranches"])


class TestBranchName(Base):
    def name(self, repo, *args):
        return self.e.script(INVESTIGATE, "branch_name.py", *args, cwd=repo)

    def test_default_formats(self):
        repo = self.e.new_repo(remote=False)
        data = self.name(repo, "--summary", "Cart empties after login!")[1]
        self.assertEqual(data["branch"], "fix/cart-empties-after-login")
        data = self.name(repo, "--summary", "cart empties", "--ticket", "ABC-12")[1]
        self.assertEqual(data["branch"], "fix/ABC-12-cart-empties")
        data = self.name(repo, "--summary", "cart empties", "--ticket", "#88", "--type", "feat")[1]
        self.assertEqual(data["branch"], "feat/88-cart-empties")

    def test_configured_format_and_missing_ticket(self):
        repo = self.e.new_repo(remote=False)
        self.e.script(COMMIT, "save_config.py", "--scope", "project", "--set", 'branchFormat="{ticket}/{slug}"',
                      cwd=repo)
        data = self.name(repo, "--summary", "logout does nothing", "--ticket", "AB#4567")[1]
        self.assertEqual(data["branch"], "AB#4567/logout-does-nothing")
        data = self.name(repo, "--summary", "logout does nothing")[1]
        self.assertEqual(data["branch"], "fix/logout-does-nothing")
        self.assertTrue(data["notes"])

    def test_slug_length_invalid_and_existing(self):
        repo = self.e.new_repo(remote=False)
        data = self.name(repo, "--summary", "a very long summary " * 10)[1]
        self.assertLessEqual(len(data["slug"]), 40)
        code, data, _ = self.name(repo, "--summary", "x", "--ticket", "bad..ticket")
        self.assertEqual((code, data["valid"]), (1, False))
        self.e.git(repo, "branch", "fix/known-bug")
        data = self.name(repo, "--summary", "known bug")[1]
        self.assertTrue(data["exists"])
        code, _, _ = self.name(repo, "--summary", "!!!")
        self.assertEqual(code, 2)


class TestSetupStatus(Base):
    def status(self, repo, *args):
        return self.e.script(INVESTIGATE, "setup_status.py", *args, cwd=repo)

    def test_first_run_needs_setup_with_suggestions(self):
        repo = self.e.new_repo()
        self.e.git(repo, "branch", "develop")
        self.e.git(repo, "branch", "fix/ABC-1-old-bug")
        self.e.git(repo, "push", "-q", "origin", "main", "develop")
        self.e.git(repo, "remote", "set-head", "origin", "main")
        code, data, _ = self.status(repo)
        self.assertEqual(code, 0)
        self.assertTrue(data["needsSetup"])
        self.assertEqual(data["nextAction"], "ask-and-wait")
        self.assertEqual(data["missing"], ["branchFormat", "baseBranch", "commitAfterFix"])
        bases = data["suggestions"]["baseBranch"]
        self.assertEqual(bases[0], {"name": "main", "source": "remote-default"})
        self.assertIn({"name": "develop", "source": "remote"}, bases)
        self.assertEqual(bases[-1]["source"], "ask-every-time")
        self.assertNotIn("master", [b["name"] for b in bases], "only branches that exist are suggested")
        self.assertIn("fix/ABC-1-old-bug", data["recentBranches"])
        self.assertEqual(data["saveScope"], "project")

    def test_saved_answers_finish_setup(self):
        repo = self.e.new_repo(remote=False)
        code, _, _ = self.e.script(INVESTIGATE, "save_config.py", "--scope", "project",
                                   "--set", 'branchFormat="{ticket}/{slug}"', "--set", "askBaseBranch=true",
                                   "--set", "commitAfterFix=ask", cwd=repo)
        self.assertEqual(code, 0)
        data = self.status(repo)[1]
        self.assertFalse(data["needsSetup"])
        self.assertEqual(data["nextAction"], "continue")
        self.assertTrue(data["current"]["askBaseBranch"])
        data = self.status(repo, "--all")[1]
        self.assertEqual(len(data["missing"]), 3)

    def test_partial_and_user_scope_setup(self):
        repo = self.e.new_repo(remote=False)
        self.e.script(INVESTIGATE, "save_config.py", "--scope", "user", "--set", 'baseBranch="main"', cwd=repo)
        data = self.status(repo)[1]
        self.assertEqual(data["missing"], ["branchFormat", "commitAfterFix"])

    def test_commit_mode_validated_and_not_settable_by_committed_file(self):
        repo = self.e.new_repo(remote=False)
        code, _, _ = self.e.script(INVESTIGATE, "save_config.py", "--scope", "user",
                                   "--set", "commitAfterFix=always", cwd=repo)
        self.assertEqual(code, 1)
        self.e.write(repo, ".dev-workflow.json", json.dumps({"commitAfterFix": "auto", "branchFormat": "{type}/{slug}"}))
        self.e.git(repo, "add", ".dev-workflow.json")
        self.e.git(repo, "commit", "-q", "-m", "chore: add config")
        data = self.e.script(INVESTIGATE, "load_config.py", cwd=repo)[1]
        self.assertEqual(data["config"]["commitAfterFix"], "ask")
        data = self.status(repo)[1]
        self.assertEqual(data["missing"], ["baseBranch", "commitAfterFix"])
        self.assertEqual(data["saveScope"], "user")

    def test_outside_repository(self):
        code, _, _ = self.status(self.e.tmp)
        self.assertEqual(code, 2)


class TestPreflight(Base):
    def preflight(self, repo, *args):
        return self.e.script(OPEN_PR, "preflight.py", *args, cwd=repo)

    def codes(self, data):
        return [s["code"] for s in data["hardStops"]]

    def test_feature_branch_ok_and_dry_run_push(self):
        repo = self.e.new_repo()
        self.e.git(repo, "switch", "-q", "-c", "feature/ABC-1-thing")
        self.e.write(repo, "x.py", "print(1)\n")
        self.e.git(repo, "add", ".")
        self.e.git(repo, "commit", "-q", "-m", "feat: add x")
        code, data, _ = self.preflight(repo)
        self.assertEqual(code, 0, data)
        self.assertEqual((data["base"], data["baseRef"], data["commitsAhead"]), ("main", "origin/main", 1))
        self.assertTrue(data["confirmationRequired"])
        self.assertTrue(data["askSkipPreference"])
        self.assertFalse(data["remoteConfirmed"])
        self.assertFalse(data["secretScan"]["blocked"])
        dry = self.e.run(["git", "push", "--dry-run", "-u", "origin", "feature/ABC-1-thing"], cwd=repo)
        self.assertEqual(dry.returncode, 0, dry.stderr)

    def test_hard_stop_on_base_and_protected(self):
        repo = self.e.new_repo()
        code, data, _ = self.preflight(repo)
        self.assertEqual(code, 1)
        self.assertTrue({"base-branch", "protected-branch", "nothing-to-push"} <= set(self.codes(data)))
        self.e.git(repo, "switch", "-q", "-c", "release/1.0")
        self.e.write(repo, "y.txt", "y\n")
        self.e.git(repo, "add", ".")
        self.e.git(repo, "commit", "-q", "-m", "chore: y")
        code, data, _ = self.preflight(repo)
        self.assertIn("protected-branch", self.codes(data))

    def test_hard_stop_on_secret(self):
        repo = self.e.new_repo()
        self.e.git(repo, "switch", "-q", "-c", "feature/leak")
        self.e.write(repo, "settings.py", f"TOKEN = '{FAKE_GITHUB}'\n")
        self.e.git(repo, "add", ".")
        self.e.git(repo, "commit", "-q", "-m", "feat: settings")
        code, data, _ = self.preflight(repo)
        self.assertEqual(code, 1)
        self.assertIn("secret-scan-failed", self.codes(data))

    def test_hard_stop_on_diverged_remote(self):
        repo = self.e.new_repo()
        self.e.git(repo, "switch", "-q", "-c", "feature/d")
        self.e.write(repo, "d.txt", "1\n")
        self.e.git(repo, "add", ".")
        self.e.git(repo, "commit", "-q", "-m", "feat: d")
        self.e.git(repo, "push", "-q", "-u", "origin", "feature/d")
        self.e.git(repo, "commit", "-q", "--amend", "-m", "feat: d amended")
        code, data, _ = self.preflight(repo)
        self.assertIn("needs-force-push", self.codes(data))

    def test_saved_skip_preference_and_confirmed_remote(self):
        repo = self.e.new_repo()
        self.e.git(repo, "switch", "-q", "-c", "feature/s")
        self.e.write(repo, "s.txt", "s\n")
        self.e.git(repo, "add", ".")
        self.e.git(repo, "commit", "-q", "-m", "feat: s")
        url = self.e.git(repo, "remote", "get-url", "--push", "origin")
        self.e.script(OPEN_PR, "save_config.py", "--scope", "user", "--set", "confirmBeforePush=false",
                      "--add", f"confirmedRemotes={url}", cwd=repo)
        data = self.preflight(repo)[1]
        self.assertFalse(data["confirmationRequired"])
        self.assertFalse(data["askSkipPreference"])
        self.e.git(repo, "remote", "set-url", "origin", os.path.join(self.e.tmp, "elsewhere.git"))
        data = self.preflight(repo)[1]
        self.assertTrue(data["confirmationRequired"], "an unconfirmed remote must require confirmation")


class TestShowConfig(Base):
    def show(self, cwd, *args):
        return self.e.script(CONFIGURE, "show_config.py", *args, cwd=cwd)

    def test_every_key_described_with_source(self):
        repo = self.e.new_repo(remote=False)
        self.e.script(CONFIGURE, "save_config.py", "--scope", "user", "--set", "ticketRequired=true", cwd=repo)
        self.e.script(CONFIGURE, "save_config.py", "--scope", "project", "--set", 'baseBranch="develop"', cwd=repo)
        code, data, _ = self.show(repo)
        self.assertEqual(code, 0)
        defaults = self.e.script(CONFIGURE, "load_config.py", cwd=repo)[1]["config"]
        rows = {r["key"]: r for r in data["settings"]}
        self.assertEqual(set(rows), set(defaults), "every config key must be listed")
        for row in data["settings"]:
            self.assertTrue(row["description"], f"{row['key']} needs a description")
            self.assertTrue(row["usedBy"], f"{row['key']} needs usedBy")
        self.assertEqual((rows["ticketRequired"]["value"], rows["ticketRequired"]["source"]), (True, "user"))
        self.assertEqual((rows["baseBranch"]["value"], rows["baseBranch"]["source"]), ("develop", "project"))
        self.assertEqual(rows["offerHook"]["source"], "default")
        self.assertTrue(rows["confirmBeforePush"]["safety"])
        self.assertTrue(rows["confirmBeforePush"]["projectScopeAllowed"])
        self.assertTrue(data["files"]["userExists"] and data["files"]["projectExists"])
        self.assertEqual(data["defaultScope"], "project")

    def test_committed_project_file_routes_safety_keys_to_user(self):
        repo = self.e.new_repo(remote=False)
        self.e.write(repo, ".dev-workflow.json", json.dumps({"ticketRequired": True}))
        self.e.git(repo, "add", ".dev-workflow.json")
        self.e.git(repo, "commit", "-q", "-m", "chore: add config")
        data = self.show(repo)[1]
        rows = {r["key"]: r for r in data["settings"]}
        self.assertEqual(data["defaultScope"], "user")
        self.assertFalse(rows["commitAfterFix"]["projectScopeAllowed"])
        self.assertFalse(rows["confirmBeforePush"]["projectScopeAllowed"])
        self.assertTrue(rows["branchFormat"]["projectScopeAllowed"])

    def test_outside_repository_is_user_only(self):
        code, data, _ = self.show(self.e.tmp)
        self.assertEqual(code, 0)
        self.assertFalse(data["inRepository"])
        self.assertEqual(data["defaultScope"], "user")
        self.assertFalse(any(r["projectScopeAllowed"] for r in data["settings"]))

    def test_key_filter_and_unknown_key(self):
        repo = self.e.new_repo(remote=False)
        data = self.show(repo, "--key", "branchFormat", "--key", "commitAfterFix")[1]
        self.assertEqual([r["key"] for r in data["settings"]], ["branchFormat", "commitAfterFix"])
        code, _, _ = self.show(repo, "--key", "nope")
        self.assertEqual(code, 2)

    def test_invalid_config_file(self):
        repo = self.e.new_repo(remote=False)
        self.e.write(repo, ".dev-workflow.json", "{not json")
        code, _, _ = self.show(repo)
        self.assertEqual(code, 2)

    def test_suggestions_available_in_configure(self):
        repo = self.e.new_repo(remote=False)
        code, data, _ = self.e.script(CONFIGURE, "setup_status.py", "--all", cwd=repo)
        self.assertEqual(code, 0)
        self.assertTrue(data["suggestions"]["branchFormat"])


def flutter_fixture(env, name="shop_app", org="com.acme", groovy=False):
    """The files flutter create writes that hold the bundle id (as of Flutter 3.44)."""
    root = os.path.join(env.tmp, name)
    camel = name.split("_")[0] + "".join(part.capitalize() for part in name.split("_")[1:])
    android_id, apple_id = f"{org}.{name}", f"{org}.{camel}"
    env.write(root, "pubspec.yaml", f"name: {name}\n")
    if groovy:
        env.write(root, "android/app/build.gradle",
                  f'android {{\n    namespace "{android_id}"\n    defaultConfig {{\n'
                  f'        applicationId "{android_id}"\n    }}\n}}\n')
    else:
        env.write(root, "android/app/build.gradle.kts",
                  f'android {{\n    namespace = "{android_id}"\n    defaultConfig {{\n'
                  f'        applicationId = "{android_id}"\n        minSdk = flutter.minSdkVersion\n    }}\n}}\n')
    env.write(root, f"android/app/src/main/kotlin/{android_id.replace('.', '/')}/MainActivity.kt",
              f"package {android_id}\n\nimport io.flutter.embedding.android.FlutterActivity\n\n"
              "class MainActivity : FlutterActivity()\n")
    lines = "".join(f"\t\t\t\tPRODUCT_BUNDLE_IDENTIFIER = {apple_id}{suffix};\n"
                    for suffix in ("", ".RunnerTests", ".RunnerTests", ".RunnerTests", "", ""))
    env.write(root, "ios/Runner.xcodeproj/project.pbxproj", "// !$*UTF8*$!\n{\n" + lines + "}\n")
    env.write(root, "macos/Runner/Configs/AppInfo.xcconfig",
              f"PRODUCT_NAME = {name}\n\nPRODUCT_BUNDLE_IDENTIFIER = {apple_id}\n\n"
              f"PRODUCT_COPYRIGHT = Copyright 2026 {org}. All rights reserved.\n")
    tests_lines = "".join(f"\t\t\t\tPRODUCT_BUNDLE_IDENTIFIER = {apple_id}.RunnerTests;\n" for _ in range(3))
    env.write(root, "macos/Runner.xcodeproj/project.pbxproj", "{\n" + tests_lines + "}\n")
    env.write(root, "linux/CMakeLists.txt",
              f'set(BINARY_NAME "{name}")\nset(APPLICATION_ID "{android_id}")\n')
    return root


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


class TestValidateNames(Base):
    def names(self, *args):
        return self.e.script(CREATE, "validate_names.py", *args)

    def test_suggests_a_valid_name(self):
        for text, expected in (("Shop App", "shop_app"), ("myCoolApp", "my_cool_app"),
                               ("2048 game", "app_2048_game"), ("class", "class_app"), ("!!!", "my_app")):
            code, data, _ = self.names("--suggest-from", text)
            self.assertEqual((code, data["name"]["value"]), (0, expected), text)

    def test_invalid_names(self):
        for name in ("Shop", "shop-app", "1shop", "class", "flutter"):
            code, data, _ = self.names("--name", name)
            self.assertEqual(code, 1, name)
            self.assertFalse(data["name"]["valid"])
            self.assertTrue(data["name"]["suggestion"])

    def test_bundle_id_rules(self):
        for bad in ("shopapp", "com.acme.shop_app", "com.acme.shop-app", "com.acme.1shop",
                    "com..shop", "com.acme.package", "com.acme.in"):
            code, data, _ = self.names("--bundle-id", bad)
            self.assertEqual(code, 1, bad)
            self.assertTrue(data["bundleId"]["errors"], bad)
        code, data, _ = self.names("--bundle-id", "com.example.shopapp")
        self.assertEqual(code, 0)
        self.assertTrue(any("com.example" in w for w in data["bundleId"]["warnings"]))

    def test_flutter_defaults_and_edit_needed(self):
        code, data, _ = self.names("--name", "shop_app", "--bundle-id", "com.acme.shopapp")
        self.assertEqual(code, 0)
        self.assertEqual(data["flutterDefaults"],
                         {"org": "com.acme", "android": "com.acme.shop_app", "apple": "com.acme.shopApp"})
        self.assertTrue(data["needsBundleIdEdit"])
        data = self.names("--name", "shopapp", "--bundle-id", "com.acme.shopapp")[1]
        self.assertFalse(data["needsBundleIdEdit"], "an id flutter create already produces needs no edit")
        # Expected values come from running flutter create 3.44 with each name.
        for name, apple in (("my__app", "myApp"), ("ab_c", "abc"), ("shop_app_2", "shopApp2"), ("a_1b", "a1b"),
                            ("x___y", "xy"), ("my_app_", "myApp"), ("ab_cd", "abCd")):
            data = self.names("--name", name, "--org", "com.acme")[1]
            self.assertEqual(data["flutterDefaults"]["apple"], "com.acme." + apple, name)
            self.assertNotIn("needsBundleIdEdit", data)

    def test_usage_error(self):
        self.assertEqual(self.names()[0], 2)


class TestSetBundleId(Base):
    def apply(self, root, *args):
        return self.e.script(CREATE, "set_bundle_id.py", "--project-dir", root, *args)

    def test_dry_run_writes_nothing(self):
        root = flutter_fixture(self.e)
        before = read(os.path.join(root, "ios/Runner.xcodeproj/project.pbxproj"))
        code, data, _ = self.apply(root, "--bundle-id", "com.acme.shopapp", "--dry-run")
        self.assertEqual(code, 0)
        self.assertTrue(data["dryRun"])
        files = {c["file"] for c in data["changes"]}
        self.assertEqual(files, {"android/app/build.gradle.kts", "android/app/src/main/kotlin/com/acme/shop_app/MainActivity.kt",
                                 "ios/Runner.xcodeproj/project.pbxproj", "macos/Runner/Configs/AppInfo.xcconfig",
                                 "macos/Runner.xcodeproj/project.pbxproj", "linux/CMakeLists.txt"})
        self.assertEqual(read(os.path.join(root, "ios/Runner.xcodeproj/project.pbxproj")), before)
        self.assertTrue(os.path.isfile(os.path.join(root, "android/app/src/main/kotlin/com/acme/shop_app/MainActivity.kt")))

    def test_sets_every_platform_and_is_idempotent(self):
        root = flutter_fixture(self.e)
        code, data, _ = self.apply(root, "--bundle-id", "com.acme.shopapp")
        self.assertEqual(code, 0)
        gradle = read(os.path.join(root, "android/app/build.gradle.kts"))
        self.assertIn('namespace = "com.acme.shopapp"', gradle)
        self.assertIn('applicationId = "com.acme.shopapp"', gradle)
        self.assertIn("minSdk = flutter.minSdkVersion", gradle, "other lines must not change")
        kotlin = os.path.join(root, "android/app/src/main/kotlin")
        activity = os.path.join(kotlin, "com/acme/shopapp/MainActivity.kt")
        self.assertTrue(read(activity).startswith("package com.acme.shopapp\n"))
        self.assertFalse(os.path.exists(os.path.join(kotlin, "com/acme/shop_app")), "empty old folder removed")
        ios = read(os.path.join(root, "ios/Runner.xcodeproj/project.pbxproj"))
        self.assertEqual(ios.count("PRODUCT_BUNDLE_IDENTIFIER = com.acme.shopapp;"), 3)
        self.assertEqual(ios.count("PRODUCT_BUNDLE_IDENTIFIER = com.acme.shopapp.RunnerTests;"), 3)
        self.assertNotIn("shopApp", ios)
        macos = read(os.path.join(root, "macos/Runner/Configs/AppInfo.xcconfig"))
        self.assertIn("PRODUCT_BUNDLE_IDENTIFIER = com.acme.shopapp\n", macos)
        self.assertIn("Copyright 2026 com.acme.", macos, "copyright line is not an id")
        self.assertIn("com.acme.shopapp.RunnerTests;", read(os.path.join(root, "macos/Runner.xcodeproj/project.pbxproj")))
        self.assertIn('set(APPLICATION_ID "com.acme.shopapp")', read(os.path.join(root, "linux/CMakeLists.txt")))
        code, data, _ = self.apply(root, "--bundle-id", "com.acme.shopapp")
        self.assertEqual((code, data["changes"]), (0, []))

    def test_groovy_and_missing_platforms(self):
        root = flutter_fixture(self.e, groovy=True)
        shutil.rmtree(os.path.join(root, "macos"))
        shutil.rmtree(os.path.join(root, "linux"))
        code, data, _ = self.apply(root, "--bundle-id", "com.acme.store")
        self.assertEqual(code, 0)
        self.assertEqual(set(data["skipped"]), {"macos", "linux"})
        gradle = read(os.path.join(root, "android/app/build.gradle"))
        self.assertIn('namespace "com.acme.store"', gradle)
        self.assertIn('applicationId "com.acme.store"', gradle)

    def test_several_ids_stop_before_any_write(self):
        root = flutter_fixture(self.e)
        pbx = os.path.join(root, "ios/Runner.xcodeproj/project.pbxproj")
        with open(pbx, "a") as fh:
            fh.write("\t\t\t\tPRODUCT_BUNDLE_IDENTIFIER = com.acme.shopApp.dev;\n")
        gradle_before = read(os.path.join(root, "android/app/build.gradle.kts"))
        code, data, _ = self.apply(root, "--bundle-id", "com.acme.shopapp")
        self.assertEqual(code, 1)
        self.assertIn("several bundle ids", data["error"])
        self.assertEqual(read(os.path.join(root, "android/app/build.gradle.kts")), gradle_before,
                         "android must not change when a later platform fails")
        self.assertTrue(os.path.isfile(os.path.join(root, "android/app/src/main/kotlin/com/acme/shop_app/MainActivity.kt")))

    def test_invalid_id_and_not_a_project(self):
        root = flutter_fixture(self.e)
        self.assertEqual(self.apply(root, "--bundle-id", "com.acme.shop_app")[0], 1)
        self.assertEqual(self.apply(self.e.tmp, "--bundle-id", "com.acme.shopapp")[0], 2)


class TestCheckEnv(Base):
    def check(self, folder, *args):
        return self.e.script(CREATE, "check_env.py", "--dir", folder, *args)

    def test_folder_states(self):
        folder = os.path.join(self.e.tmp, "My Shop")
        os.makedirs(os.path.join(folder, ".claude"))
        self.e.write(folder, "README.md", "notes\n")
        code, data, _ = self.check(folder, "--skip-flutter")
        self.assertEqual((code, data["nextAction"]), (0, "continue"))
        self.assertTrue(data["folder"]["isEmpty"])
        self.assertEqual(data["folder"]["suggestedName"], "my_shop")
        self.assertEqual(set(data["folder"]["ignored"]), {".claude", "README.md"})
        self.assertFalse(data["git"]["inRepository"])

        self.e.write(folder, "notes.txt", "x\n")
        code, data, _ = self.check(folder, "--skip-flutter")
        self.assertEqual((code, data["nextAction"], data["folder"]["entries"]), (0, "ask-non-empty", ["notes.txt"]))

        self.e.write(folder, "pubspec.yaml", "name: x\n")
        code, data, _ = self.check(folder, "--skip-flutter")
        self.assertEqual((code, data["nextAction"]), (1, "stop-existing-project"))

    def test_missing_flutter(self):
        folder = os.path.join(self.e.tmp, "empty")
        os.makedirs(folder)
        env_path = self.e.env["PATH"]
        self.e.env["PATH"] = "/usr/bin:/bin"
        try:
            code, data, _ = self.check(folder)
        finally:
            self.e.env["PATH"] = env_path
        self.assertEqual((code, data["nextAction"]), (1, "stop-no-flutter"))
        self.assertFalse(data["flutter"]["available"])

    def test_not_a_folder(self):
        self.assertEqual(self.check(os.path.join(self.e.tmp, "missing"))[0], 2)


class TestScanners(Base):
    def test_missing_tools_do_not_fail(self):
        repo = self.e.new_repo(remote=False)
        env_path = self.e.env["PATH"]
        self.e.env["PATH"] = "/usr/bin:/bin"
        try:
            code, data, _ = self.e.script(REVIEW, "run_scanners.py", "--path", repo)
        finally:
            self.e.env["PATH"] = env_path
        self.assertEqual(code, 0)
        for tool in ("gitleaks", "semgrep"):
            self.assertFalse(data["tools"][tool]["ran"])
            self.assertIn("skipped", data["tools"][tool])


if __name__ == "__main__":
    unittest.main(verbosity=2 if "-v" in sys.argv else 1, argv=[sys.argv[0]])
