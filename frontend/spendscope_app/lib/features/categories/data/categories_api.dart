import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/network/api_call.dart';
import 'package:spendscope_app/core/network/auth_interceptor.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';

/// A category (docs/API_DOCUMENTATION.md §3.5a). `kind` is `expense` or
/// `income`; a sub-category has a [parentId] (one level, decision D-25).
class Category {
  const Category({
    required this.id,
    required this.name,
    required this.kind,
    required this.isDefault,
    required this.isArchived,
    required this.sortOrder,
    this.parentId,
    this.icon,
    this.color,
  });

  factory Category.fromJson(Map<String, dynamic> json) => Category(
    id: json['id'] as String,
    name: json['name'] as String,
    kind: json['kind'] as String,
    parentId: json['parent_id'] as String?,
    icon: json['icon'] as String?,
    color: json['color'] as String?,
    isDefault: json['is_default'] as bool,
    isArchived: json['is_archived'] as bool,
    sortOrder: json['sort_order'] as int,
  );

  final String id;
  final String name;
  final String kind;
  final String? parentId;
  final String? icon;
  final String? color;
  final bool isDefault;
  final bool isArchived;
  final int sortOrder;
}

/// Calls `/categories`. Every method throws `ApiException` on failure.
class CategoriesApi {
  CategoriesApi(this._dio);

  final Dio _dio;

  /// Every live category, archived ones included, in display order.
  Future<List<Category>> list() async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>(
        'categories',
        queryParameters: {'include_archived': true},
      ),
    );
    return [
      for (final item in response.data!['items'] as List<dynamic>)
        Category.fromJson(item as Map<String, dynamic>),
    ];
  }

  Future<Category> create(Map<String, Object?> fields) async {
    final response = await apiCall(
      () => _dio.post<Map<String, dynamic>>('categories', data: fields),
    );
    return Category.fromJson(response.data!);
  }

  Future<Category> update(String id, Map<String, Object?> changes) async {
    final response = await apiCall(
      () => _dio.patch<Map<String, dynamic>>('categories/$id', data: changes),
    );
    return Category.fromJson(response.data!);
  }

  /// Fails with `409 category_in_use` if the category is still used (D-24).
  Future<void> delete(String id) =>
      apiCall(() => _dio.delete<void>('categories/$id'));
}

final categoriesApiProvider = Provider<CategoriesApi>(
  (ref) => CategoriesApi(ref.watch(authorizedDioProvider)),
);

/// The signed-in user's categories. Invalidate after a change.
final categoriesProvider = FutureProvider<List<Category>>((ref) {
  ref.watch(signedInUserIdProvider); // reload for a different user
  return ref.watch(categoriesApiProvider).list();
});
