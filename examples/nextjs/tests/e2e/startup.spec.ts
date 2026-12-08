import { spawn } from "node:child_process";
import { expect, test } from "@playwright/test";

// next start does not stop when instrumentation's register() throws: it keeps listening and
// answers 500. The example exits instead; these tests hold it to that.
function start(env: Record<string, string>): Promise<{ code: number | null; output: string }> {
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, ["node_modules/next/dist/bin/next", "start"], {
      env: { PATH: process.env.PATH ?? "", NODE_ENV: "production", NEXT_TELEMETRY_DISABLED: "1", ...env },
    });
    let output = "";
    child.stdout.on("data", (chunk) => (output += chunk));
    child.stderr.on("data", (chunk) => (output += chunk));
    const timer = setTimeout(() => {
      child.kill("SIGKILL");
      reject(new Error(`still running after 30 s:\n${output}`));
    }, 30_000);
    child.on("exit", (code) => {
      clearTimeout(timer);
      resolve({ code, output });
    });
  });
}

for (const [label, env, message] of [
  ["missing", {}, "APP_ORIGIN is required"],
  ["plain http on a public host", { APP_ORIGIN: "http://projects.example.com" }, "APP_ORIGIN must use https outside localhost"],
] as const) {
  test(`the server exits with status 1 when APP_ORIGIN is ${label}`, async () => {
    const { code, output } = await start({ PORT: String(3190 + label.length), ...env });
    expect(code).toBe(1);
    const fatal = output.split("\n").find((line) => line.startsWith("{"));
    expect(JSON.parse(fatal!)).toEqual({ level: "fatal", msg: "invalid configuration", error: expect.stringContaining(message) });
  });
}
