import 'dart:typed_data';

import 'package:flutter/foundation.dart';
import 'package:image/image.dart' as img;
import 'package:tflite_flutter/tflite_flutter.dart';

const int inputSize = 224;
const double unsureBelow = 0.5;

class Quality {
  final double brightness;
  final double sharpness;
  final double green;

  const Quality(this.brightness, this.sharpness, this.green);

  List<String> get warnings => [
        if (brightness < 55) 'warnDark' else if (brightness > 215) 'warnBright',
        if (sharpness < 40) 'warnBlur',
        if (green < 0.12) 'warnLeaf',
      ];
}

class Prepared {
  final Float32List pixels;
  final Uint8List preview;
  final Uint8List thumb;
  final Quality quality;

  Prepared(this.pixels, this.preview, this.thumb, this.quality);
}

class Result {
  final List<double> probs;
  final Quality quality;
  final Uint8List preview;
  final Uint8List thumb;
  final int millis;

  Result(this.probs, this.quality, this.preview, this.thumb, this.millis);
}

Prepared prepare(Uint8List bytes) {
  final decoded = img.decodeImage(bytes);
  if (decoded == null) throw const FormatException('Could not read this photo');
  final upright = img.bakeOrientation(decoded);
  final small = img.copyResize(upright, width: inputSize, height: inputSize, interpolation: img.Interpolation.average);

  final pixels = Float32List(inputSize * inputSize * 3);
  final grey = Float32List(inputSize * inputSize);
  var sum = 0.0, green = 0;
  var i = 0, k = 0;
  for (var y = 0; y < inputSize; y++) {
    for (var x = 0; x < inputSize; x++) {
      final p = small.getPixel(x, y);
      final r = p.r.toDouble(), g = p.g.toDouble(), b = p.b.toDouble();
      pixels[i++] = r;
      pixels[i++] = g;
      pixels[i++] = b;
      final l = 0.299 * r + 0.587 * g + 0.114 * b;
      grey[k++] = l;
      sum += l;
      if (g > r * 0.95 && g > b * 1.05 && g > 40) green++;
    }
  }
  var ls = 0.0, lq = 0.0, n = 0;
  for (var y = 1; y < inputSize - 1; y++) {
    for (var x = 1; x < inputSize - 1; x++) {
      final c = y * inputSize + x;
      final lap = grey[c - 1] + grey[c + 1] + grey[c - inputSize] + grey[c + inputSize] - 4 * grey[c];
      ls += lap;
      lq += lap * lap;
      n++;
    }
  }
  final mean = ls / n;
  final total = inputSize * inputSize;
  final preview = img.encodeJpg(
      upright.width >= upright.height ? img.copyResize(upright, width: 640) : img.copyResize(upright, height: 640),
      quality: 85);
  final thumb = img.encodeJpg(img.copyResize(upright, width: 96, height: 96), quality: 70);
  return Prepared(pixels, preview, thumb, Quality(sum / total, lq / n - mean * mean, green / total));
}

class Classifier {
  late final Interpreter _interpreter;
  late final IsolateInterpreter _isolate;
  final int classes;

  Classifier._(this.classes);

  static Future<Classifier> load(int classes) async {
    final c = Classifier._(classes);
    c._interpreter = await Interpreter.fromAsset('assets/okoscan.tflite', options: InterpreterOptions()..threads = 2);
    c._isolate = await IsolateInterpreter.create(address: c._interpreter.address);
    return c;
  }

  Future<Result> classify(Uint8List bytes) async {
    final prep = await compute(prepare, bytes);
    final input = prep.pixels.reshape([1, inputSize, inputSize, 3]);
    final output = List.filled(classes, 0.0).reshape([1, classes]);
    final watch = Stopwatch()..start();
    await _isolate.run(input, output);
    watch.stop();
    final probs = List<double>.from((output[0] as List).map((v) => (v as num).toDouble()));
    return Result(probs, prep.quality, prep.preview, prep.thumb, watch.elapsedMilliseconds);
  }

  void close() {
    _isolate.close();
    _interpreter.close();
  }
}

List<double> restrictToCrop(List<double> probs, List<String> classes, String crop) {
  if (crop == 'any') return probs;
  final p = [for (var i = 0; i < probs.length; i++) classes[i].startsWith(crop) ? probs[i] : 0.0];
  final s = p.fold<double>(0, (a, b) => a + b);
  return s == 0 ? probs : [for (final v in p) v / s];
}
