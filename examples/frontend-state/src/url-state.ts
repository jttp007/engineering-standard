// List state that belongs in the URL: parsed and normalised on every read, written in one
// canonical order so equal states give equal URLs (and equal cache keys).
import type { SearchParams } from "./api.ts";

const SORTS = ["name", "created", "budget"] as const;
export const MAX_PAGE = 1000;
export const MAX_QUERY = 100;

export function parseListParams(search: string): SearchParams {
  const params = new URLSearchParams(search);
  const q = (params.get("q") ?? "").trim().slice(0, MAX_QUERY);
  const sortValue = params.get("sort");
  const sort = (SORTS as readonly string[]).includes(sortValue ?? "") ? (sortValue as SearchParams["sort"]) : "created";
  const pageText = params.get("page") ?? "1";
  const page = /^\d{1,4}$/.test(pageText) ? Math.min(Math.max(Number(pageText), 1), MAX_PAGE) : 1;
  return { q, sort, page };
}

export function toSearch(params: SearchParams): string {
  const out = new URLSearchParams();
  if (params.q !== "") out.set("q", params.q);
  if (params.sort !== "created") out.set("sort", params.sort);
  if (params.page !== 1) out.set("page", String(params.page));
  const text = out.toString();
  return text === "" ? "" : `?${text}`;
}

// Typing replaces the history entry; choosing a page or sort pushes one, so Back undoes it.
export function writeListParams(params: SearchParams, mode: "replace" | "push"): void {
  const url = `${window.location.pathname}${toSearch(params)}`;
  if (mode === "push") window.history.pushState(null, "", url);
  else window.history.replaceState(null, "", url);
}
