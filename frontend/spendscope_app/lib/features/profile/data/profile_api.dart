import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/network/auth_interceptor.dart';
import 'package:spendscope_app/features/auth/data/account_user.dart';

/// Employment types the backend accepts, with the labels shown to the user.
const Map<String, String> employmentTypeLabels = {
  'salaried': 'Salaried',
  'self_employed': 'Self-employed',
  'student': 'Student',
  'retired': 'Retired',
  'other': 'Other',
};

/// The user's financial profile (docs/API_DOCUMENTATION.md §3.5). Every
/// personal field is optional (decision D-20).
class Profile {
  const Profile({
    required this.baseCurrency,
    required this.timeZone,
    required this.locale,
    this.occupation,
    this.employmentType,
    this.householdSize,
    this.financialGoalsNote,
  });

  factory Profile.fromJson(Map<String, dynamic> json) => Profile(
    baseCurrency: json['base_currency'] as String,
    timeZone: json['time_zone'] as String,
    locale: json['locale'] as String,
    occupation: json['occupation'] as String?,
    employmentType: json['employment_type'] as String?,
    householdSize: json['household_size'] as int?,
    financialGoalsNote: json['financial_goals_note'] as String?,
  );

  final String baseCurrency;
  final String timeZone;
  final String locale;
  final String? occupation;
  final String? employmentType;
  final int? householdSize;
  final String? financialGoalsNote;
}

/// Calls `/users/me/profile` and `/users/me/onboarding/complete`.
///
/// Every method throws [ApiException] on failure.
class ProfileApi {
  ProfileApi(this._dio);

  final Dio _dio;

  Future<Profile> getProfile() async {
    final response = await _call(
      () => _dio.get<Map<String, dynamic>>('users/me/profile'),
    );
    return Profile.fromJson(response.data!);
  }

  /// Changes only the fields in [changes], keyed by their API names.
  Future<Profile> updateProfile(Map<String, Object?> changes) async {
    final response = await _call(
      () => _dio.patch<Map<String, dynamic>>('users/me/profile', data: changes),
    );
    return Profile.fromJson(response.data!);
  }

  /// Marks onboarding as finished and returns the updated account.
  Future<AccountUser> completeOnboarding() async {
    final response = await _call(
      () => _dio.post<Map<String, dynamic>>('users/me/onboarding/complete'),
    );
    return AccountUser.fromJson(response.data!);
  }

  static Future<T> _call<T>(Future<T> Function() request) async {
    try {
      return await request();
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }
}

final profileApiProvider = Provider<ProfileApi>(
  (ref) => ProfileApi(ref.watch(authorizedDioProvider)),
);
