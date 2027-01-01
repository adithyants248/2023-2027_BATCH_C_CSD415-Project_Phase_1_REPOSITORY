import 'package:flutter/material.dart';

import '../theme.dart';

class ElderGuardLogo extends StatelessWidget {
  const ElderGuardLogo({this.size = 64, super.key});

  final double size;

  @override
  Widget build(BuildContext context) {
    return SizedBox.square(
      dimension: size,
      child: Stack(
        clipBehavior: Clip.none,
        children: [
          Container(
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(size * 0.27),
              gradient: const LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [Color(0xFF0B60D6), AppColors.navy],
              ),
              boxShadow: [
                BoxShadow(
                  color: AppColors.navy.withValues(alpha: 0.16),
                  blurRadius: 14,
                  offset: const Offset(0, 6),
                ),
              ],
            ),
            child: Icon(Icons.elderly, color: Colors.white, size: size * 0.67),
          ),
          Positioned(
            top: -size * 0.09,
            right: -size * 0.08,
            child: Container(
              width: size * 0.34,
              height: size * 0.34,
              decoration: const BoxDecoration(color: AppColors.red, shape: BoxShape.circle),
              child: Icon(Icons.notifications_active, color: Colors.white, size: size * 0.21),
            ),
          ),
        ],
      ),
    );
  }
}
