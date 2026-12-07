import type { TokenTable } from "../shared/auth.ts";
import type { Logger } from "../shared/http.ts";
import type { ProjectStore } from "../shared/projects.ts";
import type { ServerLimits } from "../shared/server.ts";

export interface NestAppConfig {
  readonly tokens: TokenTable;
  readonly store: ProjectStore;
  readonly ratesBaseUrl: URL;
  readonly upstreamTimeoutMs: number;
  readonly bodyLimitBytes: number;
  readonly limits: ServerLimits;
  /** How long in-flight requests may run once shutdown starts. */
  readonly shutdownGraceMs: number;
  readonly log: Logger;
}

export const APP_CONFIG = Symbol("APP_CONFIG");
export const PROJECT_STORE = Symbol("PROJECT_STORE");
