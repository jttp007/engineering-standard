import "reflect-metadata";

import { NestFactory } from "@nestjs/core";
import { ExpressAdapter, type NestExpressApplication } from "@nestjs/platform-express";
import type { NextFunction, Request, Response } from "express";

import { requestIdFor } from "../shared/http.ts";
import { applyLimits, trackConnections } from "../shared/server.ts";
import { AppModule } from "./app.module.ts";
import type { NestAppConfig } from "./config.ts";

export async function createNestApp(config: NestAppConfig): Promise<NestExpressApplication> {
  const app = await NestFactory.create<NestExpressApplication>(
    AppModule.forRoot(config),
    new ExpressAdapter(),
    {
      // Register the JSON parser below, with a limit and without inflation.
      bodyParser: false,
      logger: false,
      // Throw on a bootstrap error instead of calling process.exit().
      abortOnError: false,
    },
  );
  const server = app.getHttpServer();
  applyLimits(server, config.limits);
  trackConnections(server);
  app.use((req: Request, res: Response, next: NextFunction) => {
    const requestId = requestIdFor(req);
    res.locals["requestId"] = requestId;
    res.set("X-Request-Id", requestId);
    next();
  });
  app.useSecurityHeaders();
  app.enableCsrfProtection();
  app.useBodyParser("json", {
    limit: config.bodyLimitBytes,
    inflate: false,
    strict: true,
    type: "application/json",
  });
  return app;
}
