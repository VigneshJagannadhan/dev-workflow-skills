Contents: Packages - Controller - Binding - View - Routes - Initial binding, app, and main - Tests - Conventions

# GetX

Paths are for the GetX pattern; see `flutter-architectures.md` for the others. The core files from `flutter-code.md` go under `lib/app/core/`. The model and repositories come from "Repositories outside Clean Architecture" in `flutter-architectures.md`, under `lib/app/data/models/` and `lib/app/data/repositories/`.

## Packages

- Dependencies: `get`
- Dev dependencies: none beyond `flutter_test`. Add `mocktail` later only when a hand-written fake is not enough.

GetX handles routing and dependencies too; do not add go_router or another service locator.

## Controller

`lib/app/modules/products/controllers/products_controller.dart`

```dart
import 'package:get/get.dart';
import 'package:shop_app/app/core/utils/result.dart';
import 'package:shop_app/app/data/models/product.dart';
import 'package:shop_app/app/data/repositories/products_repository.dart';

class ProductsController extends GetxController {
  ProductsController(this._repository);

  final ProductsRepository _repository;

  final products = <Product>[].obs;
  final isLoading = false.obs;
  final errorMessage = RxnString();

  @override
  void onInit() {
    super.onInit();
    load();
  }

  Future<void> load() async {
    isLoading.value = true;
    errorMessage.value = null;
    final result = await _repository.getProducts();
    switch (result) {
      case Success(:final value):
        products.assignAll(value);
      case Failure(:final error):
        errorMessage.value = error.message;
    }
    isLoading.value = false;
  }
}
```

## Binding

`lib/app/modules/products/bindings/products_binding.dart`

```dart
import 'package:get/get.dart';
import 'package:shop_app/app/data/repositories/products_repository.dart';
import 'package:shop_app/app/modules/products/controllers/products_controller.dart';

class ProductsBinding extends Bindings {
  @override
  void dependencies() {
    Get.lazyPut(() => ProductsController(Get.find<ProductsRepository>()));
  }
}
```

## View

`lib/app/modules/products/views/products_view.dart`

```dart
import 'package:flutter/material.dart';
import 'package:get/get.dart';
import 'package:shop_app/app/modules/products/controllers/products_controller.dart';

class ProductsView extends GetView<ProductsController> {
  const ProductsView({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Products')),
      body: Obx(() {
        final errorMessage = controller.errorMessage.value;
        if (controller.isLoading.value) {
          return const Center(child: CircularProgressIndicator());
        }
        if (errorMessage != null) {
          return Center(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(errorMessage),
                TextButton(onPressed: controller.load, child: const Text('Retry')),
              ],
            ),
          );
        }
        return ListView.builder(
          itemCount: controller.products.length,
          itemBuilder: (context, index) => ListTile(title: Text(controller.products[index].name)),
        );
      }),
    );
  }
}
```

## Routes

`lib/app/routes/app_routes.dart`

```dart
abstract final class Routes {
  static const products = '/';
}
```

`lib/app/routes/app_pages.dart`

```dart
import 'package:get/get.dart';
import 'package:shop_app/app/modules/products/bindings/products_binding.dart';
import 'package:shop_app/app/modules/products/views/products_view.dart';
import 'package:shop_app/app/routes/app_routes.dart';

abstract final class AppPages {
  static final pages = [
    GetPage(name: Routes.products, page: () => const ProductsView(), binding: ProductsBinding()),
  ];
}
```

## Initial binding, app, and main

`lib/app/initial_binding.dart` is the composition root. Use `ProductsRemoteDataSource` when the API exists, or `const ProductsRepositoryImpl(ProductsSampleDataSource())` until then. Outside Clean Architecture, register `ProductsRepositoryRemote` or `ProductsRepositorySample` as the table in `flutter-architectures.md` ("Repositories outside Clean Architecture") shows:

```dart
import 'package:get/get.dart';
import 'package:shop_app/app/core/config/app_config.dart';
import 'package:shop_app/app/core/network/api_client.dart';
import 'package:shop_app/app/data/repositories/products_repository.dart';
import 'package:shop_app/app/data/repositories/products_repository_remote.dart';

/// App-wide objects, registered once at startup.
class InitialBinding extends Bindings {
  @override
  void dependencies() {
    Get.put(ApiClient(baseUrl: AppConfig.apiBaseUrl), permanent: true);
    Get.put<ProductsRepository>(
      ProductsRepositoryRemote(Get.find<ApiClient>()),
      permanent: true,
    );
  }
}
```

`lib/app/app.dart`

```dart
import 'package:flutter/material.dart';
import 'package:get/get.dart';
import 'package:shop_app/app/core/theme/app_theme.dart';
import 'package:shop_app/app/routes/app_pages.dart';
import 'package:shop_app/app/routes/app_routes.dart';

class App extends StatelessWidget {
  const App({super.key, this.initialBinding});

  /// App-wide dependencies. Tests pass null and register fakes with Get.put first.
  final Bindings? initialBinding;

  @override
  Widget build(BuildContext context) {
    return GetMaterialApp(
      title: 'Shop App',
      theme: AppTheme.light,
      darkTheme: AppTheme.dark,
      initialBinding: initialBinding,
      initialRoute: Routes.products,
      getPages: AppPages.pages,
    );
  }
}
```

`lib/main.dart`

```dart
import 'package:flutter/widgets.dart';
import 'package:shop_app/app/app.dart';
import 'package:shop_app/app/initial_binding.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(App(initialBinding: InitialBinding()));
}
```

## Tests

`test/app/modules/products/controllers/products_controller_test.dart`

```dart
import 'package:flutter_test/flutter_test.dart';
import 'package:shop_app/app/modules/products/controllers/products_controller.dart';

import '../../../../helpers/fakes.dart';

void main() {
  test('load sets the error message when the repository fails', () async {
    final controller = ProductsController(FakeProductsRepository(fail: true));

    await controller.load();

    expect(controller.errorMessage.value, isNotNull);
    expect(controller.products, isEmpty);
  });
}
```

`test/app_test.dart`

```dart
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';
import 'package:shop_app/app/app.dart';
import 'package:shop_app/app/data/repositories/products_repository.dart';

import 'helpers/fakes.dart';

void main() {
  setUp(() => Get.testMode = true);
  tearDown(Get.reset);

  testWidgets('shows products from the repository', (tester) async {
    Get.put<ProductsRepository>(FakeProductsRepository());

    await tester.pumpWidget(const App());
    await tester.pumpAndSettle();

    expect(find.text('Coffee'), findsOneWidget);
  });
}
```

## Conventions

- Call `Get.find` only in bindings, never in controllers, repositories, or widgets; pass dependencies through constructors so tests can use fakes.
- One binding per route. App-wide services go in `InitialBinding` with `permanent: true`.
- Controllers never import widgets; views use `Obx` around the smallest widget that changes.
