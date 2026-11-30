# Default PR/MR description template

Use this only when the repository has no PR template of its own. Fill every section from the commits and diff; delete "Screenshots" when there is no UI change. Keep it short: reviewers read the summary and the risk section first. No AI or agent attribution anywhere.

```markdown
## Summary
<one or two sentences: what this changes, for whom>

## Motivation
<why this is needed: the problem, bug, or request; link context>

## Changes
- <notable change, grouped by area>
- <...>

## Testing
- <what was run or checked, with results>
- <manual steps a reviewer can repeat>

## Risk and rollback
- Risk: <low/medium/high and why; what could break>
- Rollback: <revert this PR / feature flag / migration down step>

## Screenshots
<before/after, only for UI changes>

Refs: <ticket>
```

Notes:

- Use the ticket footer form that matches the project (`Refs: ABC-123`, `Closes #123` to auto-close a GitHub/GitLab issue, `AB#123` for Azure Boards). Omit the line when there is no ticket.
- If testing details are unknown, ask the user or write `<!-- TODO: describe testing -->` so the gap is visible.
