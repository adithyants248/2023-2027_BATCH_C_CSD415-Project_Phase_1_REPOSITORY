import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../controllers/alert_feed_controller.dart';
import '../models/fall_alert.dart';
import '../theme.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({required this.feed, required this.onShowHistory, super.key});

  final AlertFeedController feed;
  final VoidCallback onShowHistory;

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: feed,
      builder: (context, _) => RefreshIndicator(
        onRefresh: feed.refresh,
        color: AppColors.blue,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(20),
          children: [
            Text('Fall alert dashboard', style: Theme.of(context).textTheme.titleLarge?.copyWith(
              color: AppColors.navy,
              fontWeight: FontWeight.w800,
            )),
            const SizedBox(height: 6),
            const Text('Confirmed fall alerts from your monitoring system', style: TextStyle(color: AppColors.muted)),
            const SizedBox(height: 22),
            if (feed.loading && feed.alerts.isEmpty)
              const _LoadingCard()
            else if (feed.error != null && feed.alerts.isEmpty)
              _ErrorBanner(message: feed.error!, onRetry: feed.refresh)
            else if (feed.latest case final alert?)
              _LatestFallCard(alert: alert)
            else
              const _EmptyAlertCard(),
            if (feed.error != null) ...[
              const SizedBox(height: 14),
              _ErrorBanner(message: feed.error!, onRetry: feed.refresh),
            ],
            const SizedBox(height: 22),
            FilledButton.icon(
              onPressed: onShowHistory,
              icon: const Icon(Icons.format_list_bulleted_rounded),
              label: const Text('View Alert History'),
              style: FilledButton.styleFrom(
                backgroundColor: AppColors.blue,
                padding: const EdgeInsets.symmetric(vertical: 15),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(15)),
              ),
            ),
            const SizedBox(height: 18),
            const _PrivacyNote(),
            if (feed.refreshing) ...[
              const SizedBox(height: 18),
              const LinearProgressIndicator(minHeight: 2),
            ],
          ],
        ),
      ),
    );
  }
}

class _LatestFallCard extends StatelessWidget {
  const _LatestFallCard({required this.alert});
  final FallAlert alert;

  @override
  Widget build(BuildContext context) {
    final timestamp = DateFormat('EEE, MMM d · h:mm a').format(alert.createdAt);
    return Container(
      padding: const EdgeInsets.fromLTRB(24, 26, 24, 24),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(24),
        gradient: const LinearGradient(colors: [Color(0xFFFFF4F5), AppColors.paleRed]),
        border: Border.all(color: const Color(0xFFFFCDD2)),
      ),
      child: Column(
        children: [
          Container(
            width: 70,
            height: 70,
            decoration: const BoxDecoration(color: Colors.white, shape: BoxShape.circle),
            child: const Icon(Icons.warning_amber_rounded, color: AppColors.red, size: 46),
          ),
          const SizedBox(height: 14),
          Text('Fall Detected!', style: Theme.of(context).textTheme.headlineSmall?.copyWith(
            color: AppColors.red,
            fontWeight: FontWeight.w800,
          )),
          const SizedBox(height: 8),
          Text(timestamp, style: const TextStyle(color: AppColors.text, fontWeight: FontWeight.w600)),
          const SizedBox(height: 8),
          Text(alert.originLabel, style: const TextStyle(color: AppColors.muted, fontSize: 13)),
        ],
      ),
    );
  }
}

class _EmptyAlertCard extends StatelessWidget {
  const _EmptyAlertCard();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 34),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: AppColors.border),
      ),
      child: const Column(
        children: [
          Icon(Icons.verified_user_outlined, color: AppColors.blue, size: 54),
          SizedBox(height: 14),
          Text('No fall alerts yet', style: TextStyle(color: AppColors.navy, fontSize: 20, fontWeight: FontWeight.w700)),
          SizedBox(height: 7),
          Text('Confirmed fall alerts will appear here.', textAlign: TextAlign.center,
              style: TextStyle(color: AppColors.muted)),
        ],
      ),
    );
  }
}

class _LoadingCard extends StatelessWidget {
  const _LoadingCard();

  @override
  Widget build(BuildContext context) => Container(
        height: 205,
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(24),
          border: Border.all(color: AppColors.border),
        ),
        child: const Center(child: CircularProgressIndicator()),
      );
}

class _ErrorBanner extends StatelessWidget {
  const _ErrorBanner({required this.message, required this.onRetry});
  final String message;
  final Future<void> Function() onRetry;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(14)),
        child: Row(
          children: [
            const Icon(Icons.cloud_off_outlined, color: AppColors.muted),
            const SizedBox(width: 10),
            Expanded(child: Text(message, style: const TextStyle(color: AppColors.text))),
            IconButton(onPressed: onRetry, tooltip: 'Retry', icon: const Icon(Icons.refresh)),
          ],
        ),
      );
}

class _PrivacyNote extends StatelessWidget {
  const _PrivacyNote();

  @override
  Widget build(BuildContext context) => const Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.shield_outlined, color: AppColors.blue, size: 19),
          SizedBox(width: 9),
          Expanded(
            child: Text(
              'This app displays confirmed fall alerts only. It does not stream camera video.',
              style: TextStyle(color: AppColors.muted, fontSize: 12, height: 1.4),
            ),
          ),
        ],
      );
}
