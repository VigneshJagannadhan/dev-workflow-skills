# git-workflow

Agent-neutral git workflow skills:

- `code-review`: reviews code, diffs, and pull/merge requests with prioritized findings, suggested changes, and a security pass. Read-only unless you confirm posting.
- `commit`: scans staged changes for secrets and writes a Conventional Commits message, then commits after you confirm.
- `open-pr`: runs pre-flight checks, pushes after confirmation, and opens a GitHub PR or GitLab MR with a clear description and ticket reference.

Requires git and Python 3.9+. Optional: gh, glab, gitleaks, semgrep.

Install from the plugin marketplace:

```
claude plugin marketplace add VigneshJagannadhan/git-workflow-skills
claude plugin install git-workflow@vk-git-skills
```

Configuration, the safety model (hard stops, untrusted input handling, the attribution hook), and install instructions are in the repository README.
