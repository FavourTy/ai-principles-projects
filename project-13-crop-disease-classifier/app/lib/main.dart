import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'advice.dart';
import 'classifier.dart';
import 'result_screen.dart';
import 'strings.dart';
import 'theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const OkoScanApp());
}

class OkoScanApp extends StatelessWidget {
  const OkoScanApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'OkoScan',
      debugShowCheckedModeBanner: false,
      theme: okoTheme(),
      home: const ScanScreen(),
    );
  }
}

class HistoryItem {
  final String top;
  final double p;
  final String thumb;
  final int when;

  HistoryItem(this.top, this.p, this.thumb, this.when);

  Map<String, dynamic> toJson() => {'top': top, 'p': p, 'thumb': thumb, 'when': when};

  static HistoryItem fromJson(Map<String, dynamic> j) =>
      HistoryItem(j['top'], (j['p'] as num).toDouble(), j['thumb'], j['when']);
}

class ScanScreen extends StatefulWidget {
  const ScanScreen({super.key});

  @override
  State<ScanScreen> createState() => _ScanScreenState();
}

class _ScanScreenState extends State<ScanScreen> {
  final _picker = ImagePicker();
  AdviceBook? _book;
  Classifier? _classifier;
  Map<String, dynamic>? _metrics;
  SharedPreferences? _prefs;
  String _lang = 'en';
  String _crop = 'any';
  bool _busy = false;
  List<HistoryItem> _history = [];
  String? _error;

