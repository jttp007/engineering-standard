import { onScopeDispose, shallowRef, type ShallowRef } from "vue";
import { ApiError } from "../api.ts";

export type AsyncState<T> =
  | { status: "loading" }
  | { status: "success"; data: T }
  | { status: "error"; message: string };

// Loads data and keeps exactly one request in flight: reload() cancels the previous request, and
// a late answer from a cancelled request is ignored. Leaving the component cancels it too.
export function useAsync<T>(load: (signal: AbortSignal) => Promise<T>): { state: ShallowRef<AsyncState<T>>; reload: () => Promise<void> } {
  const state = shallowRef<AsyncState<T>>({ status: "loading" });
  let controller: AbortController | undefined;

  async function reload() {
    controller?.abort();
    const current = new AbortController();
    controller = current;
    state.value = { status: "loading" };
    try {
      const data = await load(current.signal);
      if (controller === current) state.value = { status: "success", data };
    } catch (error) {
      if (controller !== current || current.signal.aborted) return;
      state.value = { status: "error", message: error instanceof ApiError ? error.message : "Something went wrong." };
    }
  }

  onScopeDispose(() => controller?.abort());
  void reload();
  return { state, reload };
}
