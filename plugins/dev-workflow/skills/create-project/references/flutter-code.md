Contents: How to use this file - Core files - Example feature - Test helpers - State management files

# Flutter code

Starting code for the files every project gets, and for the example feature. It was checked with `flutter analyze` (no issues) and `flutter test` on Flutter 3.44 with dio 5, http 1, go_router 18, flutter_bloc 9, flutter_riverpod 3, provider 6, and get 4.7.

## How to use this file

- Replace `shop_app` with the project name and `products`/`Product` with the example feature's name.
- Paths are for Clean Architecture. For other architectures, move files as `flutter-architectures.md` shows and fix the imports.
- If an installed package's major version differs from the one listed above, read its changelog in the local package cache and adapt the code. `flutter analyze` must stay clean.
- Apply the user's code conventions (step 9 of the skill) on top of this code.
- `dart format .` in Verify rewraps this code to 80 columns; that is expected.
- Without the example feature, leave out the "Example feature" files and the routes that use them; the app then starts on a simple home page.

## Core files

`lib/core/utils/result.dart`

```dart
import 'package:shop_app/core/error/app_exception.dart';

/// The outcome of an operation that can fail: [Success] with a value, or
/// [Failure] with an [AppException]. Handle both cases with a switch.
sealed class Result<T> {
  const Result();
}

final class Success<T> extends Result<T> {
  const Success(this.value);
  final T value;
}

final class Failure<T> extends Result<T> {
  const Failure(this.error);
  final AppException error;
}
```

`lib/core/error/app_exception.dart`

```dart
/// Errors the app knows how to show. Data sources convert library errors
/// (DioException, ClientException, platform errors) into one of these, so the
/// UI layer never depends on a networking or storage package.
sealed class AppException implements Exception {
  const AppException(this.message);
  final String message;

  @override
  String toString() => '$runtimeType: $message';
}

final class NetworkException extends AppException {
  const NetworkException([super.message = 'No internet connection.']);
}

final class RequestTimeoutException extends AppException {
  const RequestTimeoutException([super.message = 'The request timed out.']);
}

final class UnauthorizedException extends AppException {
  const UnauthorizedException([super.message = 'Your session has expired.']);
}

final class ServerException extends AppException {
  const ServerException(super.message, {this.statusCode});
  final int? statusCode;
}

final class CacheException extends AppException {
  const CacheException([super.message = 'Could not read saved data.']);
}

final class UnknownException extends AppException {
  const UnknownException([super.message = 'Something went wrong.']);
}
```

`lib/core/config/app_config.dart`

```dart
/// Build-time settings, passed with `--dart-define-from-file=env/<name>.json`.
/// They are compiled into the app and can be read by anyone who has it:
/// never put secrets (private API keys, signing keys) here.
abstract final class AppConfig {
  static const environment = String.fromEnvironment('ENV', defaultValue: 'dev');
  static const apiBaseUrl = String.fromEnvironment('API_BASE_URL');

  static bool get isProduction => environment == 'prod';
}
```

`env/dev.json` (and `staging.json`, `prod.json` with the Environments feature). JSON has no comments, so an unknown URL is an empty string plus a "Left for you" item; never a made-up URL. Put the URL the user gave in place of the empty string:

```json
{
  "ENV": "dev",
  "API_BASE_URL": ""
}
```

While `API_BASE_URL` is empty, wire the sample data source in the composition root. `ApiClient` asserts in debug builds that the URL is set, so a forgotten `--dart-define-from-file` fails loudly instead of sending requests nowhere.

`lib/core/utils/app_logger.dart`

```dart
import 'dart:developer' as developer;

/// App-wide logging. Messages appear in the debug console and DevTools.
/// Never log tokens, passwords, or personal data.
abstract final class AppLogger {
  static void info(String message) => developer.log(message, name: 'app');

  static void error(String message, [Object? error, StackTrace? stackTrace]) =>
      developer.log(message, name: 'app', level: 1000, error: error, stackTrace: stackTrace);
}
```

`lib/core/theme/app_theme.dart`

