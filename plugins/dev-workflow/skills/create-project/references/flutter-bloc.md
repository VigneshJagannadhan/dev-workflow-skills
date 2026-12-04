Contents: Packages - State and cubit - Page - Router - Composition root - App and main - Tests - Conventions

# Bloc / Cubit

Paths are for Clean Architecture; see `flutter-architectures.md` for the others. In MVVM and Feature-first there is no use case: the cubit takes `ProductsRepository` and calls `getProducts()`.

## Packages

- Dependencies: `flutter_bloc`, `go_router`
- Dev dependencies: `bloc_test`. Add `mocktail` later only when a hand-written fake is not enough.

## State and cubit

`lib/features/products/presentation/cubit/products_state.dart`

```dart
import 'package:shop_app/features/products/domain/entities/product.dart';

sealed class ProductsState {
  const ProductsState();
}

final class ProductsInitial extends ProductsState {
  const ProductsInitial();
}

final class ProductsLoading extends ProductsState {
  const ProductsLoading();
}

final class ProductsLoaded extends ProductsState {
  const ProductsLoaded(this.products);
  final List<Product> products;
}

final class ProductsError extends ProductsState {
  const ProductsError(this.message);
  final String message;
}
```

`lib/features/products/presentation/cubit/products_cubit.dart`

```dart
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:shop_app/core/utils/result.dart';
import 'package:shop_app/features/products/domain/usecases/get_products.dart';
import 'package:shop_app/features/products/presentation/cubit/products_state.dart';

class ProductsCubit extends Cubit<ProductsState> {
  ProductsCubit(this._getProducts) : super(const ProductsInitial());

  final GetProducts _getProducts;

  Future<void> load() async {
    emit(const ProductsLoading());
    final result = await _getProducts();
    emit(switch (result) {
      Success(:final value) => ProductsLoaded(value),
      Failure(:final error) => ProductsError(error.message),
    });
  }
}
```

Use a `Bloc` with event classes instead of a `Cubit` only when the user asked for Bloc events, or a screen needs event transformations (debounce, restartable).

## Page

`lib/features/products/presentation/pages/products_page.dart`

```dart
import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:shop_app/features/products/presentation/cubit/products_cubit.dart';
import 'package:shop_app/features/products/presentation/cubit/products_state.dart';

class ProductsPage extends StatelessWidget {
  const ProductsPage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Products')),
      body: BlocBuilder<ProductsCubit, ProductsState>(
        builder: (context, state) => switch (state) {
          ProductsInitial() ||
          ProductsLoading() => const Center(child: CircularProgressIndicator()),
          ProductsLoaded(:final products) => ListView.builder(
            itemCount: products.length,
            itemBuilder: (context, index) => ListTile(title: Text(products[index].name)),
          ),
          ProductsError(:final message) => Center(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(message),
                TextButton(
                  onPressed: () => context.read<ProductsCubit>().load(),
                  child: const Text('Retry'),
                ),
              ],
            ),
          ),
        },
      ),
    );
  }
}
```

## Router

`lib/app/router.dart`. Each route creates its cubit with `BlocProvider`, so the cubit is closed when the route is removed:

```dart
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:shop_app/features/products/domain/repositories/products_repository.dart';
import 'package:shop_app/features/products/domain/usecases/get_products.dart';
import 'package:shop_app/features/products/presentation/cubit/products_cubit.dart';
import 'package:shop_app/features/products/presentation/pages/products_page.dart';

abstract final class AppRoutes {
  static const products = '/';
}

GoRouter createRouter() => GoRouter(
  initialLocation: AppRoutes.products,
  routes: [
    GoRoute(
      path: AppRoutes.products,
      builder: (context, state) => BlocProvider(
        create: (context) =>
            ProductsCubit(GetProducts(context.read<ProductsRepository>()))..load(),
        child: const ProductsPage(),
      ),
    ),
  ],
);
```

## Composition root

`lib/app/dependencies.dart`. Use `ProductsRemoteDataSource` when the API exists, or `const ProductsRepositoryImpl(ProductsSampleDataSource())` until then. Outside Clean Architecture, register `ProductsRepositoryRemote` or `ProductsRepositorySample` as the table in `flutter-architectures.md` ("Repositories outside Clean Architecture") shows:

```dart
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:shop_app/core/config/app_config.dart';
import 'package:shop_app/core/network/api_client.dart';
import 'package:shop_app/features/products/data/datasources/products_remote_data_source.dart';
import 'package:shop_app/features/products/data/repositories/products_repository_impl.dart';
import 'package:shop_app/features/products/domain/repositories/products_repository.dart';

/// Creates app-wide objects once and makes them available below with context.read.
class AppDependencies extends StatelessWidget {
  const AppDependencies({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return MultiRepositoryProvider(
      providers: [
        RepositoryProvider(create: (_) => ApiClient(baseUrl: AppConfig.apiBaseUrl)),
        RepositoryProvider<ProductsRepository>(
          create: (context) =>
              ProductsRepositoryImpl(ProductsRemoteDataSource(context.read<ApiClient>())),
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

`test/features/products/presentation/cubit/products_cubit_test.dart`

```dart
import 'package:bloc_test/bloc_test.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shop_app/features/products/domain/usecases/get_products.dart';
import 'package:shop_app/features/products/presentation/cubit/products_cubit.dart';
import 'package:shop_app/features/products/presentation/cubit/products_state.dart';

import '../../../../helpers/fakes.dart';

void main() {
  blocTest<ProductsCubit, ProductsState>(
    'emits loading then loaded',
    build: () => ProductsCubit(GetProducts(FakeProductsRepository())),
    act: (cubit) => cubit.load(),
    expect: () => [isA<ProductsLoading>(), isA<ProductsLoaded>()],
  );

  blocTest<ProductsCubit, ProductsState>(
    'emits loading then error when the repository fails',
    build: () => ProductsCubit(GetProducts(FakeProductsRepository(fail: true))),
    act: (cubit) => cubit.load(),
    expect: () => [isA<ProductsLoading>(), isA<ProductsError>()],
  );
}
```

`test/app_test.dart`

```dart
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shop_app/app/app.dart';
import 'package:shop_app/app/router.dart';
import 'package:shop_app/features/products/domain/repositories/products_repository.dart';

import 'helpers/fakes.dart';

void main() {
  testWidgets('shows products from the repository', (tester) async {
    await tester.pumpWidget(
      RepositoryProvider<ProductsRepository>.value(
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

- One cubit per screen or flow. States are `sealed` classes, so a `switch` in the UI must handle every state.
- Cubits never import Flutter widgets or `BuildContext`, and never call `ApiClient` directly.
- App-wide objects go in `AppDependencies`; screen-scoped cubits go in the route's `BlocProvider`.
