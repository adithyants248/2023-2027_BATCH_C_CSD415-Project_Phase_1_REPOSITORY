import 'package:flutter_test/flutter_test.dart';
import 'package:elderguard_ai/models/fall_alert.dart';

void main() {
  group('FallAlert', () {
    test('reads the existing backend alert response fields', () {
      final alert = FallAlert.fromJson({
        'id': 18,
        'type': 'Fall Detected',
        'confidence': 0.91,
        'created_at': '2026-12-31T13:24:00Z',
        'source': 'live:session-id:event-id',
        'alert_status': 'open',
      });

      expect(alert.id, 18);
      expect(alert.isFall, isTrue);
      expect(alert.originLabel, 'Confirmed by live monitoring');
      expect(alert.confidence, 0.91);
    });

    test('does not classify normal activity as a fall alert', () {
      final alert = FallAlert.fromJson({
        'id': 19,
        'type': 'Normal Activity',
        'confidence': 0.08,
        'created_at': '2026-12-31T13:24:00Z',
        'source': 'sample.mp4',
        'alert_status': 'informational',
      });

      expect(alert.isFall, isFalse);
    });
  });
}
