import { ConfigError, loadConfig } from "../shared/config.ts";
import { jsonLog } from "../shared/log.ts";
import { ProjectStore } from "../shared/projects.ts";
import {
  closeGracefully,
  createHttpServer,
  listen,
  PRODUCTION_LIMITS,
} from "../shared/server.ts";
import { createExpressApp } from "./app.ts";

async function main(): Promise<void> {
  let config;
  try {
    config = loadConfig(process.env);
  } catch (error) {
    if (error instanceof ConfigError) {
      process.stderr.write(`${error.message}\n`);
      process.exitCode = 1;
      return;
    }
    throw error;
  }

  const store = new ProjectStore();
  let ready = false;
  const app = createExpressApp({
    ...config,
    store,
    rateLimit: { limit: 300, windowMs: 60_000 },
    log: jsonLog,
    isReady: () => ready,
  });
  const server = createHttpServer(app, PRODUCTION_LIMITS);
  const address = await listen(server, config.port, config.host);
  ready = true;
  jsonLog({ event: "listening", port: address.port });

  const shutdown = async (signal: NodeJS.Signals): Promise<void> => {
    // Readiness fails first; behind a load balancer, wait for it to notice
    // (for example a Kubernetes preStop delay) before closing.
    ready = false;
    jsonLog({ event: "shutdown_started", signal });
    const outcome = await closeGracefully(server, config.shutdownGraceMs);
    store.close();
    jsonLog({ event: "shutdown_finished", outcome, storeClosed: store.closed });
    // No process.exit(): the process ends when nothing is left running, which
    // also proves no timer or socket was leaked.
  };
  for (const signal of ["SIGTERM", "SIGINT"] as const) {
    process.once(signal, (received) => {
      void shutdown(received);
    });
  }
}

await main();
