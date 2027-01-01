import 'dart:async';

import 'package:flutter/foundation.dart';

import '../models/fall_alert.dart';
import '../services/api_service.dart';

class AlertFeedController extends ChangeNotifier {
  AlertFeedController({
    required ApiService api,
    required String token,
    required VoidCallback onUnauthorized,
  })  : _api = api,
        _token = token,
        _onUnauthorized = onUnauthorized;

  static const refreshInterval = Duration(seconds: 30);

  final ApiService _api;
  final String _token;
  final VoidCallback _onUnauthorized;
  Timer? _timer;
  List<FallAlert> _alerts = const [];
  bool _loading = true;
  bool _refreshing = false;
  bool _disposed = false;
  String? _error;

  List<FallAlert> get alerts => _alerts;
  FallAlert? get latest => _alerts.isEmpty ? null : _alerts.first;
  bool get loading => _loading;
  bool get refreshing => _refreshing;
  String? get error => _error;

  void start() {
    unawaited(refresh());
    _timer = Timer.periodic(refreshInterval, (_) => unawaited(refresh()));
  }

  Future<void> refresh() async {
    if (_refreshing) return;
    _refreshing = true;
    _error = null;
    if (!_disposed) notifyListeners();
    try {
      final fetched = await _api.fetchConfirmedFallAlerts(_token);
      final byId = <int, FallAlert>{};
      for (final alert in fetched) {
        if (alert.isFall) byId[alert.id] = alert;
      }
      _alerts = byId.values.toList()
        ..sort((a, b) => b.createdAt.compareTo(a.createdAt));
    } on ApiException catch (exception) {
      if (exception.statusCode == 401) {
        _onUnauthorized();
      } else {
        _error = exception.message;
      }
    } finally {
      _loading = false;
      _refreshing = false;
      if (!_disposed) notifyListeners();
    }
  }

  @override
  void dispose() {
    _disposed = true;
    _timer?.cancel();
    super.dispose();
  }
}
