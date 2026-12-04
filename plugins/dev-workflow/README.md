# dev-workflow

Agent-neutral skills that start a project with a clean structure and take a bug from report to pull request:

- `create-project`: asks for the project name, bundle id, platforms, features (push notifications, deep links, real-time updates, offline mode, and more), state management, architecture, and API client, shows one plan, then creates a Flutter project with that folder structure, core services, an optional example feature with tests, and `docs/ARCHITECTURE.md`. Only Flutter is supported for now.
- `investigate-bug`: turns a bug report into steps to reproduce, a root cause with evidence, a long-term fix (A) and a scoped fix (B) with a recommendation, then applies the fix you pick with a regression test on a new branch cut from the freshly pulled reference branch, and commits it if you allow. Its first run in a project asks for your branch name format, reference branch, and commit preference.
- `pr-review`: reviews code, diffs, and pull/merge requests with prioritized findings, suggested changes, and a security pass. Read-only unless you confirm posting.
- `commit`: scans staged changes for secrets and writes a Conventional Commits message, then commits after you confirm.
- `open-pr`: runs pre-flight checks, pushes after confirmation, and opens a GitHub PR or GitLab MR with a clear description and ticket reference.
- `configure`: shows every setting (branch format, reference branch, commit and push preferences, ticket rules) with where each value comes from, and changes or resets them for one project or all projects.

Requires git and Python 3.9+. Optional: gh, glab, gitleaks, semgrep. `create-project` also needs the Flutter SDK.

Install from the plugin marketplace:

```
claude plugin marketplace add VigneshJagannadhan/dev-workflow-skills
claude plugin install dev-workflow@vk-dev-skills
```

Configuration, the safety model (hard stops, untrusted input handling, the attribution hook), upgrading from `git-workflow`, and install instructions are in the repository README.
