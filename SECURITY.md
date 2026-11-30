# Security Policy

## Supported versions

Only the latest release receives security fixes.

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub private vulnerability reporting:

https://github.com/VigneshJagannadhan/dev-workflow-skills/security/advisories/new

Do not open public issues for security problems.

Include:

- Steps to reproduce.
- The impact you observed or expect.
- The affected skill, script, or hook (for example, `commit/assets/commit-msg`).

Our goal is to acknowledge reports within 7 days. This is a target, not a guarantee.

## Scope

In scope:

- Scripts in this repository.
- The commit-msg hook template.
- Skill instructions that could make an agent bypass a documented safety rule. Examples include prompt injection through pull request content that leads to a force-push, pushing secrets, posting comments without confirmation, or executing code from a reviewed repository.

Out of scope:

- Vulnerabilities in git, `gh`, `glab`, gitleaks, semgrep, or the agent itself. Report those upstream.

## Safety model

See the README for the safety model and the rules the skills are built to follow.
