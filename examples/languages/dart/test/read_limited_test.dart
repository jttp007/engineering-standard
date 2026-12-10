import 'dart:async';

import 'package:lang_demo/read_limited.dart';
import 'package:test/test.dart';

/// An endless stream that counts the bytes it hands out.
class _Endless {
  int served = 0;
  bool cancelled = false;

  Stream<List<int>> get stream {
    late final StreamController<List<int>> controller;
    controller = StreamController<List<int>>(
      onListen: () {
        void push() {
          if (cancelled) return;
          served += 1024;
          controller.add(List<int>.filled(1024, 120));
          scheduleMicrotask(push);
        }

        push();
      },
      onCancel: () {
        cancelled = true;
        unawaited(controller.close());
      },
    );
    return controller.stream;
  }
}

void main() {
  test('returns the whole body when it fits', () async {
    final body = Stream<List<int>>.fromIterable([
      [1, 2],
      [3],
    ]);
    expect(await readAtMost(body, maxBytes: 3), [1, 2, 3]);
  });

  test('accepts an empty body and a limit of zero', () async {
    expect(await readAtMost(const Stream.empty(), maxBytes: 0), isEmpty);
  });

  test('refuses a body one byte over the limit', () async {
    final body = Stream<List<int>>.fromIterable([
      [1, 2],
      [3, 4],
    ]);
    await expectLater(readAtMost(body, maxBytes: 3), throwsA(isA<TooLarge>()));
  });

  test('stops reading an endless body soon after the limit', () async {
    final endless = _Endless();
    await expectLater(
      readAtMost(endless.stream, maxBytes: 64 * 1024),
      throwsA(isA<TooLarge>()),
    );
    expect(endless.cancelled, isTrue);
    // A few chunks past the limit at most, not an unbounded read.
    expect(endless.served, lessThanOrEqualTo(64 * 1024 + 4 * 1024));
  });

  test('passes a stream error through', () async {
    final body = Stream<List<int>>.error(const FormatException('broken'));
    await expectLater(
      readAtMost(body, maxBytes: 10),
      throwsA(isA<FormatException>()),
    );
  });

  test('gives up after the deadline and cancels the read', () async {
    var cancelled = false;
    final controller = StreamController<List<int>>(
      onCancel: () {
        cancelled = true;
      },
    );
    await expectLater(
      readAtMost(
        controller.stream,
        maxBytes: 10,
        timeout: const Duration(milliseconds: 50),
      ),
      throwsA(isA<TimeoutException>()),
    );
    expect(cancelled, isTrue);
    await controller.close();
  });

  test('rejects a negative limit', () async {
    await expectLater(
      readAtMost(const Stream.empty(), maxBytes: -1),
      throwsArgumentError,
    );
  });
}
