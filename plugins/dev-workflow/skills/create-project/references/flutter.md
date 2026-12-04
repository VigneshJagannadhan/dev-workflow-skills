Contents: Round 1: basics - Round 2: features - Round 3: technical choices - Round 4: details - Always included - Create - Verify - Docs

# Flutter guide

The Flutter-specific part of each step. Question wording can be adapted; the options, recommendations, and order should not.

## Round 1: basics

Round 1 has two parts, because the bundle id needs the name: ask part 1, then part 2.

Part 1, together:

1. **Project name.** Options: `folder.suggestedName` from `check_env.py` "(Recommended: matches the folder)", and a name taken from the request if it named the app. The user can type another. Explain the rule if they do: lowercase letters, digits, and underscores, starting with a letter (it becomes the Dart package name, not the name shown on the phone).
2. **Platforms** (multi-select): Android, iOS, Web, Desktop. If Desktop is picked, ask which of macOS, Windows, and Linux in the next round.

Part 2, the bundle id:

- Run `git config user.email`. If its domain is a company domain (not a public mail provider such as gmail.com, outlook.com, hotmail.com, live.com, yahoo.com, icloud.com, me.com, proton.me, protonmail.com, aol.com), suggest `com.<domain reversed>.<name without underscores>`, for example `acme.com` and `shop_app` give `com.acme.shopapp`, and ask the user to confirm the domain is their organization's. Otherwise ask for the organization's domain in plain text. Never make one up.
- Ask with these options:
  - "`<suggested id>` on every platform (Recommended)": one id is simpler for Firebase, deep links, and store listings.
  - "Flutter's defaults: `<org>.<name>` on Android, `<org>.<camelName>` on iOS".
  - The user can type another id.
- Validate: `python3 scripts/validate_names.py --name <name> --bundle-id <id>`. Exit 1 means invalid: show `errors` and ask again. Show any `warnings` (for example a `com.example` id, which Google Play rejects) and ask whether to keep it. Keep `bundleId.org` for `--org` and `needsBundleIdEdit` for step 8. For "Flutter's defaults", run it with `--org <org>` instead and show `flutterDefaults`.

## Round 2: features

After the user describes the app, ask these together. Mark implied features "(Suggested)". Details for each are in `flutter-features.md`.

1. **Backend** (single choice): REST API, Firebase, GraphQL, "None yet / local only".
2. **Data** (multi-select): Authentication (sign-in and tokens), Offline mode and caching, Real-time updates (WebSockets).
3. **Engagement** (multi-select): Push notifications, Deep links, Crash reporting, Analytics.
4. **Foundation** (multi-select): Environments (dev, staging, prod), Localization (more than one language), Splash screen and app icon.

The answer "Other" in any question adds a feature that is not in the catalog.

## Round 3: technical choices

Ask in two parts, because the second part's options depend on the first.

### Part A: state management

| Option | One-line description | Recommend when |
|---|---|---|
| Bloc / Cubit | Strict, event-driven, easy to test; `flutter_bloc` | Teams, larger or long-lived apps, developers who want clear rules |
| Riverpod | Compile-safe, flexible, built-in dependency injection and async state; `flutter_riverpod` | Most new apps, small or medium teams |
| Provider | The simplest option; its author recommends Riverpod for new projects | Small apps, or a team that already knows Provider |
| GetX | Fast to write, but mixes routing, dependencies, and state, which is harder to test and keep consistent | Only when the team already uses GetX; do not recommend it for new projects |

Recommend Bloc or Riverpod from the user's answers (team size, app size, what they know) and say why. If the user named a library they already use, recommend that one.

### Part B: ask together

