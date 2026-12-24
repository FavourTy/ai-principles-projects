import 'package:flutter_test/flutter_test.dart';
import 'package:okoscan/classifier.dart';
import 'package:okoscan/strings.dart';

void main() {
  test('crop filter keeps only that crop and sums to one', () {
    const classes = ['cassava_mosaic', 'cassava_healthy', 'maize_fall_armyworm', 'maize_healthy'];
    final p = restrictToCrop([0.1, 0.2, 0.6, 0.1], classes, 'cassava');
    expect(p[2], 0);
    expect(p[3], 0);
    expect(p.reduce((a, b) => a + b), closeTo(1, 1e-9));
    expect(p[1], closeTo(2 / 3, 1e-9));
  });

  test('any crop leaves the scores alone', () {
    final p = restrictToCrop([0.5, 0.5], ['cassava_mosaic', 'maize_healthy'], 'any');
    expect(p, [0.5, 0.5]);
  });

  test('quality warnings', () {
    expect(const Quality(30, 100, 0.5).warnings, ['warnDark']);
    expect(const Quality(120, 10, 0.05).warnings, ['warnBlur', 'warnLeaf']);
    expect(const Quality(120, 100, 0.5).warnings, isEmpty);
  });

  test('every Pidgin string has an English one', () {
    for (final k in ['title', 'takePhoto', 'unsureText', 'warnBlur', 'now']) {
      expect(tr('pcm', k), isNotEmpty);
      expect(tr('en', k), isNotEmpty);
    }
  });
}