```dart
import 'package:flutter/material.dart';

/// Light and dark themes generated from one brand color.
abstract final class AppTheme {
  // TODO(setup): replace with the brand's primary color.
  static const _seedColor = Color(0xFF3F51B5);

  static ThemeData get light => ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: _seedColor),
      );

  static ThemeData get dark => ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: _seedColor, brightness: Brightness.dark),
      );
}
```

`lib/core/network/api_client.dart` with **Dio**:

```dart
import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:shop_app/core/error/app_exception.dart';
import 'package:shop_app/core/utils/app_logger.dart';
import 'package:shop_app/core/utils/result.dart';

/// Returns the current access token, or null when signed out.
typedef TokenProvider = Future<String?> Function();

/// The one place that talks HTTP. Repositories call [get] and [post] and get a
/// [Result] back; Dio types never leave this file.
class ApiClient {
  ApiClient({required String baseUrl, TokenProvider? tokenProvider, Dio? dio})
    : assert(
        baseUrl != '' || dio != null,
        'API_BASE_URL is empty: run with --dart-define-from-file=env/<name>.json',
      ),
      _dio =
          dio ??
          Dio(
            BaseOptions(
              baseUrl: baseUrl,
              connectTimeout: const Duration(seconds: 15),
              receiveTimeout: const Duration(seconds: 15),
            ),
          ) {
    if (tokenProvider != null) {
      _dio.interceptors.add(
        InterceptorsWrapper(
          onRequest: (options, handler) async {
            final token = await tokenProvider();
            if (token != null) {
              options.headers['Authorization'] = 'Bearer $token';
            }
            handler.next(options);
          },
        ),
      );
    }
    if (kDebugMode) {
      // requestHeader is off so tokens are never printed.
      _dio.interceptors.add(
        LogInterceptor(requestHeader: false, requestBody: true, responseBody: true),
      );
    }
  }

  final Dio _dio;

  Future<Result<T>> get<T>(
    String path, {
    Map<String, dynamic>? query,
    required T Function(Object? json) parse,
  }) => _send(() => _dio.get<Object?>(path, queryParameters: query), parse);

  Future<Result<T>> post<T>(
    String path, {
    Object? body,
    required T Function(Object? json) parse,
  }) => _send(() => _dio.post<Object?>(path, data: body), parse);

  Future<Result<T>> _send<T>(
    Future<Response<Object?>> Function() request,
    T Function(Object? json) parse,
  ) async {
    try {
      final response = await request();
      return Success(parse(response.data));
    } on DioException catch (e) {
      return Failure(_toAppException(e));
    } on TypeError catch (e, stackTrace) {
      // The response did not match the model: an API change or a parsing bug.
      AppLogger.error('Unexpected response shape', e, stackTrace);
      return const Failure(UnknownException('Unexpected response from the server.'));
    }
  }

  AppException _toAppException(DioException e) => switch (e.type) {
    DioExceptionType.connectionTimeout ||
    DioExceptionType.sendTimeout ||
    DioExceptionType.receiveTimeout => const RequestTimeoutException(),
    DioExceptionType.connectionError => const NetworkException(),
    DioExceptionType.badResponse when e.response?.statusCode == 401 =>
      const UnauthorizedException(),
    DioExceptionType.badResponse => ServerException(
      'Request failed (${e.response?.statusCode}).',
      statusCode: e.response?.statusCode,
    ),
    _ => const UnknownException(),
  };
}
```

`lib/core/network/api_client.dart` with **http** (same public API, so repositories do not change):