1. **Architecture.** Options depend on Part A. Folder trees are in `flutter-architectures.md`.
   - Bloc, Riverpod, or Provider: Clean Architecture (feature-first), MVVM (the Flutter team's app architecture guide), Feature-first (lightweight).
   - GetX: GetX pattern (modules) "(Recommended: how GetX projects are usually organized)", Feature-first (lightweight), Clean Architecture.
   - Recommend Clean Architecture for large or multi-team apps, MVVM for most apps, Feature-first for small apps and prototypes.
2. **API client** (only for a REST backend): Dio "(Recommended: interceptors for auth and logging, timeouts, cancellation)", or http (lighter, from the Dart team, fewer features).
3. **Navigation:** go_router "(Recommended: maintained by the Flutter team, URL-based, works with deep links)", or auto_route (typed routes, needs code generation). With GetX, offer GetX routing "(Recommended with GetX)" first.
4. **Models:** hand-written `fromJson`/`toJson` "(Recommended for a few models: no build step)", or freezed with json_serializable (generated JSON, equality, `copyWith`; needs `build_runner`). Recommend code generation when the API has many models.

Poor fits to flag (explain, then ask once whether to keep the choice):

- GetX with Clean Architecture: `Get.find` tends to spread into every layer, which undoes the layer boundaries.
- GetX with go_router or auto_route: two routers; GetX bindings no longer attach to routes.
- auto_route or freezed without anyone on the team who knows `build_runner`: every model or route change needs a generation step.

## Round 4: details

Ask together, skipping what is already answered:

- **Example feature:** "Add one small example feature that shows the whole flow, with tests? (Recommended for teams new to this architecture)". Name it after something real from the user's description (for example `products` for a shop). It uses a fake data source until the real API exists.
- The "Ask" items for each chosen feature in `flutter-features.md`.
- With a REST or GraphQL backend: the API base URL for each environment, or "not yet" (an empty value and a "Left for you" item).
- **Brand color:** the primary color as a hex value, or "later" to keep the placeholder seed color marked `TODO(setup)`.

## Always included

List these in the plan without asking:

- `lib/main.dart` with startup code, and the app widget
- Build-time configuration (`AppConfig`) read from `env/dev.json` with `--dart-define-from-file`
- Error types (`AppException`) and a `Result` type for operations that can fail
- `AppLogger`, a light and dark theme from one seed color, and the chosen router
- The API client (with a REST backend)
- `flutter_lints`, which `flutter create` already sets up
- `test/` mirroring `lib/`, `docs/ARCHITECTURE.md`, and a project section in `README.md`

## Create

Run in the project folder, in this order:

1. Create the project. `--org` is the bundle id without its last part. `--empty` gives a minimal `main.dart` and no sample counter app or test.

   ```
   flutter create --project-name <name> --org <org> --platforms <android,ios,...> --description "<one line from the user's description>" --empty .
   ```

2. Bundle id: if `needsBundleIdEdit` was true and the user chose one id for every platform, run `python3 scripts/set_bundle_id.py --bundle-id <id> --dry-run`, show the changes in one line each, then run it again without `--dry-run`. It edits Gradle, the Kotlin package and folder, the Xcode projects, and the Linux build file, and changes nothing if the id is already set.

3. Packages, in one command each (names from the plan; the SDK package syntax is shown for `flutter_localizations`):

   ```
   flutter pub add <package> <package> ... 'flutter_localizations:{"sdk":"flutter"}'
   flutter pub add --dev <package> <package> ...
   ```

   If `pub` reports a version conflict or a missing package, show the output and stop.

4. Files that already existed: `flutter create` does not overwrite them, so the Flutter versions are missing.
   - `.gitignore`: get the current Flutter rules by running `flutter create --no-pub --empty --project-name tmp_app <new temporary folder outside the project>`. Append the lines from its `.gitignore` that the existing file lacks, under a `# Flutter` comment, then delete the temporary folder.
   - `README.md`: append the project section (see Docs) instead of replacing the file.

5. Write the structure and files (step 9 of the skill).

## Verify

Run in order and read the output:

```
dart run build_runner build --delete-conflicting-outputs   # only with freezed, json_serializable, auto_route, or drift
flutter gen-l10n                                            # only with localization
dart format .
flutter analyze
flutter test
```

`flutter analyze` must print "No issues found!". `flutter test` must report at least one test and "All tests passed!".

The plan's commands list one debug build as optional (for example `flutter build apk --debug`, or `flutter build ios --debug --no-codesign` on a Mac), with a note that it checks the native changes (bundle id, manifest, Info.plist) and can take several minutes the first time. Run it only if the user kept it when confirming the plan; otherwise report the native changes as not built.

`flutter create` may set `DEVELOPMENT_TEAM` in the iOS project from a signing identity on this Mac. Mention it in the report so the user can check it is the right team.

## Docs

`docs/ARCHITECTURE.md`, written for a developer joining the project:

1. **Overview:** the architecture and state management in two lines, and why they were chosen (from the user's answers).
2. **Folder map:** the project's real `lib/` tree with one line per folder saying what goes there.
3. **How data flows:** one line, for example `Screen -> Cubit -> Use case -> Repository -> Data source -> ApiClient`.
4. **Rules:** widgets never import data sources or HTTP packages; errors become `AppException` in the data layer; one folder per feature; tests mirror `lib/`; never put secrets in `env/*.json`.
5. **Adding a feature:** the numbered steps from `flutter-architectures.md` for this architecture and state management.
6. **Running:** the `flutter run --dart-define-from-file=env/<name>.json` command for each environment.

`README.md` section: project name and description, the Flutter version from `check_env.py`, how to run each environment, a link to `docs/ARCHITECTURE.md`, and the "Left for you" list.
