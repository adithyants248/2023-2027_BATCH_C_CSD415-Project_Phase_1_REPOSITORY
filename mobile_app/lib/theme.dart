import 'package:flutter/material.dart';

abstract final class AppColors {
  static const navy = Color(0xFF092A66);
  static const blue = Color(0xFF0758CE);
  static const lightBlue = Color(0xFFE8F2FF);
  static const paleBlue = Color(0xFFF3F8FF);
  static const red = Color(0xFFE31B2B);
  static const paleRed = Color(0xFFFFE9EB);
  static const text = Color(0xFF172B4D);
  static const muted = Color(0xFF64748B);
  static const border = Color(0xFFD9E5F5);
}

final elderGuardTheme = ThemeData(
  useMaterial3: true,
  colorScheme: ColorScheme.fromSeed(
    seedColor: AppColors.blue,
    primary: AppColors.blue,
    surface: Colors.white,
    error: AppColors.red,
  ),
  scaffoldBackgroundColor: AppColors.paleBlue,
  fontFamily: 'Roboto',
  appBarTheme: const AppBarTheme(
    backgroundColor: AppColors.blue,
    foregroundColor: Colors.white,
    centerTitle: false,
    elevation: 0,
  ),
  inputDecorationTheme: InputDecorationTheme(
    filled: true,
    fillColor: Colors.white,
    contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
    border: OutlineInputBorder(
      borderRadius: BorderRadius.circular(16),
      borderSide: const BorderSide(color: AppColors.border),
    ),
    enabledBorder: OutlineInputBorder(
      borderRadius: BorderRadius.circular(16),
      borderSide: const BorderSide(color: AppColors.border),
    ),
    focusedBorder: OutlineInputBorder(
      borderRadius: BorderRadius.circular(16),
      borderSide: const BorderSide(color: AppColors.blue, width: 1.5),
    ),
  ),
);