```dart
import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:shop_app/core/error/app_exception.dart';
import 'package:shop_app/core/utils/app_logger.dart';
import 'package:shop_app/core/utils/result.dart';

/// Returns the current access token, or null when signed out.
typedef TokenProvider = Future<String?> Function();

/// The one place that talks HTTP. Repositories call [get] and [post] and get a
/// [Result] back; http types never leave this file.
class ApiClient {
  ApiClient({required String baseUrl, TokenProvider? tokenProvider, http.Client? client})
    : assert(
        baseUrl != '',
        'API_BASE_URL is empty: run with --dart-define-from-file=env/<name>.json',
      ),
      _baseUri = Uri.parse(baseUrl),
      _getToken = tokenProvider,
      _client = client ?? http.Client();

  static const _timeout = Duration(seconds: 15);

  final Uri _baseUri;
  final TokenProvider? _getToken;
  final http.Client _client;

  Future<Result<T>> get<T>(
    String path, {
    Map<String, String>? query,
    required T Function(Object? json) parse,
  }) => _send((headers) => _client.get(_uri(path, query), headers: headers), parse);

  Future<Result<T>> post<T>(
    String path, {
    Object? body,
    required T Function(Object? json) parse,
  }) => _send(
    (headers) => _client.post(_uri(path), headers: headers, body: jsonEncode(body)),
    parse,
  );

  Uri _uri(String path, [Map<String, String>? query]) {
    final uri = _baseUri.resolve(path);
    return query == null ? uri : uri.replace(queryParameters: query);
  }

  Future<Result<T>> _send<T>(
    Future<http.Response> Function(Map<String, String> headers) request,
    T Function(Object? json) parse,
  ) async {
    final headers = {'Content-Type': 'application/json', 'Accept': 'application/json'};
    final token = await _getToken?.call();
    if (token != null) headers['Authorization'] = 'Bearer $token';
    try {
      final response = await request(headers).timeout(_timeout);
      final status = response.statusCode;
      if (status == 401) return const Failure(UnauthorizedException());
      if (status < 200 || status >= 300) {
        return Failure(ServerException('Request failed ($status).', statusCode: status));
      }
      return Success(parse(response.body.isEmpty ? null : jsonDecode(response.body)));
    } on TimeoutException {
      return const Failure(RequestTimeoutException());
    } on http.ClientException {
      return const Failure(NetworkException());
    } on FormatException catch (e, stackTrace) {
      AppLogger.error('Response is not valid JSON', e, stackTrace);
      return const Failure(UnknownException('Unexpected response from the server.'));
    } on TypeError catch (e, stackTrace) {
      AppLogger.error('Unexpected response shape', e, stackTrace);
      return const Failure(UnknownException('Unexpected response from the server.'));
    }
  }
}
```

## Example feature

`lib/features/products/domain/entities/product.dart`

```dart
/// What the app means by a product, independent of how the API sends it.
class Product {
  const Product({required this.id, required this.name});

  final String id;
  final String name;
}
```

`lib/features/products/domain/repositories/products_repository.dart`

```dart
import 'package:shop_app/core/utils/result.dart';
import 'package:shop_app/features/products/domain/entities/product.dart';

/// The contract the rest of the app depends on. The data layer implements it,
/// and tests replace it with a fake.
abstract interface class ProductsRepository {
  Future<Result<List<Product>>> getProducts();
}
```

`lib/features/products/domain/usecases/get_products.dart`

```dart
import 'package:shop_app/core/utils/result.dart';
import 'package:shop_app/features/products/domain/entities/product.dart';
import 'package:shop_app/features/products/domain/repositories/products_repository.dart';

/// One business action. Add rules here (filtering, sorting, validation),
/// not in widgets or in the repository.
class GetProducts {
  const GetProducts(this._repository);

  final ProductsRepository _repository;

  Future<Result<List<Product>>> call() => _repository.getProducts();
}
```

`lib/features/products/data/models/product_model.dart`

```dart
import 'package:shop_app/features/products/domain/entities/product.dart';

/// The API's JSON shape. Converts to the domain [Product] so API changes stay in
/// the data layer.
class ProductModel {
  const ProductModel({required this.id, required this.name});

  factory ProductModel.fromJson(Map<String, dynamic> json) => ProductModel(
        id: json['id'] as String,
        name: json['name'] as String,
      );

  final String id;
  final String name;

  Map<String, dynamic> toJson() => {'id': id, 'name': name};

  Product toEntity() => Product(id: id, name: name);
}
```

With freezed and json_serializable, write the model with `@freezed` and `fromJson` instead, following the installed freezed version's README, and run `build_runner`.

`lib/features/products/data/datasources/products_data_source.dart`

```dart
import 'package:shop_app/core/utils/result.dart';
import 'package:shop_app/features/products/data/models/product_model.dart';

/// Where products come from. The repository depends on this interface, so the
/// sample source can be swapped for the real API in the composition root.
abstract interface class ProductsDataSource {
  Future<Result<List<ProductModel>>> fetchProducts();
}
```

