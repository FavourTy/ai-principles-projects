import 'package:flutter/material.dart';

class Oko {
  static const green9 = Color(0xFF163A21);
  static const green8 = Color(0xFF1F4D2C);
  static const green = Color(0xFF2F7A43);
  static const green1 = Color(0xFFE5F1E6);
  static const green0 = Color(0xFFF2F8F2);
  static const soil = Color(0xFF8A5A2B);
  static const soil1 = Color(0xFFF6ECE0);
  static const cream = Color(0xFFF8F6F0);
  static const ink = Color(0xFF1D2620);
  static const muted = Color(0xFF5D6B61);
  static const line = Color(0xFFE2E4DC);
  static const red = Color(0xFFB3261E);
  static const red1 = Color(0xFFFBE4E2);
  static const amber = Color(0xFF8A5A00);
  static const amber1 = Color(0xFFFFF1D6);
  static const grey1 = Color(0xFFECEEE9);
}

ThemeData okoTheme() {
  final scheme = ColorScheme.fromSeed(seedColor: Oko.green8, primary: Oko.green8, surface: Colors.white);
  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: Oko.cream,
    appBarTheme: const AppBarTheme(backgroundColor: Oko.cream, foregroundColor: Oko.green9, elevation: 0, scrolledUnderElevation: 0),
    textTheme: const TextTheme(
      headlineMedium: TextStyle(fontSize: 28, fontWeight: FontWeight.w800, color: Oko.green9),
      titleLarge: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: Oko.ink),
    ),
    cardTheme: CardThemeData(
      color: Colors.white,
      elevation: 0,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14), side: const BorderSide(color: Oko.line)),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: Oko.green8,
        minimumSize: const Size.fromHeight(56),
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: Oko.green8,
        minimumSize: const Size.fromHeight(56),
        side: const BorderSide(color: Oko.green8, width: 2),
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
    ),
  );
}

class KindChip extends StatelessWidget {
  final String kind;
  final String text;

  const KindChip({super.key, required this.kind, required this.text});

  @override
  Widget build(BuildContext context) {
    final (bg, fg) = switch (kind) {
      'healthy' => (Oko.green1, Oko.green8),
      'disease' || 'pest' => (Oko.red1, Oko.red),
      'alert' => (Oko.amber1, Oko.amber),
      _ => (Oko.grey1, Oko.muted),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(99)),
      child: Text(text, style: TextStyle(color: fg, fontWeight: FontWeight.w700, fontSize: 12)),
    );
  }
}

Color kindColor(String kind) => switch (kind) {
      'healthy' => Oko.green,
      'disease' || 'pest' => Oko.red,
      'alert' => const Color(0xFFC98A12),
      _ => Oko.muted,
    };
