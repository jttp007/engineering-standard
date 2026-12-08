// Next.js calls register() once when the server starts. Check configuration here so a bad
// deployment fails at start-up instead of on the first request that needs the value.
// A throw is not enough: `next start` logs it, keeps listening and answers every request with
// 500. Exit instead, so the orchestrator sees a failed start and keeps the previous release.
export async function register() {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  const { loadConfig } = await import("./lib/config");
  try {
    loadConfig();
  } catch (error) {
    console.error(JSON.stringify({ level: "fatal", msg: "invalid configuration", error: (error as Error).message }));
    process.exit(1);
  }
}
