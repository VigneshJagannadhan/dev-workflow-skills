# Investigation techniques

Pick what fits the bug. Read-only commands need no permission; anything that runs project code does (see the rules in SKILL.md).

## Find the code

- Search for the exact error text, log message, or UI string first. Then follow the call chain from there.
- Search for the identifiers in a stack trace. Read the frames that belong to the project, not library frames, starting from the deepest project frame.
- For a wrong value, find every place that writes it, not only where it is read.

## Find when it started

- `git log -S '<code or string>' --oneline` lists commits that added or removed that text. `-G '<regex>'` matches changed lines instead.
- `git log -L <start>,<end>:<file> --oneline` shows the history of a line range.
- `git blame -w -C <file> -L <start>,<end>` ignores whitespace and follows code moved between files.
- `git log --oneline <last-good-tag>..<first-bad-tag> -- <path>` narrows the search when the user knows a good and a bad release.
- `git bisect` finds the breaking commit, but it checks out other versions and usually runs code. Use it only with a clean working tree and the user's agreement, prefer `git bisect run <test command>`, and always finish with `git bisect reset`.

## Common causes to check

- **Data shape**: null or missing fields, empty lists, very long values, unicode, duplicates, values from an older schema version.
- **Time**: time zones, daylight saving, end of month, server and client clocks, caching that outlives the data.
- **Order and timing**: race conditions, missing `await`, events firing twice or out of order, state read before it is set, retries that repeat a side effect.
- **Environment**: config or feature flags that differ between environments, platform or OS version, permissions, locale, dependency version changes (check the lockfile diff).
- **State**: stale cache, data left by an earlier step, a singleton or global shared between requests or tests.
- **Contracts**: a caller and callee that disagree on units, nullability, error handling, or the meaning of a return value, often after only one side changed.

## Explain every detail

A correct root cause explains every detail of the report. Check it against each one:

- Why only this platform, user, or data, and not others?
- Why now and not before? Look for the change that made the cause reachable.
- Why does it happen intermittently, if it does?

If one detail does not fit, keep looking, or report the cause as a hypothesis and name the detail it does not explain.
