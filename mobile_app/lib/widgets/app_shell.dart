import 'package:flutter/material.dart';

import '../controllers/alert_feed_controller.dart';
import '../screens/alert_history_screen.dart';
import '../screens/home_screen.dart';
import '../services/api_service.dart';
import '../theme.dart';
import 'elder_guard_logo.dart';

class AppShell extends StatefulWidget {
  const AppShell({
    required this.api,
    required this.token,
    required this.onSignOut,
    super.key,
  });

  final ApiService api;
  final String token;
  final Future<void> Function() onSignOut;

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  late final AlertFeedController _feed;
  int _selected = 0;

  @override
  void initState() {
    super.initState();
    _feed = AlertFeedController(
      api: widget.api,
      token: widget.token,
      onUnauthorized: widget.onSignOut,
    )..start();
  }

  @override
  void dispose() {
    _feed.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final title = _selected == 0 ? 'ElderGuard AI' : 'Alert History';
    return Scaffold(
      appBar: AppBar(
        titleSpacing: 16,
        title: Row(
          children: [
            const ElderGuardLogo(size: 38),
            const SizedBox(width: 12),
            Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Sign out',
            onPressed: widget.onSignOut,
            icon: const Icon(Icons.logout_rounded),
          ),
          const SizedBox(width: 6),
        ],
      ),
      body: SafeArea(
        top: false,
        child: IndexedStack(
          index: _selected,
          children: [
            HomeScreen(feed: _feed, onShowHistory: () => setState(() => _selected = 1)),
            AlertHistoryScreen(feed: _feed),
          ],
        ),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _selected,
        onDestinationSelected: (index) => setState(() => _selected = index),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home), label: 'Home'),
          NavigationDestination(icon: Icon(Icons.history), selectedIcon: Icon(Icons.history_rounded), label: 'History'),
        ],
        indicatorColor: AppColors.lightBlue,
        backgroundColor: Colors.white,
      ),
    );
  }
}