`lib/features/products/data/datasources/products_remote_data_source.dart`

```dart
import 'package:shop_app/core/network/api_client.dart';
import 'package:shop_app/core/utils/result.dart';
import 'package:shop_app/features/products/data/datasources/products_data_source.dart';
import 'package:shop_app/features/products/data/models/product_model.dart';

class ProductsRemoteDataSource implements ProductsDataSource {
  const ProductsRemoteDataSource(this._client);

  final ApiClient _client;

  // TODO(setup): replace '/products' with the real endpoint.
  @override
  Future<Result<List<ProductModel>>> fetchProducts() => _client.get(
    '/products',
    parse: (json) => (json as List<dynamic>)
        .map((item) => ProductModel.fromJson(item as Map<String, dynamic>))
        .toList(),
  );
}
```

`lib/features/products/data/datasources/products_sample_data_source.dart`. Wire this one in the composition root when the backend or its URL does not exist yet, and list the switch under "Left for you":

```dart
import 'package:shop_app/core/utils/result.dart';
import 'package:shop_app/features/products/data/datasources/products_data_source.dart';
import 'package:shop_app/features/products/data/models/product_model.dart';

/// Sample data so the app runs before the API exists.
/// TODO(setup): use ProductsRemoteDataSource in the composition root instead.
class ProductsSampleDataSource implements ProductsDataSource {
  const ProductsSampleDataSource();

  @override
  Future<Result<List<ProductModel>>> fetchProducts() async {
    await Future<void>.delayed(const Duration(milliseconds: 300));
    return const Success([
      ProductModel(id: '1', name: 'Sample product 1'),
      ProductModel(id: '2', name: 'Sample product 2'),
    ]);
  }
}
```

`lib/features/products/data/repositories/products_repository_impl.dart`

```dart
import 'package:shop_app/core/utils/result.dart';
import 'package:shop_app/features/products/data/datasources/products_data_source.dart';
import 'package:shop_app/features/products/domain/entities/product.dart';
import 'package:shop_app/features/products/domain/repositories/products_repository.dart';

class ProductsRepositoryImpl implements ProductsRepository {
  const ProductsRepositoryImpl(this._dataSource);

  final ProductsDataSource _dataSource;

  @override
  Future<Result<List<Product>>> getProducts() async {
    final result = await _dataSource.fetchProducts();
    return switch (result) {
      Success(:final value) => Success(value.map((model) => model.toEntity()).toList()),
      Failure(:final error) => Failure(error),
    };
  }
}
```

## Test helpers

`test/helpers/fakes.dart`

```dart
import 'package:shop_app/core/error/app_exception.dart';
import 'package:shop_app/core/utils/result.dart';
import 'package:shop_app/features/products/domain/entities/product.dart';
import 'package:shop_app/features/products/domain/repositories/products_repository.dart';

class FakeProductsRepository implements ProductsRepository {
  FakeProductsRepository({this.fail = false});

  final bool fail;

  @override
  Future<Result<List<Product>>> getProducts() async => fail
      ? const Failure(NetworkException())
      : const Success([Product(id: '1', name: 'Coffee')]);
}
```

`test/features/products/data/repositories/products_repository_impl_test.dart`

```dart
import 'package:flutter_test/flutter_test.dart';
import 'package:shop_app/core/utils/result.dart';
import 'package:shop_app/features/products/data/datasources/products_sample_data_source.dart';
import 'package:shop_app/features/products/data/repositories/products_repository_impl.dart';

void main() {
  test('repository maps sample models to products', () async {
    final repository = ProductsRepositoryImpl(const ProductsSampleDataSource());

    final result = await repository.getProducts();

    expect(result, isA<Success<List<Object>>>());
    expect((result as Success).value, hasLength(2));
  });
}
```

## State management files

Read the one file for the chosen library. Each has the state holder, the screen, the app widget with its router and composition root, `main.dart`, and tests.

- Bloc / Cubit: [flutter-bloc.md](flutter-bloc.md)
- Riverpod: [flutter-riverpod.md](flutter-riverpod.md)
- Provider: [flutter-provider.md](flutter-provider.md)
- GetX: [flutter-getx.md](flutter-getx.md)
