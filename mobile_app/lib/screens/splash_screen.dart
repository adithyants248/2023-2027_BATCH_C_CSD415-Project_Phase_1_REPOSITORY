import 'package:flutter/material.dart';

import '../theme.dart';
import '../widgets/elder_guard_logo.dart';

class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Stack(
        children: [
          const Positioned.fill(child: _WaveBackdrop()),
          Center(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const ElderGuardLogo(size: 112),
                const SizedBox(height: 24),
                Text(
                  'ElderGuard AI',
                  style: Theme.of(context).textTheme.headlineMedium?.copyWith(
                        color: AppColors.navy,
                        fontWeight: FontWeight.w800,
                        letterSpacing: -0.7,
                      ),
                ),
                const SizedBox(height: 8),
                const Text('Fall Alert App', style: TextStyle(color: AppColors.muted)),
                const SizedBox(height: 34),
                const SizedBox.square(
                  dimension: 30,
                  child: CircularProgressIndicator(strokeWidth: 3, color: AppColors.blue),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _WaveBackdrop extends StatelessWidget {
  const _WaveBackdrop();

  @override
  Widget build(BuildContext context) {
    return CustomPaint(
      painter: _WavePainter(),
      child: const SizedBox.expand(),
    );
  }
}

class _WavePainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final waveHeight = size.height * 0.1;
    final top = Path()
      ..moveTo(0, size.height * 0.11)
      ..quadraticBezierTo(size.width * 0.45, size.height * 0.02, size.width, size.height * 0.12)
      ..lineTo(size.width, size.height * 0.2)
      ..quadraticBezierTo(size.width * 0.4, size.height * 0.1, 0, size.height * 0.2)
      ..close();
    final bottom = Path()
      ..moveTo(0, size.height * 0.82)
      ..quadraticBezierTo(size.width * 0.46, size.height * 0.73, size.width, size.height * 0.84)
      ..lineTo(size.width, size.height + waveHeight)
      ..lineTo(0, size.height + waveHeight)
      ..close();
    canvas.drawPath(top, Paint()..color = const Color(0xFFDAECFF));
    canvas.drawPath(bottom, Paint()..color = const Color(0xFFB9DDFC));
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
