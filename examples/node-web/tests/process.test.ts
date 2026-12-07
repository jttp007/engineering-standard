// Starts the real entry points as child processes and stops them with SIGTERM.
import assert from "node:assert/strict";
import { type ChildProcess, spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { describe, test } from "node:test";
import { fileURLToPath } from "node:url";

import { hashToken } from "../src/shared/auth.ts";
import { AUTH_A, json, JSON_HEADERS, startUpstream, TOKEN_A } from "./helpers.ts";

const ENTRY_POINTS = {
  express: fileURLToPath(new URL("../src/express/main.js", import.meta.url)),
  nest: fileURLToPath(new URL("../src/nest/main.js", import.meta.url)),
} as const;

interface Child {
  readonly process: ChildProcess;
  readonly logs: Record<string, unknown>[];
  readonly port: number;
  readonly exited: Promise<{ code: number | null; signal: NodeJS.Signals | null }>;
}

async function startChild(entry: string, env: Record<string, string>): Promise<Child> {
  const child = spawn(process.execPath, [entry], {
    env: { PATH: process.env["PATH"] ?? "", NODE_ENV: "production", ...env },
    stdio: ["ignore", "pipe", "pipe"],
  });
  const exited = once(child, "exit").then(([code, signal]) => ({
    code: code as number | null,
    signal: signal as NodeJS.Signals | null,
  }));
  const logs: Record<string, unknown>[] = [];
  const lines = createInterface({ input: child.stdout! });
  const port = await new Promise<number>((resolve, reject) => {
    lines.on("line", (line) => {
      const entry = JSON.parse(line) as Record<string, unknown>;
      logs.push(entry);
      if (entry["event"] === "listening") {
        resolve(entry["port"] as number);
      }
    });
    void exited.then(({ code }) => reject(new Error(`exited early with ${String(code)}`)));
  });
  return { process: child, logs, port, exited };
}

function envFor(ratesUrl: URL): Record<string, string> {
  return {
    PORT: "0",
    RATES_URL: ratesUrl.href,
    API_TOKENS: `tenant-a:alice:${hashToken(TOKEN_A)}`,
    SHUTDOWN_GRACE_MS: "5000",
  };
}

for (const [kind, entry] of Object.entries(ENTRY_POINTS)) {
  describe(`${kind}: process lifecycle`, () => {
    test("SIGTERM lets the in-flight request finish, then the process exits", async () => {
      const upstream = await startUpstream((_req, res) => {
        setTimeout(() => res.end(JSON.stringify({ rate: 3 })), 400);
      });
      const child = await startChild(entry, envFor(upstream.url));
      try {
        const base = `http://127.0.0.1:${child.port}`;
        assert.equal((await fetch(`${base}/health/ready`)).status, 200);
        const created = await json(
          await fetch(`${base}/projects`, {
            method: "POST",
            headers: { ...AUTH_A, ...JSON_HEADERS },
            body: JSON.stringify({ name: "p", budgetCents: 7 }),
          }),
        );
        const arrived = upstream.nextRequest();
        const inFlight = fetch(`${base}/projects/${String(created["id"])}/budget?currency=EUR`, {
          headers: AUTH_A,
        });
        await arrived;
        child.process.kill("SIGTERM");
        const response = await inFlight;
        assert.equal(response.status, 200);
        assert.deepEqual(await json(response), { currency: "EUR", amountMinor: 21 });
        const started = performance.now();
        const exit = await child.exited;
        assert.ok(performance.now() - started < 3_000, "the process did not exit promptly");
        if (kind === "express") {
          // The event loop emptied: nothing (timer, socket) was left running.
          assert.deepEqual(exit, { code: 0, signal: null });
          const finished = child.logs.find((l) => l["event"] === "shutdown_finished");
          assert.equal(finished?.["outcome"], "drained");
          assert.equal(finished?.["storeClosed"], true);
        } else {
          // Nest re-raises the signal after its hooks (exit status 143 in a
          // shell); enableShutdownHooks(signals, { useProcessExit: true }) exits 0.
          assert.deepEqual(exit, { code: null, signal: "SIGTERM" });
          const closed = child.logs.find((l) => l["event"] === "store_closed");
          assert.equal(closed?.["signal"], "SIGTERM");
          assert.equal(child.logs.find((l) => l["event"] === "http_drained")?.["outcome"], "drained");
        }
      } finally {
        child.process.kill("SIGKILL");
        await upstream.close();
      }
    });

    test("invalid configuration exits 1 and names the variable, not the value", async () => {
      const child = spawn(process.execPath, [entry], {
        env: {
          PATH: process.env["PATH"] ?? "",
          PORT: "0",
          RATES_URL: "https://rates.example.com/",
          API_TOKENS: "tenant-a:alice:SUPER-SECRET-TOKEN",
        },
        stdio: ["ignore", "pipe", "pipe"],
      });
      let stderr = "";
      child.stderr.setEncoding("utf8").on("data", (chunk: string) => (stderr += chunk));
      const [code] = await once(child, "exit");
      assert.equal(code, 1);
      assert.equal(stderr.trim(), "invalid configuration: API_TOKENS");
    });
  });
}
