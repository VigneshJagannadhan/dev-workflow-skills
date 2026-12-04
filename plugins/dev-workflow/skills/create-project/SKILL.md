---
name: create-project
description: 'Creates a new, well-structured app project after asking for its name, bundle id, features, state management, architecture, and libraries. Use for "create new flutter project" or "create an app".'
license: MIT
compatibility: Needs Python 3.9+ and the Flutter SDK. Installing packages needs network access. Git is optional and only used for the first commit.
metadata:
  version: "0.4.0" # x-release-please-version
---

# Create project

Turns an empty folder into a new project with a clean structure: it asks what the project is and needs, shows one plan, and builds it only after the user confirms. The result has the chosen architecture's folders, core services (configuration, networking, errors, logging, theme, routing), the selected features wired in, one optional example feature with tests, and a short architecture guide so a junior developer knows where new code goes.

Paths below are relative to this skill's directory. Run the scripts; do not read their source. Every script prints JSON on stdout and messages on stderr, supports `--help`, and exits 0 (ok), 1 (check failed), or 2 (usage or environment error).

## Supported stacks

| Stack | Guide |
|---|---|
| Flutter | [references/flutter.md](references/flutter.md) |

Only the stacks in this table are supported. For any other stack, say that this skill does not support it yet and stop. Do not scaffold it from general knowledge.

## Rules that always apply

- **Ask, do not assume.** Values that belong to the user or their systems come from the user: organization domain, bundle id, backend type and URLs, socket server type, push provider, deep link domain, languages, brand color. When the user does not know yet, use a placeholder marked `TODO(setup)` and list it under "Left for you" in the report. Never invent values that look real.
- **Nothing is written before the plan is confirmed.** Steps 1 to 7 only read and ask. The first change is `flutter create` in step 8.
- **Recommend, with a reason.** For every choice, put the recommended option first, mark it "(Recommended)", and give a one-line reason based on the user's answers. Then let the user choose.
- **How to ask.** If the agent has a tool for multiple-choice questions, use it: at most 4 options per question, at most 4 questions at a time, multi-select for features, and a free-text "Other" answer always possible. Without such a tool, number the options and accept answers like "1, 3". Ask open questions (what the app does, a domain, a URL) as plain text. Ask every question in a round together; do not drip them one at a time. A round splits into parts only where the guide says so, because a later question depends on an earlier answer.
- **Current packages, not remembered versions.** Install packages with the stack's package command so the latest compatible versions resolve; never write version numbers from memory. Before writing code against a package, read the README or example of the installed version in the local package cache. If a package is marked discontinued, say so and suggest its replacement.
- **No fake configuration or secrets.** Never create Firebase config files (`google-services.json`, `GoogleService-Info.plist`, `firebase_options.dart`), signing keys, API keys, or environment files with real-looking secrets. The user's own tools create them; list the steps under "Left for you".
- **Keep existing files.** Never delete or overwrite a file that was in the folder before this skill ran, and never use `--overwrite`. Merge into such files (for example `.gitignore`) and say what was added.
- **The user's conventions win.** If the request or the user's agent instruction files (project and user-level ones, which apply to every project) set code rules (a shared button widget, text style helpers, banned widgets, lint rules, naming), apply them to the generated code, create the base pieces those rules expect if they do not exist yet, and list them in the plan with the file the rules came from. If a rule depends on something the new project lacks (for example "the lint flags it" with no such lint), say so in the plan and ask whether to set it up.
- **Commands.** The plan lists the create, package, and code generation commands, and confirming the plan approves them. Ask before any other command. Never run commands that sign in, create cloud projects, change global settings, or publish anything.
- **Structure, not the whole app.** Build the folders, core services, selected feature services, and at most one example feature. Do not build the app's real screens; list them as suggested next steps instead.

## Workflow

Copy this checklist and tick it off:

```
- [ ] 1. Pick the stack
- [ ] 2. Check the folder and tools
- [ ] 3. Project basics
- [ ] 4. What the app does and needs
- [ ] 5. Technical choices
- [ ] 6. Details for the chosen features
- [ ] 7. Plan and confirm
- [ ] 8. Create the project
- [ ] 9. Add structure, services, and docs
- [ ] 10. Verify
- [ ] 11. Report
- [ ] 12. First commit
```

### 1. Pick the stack

If the request names Flutter ("create new flutter project"), the stack is Flutter. If it names no stack ("create an app", "start a new project"), ask which stack, offering Flutter and "Other". If the answer is not in the supported table, say so and stop.

Read the stack's guide now. Steps 3 to 10 follow its sections.

### 2. Check the folder and tools

Run `python3 scripts/check_env.py` in the folder the user is in (the project goes there; `--dir` checks another existing folder). By `nextAction`:

- `continue`: say in one line which folder, Flutter version, and git status were found, and go on.
- `ask-non-empty`: list `folder.entries` and ask whether to create the project here (existing files are kept), in a new subfolder named after the project, or to stop. For a subfolder, run every later command in it.
- `stop-existing-project`: the folder already contains a project (`pubspec.yaml`). Say this skill only creates new projects, and stop.
- `stop-no-flutter`: Flutter is not installed or not on `PATH`. Point the user to the Flutter install guide and `flutter doctor`, and stop.

