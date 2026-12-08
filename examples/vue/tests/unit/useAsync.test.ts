import { effectScope, nextTick } from "vue";
import { describe, expect, test } from "vitest";
import { ApiError } from "../../src/api.ts";
import { useAsync } from "../../src/composables/useAsync.ts";

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((done, fail) => {
    resolve = done;
    reject = fail;
  });
  return { promise, resolve, reject };
}

const flush = async () => {
  await Promise.resolve();
  await nextTick();
};

describe("useAsync", () => {
  test("goes from loading to success", async () => {
    const scope = effectScope();
    const { state } = scope.run(() => useAsync(async () => ["a"]))!;
    expect(state.value).toEqual({ status: "loading" });
    await flush();
    expect(state.value).toEqual({ status: "success", data: ["a"] });
    scope.stop();
  });

  test("shows an ApiError's message, and a generic one for anything else", async () => {
    const scope = effectScope();
    const known = scope.run(() => useAsync(async () => Promise.reject(new ApiError("network", "Offline."))))!;
    const unknown = scope.run(() => useAsync(async () => Promise.reject(new Error("TypeError: x is undefined"))))!;
    await flush();
    expect(known.state.value).toEqual({ status: "error", message: "Offline." });
    expect(unknown.state.value).toEqual({ status: "error", message: "Something went wrong." });
    scope.stop();
  });

  test("reload cancels the request in flight and a late answer from it is ignored", async () => {
    const calls: Array<{ signal: AbortSignal; answer: ReturnType<typeof deferred<string>> }> = [];
    const scope = effectScope();
    const { state, reload } = scope.run(() =>
      useAsync((signal) => {
        const answer = deferred<string>();
        calls.push({ signal, answer });
        return answer.promise;
      }),
    )!;
    void reload();
    expect(calls[0]!.signal.aborted).toBe(true);
    calls[1]!.answer.resolve("new");
    await flush();
    calls[0]!.answer.resolve("old");
    await flush();
    expect(state.value).toEqual({ status: "success", data: "new" });
    scope.stop();
  });

  test("a cancelled request that fails late does not show an error", async () => {
    const answers: Array<ReturnType<typeof deferred<string>>> = [];
    const scope = effectScope();
    const { state, reload } = scope.run(() =>
      useAsync(() => {
        answers.push(deferred<string>());
        return answers[answers.length - 1]!.promise;
      }),
    )!;
    void reload();
    answers[1]!.resolve("fresh");
    await flush();
    answers[0]!.reject(new ApiError("network", "late failure"));
    await flush();
    expect(state.value).toEqual({ status: "success", data: "fresh" });
    scope.stop();
  });

  test("leaving the component cancels the request", () => {
    let seen: AbortSignal | undefined;
    const scope = effectScope();
    scope.run(() => useAsync((signal) => {
      seen = signal;
      return new Promise(() => {});
    }));
    scope.stop();
    expect(seen!.aborted).toBe(true);
  });
});
