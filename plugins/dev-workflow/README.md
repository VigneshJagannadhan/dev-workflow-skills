# dev-workflow

Agent-neutral development workflow skills:

- `pr-review`: reviews code, diffs, and pull/merge requests with prioritized findings, suggested changes, and a security pass. Read-only unless you confirm posting.
- `commit`: scans staged changes for secrets and writes a Conventional Commits message, then commits after you confirm.
- `open-pr`: runs pre-flight checks, pushes after confirmation, and opens a GitHub PR or GitLab MR with a clear description and ticket reference.

Requires git and Python 3.9+. Optional: gh, glab, gitleaks, semgrep.

Install from the plugin marketplace:

```
claude plugin marketplace add VigneshJagannadhan/dev-workflow-skills
claude plugin install dev-workflow@vk-dev-skills
```

Configuration, the safety model (hard stops, untrusted input handling, the attribution hook), upgrading from `git-workflow`, and install instructions are in the repository README.
