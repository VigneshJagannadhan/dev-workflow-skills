# Conventional Commits rules for this skill

Based on Conventional Commits 1.0.0, with the project rules the validator enforces.

## Format

```
type(scope)!: subject

body: why the change is needed, wrapped near 72 characters

BREAKING CHANGE: what breaks and how to migrate
Refs: ABC-123
```

- Header: at most 72 characters. `scope` and `!` are optional.
- Subject: imperative mood ("add", not "added" or "adds"), no trailing period.
- Body: optional. Explain the motivation and any non-obvious decision; the diff already shows what changed.
- Footers: last paragraph, one per line. Allowed: `BREAKING CHANGE:` (capitals), and one ticket footer (`Refs:`, or `Closes:`/`Fixes:`/`Resolves:` when the commit completes the ticket). Nothing else unless the user explicitly asks.

## Choosing the type

| Type | Use when the commit |
|---|---|
| feat | adds user-facing behavior |
| fix | corrects wrong behavior |
| perf | improves performance without changing behavior |
| refactor | restructures code without changing behavior |
| docs | changes documentation only |
| test | adds or changes tests only |
| build | changes the build system or dependencies |
| ci | changes CI configuration |
| style | changes formatting only |
| chore | does maintenance that fits nothing above |
| revert | reverts an earlier commit (subject: the reverted header) |

Describe the problem solved, not the mechanism: `fix(cart): keep items after login` rather than `fix(cart): call mergeCart in onAuth`.

Scope: the module, package, or area changed, lowercase, matching scopes already used in `git log --oneline -20` when present. Omit it if the change spans many areas.

## Breaking changes

Use `!` after the type or scope and a `BREAKING CHANGE:` footer whenever the commit removes or changes public API, CLI flags, config keys, data formats, or required environment, in a way that needs consumers to act.

## Ticket footer formats

| Ticket style | Footer |
|---|---|
| ABC-123 | `Refs: ABC-123` |
| GitHub/GitLab issue | `Refs: #123` |
| Azure Boards | `Refs: AB#123` |

## Examples

```
feat(auth): allow login with one-time email codes

Password resets were the top support request; codes remove the need
for most of them.

Refs: AUTH-482
```

```
fix!: reject config files with unknown keys

Unknown keys were silently ignored, which hid typos in production
config.

BREAKING CHANGE: startup now fails on unknown config keys. Remove or
rename them before upgrading.
```
