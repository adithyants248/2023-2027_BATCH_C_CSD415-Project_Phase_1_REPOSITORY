import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../controllers/alert_feed_controller.dart';
import '../models/fall_alert.dart';
import '../theme.dart';

class AlertHistoryScreen extends StatelessWidget {
  const AlertHistoryScreen({required this.feed, super.key});

  final AlertFeedController feed;

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: feed,
      builder: (context, _) => RefreshIndicator(
        onRefresh: feed.refresh,
        color: AppColors.blue,
        child: feed.loading && feed.alerts.isEmpty
            ? const Center(child: CircularProgressIndicator())
            : feed.error != null && feed.alerts.isEmpty
                ? ListView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.all(22),
                    children: [
                      const SizedBox(height: 82),
                      const Icon(Icons.cloud_off_outlined, size: 48, color: AppColors.muted),
                      const SizedBox(height: 14),
                      Text(feed.error!, textAlign: TextAlign.center,
                          style: const TextStyle(color: AppColors.text)),
                      const SizedBox(height: 8),
                      TextButton.icon(
                        onPressed: feed.refresh,
                        icon: const Icon(Icons.refresh),
                        label: const Text('Try again'),
                      ),
                    ],
                  )
                : feed.alerts.isEmpty
                ? ListView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.all(22),
                    children: [
                      const SizedBox(height: 95),
                      const Icon(Icons.history, size: 52, color: AppColors.blue),
                      const SizedBox(height: 14),
                      Text('No fall alerts yet', textAlign: TextAlign.center,
                          style: Theme.of(context).textTheme.titleLarge?.copyWith(color: AppColors.navy)),
                    ],
                  )
                : ListView.separated(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.all(18),
                    itemCount: feed.alerts.length + (feed.error == null ? 0 : 1),
                    separatorBuilder: (_, _) => const SizedBox(height: 10),
                    itemBuilder: (context, index) {
                      if (feed.error != null && index == 0) {
                        return Text(feed.error!, style: const TextStyle(color: AppColors.muted));
                      }
                      final alertIndex = feed.error == null ? index : index - 1;
                      return _AlertTile(alert: feed.alerts[alertIndex]);
                    },
                  ),
      ),
    );
  }
}

class _AlertTile extends StatelessWidget {
  const _AlertTile({required this.alert});
  final FallAlert alert;

  @override
  Widget build(BuildContext context) {
    final date = DateFormat('EEE, MMM d · h:mm a').format(alert.createdAt);
    return Container(
      decoration: BoxDecoration(
        color: AppColors.paleRed,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color(0xFFFFD6DA)),
      ),
      child: ListTile(
        contentPadding: const EdgeInsets.symmetric(horizontal: 15, vertical: 5),
        leading: const Icon(Icons.warning_amber_rounded, color: AppColors.red, size: 30),
        title: const Text('Fall Detected', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.text)),
        subtitle: Text(date, style: const TextStyle(color: AppColors.muted)),
        trailing: const Icon(Icons.chevron_right_rounded, color: AppColors.navy),
      ),
    );
  }
}
