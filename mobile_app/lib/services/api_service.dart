import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/fall_alert.dart';
import 'token_store.dart';

class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => message;
}

class ApiService {
  ApiService({TokenStore? tokenStore, http.Client? client})
      : _tokenStore = tokenStore ?? TokenStore(),
        _client = client ?? http.Client();

  static const _configuredBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000/api',
  );

  final TokenStore _tokenStore;
  final http.Client _client;

  Uri _uri(String path, [Map<String, String>? query]) {
    final base = _configuredBaseUrl.replaceFirst(RegExp(r'/+$'), '');
    return Uri.parse('$base$path').replace(queryParameters: query);
  }

  Future<String> login(String username, String password) async {
    final response = await _send(
      () => _client.post(
        _uri('/auth/login'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({'username': username.trim(), 'password': password}),
      ),
    );
    final body = _decodeObject(response);
    final token = body['access_token'];
    if (token is! String || token.isEmpty) {
      throw const ApiException('The server returned an invalid sign-in response.');
    }
    return token;
  }

  Future<Map<String, dynamic>> currentUser(String token) async {
    final response = await _send(
      () => _client.get(_uri('/auth/me'), headers: _authHeaders(token)),
    );
    return _decodeObject(response);
  }

  Future<List<FallAlert>> fetchConfirmedFallAlerts(String token) async {
    final response = await _send(
      () => _client.get(
        _uri('/alerts', const {'confirmed_only': 'true', 'limit': '100'}),
        headers: _authHeaders(token),
      ),
    );
    final decoded = jsonDecode(response.body);
    if (decoded is! List) {
      throw const ApiException('The alert response had an unexpected format.');
    }
    final alerts = decoded
        .whereType<Map<String, dynamic>>()
        .map(FallAlert.fromJson)
        .where((alert) => alert.isFall)
        .toList()
      ..sort((a, b) => b.createdAt.compareTo(a.createdAt));
    final uniqueById = <int, FallAlert>{for (final alert in alerts) alert.id: alert};
    return uniqueById.values.toList()
      ..sort((a, b) => b.createdAt.compareTo(a.createdAt));
  }

  Map<String, String> _authHeaders(String token) => {
        'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      };

  Future<http.Response> _send(Future<http.Response> Function() request) async {
    try {
      final response = await request().timeout(const Duration(seconds: 15));
      if (response.statusCode >= 200 && response.statusCode < 300) return response;
      if (response.statusCode == 401) {
        await _tokenStore.clear();
        throw const ApiException('Your session expired. Please sign in again.', statusCode: 401);
      }
      final detail = _tryReadDetail(response.body);
      throw ApiException(
        detail ?? 'The server could not complete the request (${response.statusCode}).',
        statusCode: response.statusCode,
      );
    } on ApiException {
      rethrow;
    } on http.ClientException {
      throw const ApiException('Could not reach the backend. Check its address and that it is running.');
    } on Exception {
      throw const ApiException('Could not reach the backend. Check its address and that it is running.');
    }
  }

  Map<String, dynamic> _decodeObject(http.Response response) {
    final decoded = jsonDecode(response.body);
    if (decoded is! Map<String, dynamic>) {
      throw const ApiException('The server returned an unexpected response.');
    }
    return decoded;
  }

  String? _tryReadDetail(String body) {
    try {
      final decoded = jsonDecode(body);
      return decoded is Map<String, dynamic> && decoded['detail'] is String
          ? decoded['detail'] as String
          : null;
    } on FormatException {
      return null;
    }
  }
}
