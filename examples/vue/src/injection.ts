import { inject, type InjectionKey } from "vue";
import type { Api } from "./api.ts";

// Components get the API through provide/inject, so tests can provide a fake.
export const API: InjectionKey<Api> = Symbol("api");

export function useApi(): Api {
  const api = inject(API);
  if (api === undefined) throw new Error("No API provided");
  return api;
}
