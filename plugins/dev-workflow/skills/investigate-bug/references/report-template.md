# Bug report template

Use these sections in this order. Keep each one short: the user should be able to read the whole report in two minutes. Size it to the bug: for a one-line, confirmed fix, each section is one or two lines, and lines that add nothing (Introduced in a repository with one commit, Effort and Risk for a trivial change) are left out. If the project or the user's instructions define their own report format, use that instead.

```
Checked against: <branch>, <up to date with remote | N commits behind | no remote>; open PRs/MRs: <none found | link | not searched (why)>

## Issue
<What the user sees, in one or two sentences. Expected: <...>. Actual: <...>.>
<Who and where: platform, screen, endpoint, data shape. Ticket: <ID or "none">.>

## Steps to reproduce
1. <step a person can follow>
2. <step>
3. <step>

Expected: <result>
Actual: <result>
Reproduced: yes - <how: test name, command> | no - <what was tried and what differed> | not attempted - <why>

## Root cause
<The causal chain from trigger to symptom, in plain language: "When X, function Y assumes Z, but Z is false because W, so V happens.">

Evidence:
- `path/to/file.ext:42` - <what this line does wrong or assumes>
- `path/to/other.ext:10` - <where the bad value comes from>
- <command output or log line, quoted exactly, if relevant>

Introduced: <commit short hash and subject, or PR link, or "unknown">
Confidence: confirmed | likely - <what would confirm it> | hypothesis - <what would confirm it>

## Fix A - long-term
Approach: <what changes at the root cause and why it fixes every trigger, not only this one>
Changes: `path/one.ext` (<what>), `path/two.ext` (<what>)
Tests: <regression test to add, other tests affected>
Risk: <what could break, who else calls this code>
Effort: small | medium | large

## Fix B - scoped
Approach: <smaller change that stops the symptom now; label it "workaround" if it does not touch the root cause>
Changes: `path/one.ext` (<what>)
Tests: <regression test>
Risk: <what it leaves unfixed>
Effort: small | medium | large

## Recommendation
<A or B, and why in two or three sentences. Say when the other option would be the better choice, e.g. "B if this must ship today; follow up with A.">

## Branch
`<name from scripts/branch_name.py>`

## Other issues found (not fixed)
- `path:line` - <problem> - <why it is separate from this bug>

Which fix should I apply: A, B, or neither?
```

## When there is one fix

If the right fix is already small and safe, replace the two fix sections with:

```
## Fix
Approach: ...
Changes: ...
Tests: ...
Risk: ...
Effort: ...
One option only: <why a smaller variant would not be safer or faster>
```

and end with "Should I apply this fix?".

## When the cause is not found

Do not present fixes for a cause you have not found. Replace "Root cause" with "Findings so far" (what was ruled out and why, with evidence), and replace the fix sections with "Next steps": the specific information, access, or experiment that would narrow it down (a log line to add, a value to capture, a device to test on). Ask the user for it.
