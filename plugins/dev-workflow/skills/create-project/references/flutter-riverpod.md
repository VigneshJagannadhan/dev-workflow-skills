Contents: Packages - Providers - View model - Page - App, router, and main - Tests - Conventions

# Riverpod

Paths are for Clean Architecture; see `flutter-architectures.md` for the others. In MVVM and Feature-first there is no use case: the view model reads `productsRepositoryProvider` and calls `getProducts()` directly (as below).

## Packages

- Dependencies: `flutter_riverpod`, `go_router`
- Dev dependencies: none beyond `flutter_test`. Add `mocktail` later only when a hand-written fake is not enough.

The code below uses plain providers, with no code generation. Use `riverpod_generator` only if the user chose code generation and wants it for providers too.

## Providers

`lib/app/providers.dart` is the composition root. Use `ProductsRemoteDataSource` when the API exists, or `const ProductsRepositoryImpl(ProductsSampleDataSource())` until then. Outside Clean Architecture, register `ProductsRepositoryRemote` or `ProductsRepositorySample` as the table in `flutter-architectures.md` ("Repositories outside Clean Architecture") shows:

```dart
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shop_app/core/config/app_config.dart';
import 'package:shop_app/core/network/api_client.dart';
import 'package:shop_app/features/products/data/datasources/products_remote_data_source.dart';
import 'package:shop_app/features/products/data/repositories/products_repository_impl.dart';
import 'package:shop_app/features/products/domain/repositories/products_repository.dart';

final apiClientProvider = Provider<ApiClient>(
  (ref) => ApiClient(baseUrl: AppConfig.apiBaseUrl),
);

final productsRepositoryProvider = Provider<ProductsRepository>(
  (ref) => ProductsRepositoryImpl(ProductsRemoteDataSource(ref.watch(apiClientProvider))),
);
```

## View model

`lib/features/products/presentation/providers/products_view_model.dart`

```dart
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shop_app/app/providers.dart';
import 'package:shop_app/core/utils/result.dart';
import 'package:shop_app/features/products/domain/entities/product.dart';

final productsViewModelProvider =
    AsyncNotifierProvider<ProductsViewModel, List<Product>>(
      ProductsViewModel.new,
      // Riverpod 3 retries failed providers automatically, which keeps the
      // screen loading for many seconds. Show the error and let the user retry.
      retry: (retryCount, error) => null,
    );

class ProductsViewModel extends AsyncNotifier<List<Product>> {
  @override
  Future<List<Product>> build() async {
    final result = await ref.watch(productsRepositoryProvider).getProducts();
    return switch (result) {
      Success(:final value) => value,
      Failure(:final error) => throw error,
    };
  }

  Future<void> refresh() async {
    ref.invalidateSelf();
    await future;
  }
}
```

In Clean Architecture with use cases, add `final getProductsProvider = Provider((ref) => GetProducts(ref.watch(productsRepositoryProvider)));` to `providers.dart` and call it from `build()`.

## Page

`lib/features/products/presentation/pages/products_page.dart`

```dart
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shop_app/core/error/app_exception.dart';
import 'package:shop_app/features/products/presentation/providers/products_view_model.dart';

class ProductsPage extends ConsumerWidget {
  const ProductsPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final products = ref.watch(productsViewModelProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Products')),
      body: switch (products) {
        AsyncData(:final value) => ListView.builder(
          itemCount: value.length,
          itemBuilder: (context, index) => ListTile(title: Text(value[index].name)),
        ),
        AsyncError(:final error) => Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(error is AppException ? error.message : 'Something went wrong.'),
              TextButton(
                onPressed: () => ref.read(productsViewModelProvider.notifier).refresh(),
                child: const Text('Retry'),
              ),
            ],
          ),
        ),
        _ => const Center(child: CircularProgressIndicator()),
      },
    );
  }
}
```

## App, router, and main

`lib/app/router.dart`. The router is a provider so redirects can watch other providers (for example the sign-in state):

```dart
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:shop_app/features/products/presentation/pages/products_page.dart';

abstract final class AppRoutes {
  static const products = '/';
}

final routerProvider = Provider<GoRouter>(
  (ref) => GoRouter(
    initialLocation: AppRoutes.products,
    routes: [
      GoRoute(path: AppRoutes.products, builder: (context, state) => const ProductsPage()),
    ],
  ),
);
```

`lib/app/app.dart`

```dart
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shop_app/app/router.dart';
import 'package:shop_app/core/theme/app_theme.dart';

class App extends ConsumerWidget {
  const App({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return MaterialApp.router(
      title: 'Shop App',
      theme: AppTheme.light,
      darkTheme: AppTheme.dark,
      routerConfig: ref.watch(routerProvider),
    );
  }
}
```

`lib/main.dart`

```dart
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shop_app/app/app.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const ProviderScope(child: App()));
}
```

## Tests

`test/features/products/presentation/providers/products_view_model_test.dart`

```dart
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shop_app/app/providers.dart';
import 'package:shop_app/core/error/app_exception.dart';
import 'package:shop_app/features/products/presentation/providers/products_view_model.dart';

import '../../../../helpers/fakes.dart';

ProviderContainer _container({bool fail = false}) {
  final container = ProviderContainer(
    overrides: [
      productsRepositoryProvider.overrideWithValue(FakeProductsRepository(fail: fail)),
    ],
  );
  addTearDown(container.dispose);
  return container;
}

void main() {
  test('loads products from the repository', () async {
    final products = await _container().read(productsViewModelProvider.future);

    expect(products.single.name, 'Coffee');
  });

  test('reports the repository error without retrying', () async {
    final container = _container(fail: true);
    final subscription = container.listen(productsViewModelProvider, (_, _) {});
    addTearDown(subscription.close);

    await expectLater(
      container.read(productsViewModelProvider.future),
      throwsA(isA<NetworkException>()),
    );
  }, timeout: const Timeout(Duration(seconds: 5)));
}
```

`test/app_test.dart`

```dart
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shop_app/app/app.dart';
import 'package:shop_app/app/providers.dart';

import 'helpers/fakes.dart';

void main() {
  testWidgets('shows products from the repository', (tester) async {
    await tester.pumpWidget(
      ProviderScope(
        overrides: [productsRepositoryProvider.overrideWithValue(FakeProductsRepository())],
        child: const App(),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Coffee'), findsOneWidget);
    expect(find.byType(ListTile), findsOneWidget);
  });
}
```

## Conventions

- Use `ref.watch` in `build` methods and provider bodies, and `ref.read` in callbacks such as `onPressed`.
- App-wide providers (clients, repositories) live in `lib/app/providers.dart`; screen state lives next to its screen.
- Tests replace dependencies with `overrides`, never by changing global state.
- Repositories return `Result`; `build()` turns a `Failure` into a thrown `AppException` because `AsyncValue` carries errors that way. The page shows `AsyncError` with a Retry button.
- Riverpod 3 retries failing providers by default. Every provider that loads data for a screen sets `retry: (retryCount, error) => null` so errors show right away; the error test above fails (times out) without it.
