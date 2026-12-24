import 'dart:convert';

import 'package:flutter/services.dart';

class AdviceText {
  final String name;
  final String what;
  final List<String> now;
  final List<String> prevent;

  AdviceText.fromJson(Map<String, dynamic> j)
      : name = j['name'],
        what = j['what'],
        now = List<String>.from(j['now']),
        prevent = List<String>.from(j['prevent']);
}

class Advice {
  final String id;
  final String crop;
  final String kind;
  final Map<String, AdviceText> text;

  Advice(this.id, Map<String, dynamic> j)
      : crop = j['crop'],
        kind = j['kind'],
        text = {
          'en': AdviceText.fromJson(j['en']),
          'pcm': AdviceText.fromJson(j['pcm']),
        };

  AdviceText inLang(String lang) => text[lang] ?? text['en']!;
}

class AdviceBook {
  final List<String> classes;
  final Map<String, Advice> items;

  AdviceBook(this.classes, this.items);

  static Future<AdviceBook> load() async {
    final j = jsonDecode(await rootBundle.loadString('assets/advice.json'));
    final classes = List<String>.from(j['classes']);
    final items = {for (final c in classes) c: Advice(c, j['advice'][c])};
    return AdviceBook(classes, items);
  }
}
