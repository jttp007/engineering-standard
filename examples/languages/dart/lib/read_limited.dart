import 'dart:async';
import 'dart:typed_data';

/// Thrown when a body is longer than the caller allows.
final class TooLarge implements Exception {
  const TooLarge(this.limit);

  final int limit;

  @override
  String toString() => 'TooLarge: more than $limit bytes';
}

/// Reads at most [maxBytes] from [body], such as an `HttpClientResponse`, and
/// stops reading as soon as the limit is passed: the subscription is
/// cancelled, so an endless or hostile stream is not drained into memory.
/// A [timeout] bounds the whole read, not each chunk.
Future<Uint8List> readAtMost(
  Stream<List<int>> body, {
  required int maxBytes,
  Duration timeout = const Duration(seconds: 10),
}) async {
  if (maxBytes < 0) throw ArgumentError.value(maxBytes, 'maxBytes');
  final builder = BytesBuilder(copy: false);
  final done = Completer<Uint8List>();
  late final StreamSubscription<List<int>> subscription;
  subscription = body.listen(
    (chunk) {
      if (chunk.length > maxBytes - builder.length) {
        // cancel() returns a future; the error is reported without waiting.
        unawaited(subscription.cancel());
        if (!done.isCompleted) done.completeError(TooLarge(maxBytes));
        return;
      }
      builder.add(chunk);
    },
    onError: (Object error, StackTrace stack) {
      unawaited(subscription.cancel());
      if (!done.isCompleted) done.completeError(error, stack);
    },
    onDone: () {
      if (!done.isCompleted) done.complete(builder.takeBytes());
    },
    cancelOnError: true,
  );
  try {
    return await done.future.timeout(timeout);
  } on TimeoutException {
    await subscription.cancel();
    rethrow;
  }
}
