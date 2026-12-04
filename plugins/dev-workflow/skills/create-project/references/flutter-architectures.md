Contents: Shared parts - Clean Architecture - MVVM - Feature-first - GetX pattern - Where each code file goes - Repositories outside Clean Architecture - Names and folders per architecture - Adding a feature

# Flutter architectures

Folder trees for a project with one example feature called `products`. Replace `products` with the project's example feature, and leave out folders for features that were not chosen.

## Shared parts

Every architecture has:

- `lib/main.dart`: startup only (bindings, dependencies, `runApp`). No widgets beyond the root.
- A composition root in `lib/app/` (GetX: `lib/app/initial_binding.dart`) that creates the `ApiClient` and repositories. It is the only place that knows which implementation backs each interface, so tests can swap in fakes.
- `env/dev.json` (plus `staging.json` and `prod.json` with the Environments feature), `docs/ARCHITECTURE.md`, and `test/` mirroring `lib/` with shared fakes in `test/helpers/fakes.dart`.

The dependency rule for all of them: widgets never import data sources, `ApiClient`, or HTTP and storage packages. They talk to a state holder, which talks to repositories (or use cases).

## Clean Architecture

Feature-first, with data, domain, and presentation layers inside each feature. Best for large, long-lived apps and teams: strict boundaries, more files.

```
lib/
  main.dart
  app/
    app.dart                    MaterialApp.router: theme, router, localization
    router.dart                 route names and the router
    dependencies.dart           composition root (Riverpod: providers.dart)
  core/
    config/app_config.dart
    error/app_exception.dart
    network/api_client.dart
    theme/app_theme.dart
    utils/app_logger.dart
    utils/result.dart
    services/                   app-wide services: push, deep links, connectivity, storage
    widgets/                    widgets used by two or more features
  features/
    products/
      data/
        datasources/products_remote_data_source.dart
        models/product_model.dart          API JSON shape, converts to the entity
        repositories/products_repository_impl.dart
      domain/
        entities/product.dart              plain Dart, no Flutter or package imports
        repositories/products_repository.dart   interface
        usecases/get_products.dart         one business action per class
      presentation/
        <state holder folder>/
        pages/products_page.dart
        widgets/
test/
  features/products/...         same paths as lib
  helpers/fakes.dart
```

Layer rule: presentation depends on domain, data depends on domain, and domain depends on nothing else in the app.

## MVVM

The structure from the Flutter team's app architecture guide (docs.flutter.dev/app-architecture): a UI layer of views and view models, and a data layer of repositories and services. Best default for most apps.

```
lib/
  main.dart
  app/
    app.dart
    router.dart
    dependencies.dart           composition root (Riverpod: providers.dart)
  config/app_config.dart
  data/
    services/api_client.dart    wraps an external API (HTTP, a plugin); no business logic
    repositories/products/
      products_repository.dart          interface
      products_repository_remote.dart   implementation using services
      products_repository_sample.dart   sample data until the API exists
  domain/
    models/product.dart         app models with fromJson (add use_cases/ only when logic spans repositories)
  ui/
    core/
      themes/app_theme.dart
      widgets/                  shared widgets
    products/
      view_models/products_view_model.dart   (Bloc: products_cubit.dart and products_state.dart)
      widgets/products_screen.dart
  utils/
    app_exception.dart
    app_logger.dart
    result.dart
test/
  data/repositories/products/...
  ui/products/...
  helpers/fakes.dart
```

No use cases by default: the view model calls the repository directly.

## Feature-first

Each feature folder holds its data and UI, with no domain layer. Best for small apps and prototypes: few files, easy to grow into Clean Architecture later.

```
lib/
  main.dart
  app/
    app.dart
    router.dart
    dependencies.dart           (Riverpod: providers.dart)
  core/
    config/  error/  network/  theme/  utils/  services/  widgets/
  features/
    products/
      data/
        product.dart                    model with fromJson, used by the UI too
        products_repository.dart        interface
        products_repository_remote.dart
        products_repository_sample.dart
      presentation/
        products_cubit.dart | products_view_model.dart | products_controller.dart
        products_page.dart
        widgets/
test/
  features/products/...
  helpers/fakes.dart
```

## GetX pattern

The module layout GetX projects usually use. Offer it only with GetX.

