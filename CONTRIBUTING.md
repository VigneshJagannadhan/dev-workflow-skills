# Contributing

Thanks for helping improve these skills. This guide covers the ground rules, layout, and checks for changes.

## Ground rules

- Use [Conventional Commits](https://www.conventionalcommits.org) for commit messages.
- Commit messages and pull request text must not contain AI tool attribution (for example, co-author trailers or "generated with" footers). The repo's own validator enforces this.
- Skills must stay agent-neutral:
  - Refer to "the agent", not a specific product.
  - Do not name product-specific tools or slash commands.
  - Do not add agent-specific frontmatter fields.

## Repository layout

```
.claude-plugin/marketplace.json                  marketplace manifest
plugins/dev-workflow/.claude-plugin/plugin.json  plugin manifest
plugins/dev-workflow/skills/<skill>/SKILL.md     skill entry point
plugins/dev-workflow/skills/<skill>/references/  long-form material (one level deep)
plugins/dev-workflow/skills/<skill>/scripts/     helper scripts
plugins/dev-workflow/skills/<skill>/assets/      templates and static files
shared/scripts/                                  canonical copies of shared scripts
tools/sync-shared.sh                             copies shared/scripts into each skill
tools/validate_skills.py                         validates frontmatter, limits, links, manifests
tools/check_forbidden_strings.py                 checks for attribution strings, long dashes, secrets
tests/run_tests.py                               unittest suite (temp git repos, no network)
.github/workflows/validate.yml                   CI
.github/workflows/release.yml                    release automation
release-please-config.json                       release configuration
.release-please-manifest.json                    current released version
```

## Adding a skill

1. Create `plugins/dev-workflow/skills/<name>/SKILL.md`.
2. Set `name` to the directory name. Use lowercase letters, digits, and hyphens only. Maximum 64 characters.
3. Write the `description` in the third person. It must say what the skill does and when to use it, and include trigger phrases. Maximum 200 characters (project rule; the Agent Skills spec allows 1024).
4. Keep the body under 500 lines. Move long material into `references/`, one level deep.
5. Put scripts in `scripts/`. They must be executable, support `--help`, and follow the exit codes below. They must use only the Python 3.9+ standard library (or POSIX sh), never prompt, and never use the network.
6. Put templates and static files in `assets/`.

Script conventions:

- Print JSON to stdout and messages to stderr.
- Exit `0` on success, `1` when a check fails, and `2` on usage or environment error.

Skill format reference: https://agentskills.io

## Shared scripts

Scripts used by more than one skill live in `shared/scripts/`.

- Edit only `shared/scripts/`. Never edit the copies inside skill directories.
- After editing, run `tools/sync-shared.sh` to copy the changes into each skill.
- CI runs `tools/sync-shared.sh --check` and fails if any copy has drifted.

## Attribution patterns

The attribution check exists twice: in `shared/scripts/validate_message.py` and in the POSIX sh hook `plugins/dev-workflow/skills/commit/assets/commit-msg` (a hook must work on its own once copied into `.git/hooks`). When you change a pattern:

1. Change both files identically (patterns use syntax valid in both Python `re` and POSIX ERE).
2. Add BLOCK and ALLOW cases to `tests/fixtures/attribution-cases.txt`. The test suite runs both implementations against every case.

## Testing locally

Run these from the repo root before opening a pull request:

```sh
python3 tests/run_tests.py
python3 tools/validate_skills.py
tools/sync-shared.sh --check
python3 tools/check_forbidden_strings.py
shellcheck plugins/dev-workflow/skills/commit/assets/commit-msg tools/*.sh
```

If you have an agent CLI that supports plugin marketplaces, run its plugin validate command on the repo root and on `plugins/dev-workflow`.

## Releases

Releases are automated with [release-please](https://github.com/googleapis/release-please) and driven by commit types:

- `fix:` bumps the patch version, `feat:` bumps the minor version.
- Before 1.0.0, a breaking change (`feat!:` or a `BREAKING CHANGE:` footer) bumps the minor version.
- `docs:`, `ci:`, `chore:`, `test:`, and `refactor:` do not trigger a release on their own.

On every push to `main`, the release workflow opens or updates a release pull request. That pull request bumps the version in `plugin.json` and in each SKILL.md `metadata.version`, and adds a CHANGELOG entry. Merging it tags `vX.Y.Z` and publishes the GitHub release.

Do not change version numbers by hand. Each SKILL.md `metadata.version` line keeps its `# x-release-please-version` comment so releases can update it, and `tools/validate_skills.py` fails if a skill's version differs from `plugin.json` or the comment is missing.

The workflow uses a repository secret named `RELEASE_TOKEN`: a fine-grained personal access token for this repository only, with read and write access to Contents, Pull requests, and Issues (used for release labels). When it expires, create a new one and update the secret.

## Pull requests

- Keep pull requests small and focused on one change.
- Describe what changed and how you tested it.
- Pull requests are squash-merged. The PR title becomes the commit message on `main` and drives the release, so it must be a Conventional Commit (e.g. `fix: review compares against the wrong base branch`).
