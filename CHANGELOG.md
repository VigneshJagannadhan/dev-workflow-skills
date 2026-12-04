# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Before 1.0.0, the public API may change in any minor release.

## [0.5.0](https://github.com/VigneshJagannadhan/dev-workflow-skills/compare/v0.4.0...v0.5.0) (2026-12-04)


### Features

* create new flutter projects with a clean structure ([#13](https://github.com/VigneshJagannadhan/dev-workflow-skills/issues/13)) ([b73624e](https://github.com/VigneshJagannadhan/dev-workflow-skills/commit/b73624e0ea5fccebf8c685c3c42d7efc1fe3f0aa))

## [0.4.0](https://github.com/VigneshJagannadhan/dev-workflow-skills/compare/v0.3.2...v0.4.0) (2026-12-02)


### Features

* let devs view and change saved workflow settings ([#11](https://github.com/VigneshJagannadhan/dev-workflow-skills/issues/11)) ([df7fb9f](https://github.com/VigneshJagannadhan/dev-workflow-skills/commit/df7fb9f38d4197b7dc096f65de39a4b1544cb45f))

## [0.3.2](https://github.com/VigneshJagannadhan/dev-workflow-skills/compare/v0.3.1...v0.3.2) (2026-12-01)


### Bug Fixes

* investigate-bug skips first-run setup questions ([d95bc47](https://github.com/VigneshJagannadhan/dev-workflow-skills/commit/d95bc47fa1aa7ec0368d39b785d27c5613011625))

## [0.3.1](https://github.com/VigneshJagannadhan/dev-workflow-skills/compare/v0.3.0...v0.3.1) (2026-12-01)


### Bug Fixes

* review compares against the wrong base branch ([002a419](https://github.com/VigneshJagannadhan/dev-workflow-skills/commit/002a419e4d6e2e2ca4383a1a66c6b11d890d6fb8))

## [0.3.0](https://github.com/VigneshJagannadhan/dev-workflow-skills/compare/v0.2.0...v0.3.0) (2026-12-01)


### ⚠ BREAKING CHANGES

* investigate-bug now switches to and fast-forwards the reference branch before investigating, and can commit fixes itself (commitAfterFix: ask by default, auto, or off). commitAfterFix cannot be set by a committed .dev-workflow.json.
* the plugin is now dev-workflow in the vk-dev-skills marketplace (was git-workflow@vk-git-skills); reinstall to upgrade. Config files are now .dev-workflow.json and ~/.config/dev-workflow-skills/config.json. The old names are still read and move to the new names on the next save.

### Features

* bug fixes start from stale code and are left uncommitted ([2836f70](https://github.com/VigneshJagannadhan/dev-workflow-skills/commit/2836f7065f600e293979c542c03df9dd1f70ae0f))
* no way to investigate and fix a reported bug ([8eae410](https://github.com/VigneshJagannadhan/dev-workflow-skills/commit/8eae41018f146ef4d7f6944c7ca5b680bfb16335))
* plugin name does not fit work beyond git ([8a3ad14](https://github.com/VigneshJagannadhan/dev-workflow-skills/commit/8a3ad14ed73444895e537e308fa62a4bb4d23b75))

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