```
lib/
  main.dart
  app/
    app.dart                    GetMaterialApp
    initial_binding.dart        app-wide dependencies (composition root)
    core/
      config/  error/  network/  theme/  utils/  services/  widgets/
    data/
      models/product.dart
      repositories/products_repository.dart          interface
      repositories/products_repository_remote.dart
      repositories/products_repository_sample.dart
    modules/
      products/
        bindings/products_binding.dart
        controllers/products_controller.dart
        views/products_view.dart
    routes/
      app_routes.dart           route name constants
      app_pages.dart            GetPage list
test/
  app/modules/products/...
  helpers/fakes.dart
```

## Where each code file goes

The code in `flutter-code.md` is written for Clean Architecture. Move files as shown and fix the imports.

| File | Clean Architecture | MVVM | Feature-first | GetX pattern |
|---|---|---|---|---|
| `result.dart`, `app_logger.dart` | `core/utils/` | `utils/` | `core/utils/` | `app/core/utils/` |
| `app_exception.dart` | `core/error/` | `utils/` | `core/error/` | `app/core/error/` |
| `app_config.dart` | `core/config/` | `config/` | `core/config/` | `app/core/config/` |
| `app_theme.dart` | `core/theme/` | `ui/core/themes/` | `core/theme/` | `app/core/theme/` |
| `api_client.dart` | `core/network/` | `data/services/` | `core/network/` | `app/core/network/` |
| `product.dart` | `domain/entities/` | `domain/models/` | `data/` | `app/data/models/` |
| `product_model.dart` | `data/models/` | merge into `product.dart` | merge into `product.dart` | merge into `product.dart` |
| `products_data_source.dart`, `products_remote_data_source.dart`, `products_sample_data_source.dart` | `data/datasources/` | replaced by the two repositories below | same as MVVM | same as MVVM |
| `products_repository.dart` (interface) | `domain/repositories/` | `data/repositories/products/` | `data/` | `app/data/repositories/` |
| `products_repository_impl.dart` | `data/repositories/` | replaced by `products_repository_remote.dart` and `products_repository_sample.dart` | same as MVVM | same as MVVM |
| `get_products.dart` | `domain/usecases/` | leave out | leave out | leave out |
| `products_repository_impl_test.dart` | `test/features/products/data/repositories/` | replaced by the model test below | same as MVVM | same as MVVM |

"Merge into `product.dart`" means one `Product` class with `fromJson` and `toJson` and no `toEntity`. Without a use case, the state holder takes the repository and calls `getProducts()`. `test/helpers/fakes.dart` imports `Product` and `ProductsRepository` from their paths in the chosen layout.

## Repositories outside Clean Architecture

MVVM, Feature-first, and the GetX pattern have no data source layer: the repository talks to `ApiClient` itself. Paths below are MVVM; move them as the table shows.

`lib/domain/models/product.dart`

```dart
class Product {
  const Product({required this.id, required this.name});

  factory Product.fromJson(Map<String, dynamic> json) =>
      Product(id: json['id'] as String, name: json['name'] as String);

  final String id;
  final String name;

  Map<String, dynamic> toJson() => {'id': id, 'name': name};
}
```

`lib/data/repositories/products/products_repository.dart`

```dart
import 'package:shop_app/domain/models/product.dart';
import 'package:shop_app/utils/result.dart';

/// The contract the rest of the app depends on; tests replace it with a fake.
abstract interface class ProductsRepository {
  Future<Result<List<Product>>> getProducts();
}
```

`lib/data/repositories/products/products_repository_remote.dart`

```dart
import 'package:shop_app/data/repositories/products/products_repository.dart';
import 'package:shop_app/data/services/api_client.dart';
import 'package:shop_app/domain/models/product.dart';
import 'package:shop_app/utils/result.dart';

class ProductsRepositoryRemote implements ProductsRepository {
  const ProductsRepositoryRemote(this._client);

  final ApiClient _client;

  // TODO(setup): replace '/products' with the real endpoint.
  @override
  Future<Result<List<Product>>> getProducts() => _client.get(
    '/products',
    parse: (json) => (json as List<dynamic>)
        .map((item) => Product.fromJson(item as Map<String, dynamic>))
        .toList(),
  );
}
```

`lib/data/repositories/products/products_repository_sample.dart`

