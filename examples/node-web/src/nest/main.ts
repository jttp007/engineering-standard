import type { AddressInfo } from "node:net";

import { ConfigError, loadConfig } from "../shared/config.ts";
import { jsonLog } from "../shared/log.ts";
import { ProjectStore } from "../shared/projects.ts";
import { PRODUCTION_LIMITS } from "../shared/server.ts";
import { createNestApp } from "./create-app.ts";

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
  const app = await createNestApp({
    ...config,
    store: new ProjectStore(),
    limits: PRODUCTION_LIMITS,
    log: jsonLog,
  });
  // On SIGTERM or SIGINT, app.close() runs: new requests get 503, HttpDrain
  // lets in-flight ones finish, then onApplicationShutdown closes the store.
  app.enableShutdownHooks(["SIGTERM", "SIGINT"]);
  await app.listen(config.port, config.host);
  jsonLog({ event: "listening", port: (app.getHttpServer().address() as AddressInfo).port });
}

await main();