If `flutter.error` is set, show it and suggest `flutter doctor` before going on. Remember `folder.ignored` and `folder.entries`: files that were already there are handled separately in steps 8 and 12.

### 3. Project basics

Ask the questions in the guide's "Round 1: basics" section. Validate the name and bundle id with `scripts/validate_names.py` as the guide describes, and ask again when a value is invalid, showing the error and the suggestion.

### 4. What the app does and needs

Ask in plain text: "What is the app about? In one or two sentences: who uses it, the main things they do, and the backend if you know it." Wait for the answer.

Then ask the guide's "Round 2: features" questions. Mark the features the description implies as "(Suggested)", each with a short reason (for example "Suggested: drivers keep working in areas with no signal"). The user can tick any feature and add their own with "Other".

For a feature that is not in the guide's catalog, ask what it must do, propose packages and where its code goes, and mark it "not from the catalog" in the plan so the user reviews it closely.

### 5. Technical choices

Ask the guide's "Round 3: technical choices" questions in the order the guide gives, because later options depend on earlier answers. When the user picks a combination the guide marks as a poor fit, explain why in one or two lines and ask once whether to keep it.

### 6. Details for the chosen features

Ask the guide's "Round 4: details" questions in one round: the example feature, the "Ask" items from each chosen feature's entry in [references/flutter-features.md](references/flutter-features.md), and backend URLs. Skip items the user already answered. "Not sure yet" is always a valid answer: use a `TODO(setup)` placeholder and list it in the report.

### 7. Plan and confirm

Read [references/flutter-architectures.md](references/flutter-architectures.md) and the state management file for the chosen library (listed in step 9) now: the plan needs their folder tree and packages.

Show the plan in this format, sized to the project:

```
## Project plan

| Item | Choice |
|---|---|
| Name / bundle id | shop_app / com.acme.shopapp (all platforms) |
| Platforms | Android, iOS |
| State management | ... |
| Architecture | ... |
| ... | ... |

### Commands
<the exact create, package, and code generation commands, in order>

### Packages
<dependencies and dev dependencies, names only: current versions are installed>

### Folder structure
<the lib/ and test/ tree from the architecture guide, with this project's names>

### Left for you
<steps the skill cannot do, such as connecting Firebase or adding the app icon image>
```

Ask "Create the project with this plan?" and wait. If the user changes something, update the plan and show only the parts that changed before asking again.

### 8. Create the project

Follow the guide's "Create" section: run `flutter create`, set the bundle id, install packages, and restore anything `flutter create` skipped because a file already existed (for example, merge Flutter's ignore rules into an existing `.gitignore`). If a command fails, show its output and stop; do not work around a failed install by writing package code by hand.

### 9. Add structure, services, and docs

Use [references/flutter-architectures.md](references/flutter-architectures.md), [references/flutter-code.md](references/flutter-code.md), and the file for the chosen state management: [references/flutter-bloc.md](references/flutter-bloc.md), [references/flutter-riverpod.md](references/flutter-riverpod.md), [references/flutter-provider.md](references/flutter-provider.md), or [references/flutter-getx.md](references/flutter-getx.md). Then create the folders and files for the chosen architecture and state management. Add each chosen feature from [references/flutter-features.md](references/flutter-features.md), including its platform configuration where the user gave the values. Write `docs/ARCHITECTURE.md` and update `README.md` as the guide describes.

Write only what the plan listed. If something new turns out to be needed (another package, a platform file), stop, say what and why, and ask before adding it.

### 10. Verify

Run the guide's "Verify" commands. The analyzer must report no issues and the tests must pass with a test count above zero. Fix problems in the generated code itself. Never add `ignore` comments, turn off lint rules, or delete or skip tests to get a clean run. If a problem cannot be fixed without changing the plan, explain it and ask.

### 11. Report

```
## Project created
- Folder: <path>
- Bundle id: <id> (<platforms>)
- Stack: <state management>, <architecture>, <API client>, <navigation>
- Features: <list>
- Checks: `flutter analyze` - no issues; `flutter test` - <n> passed
- Run it: `flutter run --dart-define-from-file=env/dev.json`

### Left for you
1. <each TODO(setup) and manual step, with the file or command>

### Suggested next steps
- <the app's first real features, from the user's description>
```

### 12. First commit

Ask "Commit this as the first commit?". On no, show these commands for later and stop: `git init` (when not a repository yet), `git add -- <the generated files and folders>`, and `git commit -m "chore: initial project setup"`.

On yes:

1. If `git.inRepository` from step 2 was false, run `git init`.
2. Run `git status --short`. Files from `folder.entries` and `folder.ignored` were there before this skill ran: list them and ask whether to include them. Never include an agent's local settings file (for example a `settings.local.json`) or `.dev-workflow.json`.
3. Stage the project: `git add -- <paths>`, naming the generated files and folders plus any earlier files the user agreed to.
4. Hand off to the `commit` skill, which scans the staged files for secrets and writes the message. Suggest `chore: initial project setup` as the subject. If that skill is not installed, show the commit command for the user to run instead.

Do not push. The user adds a remote and pushes the first commit themselves. Later work on feature branches can use the `open-pr` skill.