```dart
import 'package:shop_app/data/repositories/products/products_repository.dart';
import 'package:shop_app/domain/models/product.dart';
import 'package:shop_app/utils/result.dart';

/// Sample data so the app runs before the API exists.
/// TODO(setup): use ProductsRepositoryRemote in the composition root instead.
class ProductsRepositorySample implements ProductsRepository {
  const ProductsRepositorySample();

  @override
  Future<Result<List<Product>>> getProducts() async {
    await Future<void>.delayed(const Duration(milliseconds: 300));
    return const Success([
      Product(id: '1', name: 'Sample product 1'),
      Product(id: '2', name: 'Sample product 2'),
    ]);
  }
}
```

`test/domain/models/product_test.dart`

```dart
import 'package:flutter_test/flutter_test.dart';
import 'package:shop_app/domain/models/product.dart';

void main() {
  test('fromJson and toJson round-trip', () {
    final json = {'id': '1', 'name': 'Coffee'};

    final product = Product.fromJson(json);

    expect((product.id, product.name), ('1', 'Coffee'));
    expect(product.toJson(), json);
  });
}
```

The composition root (in the state management file) then registers one of the two repositories:

| State management | Remote (API exists) | Sample (until then) |
|---|---|---|
| Bloc | `RepositoryProvider<ProductsRepository>(create: (context) => ProductsRepositoryRemote(context.read<ApiClient>()))` | `RepositoryProvider<ProductsRepository>(create: (_) => const ProductsRepositorySample())` |
| Riverpod | `Provider<ProductsRepository>((ref) => ProductsRepositoryRemote(ref.watch(apiClientProvider)))` | `Provider<ProductsRepository>((ref) => const ProductsRepositorySample())` |
| Provider | `Provider<ProductsRepository>(create: (context) => ProductsRepositoryRemote(context.read<ApiClient>()))` | `Provider<ProductsRepository>(create: (_) => const ProductsRepositorySample())` |
| GetX | `Get.put<ProductsRepository>(ProductsRepositoryRemote(Get.find<ApiClient>()), permanent: true)` | `Get.put<ProductsRepository>(const ProductsRepositorySample(), permanent: true)` |

## Names and folders per architecture

The state management files use Clean Architecture names. Use these instead in the other layouts:

| | Clean Architecture | MVVM | Feature-first | GetX pattern |
|---|---|---|---|---|
| Screen file and class | `presentation/pages/products_page.dart`, `ProductsPage` | `ui/products/widgets/products_screen.dart`, `ProductsScreen` | `presentation/products_page.dart`, `ProductsPage` | `modules/products/views/products_view.dart`, `ProductsView` |
| State holder folder | Bloc `cubit/` (`bloc/` with events), Riverpod `providers/`, Provider `view_models/`, GetX `controllers/` and `bindings/` | `ui/products/view_models/` for every library | `presentation/` (no subfolder) | `modules/products/controllers/` and `bindings/` |
| Tests | mirror `lib/` under `test/` | mirror `lib/` under `test/` | mirror `lib/` under `test/` | mirror `lib/` under `test/` |

## Adding a feature

Put the steps for the project's architecture in `docs/ARCHITECTURE.md`, with the real folder names and the composition root file.

**Clean Architecture**

1. Create `lib/features/<feature>/` with `data/`, `domain/`, and `presentation/`.
2. Domain: the entity, the repository interface, and one use case per action.
3. Data: the model (`fromJson`, `toEntity`), the data source using `ApiClient`, and the repository implementation that returns `Result`.
4. Register the repository in the composition root.
5. Presentation: the state holder, the page, and its widgets.
6. Add the route.
7. Tests: the state holder and use cases with a fake repository; the repository with a fake data source.

**MVVM**

1. A new external API gets a service in `data/services/`.
2. Add the repository interface and implementation in `data/repositories/<feature>/`, and the models in `domain/models/`.
3. Register the repository in the composition root.
4. Add `ui/<feature>/view_models/` and `ui/<feature>/widgets/<feature>_screen.dart`.
5. Add the route.
6. Tests: the view model with a fake repository; the repository with a fake service.

**Feature-first**

1. Create `lib/features/<feature>/data/` (model, repository) and `presentation/` (state holder, page, widgets).
2. Register the repository in the composition root.
3. Add the route.
4. Tests: the state holder with a fake repository.

**GetX pattern**

1. Add the model, data source, and repository under `app/data/`.
2. Register app-wide repositories in `initial_binding.dart`.
3. Create `app/modules/<feature>/` with its binding, controller, and view.
4. Add the route name to `app_routes.dart` and the `GetPage` to `app_pages.dart`.
5. Tests: the controller with a fake repository.
