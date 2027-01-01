import 'package:flutter/material.dart';

import 'screens/login_screen.dart';
import 'screens/splash_screen.dart';
import 'services/api_service.dart';
import 'services/token_store.dart';
import 'theme.dart';
import 'widgets/app_shell.dart';

class ElderGuardApp extends StatefulWidget {
  const ElderGuardApp({super.key});

  @override
  State<ElderGuardApp> createState() => _ElderGuardAppState();
}

class _ElderGuardAppState extends State<ElderGuardApp> {
  final _tokenStore = TokenStore();
  late final ApiService _api = ApiService(tokenStore: _tokenStore);
  bool _checkingSession = true;
  String? _token;

  @override
  void initState() {
    super.initState();
    _restoreSession();
  }

  Future<void> _restoreSession() async {
    final savedToken = await _tokenStore.read();
    if (savedToken != null) {
      try {
        await _api.currentUser(savedToken);
        _token = savedToken;
      } on ApiException catch (exception) {
        if (exception.statusCode == 401) {
          await _tokenStore.clear();
        } else {
          _token = savedToken;
        }
      }
    }
    if (mounted) setState(() => _checkingSession = false);
  }

  Future<void> _signIn(String username, String password) async {
    final token = await _api.login(username, password);
    await _tokenStore.write(token);
    if (mounted) setState(() => _token = token);
  }

  Future<void> _signOut() async {
    await _tokenStore.clear();
    if (mounted) setState(() => _token = null);
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'ElderGuard AI',
      debugShowCheckedModeBanner: false,
      theme: elderGuardTheme,
      home: _checkingSession
          ? const SplashScreen()
          : _token == null
              ? LoginScreen(onSignIn: _signIn)
              : AppShell(
                  key: ValueKey(_token),
                  api: _api,
                  token: _token!,
                  onSignOut: _signOut,
                ),
    );
  }
}
