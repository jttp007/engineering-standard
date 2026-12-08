import { spawn } from "node:child_process";
import { expect, test } from "@playwright/test";

// adapter-node awaits the init hook before it listens, so a throw there ends the process.
function start(env: Record<string, string>): Promise<{ code: number | null; output: string }> {
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, ["build"], { env: { PATH: process.env.PATH ?? "", ...env } });
    let output = "";
    child.stdout.on("data", (chunk: Buffer) => (output += chunk));
    child.stderr.on("data", (chunk: Buffer) => (output += chunk));
    const timer = setTimeout(() => {
      child.kill("SIGKILL");
      reject(new Error(`still running after 20 s:\n${output}`));
    }, 20_000);
    child.on("exit", (code) => {
      clearTimeout(timer);
      resolve({ code, output });
    });
  });
}

for (const [label, env, message] of [
  ["missing", {}, "ORIGIN is required"],
  ["plain http on a public host", { ORIGIN: "http://projects.example.com" }, "ORIGIN must use https outside localhost"],
] as const) {
  test(`the server exits with status 1 when ORIGIN is ${label}`, async () => {
    const { code, output } = await start({ PORT: String(3290 + label.length), ...env });
    expect(code).toBe(1);
    expect(output).toContain(message);
    expect(output).not.toContain("Listening on");
  });
}
