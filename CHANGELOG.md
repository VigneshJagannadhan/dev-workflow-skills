# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Before 1.0.0, the public API may change in any minor release.

## [0.2.0](https://github.com/VigneshJagannadhan/git-workflow-skills/compare/v0.1.1...v0.2.0) (2026-11-30)


### ⚠ BREAKING CHANGES

* the code-review skill is now pr-review. Invoke it as /git-workflow:pr-review.

### Features

* review skill conflicts with the built-in code-review skill ([c13b189](https://github.com/VigneshJagannadhan/git-workflow-skills/commit/c13b189a7c6642c2066e6f97f9fd45d03e2792e5))

## [0.1.1](https://github.com/VigneshJagannadhan/git-workflow-skills/compare/v0.1.0...v0.1.1) (2026-11-29)


### Bug Fixes

* skills offer to edit the team's .gitignore in shared repos ([bc28072](https://github.com/VigneshJagannadhan/git-workflow-skills/commit/bc280720995b6a4facd9aa71666c7fce67ea70fb))

## [0.1.0] - 2026-11-29

### Added

- Three Agent Skills: `code-review`, `commit`, and `open-pr`.
- Shared config: user-level `~/.config/git-workflow-skills/config.json` and project-level `.git-workflow.json`.
- Secret scan for staged changes and pull request diffs.
- Attribution check script and commit-msg hook template.
- CI validation for skill manifests, shared script copies, forbidden strings, and the test suite.
