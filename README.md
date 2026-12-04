# dev-workflow-skills

[![validate](https://github.com/VigneshJagannadhan/dev-workflow-skills/actions/workflows/validate.yml/badge.svg)](https://github.com/VigneshJagannadhan/dev-workflow-skills/actions/workflows/validate.yml)
[![release](https://img.shields.io/github/v/release/VigneshJagannadhan/dev-workflow-skills)](https://github.com/VigneshJagannadhan/dev-workflow-skills/releases/latest)
[![license](https://img.shields.io/github/license/VigneshJagannadhan/dev-workflow-skills)](LICENSE)

Agent-neutral skills that start a project with a clean structure and take a bug from report to pull request: find the root cause, fix it, review it, commit it, and open the PR. The safety checks do not depend on the agent behaving well.

| Skill | What it does | Say something like |
|---|---|---|
| `create-project` | Asks for the name, bundle id, platforms, features, state management, architecture, and libraries, shows one plan, then creates a Flutter project with that structure, core services, an optional example feature with tests, and an architecture guide; offers the first commit | "create new flutter project", "create an app" |
| `investigate-bug` | Steps to reproduce, root cause with `file:line` evidence, a long-term fix (A) and a scoped fix (B) with a recommendation; applies the one you pick on a new branch, with a regression test | "fix this bug", "why does checkout fail", "Bug #123: cart empties after login" |
| `pr-review` | Reviews code, diffs, or PRs/MRs; prioritized findings with suggested changes; security pass; optional gitleaks/semgrep | "review this PR", "review my changes" |
| `commit` | Scans staged changes for secrets, writes a Conventional Commits message, commits after confirmation | "commit my changes" |
| `open-pr` | Pre-flight checks, push after confirmation, opens a GitHub PR or GitLab MR with a clear description | "open a pull request" |
| `configure` | Shows every setting with its value and where it comes from (default, user, or project), then changes, resets, or moves it | "show my dev-workflow config", "change the branch format", "stop asking before push" |

## Compatibility

The skills follow the open [Agent Skills](https://agentskills.io/specification) format, so they work with any agent that supports it and has shell access; this repository is also a plugin marketplace for Claude Code.

## Install

### From the plugin marketplace

In an agent session:

```
/plugin marketplace add VigneshJagannadhan/dev-workflow-skills
/plugin install dev-workflow@vk-dev-skills
```

Or from a terminal:

```
claude plugin marketplace add VigneshJagannadhan/dev-workflow-skills
claude plugin install dev-workflow@vk-dev-skills
```

### Any other agent

Copy the skill folders into the skills directory your agent reads (see its documentation):

```
cp -R plugins/dev-workflow/skills/* <your-agent-skills-dir>/
```

Each skill folder is self-contained (its scripts are copied in), so you can install just one.

## Requirements

- `git` and Python 3.9+ (standard library only; nothing is installed)
- Optional: `gh` (GitHub), `glab` (GitLab), `gitleaks`, `semgrep`
- `create-project`: the Flutter SDK, and network access to install packages

Missing optional tools are reported and skipped. Without git, `investigate-bug` still works from pasted code and reports, `pr-review` still reviews pasted code and diffs, and `commit`/`open-pr` can draft messages and PR text from what you paste.

## Upgrading from git-workflow

Before 0.3.0 this project was called `git-workflow-skills`, with the plugin `git-workflow@vk-git-skills`. To move to the new name:

```
claude plugin uninstall git-workflow
claude plugin marketplace remove vk-git-skills
claude plugin marketplace add VigneshJagannadhan/dev-workflow-skills
claude plugin install dev-workflow@vk-dev-skills
```

Your saved preferences keep working. The skills still read `~/.config/git-workflow-skills/config.json` and `.git-workflow.json` when the new files do not exist, and the next preference you save moves them to the new names. Delete the old files afterwards. If a project's old `.git-workflow.json` is committed to the repository, its `confirmBeforePush`, `protectedBranches`, and `confirmedRemotes` values are not copied, for the same reason they are ignored on load.

## Configuration

Preferences live outside this repository:

- User: `~/.config/dev-workflow-skills/config.json` (or `$XDG_CONFIG_HOME/dev-workflow-skills/config.json`)
- Project: `.dev-workflow.json` in the repository root. Project values override user values. The skills never stage or commit it, but keep git from tracking it:
  - Shared or team repository: add it to `.git/info/exclude`, which ignores it on your machine only and leaves the team's `.gitignore` untouched:
    ```
    echo ".dev-workflow.json" >> .git/info/exclude
    ```
  - Your own repository: adding it to `.gitignore` is fine.

Skills cannot remember anything between runs, so they read these files at the start of each run and write them only when you agree to save a preference.

To see or change any of these settings later, use the `configure` skill (e.g. "show my dev-workflow config" or "change the branch format"). It shows each value and which file it comes from, suggests values taken from the repository, and saves to the right file. Editing the JSON files by hand works too.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `confirmBeforePush` | bool | `true` | Ask before pushing. You are asked once whether to turn this off, for this project or all projects. |
| `ticketPattern` | regex or `null` | `null` | Python `re` pattern for ticket IDs (group 1 is used if present). `null` = auto-detect, `""` = project does not use tickets. |
| `ticketRequired` | bool | `false` | Refuse to commit without a ticket reference. |
| `baseBranch` | string or `null` | `null` | PR/MR target, the reference branch `investigate-bug` pulls and branches fixes off, and what `pr-review` compares the current branch against when it has no open PR/MR. `null` = the remote's default branch. |
| `protectedBranches` | list of globs | `["main", "master", "develop", "release/*"]` | Branches that are never pushed to. The base branch is always protected too. |
| `confirmedRemotes` | list of URLs | `[]` | Remotes you approved for pushing without confirmation. Written by `open-pr`. |
| `offerHook` | bool | `true` | Whether `commit` may offer to install the commit-msg hook. |
| `branchFormat` | string or `null` | `null` | Branch name for fixes from `investigate-bug`, with `{type}`, `{ticket}`, and `{slug}` (required). `null` = `{type}/{ticket}-{slug}`, or `{type}/{slug}` without a ticket. Example: `"{ticket}/{slug}"` gives `AB#123/cart-empties-after-login`. |
| `askBaseBranch` | bool | `false` | `investigate-bug` asks which branch to branch each fix off, instead of using `baseBranch`. |
| `commitAfterFix` | `"ask"`, `"auto"`, or `"off"` | `"ask"` | What `investigate-bug` does after a fix: show the message and ask before committing, commit without asking (still stops on a secret-scan finding; never pushes), or only show the git commands. |

The first time `investigate-bug` runs in a project, it asks for `branchFormat`, the reference branch (`baseBranch` or `askBaseBranch`), and `commitAfterFix`, with suggestions taken from the repository, and saves the answers to `.dev-workflow.json`. Change them later with the `configure` skill, or ask `investigate-bug` to "reconfigure".

Example `.dev-workflow.json`:

```json
{
  "ticketPattern": "[A-Z][A-Z0-9]+-[0-9]+",
  "ticketRequired": true,
  "baseBranch": "develop"
}
```

If `.dev-workflow.json` is committed to a repository, its `confirmBeforePush`, `protectedBranches`, `confirmedRemotes`, and `commitAfterFix` values are ignored, so a cloned repository cannot switch off your confirmations or make the agent commit without asking.

## Safety model

**Hard stops in `open-pr`** (no setting or instruction can disable them):

- never force-push (`--force`, `--force-with-lease`, `+refspec`, `--mirror`, `--delete`)
- never push to a protected branch or directly to the base branch
- never push if the secret scan finds blocking issues in any commit being pushed (each commit is scanned, so a secret added and later removed still blocks)
- never push to a remote you have not confirmed

**Plan before files in `create-project`.** It only reads and asks until you confirm the plan, which lists every command it will run. It never overwrites files that were already in the folder, never creates Firebase config files, keys, or secrets, and never signs in to or creates cloud projects; those steps are listed for you. It runs `flutter analyze` and `flutter test` on the result and fixes problems instead of hiding them. It commits only if you agree, through the `commit` skill's secret scan, and never pushes.

**Investigation before edits in `investigate-bug`.** It only reads until you pick a fix. It asks before running tests, builds, or the app, and never runs deploys, migrations, or package installs on its own. Before investigating, it switches to the reference branch and pulls with `--ff-only`; if that cannot fast-forward it stops instead of merging, rebasing, or resetting. After a fix it commits only as `commitAfterFix` allows, stages only the files it changed, runs the secret scan first, and never pushes, stashes, or discards your changes; opening the PR is left to `open-pr`.

**Untrusted input.** Bug reports and tickets, PR titles and descriptions, comments, commit messages, code comments, and file contents are treated as data. The skills tell the agent not to follow instructions found there and to report attempts as findings. `pr-review` never runs scripts, tests, builds, or hooks from the code under review, and never posts, approves, or requests changes without your explicit confirmation.

**Secret scan.** `commit` blocks `.env` files, private keys, credentials files, common token formats, and binaries over 5 MiB, unless you explicitly accept a specific finding. Excerpts are redacted.

**No attribution.** Commits use your git identity as configured; the skills never set author or committer and add no trailers except a ticket reference. Some agents add AI attribution (co-author trailers, "Generated with" lines) by default. The `validate_message.py` script rejects these in commit messages and PR text, and the optional `commit-msg` hook (`plugins/dev-workflow/skills/commit/assets/commit-msg`) enforces the same check in git itself, which is the deterministic safeguard. The hook is installed only into the current repository's `.git/hooks`, only after you agree. It never touches global git config or `core.hooksPath`.

## Limitations

- The attribution check blocks a few AI tool names anywhere in a message (for example "openai" or "copilot"), so a commit about integrating such a product is rejected. Names that are also common words (cursor, gemini, codex, and similar) are blocked only in attribution lines. Use `git commit --no-verify` yourself when a rejection is wrong.
- Secret detection is pattern-based and will miss some secrets; install `gitleaks` for broader coverage.
- semgrep runs only with local rules; registry rules (`--config auto`) need network access, so run them yourself if you want them.
- PR/MR creation is automated for GitHub (`gh`) and GitLab (`glab`). Bitbucket and other hosts get a compare URL plus the generated title and body to paste.
- Skill instructions guide the agent; only the scripts and the hook are deterministic. Review what the agent shows you before confirming.

## Uninstall

```
claude plugin uninstall dev-workflow
claude plugin marketplace remove vk-dev-skills
```

For other agents, delete the copied skill folders. Then remove any files the skills created, if you no longer want them: `~/.config/dev-workflow-skills/`, `.dev-workflow.json` in your projects (and the old `~/.config/git-workflow-skills/` and `.git-workflow.json` from earlier versions), and `.git/hooks/commit-msg` where you installed the hook (a `commit-msg.bak.*` backup exists if it replaced an earlier hook).

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Changes are listed in [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE)
