/** Fetch JSON with a deadline and a size limit. Never wait forever and never read an unbounded body. */
export async function fetchJson(url: string, options: { timeoutMs: number; maxBytes: number }, fetchImpl: typeof fetch = fetch): Promise<unknown> {
  const response = await fetchImpl(url, { signal: AbortSignal.timeout(options.timeoutMs), redirect: "error" });
  if (!response.ok) throw new Error(`upstream returned ${response.status}`);
  const declared = Number(response.headers.get("content-length") ?? "0");
  if (declared > options.maxBytes) throw new Error("response too large");
  const reader = response.body?.getReader();
  if (reader === undefined) return null;
  const chunks: Uint8Array[] = [];
  let total = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > options.maxBytes) { await reader.cancel(); throw new Error("response too large"); }
    chunks.push(value);
  }
  return JSON.parse(Buffer.concat(chunks).toString("utf8")) as unknown;
}
