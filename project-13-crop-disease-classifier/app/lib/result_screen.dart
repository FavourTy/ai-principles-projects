import 'package:flutter/material.dart';

import 'advice.dart';
import 'classifier.dart';
import 'strings.dart';
import 'theme.dart';

class ResultScreen extends StatelessWidget {
  final Result result;
  final List<double> probs;
  final AdviceBook book;
  final String lang;
  final Map<String, dynamic>? metrics;

  const ResultScreen({super.key, required this.result, required this.probs, required this.book, required this.lang, this.metrics});

  String t(String k) => tr(lang, k);

  @override
  Widget build(BuildContext context) {
    final order = List.generate(probs.length, (i) => i)..sort((a, b) => probs[b].compareTo(probs[a]));
    final top = book.items[book.classes[order.first]]!;
    final p = probs[order.first];
    final unsure = p < unsureBelow;
    final kind = unsure ? 'unsure' : top.kind;
    final text = top.inLang(lang);
    final chip = {'healthy': t('healthy'), 'disease': t('disease'), 'pest': t('pest'), 'alert': t('alert'), 'unsure': t('unsure')}[kind]!;
    final warnings = result.quality.warnings;

    return Scaffold(
      appBar: AppBar(actions: [
        IconButton(
          tooltip: t('about'),
          icon: const Icon(Icons.info_outline),
          onPressed: () => showAbout(context, lang, metrics, result.millis),
        ),
      ]),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 0, 16, 32), children: [
        ClipRRect(
          borderRadius: BorderRadius.circular(14),
          child: Container(color: Oko.grey1, height: 300, child: Image.memory(result.preview, fit: BoxFit.contain)),
        ),
        const SizedBox(height: 14),
        if (warnings.isNotEmpty)
          Container(
            padding: const EdgeInsets.all(12),
            margin: const EdgeInsets.only(bottom: 12),
            decoration: BoxDecoration(color: Oko.amber1, borderRadius: BorderRadius.circular(10)),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              for (final w in warnings) Text(t(w), style: const TextStyle(color: Oko.amber, fontWeight: FontWeight.w600)),
            ]),
          ),
        Align(alignment: Alignment.centerLeft, child: KindChip(kind: kind, text: chip)),
        const SizedBox(height: 8),
        Text(unsure ? t('unsure') : text.name, style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w800, color: Oko.ink)),
        if (unsure) Padding(padding: const EdgeInsets.only(top: 6), child: Text(t('unsureText'), style: const TextStyle(color: Oko.muted, fontSize: 16))),
        const SizedBox(height: 16),
        Row(children: [
          Expanded(child: Text(t('sure'), style: const TextStyle(color: Oko.muted))),
          Text('${(p * 100).round()}%', style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18)),
        ]),
        const SizedBox(height: 6),
        ClipRRect(
          borderRadius: BorderRadius.circular(99),
          child: LinearProgressIndicator(value: p, minHeight: 10, backgroundColor: Oko.grey1, color: kindColor(kind)),
        ),
        const SizedBox(height: 18),
        Text(t('others').toUpperCase(), style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, letterSpacing: 0.6, color: Oko.muted)),
        const SizedBox(height: 6),
        for (final i in order.skip(unsure ? 0 : 1).take(unsure ? 3 : 2))
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 4),
            child: Row(children: [
              Expanded(flex: 5, child: Text(book.items[book.classes[i]]!.inLang(lang).name)),
              Expanded(
                flex: 3,
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(99),
                  child: LinearProgressIndicator(value: probs[i], minHeight: 6, backgroundColor: Oko.grey1, color: const Color(0xFF9AA59D)),
                ),
              ),
              SizedBox(width: 48, child: Text('${(probs[i] * 100).round()}%', textAlign: TextAlign.right, style: const TextStyle(fontWeight: FontWeight.w700))),
            ]),
          ),
        if (!unsure) ...[
          const SizedBox(height: 16),
          _Block(title: t('what'), color: Oko.green0, titleColor: Oko.green9, child: Text(text.what, style: const TextStyle(fontSize: 15))),
          _Block(title: t('now'), color: Oko.soil1, titleColor: Oko.soil, child: _List(text.now, numbered: true)),
          _Block(title: t('prevent'), color: Oko.green0, titleColor: Oko.green9, child: _List(text.prevent)),
        ],
        const SizedBox(height: 12),
        FilledButton.icon(onPressed: () => Navigator.of(context).pop(), icon: const Icon(Icons.refresh), label: Text(t('again'))),
        const SizedBox(height: 12),
        Text(t('disclaimer'), style: const TextStyle(color: Oko.muted, fontSize: 13)),
      ]),
    );
  }
}

class _Block extends StatelessWidget {
  final String title;
  final Color color;
  final Color titleColor;
  final Widget child;

  const _Block({required this.title, required this.color, required this.titleColor, required this.child});

  @override
  Widget build(BuildContext context) => Container(
        width: double.infinity,
        margin: const EdgeInsets.only(bottom: 12),
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(12)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(title, style: TextStyle(fontWeight: FontWeight.w800, color: titleColor)),
          const SizedBox(height: 6),
          child,
        ]),
      );
}

class _List extends StatelessWidget {
  final List<String> items;
  final bool numbered;

  const _List(this.items, {this.numbered = false});

  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        for (var i = 0; i < items.length; i++)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 3),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              SizedBox(width: 22, child: Text(numbered ? '${i + 1}.' : '•', style: const TextStyle(fontWeight: FontWeight.w700))),
              Expanded(child: Text(items[i], style: const TextStyle(fontSize: 15))),
            ]),
          ),
      ]);
}

void showAbout(BuildContext context, String lang, Map<String, dynamic>? metrics, int? millis) {
  String t(String k) => tr(lang, k);
  final stats = <(String, String)>[];
  if (metrics != null) {
    final m = metrics[metrics['main']] as Map<String, dynamic>;
    stats.add(('${((m['accuracy'] as num) * 100).toStringAsFixed(1)}%', t('acc')));
    stats.add(('${((m['cassava_mosaic']['recall'] as num) * 100).round()}%', t('cmd')));
    stats.add(('${((m['maize_fall_armyworm']['recall'] as num) * 100).round()}%', t('faw')));
    final kb = metrics['tflite']?['int8']?['size_kb'];
    if (kb != null) stats.add(('${((kb as num) / 1024).toStringAsFixed(1)} MB', t('size')));
  }
  if (millis != null) stats.add(('$millis ms', t('ms')));
  showModalBottomSheet(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    builder: (_) => Padding(
      padding: const EdgeInsets.fromLTRB(20, 0, 20, 28),
      child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(t('about'), style: Theme.of(context).textTheme.titleLarge),
        const SizedBox(height: 8),
        Text(t('aboutText'), style: const TextStyle(color: Oko.muted)),
        const SizedBox(height: 16),
        Wrap(spacing: 10, runSpacing: 10, children: [
          for (final (v, k) in stats)
            Container(
              width: 150,
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(color: Oko.green8, borderRadius: BorderRadius.circular(12)),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(v, style: const TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w800)),
                Text(k, style: const TextStyle(color: Colors.white70, fontSize: 12)),
              ]),
            ),
        ]),
        const SizedBox(height: 16),
        Text(t('sources'), style: const TextStyle(color: Oko.muted, fontSize: 13)),
      ]),
    ),
  );
}
