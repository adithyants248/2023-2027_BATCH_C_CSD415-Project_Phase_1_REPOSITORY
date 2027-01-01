class FallAlert {
  const FallAlert({
    required this.id,
    required this.type,
    required this.confidence,
    required this.createdAt,
    required this.alertStatus,
    this.source,
  });

  final int id;
  final String type;
  final double confidence;
  final DateTime createdAt;
  final String alertStatus;
  final String? source;

  bool get isFall => type == 'Fall Detected';

  String get originLabel => source?.startsWith('live:') == true
      ? 'Confirmed by live monitoring'
      : 'Confirmed from video analysis';

  factory FallAlert.fromJson(Map<String, dynamic> json) {
    return FallAlert(
      id: (json['id'] as num).toInt(),
      type: json['type'] as String,
      confidence: (json['confidence'] as num).toDouble(),
      createdAt: DateTime.parse(json['created_at'] as String).toLocal(),
      source: json['source'] as String?,
      alertStatus: json['alert_status'] as String? ?? 'open',
    );
  }
}
