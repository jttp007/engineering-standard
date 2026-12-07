import { rateResponseSchema } from "./schemas.ts";

export class UpstreamTimeoutError extends Error {
  override readonly name = "UpstreamTimeoutError";
}

export class UpstreamError extends Error {
  override readonly name = "UpstreamError";
}

/** The caller went away; there is nobody to answer and nothing to report. */
export class ClientGoneError extends Error {
  override readonly name = "ClientGoneError";
}

const MAX_RESPONSE_BYTES = 16 * 1024;

async function readBounded(response: Response, limit: number): Promise<string> {
  if (response.body === null) {
    return "";
  }
  const chunks: Uint8Array[] = [];
  let total = 0;
  for await (const chunk of response.body) {
    total += chunk.byteLength;
    if (total > limit) {
      throw new UpstreamError("upstream response too large");
    }
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString("utf8");
}

/**
 * Calls the exchange-rate service with a deadline that covers connecting,
 * the headers, and the body. `signal` aborts the call when the client that
 * asked for it goes away.
 */
export async function fetchExchangeRate(
  baseUrl: URL,
  currency: string,
  options: { timeoutMs: number; signal: AbortSignal },
): Promise<number> {
  const url = new URL(`rates/${encodeURIComponent(currency)}`, baseUrl);
  const deadline = AbortSignal.timeout(options.timeoutMs);
  const signal = AbortSignal.any([deadline, options.signal]);
  try {
    const response = await fetch(url, {
      signal,
      redirect: "error",
      headers: { accept: "application/json" },
    });
    if (!response.ok) {
      await response.body?.cancel();
      throw new UpstreamError(`upstream answered ${response.status}`);
    }
    const parsed = rateResponseSchema.safeParse(
      JSON.parse(await readBounded(response, MAX_RESPONSE_BYTES)),
    );
    if (!parsed.success) {
      throw new UpstreamError("upstream response did not match the contract");
    }
    return parsed.data.rate;
  } catch (error) {
    if (deadline.aborted) {
      throw new UpstreamTimeoutError(`no answer within ${options.timeoutMs} ms`, {
        cause: error,
      });
    }
    if (options.signal.aborted) {
      throw new ClientGoneError("client went away", { cause: error });
    }
    if (error instanceof UpstreamError) {
      throw error;
    }
    throw new UpstreamError("upstream request failed", { cause: error });
  }
}
