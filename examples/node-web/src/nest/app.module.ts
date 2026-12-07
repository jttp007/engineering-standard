import type { Server } from "node:http";

import {
  type BeforeApplicationShutdown,
  type DynamicModule,
  Inject,
  Injectable,
  type MiddlewareConsumer,
  Module,
  type NestModule,
  type OnApplicationShutdown,
  RequestMethod,
  StandardSchemaValidationPipe,
} from "@nestjs/common";
import { APP_FILTER, APP_GUARD, APP_PIPE, HttpAdapterHost } from "@nestjs/core";

import type { ProjectStore } from "../shared/projects.ts";
import { closeGracefully } from "../shared/server.ts";
import { BearerAuthGuard } from "./auth.ts";
import { APP_CONFIG, type NestAppConfig, PROJECT_STORE } from "./config.ts";
import { HealthController } from "./health.controller.ts";
import { ProblemFilter, SchemaValidationException } from "./problem.filter.ts";
import { ProjectsController } from "./projects.controller.ts";
import { RequireJsonMiddleware } from "./require-json.middleware.ts";

/**
 * Drains HTTP before the providers shut down. Nest's own close calls
 * `server.close()`, which waits for idle and never-used connections, and
 * `forceCloseConnections` would cut in-flight requests instead.
 */
@Injectable()
export class HttpDrain implements BeforeApplicationShutdown {
  constructor(
    private readonly adapterHost: HttpAdapterHost,
    @Inject(APP_CONFIG) private readonly config: NestAppConfig,
  ) {}

  async beforeApplicationShutdown(): Promise<void> {
    const server = this.adapterHost.httpAdapter.getHttpServer() as Server;
    if (server.listening) {
      const outcome = await closeGracefully(server, this.config.shutdownGraceMs);
      this.config.log({ event: "http_drained", outcome });
    }
  }
}

/** Closes process-wide resources once requests have finished. */
@Injectable()
export class StoreLifecycle implements OnApplicationShutdown {
  constructor(
    @Inject(PROJECT_STORE) private readonly store: ProjectStore,
    @Inject(APP_CONFIG) private readonly config: NestAppConfig,
  ) {}

  onApplicationShutdown(signal?: string): void {
    this.store.close();
    this.config.log({ event: "store_closed", signal: signal ?? "app.close()" });
  }
}

@Module({})
export class AppModule implements NestModule {
  configure(consumer: MiddlewareConsumer): void {
    consumer
      .apply(RequireJsonMiddleware)
      .forRoutes({ path: "projects", method: RequestMethod.POST });
  }

  static forRoot(config: NestAppConfig): DynamicModule {
    return {
      module: AppModule,
      controllers: [HealthController, ProjectsController],
      providers: [
        { provide: APP_CONFIG, useValue: config },
        { provide: PROJECT_STORE, useValue: config.store },
        { provide: APP_GUARD, useClass: BearerAuthGuard },
        { provide: APP_FILTER, useClass: ProblemFilter },
        {
          provide: APP_PIPE,
          useValue: new StandardSchemaValidationPipe({
            exceptionFactory: (issues) => new SchemaValidationException(issues),
          }),
        },
        HttpDrain,
        StoreLifecycle,
      ],
    };
  }
}
