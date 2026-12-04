Contents: Rules for every feature - REST API - Firebase - GraphQL - Authentication - Offline mode and caching - Real-time updates - Push notifications - Deep links - Crash reporting - Analytics - Environments - Localization - Splash screen and app icon - Features not in this catalog

# Flutter features

Each entry lists what to ask in Round 4, the packages, the files, the platform setup, and what is left for the user. Package names are a starting point: install current versions, and read the installed version's README (in the local package cache) before writing code or platform configuration for it.

## Rules for every feature

- **Behind an interface.** Each service goes in `core/services/` (or the architecture's equivalent) as an interface plus one implementation, registered in the composition root. Package types (Firebase, socket, storage classes) never reach widgets or state holders.
- **Platform minimums.** Some packages raise the minimum Android SDK or iOS version. After installing, check each README and update `minSdk` in `android/app/build.gradle.kts`, and the iOS minimum version the way the README describes (the project may use CocoaPods or Swift Package Manager). Say what changed in the report.
- **Firebase must not break the build.** `firebase_options.dart` only exists after the user runs `flutterfire configure`. Never import it before it exists. Write `main.dart` so the app runs without Firebase, with a `TODO(setup)` comment that names the exact lines to add afterwards. Offer to let the user run `flutterfire configure` in their own terminal during the session (it needs their login and is interactive). If they do, add the lines and verify again.
- **Edit native files only where it is safe.** `AndroidManifest.xml`, `Info.plist`, and Gradle files can be edited. Do not hand-edit `project.pbxproj` to add capabilities or entitlements; list those Xcode steps for the user instead.

## REST API

- **Ask:** the base URL for each environment, or "not yet".
- **Packages:** `dio` or `http` (from Round 3).
- **Files:** `api_client.dart` from `flutter-code.md`; `API_BASE_URL` in each `env/*.json`.
- **Left for you:** real endpoints in the data sources (marked `TODO(setup)`), and the URL if it was not known.

## Firebase

- **Ask:** which Firebase products the app uses: Authentication, Cloud Firestore, Cloud Storage, Cloud Functions, others.
- **Packages:** `firebase_core` plus one per product (`firebase_auth`, `cloud_firestore`, `firebase_storage`, `cloud_functions`).
- **Files:** data sources that wrap the Firebase SDK (for example `ProductsFirestoreDataSource implements ProductsDataSource`) and convert Firebase errors to `AppException`.
- **Left for you:** create the Firebase project, run `dart pub global activate flutterfire_cli` and `flutterfire configure`, then add `await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);` in `main.dart` where the TODO says.

## GraphQL

- **Ask:** typed code generation (`ferry`) or a simpler client (`graphql_flutter`); the endpoint URL for each environment.
- **Files:** `core/network/graphql_client.dart` wrapping the client and returning `Result`, like `ApiClient`; `GRAPHQL_URL` in each `env/*.json`.
- **Left for you:** the schema file and queries, if the user chose code generation.

## Authentication

- **Ask:** how users sign in: the app's own API (email and password, tokens), Firebase Authentication, an OAuth or SSO provider (name it), or not sure. For the own API: does it issue refresh tokens?
- **Packages:** `flutter_secure_storage` for tokens; `firebase_auth` for Firebase; for OAuth or OpenID Connect providers, the provider's own SDK or `flutter_appauth`.
- **Files:**
  - `core/services/token_storage.dart`: reads, writes, and clears tokens in secure storage. Never store tokens in `shared_preferences`.
  - `features/auth/`: the auth repository (sign in, sign out, current session) and a session state holder that exposes signed in or signed out.
  - A minimal sign-in page with a `TODO(setup)` for the real form.
  - Router redirect: signed-out users go to sign-in. With go_router, use `redirect` with `refreshListenable` (Riverpod: watch the session provider in `routerProvider`).
  - Pass `tokenProvider` to `ApiClient`. A 401 response signs the user out.
  - With refresh tokens and Dio: a `QueuedInterceptor` that refreshes once and retries, using the endpoint the user gave (`TODO(setup)` if unknown).
- **Platform:** follow the installed `flutter_secure_storage` README (macOS needs a keychain entitlement, which is an Xcode step).
- **Left for you:** the real sign-in endpoints or provider configuration.

## Offline mode and caching

- **Ask:**
  - What must work offline: show the last loaded data (cache, then network), or also make changes offline that sync later? Syncing offline changes needs a queue and conflict rules; this skill builds only the queue interface for it and lists the rest as a next step.
  - Storage: drift "(Recommended for structured data: queries, migrations; needs build_runner)", hive_ce (simple object storage, fast), or sqflite (plain SQL, no code generation). `shared_preferences` is for small settings only, not cached data.
- **Packages:** drift: `drift`, `drift_flutter`, dev `drift_dev`, `build_runner`. hive_ce: `hive_ce`, `hive_ce_flutter` (and `hive_ce_generator`, `build_runner` for type adapters). sqflite: `sqflite`, `path`. Also `connectivity_plus`.
- **Files:**
  - `core/database/` (drift database or hive setup), opened once in the composition root.
  - `<feature>/data/datasources/<feature>_local_data_source.dart`, converting storage errors to `CacheException`.
  - The repository returns cached data first, then fetches, saves, and returns fresh data.
  - `core/services/connectivity_service.dart`: exposes online or offline status. `connectivity_plus` only reports the network type, not whether the internet is reachable, so a request can still fail while "online".
- **Left for you:** which data to cache and for how long.

## Real-time updates

- **Ask:** is the server Socket.IO, or plain WebSocket? (If not sure, ask the backend team; build only the interface until then.) The socket URL for each environment, and whether it needs the auth token.
- **Packages:** Socket.IO: `socket_io_client` (its major version must match the server's Socket.IO version; check the compatibility table in its README). WebSocket: `web_socket_channel`.
- **Files:** `core/network/realtime_client.dart` with an interface (`connect`, `disconnect`, `send`, and an `events` stream) and one implementation that reconnects with a growing delay. Repositories expose streams; state holders cancel their subscriptions when they close. `SOCKET_URL` in each `env/*.json`.
- **Left for you:** the event names and payloads.

## Push notifications

- **Ask:** the provider: Firebase Cloud Messaging "(Recommended with Firebase)", OneSignal, other, or not sure (interface only). Show notifications while the app is open? Should tapping a notification open a specific screen?
- **Packages:** FCM: `firebase_core`, `firebase_messaging`, and `flutter_local_notifications` to show notifications while the app is open. OneSignal: `onesignal_flutter`.
- **Files:** `core/services/push_notification_service.dart` with an interface (request permission, the device token, incoming messages, opened messages) and the provider's implementation. With FCM, the background handler is a top-level function marked `@pragma('vm:entry-point')`. Tapping a notification navigates through the router, using route names, never widgets.
- **Platform:** Android 13 and later need the notification permission at runtime (requested through the service). Follow the README for any manifest entries.
- **Left for you:** Firebase setup (see Firebase) or the OneSignal app ID; in Xcode, add the Push Notifications capability and Background Modes with "Remote notifications"; upload the APNs key to the provider; test on a physical iPhone.

## Deep links

- **Ask:** custom scheme links (`shopapp://...`), verified web links (`https://<domain>/...`), or both; the domain; which paths open which screens.
- **Packages:** none with go_router or GetX routing: Flutter passes links to the router. Add `app_links` only if links must be handled outside the router.
- **Files:** routes for each linked path; check that every route works when opened directly, with no previous screen in the stack.
- **Platform:**
  - Android: in `AndroidManifest.xml`, inside the main activity, an `intent-filter` with `VIEW`, `DEFAULT`, and `BROWSABLE` for each link type; verified web links add `android:autoVerify="true"` with `https`, the host, and the path prefix.
  - iOS custom scheme: `CFBundleURLTypes` in `Info.plist`.
  - Flutter 3.27 and later enable deep linking by default. On older versions, add the `flutter_deeplinking_enabled` metadata (Android) and `FlutterDeepLinkingEnabled` (iOS) as the Flutter deep linking docs show.
- **Left for you:** iOS Associated Domains capability with `applinks:<domain>` (Xcode); host `/.well-known/assetlinks.json` (package name and the SHA-256 fingerprints of the signing certificates) and `/.well-known/apple-app-site-association` (Team ID and bundle id) on the domain. Include both file templates in the report with those values marked `TODO(setup)`.

## Crash reporting

- **Ask:** Firebase Crashlytics or Sentry; report from every environment or only staging and prod.
- **Packages:** `firebase_core`, `firebase_crashlytics`; or `sentry_flutter`.
- **Files:** `core/services/crash_reporter.dart` with an interface (record an error, set the user id) and the implementation. Hook `FlutterError.onError` and `PlatformDispatcher.instance.onError` in `main.dart`, and forward `AppLogger.error` to the reporter. Sentry: wrap `runApp` in `SentryFlutter.init` as its README shows; the DSN goes in `env/*.json` as `SENTRY_DSN`.
- **Left for you:** Firebase setup or the Sentry DSN; uploading debug symbols for release builds.

## Analytics

- **Ask:** Firebase Analytics, another provider (name it), or not sure (interface only); whether users must consent before tracking.
- **Packages:** `firebase_analytics`, or the provider's SDK.
- **Files:** `core/services/analytics_service.dart` with an interface (log event, set user id, screen view) and the implementation; a router observer for screen views. With consent, nothing is sent until the user agrees.
- **Left for you:** the event list, and the consent text.

## Environments

- **Ask:**
  - Environment names: dev, staging, and prod, or others.
  - Install the environments side by side on one phone, with their own bundle ids, names, or icons (native flavors)? Or one app with different settings (Dart only, "(Recommended to start: no native changes)").
  - Launch configurations for VS Code, Android Studio, both, or none.
- **Dart only:** one `env/<name>.json` per environment with the same keys; run with `flutter run --dart-define-from-file=env/<name>.json`. VS Code: `.vscode/launch.json` with one configuration per environment passing that argument (do not overwrite an existing file; add to it). Android Studio: describe the "Additional run args" setting in the README.
- **Native flavors:** dev dependency `flutter_flavorizr`, configured as its README shows with an id suffix per flavor (for example `.dev`). It rewrites native files, so run it right after `flutter create` and before any other platform edits (deep links, push), then build each flavor once. Run commands add `--flavor <name>`.
- **Left for you:** values for staging and prod; with native flavors, a Firebase app per flavor if Firebase is used.

## Localization

- **Ask:** the languages, and which one the texts are written in first (the template).
- **Packages:** `flutter_localizations` (SDK) and `intl`.
- **Files:**
  - `l10n.yaml` with `arb-dir: lib/l10n`, `template-arb-file: app_<template>.arb`, `output-localization-file: app_localizations.dart`, and `nullable-getter: false` (so code writes `AppLocalizations.of(context).key` without `!`).
  - `lib/l10n/app_<template>.arb` with every visible text of the generated code: the app title (use `onGenerateTitle` instead of `title`), the example screen's title and Retry button, and one message per `AppException` type.
  - Other languages: `lib/l10n/app_<lang>.arb` with only `"@@locale"`. `flutter gen-l10n` then prints "untranslated message(s)" and those languages show the template text; that warning is expected until translations exist, and is listed under "Left for you".
  - `generate: true` under `flutter:` in `pubspec.yaml`.
  - `MaterialApp`: `localizationsDelegates: AppLocalizations.localizationsDelegates`, `supportedLocales: AppLocalizations.supportedLocales`. Import `package:<name>/l10n/app_localizations.dart`. `flutter gen-l10n` generates it into `lib/l10n/`; keep the generated files in git and never edit them by hand.
  - Error texts: `AppException.message` stays English, for logs. State holders keep the `AppException` itself (for Bloc, `ProductsError(this.error)` instead of a message string), and a function in the shared UI folder maps each exception type to its ARB text with a `switch`.
- **Platform:** iOS: add `CFBundleLocalizations` with the language codes to `Info.plist`.
- **Left for you:** translations for languages other than the template.

## Splash screen and app icon

- **Ask:** is the icon ready (a square PNG of at least 1024 by 1024)? The splash background color and logo.
- **Packages (dev):** `flutter_launcher_icons`, `flutter_native_splash`.
- **Files:** `flutter_launcher_icons.yaml` and `flutter_native_splash.yaml` as their READMEs show, pointing at `assets/icon/app_icon.png` and `assets/splash/splash_logo.png`.
- **Commands:** `dart run flutter_launcher_icons` and `dart run flutter_native_splash:create`. Run them only when the images exist; never generate placeholder images.
- **Left for you:** add the images and run the two commands, if the images were not ready.

## Features not in this catalog

For a feature the user added with "Other":

1. Ask what it must do and on which platforms.
2. Find a package that is maintained (recent releases, not marked discontinued on pub.dev), or plan it without a package if it is small.
3. Plan it like the entries above: Ask, Packages, Files, Platform, Left for you. Mark it "not from the catalog" in the plan.
