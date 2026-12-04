Contents: Packages - View model - Page - Router - Composition root - App and main - Tests - Conventions

# Provider

Paths are for Clean Architecture; see `flutter-architectures.md` for the others. This is the `ChangeNotifier` view model style the Flutter team's architecture guide uses. Without a use case (MVVM, Feature-first), the view model takes `ProductsRepository`, as below.

## Packages

- Dependencies: `provider`, `go_router`
- Dev dependencies: none beyond `flutter_test`. Add `mocktail` later only when a hand-written fake is not enough.

## View model

`lib/features/products/presentation/view_models/products_view_model.dart`

```dart
import 'package:flutter/foundation.dart';
import 'package:shop_app/core/utils/result.dart';
import 'package:shop_app/features/products/domain/entities/product.dart';
import 'package:shop_app/features/products/domain/repositories/products_repository.dart';

class ProductsViewModel extends ChangeNotifier {
  ProductsViewModel(this._repository);

  final ProductsRepository _repository;

  bool _isLoading = false;
  List<Product> _products = const [];
  String? _errorMessage;

  bool get isLoading => _isLoading;
  List<Product> get products => _products;
  String? get errorMessage => _errorMessage;

  Future<void> load() async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();
    final result = await _repository.getProducts();
    switch (result) {
      case Success(:final value):
        _products = value;
      case Failure(:final error):
        _errorMessage = error.message;
    }
    _isLoading = false;
    notifyListeners();
  }
}
```

In Clean Architecture with use cases, the view model takes `GetProducts` instead and calls `_getProducts()`.

## Page

`lib/features/products/presentation/pages/products_page.dart`

```dart
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:shop_app/features/products/presentation/view_models/products_view_model.dart';

class ProductsPage extends StatelessWidget {
  const ProductsPage({super.key});

  @override
  Widget build(BuildContext context) {
    final viewModel = context.watch<ProductsViewModel>();
    final errorMessage = viewModel.errorMessage;
    return Scaffold(
      appBar: AppBar(title: const Text('Products')),
      body: viewModel.isLoading
          ? const Center(child: CircularProgressIndicator())
          : errorMessage != null
          ? Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(errorMessage),
                  TextButton(onPressed: viewModel.load, child: const Text('Retry')),
                ],
              ),
            )
          : ListView.builder(
              itemCount: viewModel.products.length,
              itemBuilder: (context, index) =>
                  ListTile(title: Text(viewModel.products[index].name)),
            ),
    );
  }
}
```

## Router

`lib/app/router.dart`. Each route creates its view model, so it is disposed with the route:

```dart
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:shop_app/features/products/domain/repositories/products_repository.dart';
import 'package:shop_app/features/products/presentation/pages/products_page.dart';
import 'package:shop_app/features/products/presentation/view_models/products_view_model.dart';

abstract final class AppRoutes {
  static const products = '/';
}

GoRouter createRouter() => GoRouter(
  initialLocation: AppRoutes.products,
  routes: [
    GoRoute(
      path: AppRoutes.products,
      builder: (context, state) => ChangeNotifierProvider(
        create: (context) => ProductsViewModel(context.read<ProductsRepository>())..load(),
        child: const ProductsPage(),
      ),
    ),
  ],
);
```

## Composition root

`lib/app/dependencies.dart`. Shown with the sample data source; when the API exists, add `Provider(create: (_) => ApiClient(baseUrl: AppConfig.apiBaseUrl))` first and use `ProductsRepositoryImpl(ProductsRemoteDataSource(context.read<ApiClient>()))`. Outside Clean Architecture, register `ProductsRepositoryRemote` or `ProductsRepositorySample` as the table in `flutter-architectures.md` ("Repositories outside Clean Architecture") shows:

```dart
import 'package:flutter/widgets.dart';
import 'package:provider/provider.dart';
import 'package:shop_app/features/products/data/datasources/products_sample_data_source.dart';
import 'package:shop_app/features/products/data/repositories/products_repository_impl.dart';
import 'package:shop_app/features/products/domain/repositories/products_repository.dart';

/// Creates app-wide objects once and makes them available below with context.read.
class AppDependencies extends StatelessWidget {
  const AppDependencies({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        Provider<ProductsRepository>(
          create: (context) => const ProductsRepositoryImpl(ProductsSampleDataSource()),
        ),
      ],
      child: child,
    );
  }
}
```

## App and main

`lib/app/app.dart`

```dart
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:shop_app/core/theme/app_theme.dart';

class App extends StatelessWidget {
  const App({super.key, required this.router});

  final GoRouter router;

  @override
  Widget build(BuildContext context) {
    return MaterialApp.router(
      title: 'Shop App',
      theme: AppTheme.light,
      darkTheme: AppTheme.dark,
      routerConfig: router,
    );
  }
}
```

`lib/main.dart`

```dart
import 'package:flutter/widgets.dart';
import 'package:shop_app/app/app.dart';
import 'package:shop_app/app/dependencies.dart';
import 'package:shop_app/app/router.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(AppDependencies(child: App(router: createRouter())));
}
```

## Tests

`test/features/products/presentation/view_models/products_view_model_test.dart`

```dart
import 'package:flutter_test/flutter_test.dart';
import 'package:shop_app/features/products/presentation/view_models/products_view_model.dart';

import '../../../../helpers/fakes.dart';

void main() {
  test('load fills products and clears loading', () async {
    final viewModel = ProductsViewModel(FakeProductsRepository());

    await viewModel.load();

    expect(viewModel.isLoading, isFalse);
    expect(viewModel.products, hasLength(1));
    expect(viewModel.errorMessage, isNull);
  });

  test('load sets the error message when the repository fails', () async {
    final viewModel = ProductsViewModel(FakeProductsRepository(fail: true));

    await viewModel.load();

    expect(viewModel.isLoading, isFalse);
    expect(viewModel.errorMessage, isNotNull);
  });
}
```

`test/app_test.dart`

```dart
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';
import 'package:shop_app/app/app.dart';
import 'package:shop_app/app/router.dart';
import 'package:shop_app/features/products/domain/repositories/products_repository.dart';

import 'helpers/fakes.dart';

void main() {
  testWidgets('shows products from the repository', (tester) async {
    await tester.pumpWidget(
      Provider<ProductsRepository>.value(
        value: FakeProductsRepository(),
        child: App(router: createRouter()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Coffee'), findsOneWidget);
  });
}
```

## Conventions

- Use `context.watch` in `build` methods and `context.read` in callbacks.
- View models never import widgets or hold a `BuildContext`.
- App-wide objects go in `AppDependencies`; screen view models go in the route's `ChangeNotifierProvider`.