  String t(String k) => tr(_lang, k);

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final book = await AdviceBook.load();
      final classifier = await Classifier.load(book.classes.length);
      final metrics = jsonDecode(await rootBundle.loadString('assets/metrics.json')) as Map<String, dynamic>;
      final prefs = await SharedPreferences.getInstance();
      final saved = prefs.getStringList('history') ?? [];
      setState(() {
        _book = book;
        _classifier = classifier;
        _metrics = metrics;
        _prefs = prefs;
        _lang = prefs.getString('lang') ?? 'en';
        _history = saved.map((s) => HistoryItem.fromJson(jsonDecode(s))).toList();
      });
    } catch (e) {
      setState(() => _error = '$e');
    }
  }

  @override
  void dispose() {
    _classifier?.close();
    super.dispose();
  }

  Future<void> _pick(ImageSource source) async {
    final file = await _picker.pickImage(source: source, maxWidth: 1600, maxHeight: 1600, imageQuality: 92);
    if (file == null) return;
    await _check(await file.readAsBytes());
  }

  Future<void> _example(String id) async {
    final data = await rootBundle.load('assets/samples/${id}_1.jpg');
    await _check(data.buffer.asUint8List());
  }

  Future<void> _check(Uint8List bytes) async {
    if (_classifier == null || _book == null || _busy) return;
    setState(() => _busy = true);
    try {
      final r = await _classifier!.classify(bytes);
      final probs = restrictToCrop(r.probs, _book!.classes, _crop);
      var best = 0;
      for (var i = 1; i < probs.length; i++) {
        if (probs[i] > probs[best]) best = i;
      }
      final item = HistoryItem(_book!.classes[best], probs[best], base64Encode(r.thumb), DateTime.now().millisecondsSinceEpoch);
      _history = [item, ..._history].take(8).toList();
      await _prefs?.setStringList('history', _history.map((h) => jsonEncode(h.toJson())).toList());
      if (!mounted) return;
      await Navigator.of(context).push(MaterialPageRoute(
        builder: (_) => ResultScreen(result: r, probs: probs, book: _book!, lang: _lang, metrics: _metrics),
      ));
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('$e')));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _setLang(String l) {
    setState(() => _lang = l);
    _prefs?.setString('lang', l);
  }

  @override
  Widget build(BuildContext context) {
    final ready = _book != null && _classifier != null;
    return Scaffold(
      appBar: AppBar(
        title: const Row(children: [Icon(Icons.eco, color: Oko.green), SizedBox(width: 8), Text('OkoScan')]),
        actions: [
          SegmentedButton<String>(
            showSelectedIcon: false,
            style: const ButtonStyle(visualDensity: VisualDensity.compact),
            segments: const [ButtonSegment(value: 'en', label: Text('EN')), ButtonSegment(value: 'pcm', label: Text('Pidgin'))],
            selected: {_lang},
            onSelectionChanged: (s) => _setLang(s.first),
          ),
          IconButton(
            tooltip: t('about'),
            icon: const Icon(Icons.info_outline),
            onPressed: () => showAbout(context, _lang, _metrics, null),
          ),
        ],
      ),
      body: _error != null
          ? Center(child: Padding(padding: const EdgeInsets.all(24), child: Text(_error!)))
          : Stack(children: [
              ListView(padding: const EdgeInsets.fromLTRB(16, 8, 16, 32), children: [
                Text(t('title'), style: Theme.of(context).textTheme.headlineMedium),
                const SizedBox(height: 6),
                Text(t('lead'), style: const TextStyle(color: Oko.muted, fontSize: 16)),
                const SizedBox(height: 20),
                Label(t('whichCrop')),
                Row(children: [
                  for (final c in const ['cassava', 'maize', 'any'])
                    Expanded(
                      child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 4),
                        child: CropChoice(
                          label: t(c == 'any' ? 'notSure' : c),
                          icon: c == 'cassava' ? Icons.grass : c == 'maize' ? Icons.agriculture : Icons.help_outline,
                          selected: _crop == c,
                          onTap: () => setState(() => _crop = c),
                        ),
                      ),
                    ),
                ]),
                const SizedBox(height: 20),
                Row(children: [
                  Expanded(
                    child: FilledButton.icon(
                      onPressed: ready ? () => _pick(ImageSource.camera) : null,
                      icon: const Icon(Icons.photo_camera_outlined),
                      label: Text(t('takePhoto')),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: ready ? () => _pick(ImageSource.gallery) : null,
                      icon: const Icon(Icons.photo_library_outlined),
                      label: Text(t('choosePhoto')),
                    ),
                  ),
                ]),
                const SizedBox(height: 12),
                Text(t('tips'), style: const TextStyle(color: Oko.muted)),
                const SizedBox(height: 20),
                Label(t('tryExample')),
                if (_book != null)
                  GridView.count(
                    crossAxisCount: 4,
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    mainAxisSpacing: 8,
                    crossAxisSpacing: 8,
                    children: [
                      for (final c in _book!.classes.where((c) => c != 'cassava_green_mottle'))
                        InkWell(
                          borderRadius: BorderRadius.circular(10),
                          onTap: ready ? () => _example(c) : null,
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(10),
                            child: Image.asset('assets/samples/${c}_1.jpg', fit: BoxFit.cover),
                          ),
                        ),
                    ],
                  ),
                if (_history.isNotEmpty) ...[
                  const SizedBox(height: 24),
                  Row(children: [
                    Expanded(child: Text(t('history'), style: Theme.of(context).textTheme.titleLarge)),
                    TextButton(
                      onPressed: () {
                        setState(() => _history = []);
                        _prefs?.remove('history');
                      },
                      child: Text(t('clear')),
                    ),
                  ]),
                  for (final h in _history) _historyTile(h),
                ],
              ]),
              if (_busy || !ready)
                Container(
                  color: Colors.white70,
                  child: Center(
                    child: Column(mainAxisSize: MainAxisSize.min, children: [
                      const CircularProgressIndicator(),
                      const SizedBox(height: 12),
                      Text(t('checking')),
                    ]),
                  ),
                ),
            ]),
    );
  }

  Widget _historyTile(HistoryItem h) {
    final a = _book?.items[h.top];
    final unsure = h.p < unsureBelow;
    final name = unsure ? t('unsure') : a?.inLang(_lang).name ?? h.top;
    return Card(
      margin: const EdgeInsets.only(top: 8),
      child: ListTile(
        leading: ClipRRect(borderRadius: BorderRadius.circular(8), child: Image.memory(base64Decode(h.thumb), width: 48, height: 48, fit: BoxFit.cover)),
        title: Text(name),
        trailing: KindChip(kind: unsure ? 'unsure' : a?.kind ?? 'unsure', text: '${(h.p * 100).round()}%'),
      ),
    );
  }
}

class Label extends StatelessWidget {
  final String text;
  const Label(this.text, {super.key});

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Text(text.toUpperCase(),
            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, letterSpacing: 0.6, color: Oko.muted)),
      );
}

class CropChoice extends StatelessWidget {
  final String label;
  final IconData icon;
  final bool selected;
  final VoidCallback onTap;

  const CropChoice({super.key, required this.label, required this.icon, required this.selected, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return Material(
      color: selected ? Oko.green0 : Colors.white,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: selected ? Oko.green : Oko.line, width: 2),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 14),
          child: Column(children: [
            Icon(icon, color: selected ? Oko.green : Oko.muted, size: 30),
            const SizedBox(height: 6),
            Text(label, style: const TextStyle(fontWeight: FontWeight.w600)),
          ]),
        ),
      ),
    );
  }
}
