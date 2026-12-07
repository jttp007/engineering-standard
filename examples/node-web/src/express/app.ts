import express, {
  type ErrorRequestHandler,
  type Express,
  type NextFunction,
  type Request,
  type RequestHandler,
  type Response,
} from "express";
import helmet from "helmet";

import { authenticate, type Identity, type TokenTable } from "../shared/auth.ts";
import {
  clientGoneSignal,
  errorFields,
  requestIdFor,
  type Logger,
} from "../shared/http.ts";
import {
  exposedClientStatus,
  issuesToErrors,
  PROBLEM_CONTENT_TYPE,
  problem,
  type FieldError,
} from "../shared/problems.ts";
import { type ProjectStore, toView } from "../shared/projects.ts";
import {
  budgetQuerySchema,
  createProjectSchema,
  projectIdSchema,
} from "../shared/schemas.ts";
import {
  ClientGoneError,
  fetchExchangeRate,
  UpstreamError,
  UpstreamTimeoutError,
} from "../shared/upstream.ts";
import { rateLimitByIp, type RateLimitOptions } from "./rate-limit.ts";

export interface ExpressAppConfig {
  readonly tokens: TokenTable;
  readonly store: ProjectStore;
  readonly ratesBaseUrl: URL;
  readonly upstreamTimeoutMs: number;
  readonly bodyLimitBytes: number;
  /** Number of proxies in front of the service; 0 ignores X-Forwarded-For. */
  readonly trustedProxyHops: number;
  readonly rateLimit: RateLimitOptions;
  readonly log: Logger;
  readonly isReady: () => boolean;
}

function sendProblem(
  res: Response,
  status: number,
  errors?: readonly FieldError[],
): void {
  const requestId = res.locals["requestId"] as string | undefined;
  res
    .status(status)
    .type(PROBLEM_CONTENT_TYPE)
    .json(problem(status, { requestId, ...(errors === undefined ? {} : { errors }) }));
}

function identityOf(res: Response): Identity {
  const identity = res.locals["identity"] as Identity | undefined;
  if (identity === undefined) {
    throw new Error("route registered outside the authenticated router");
  }
  return identity;
}

function requestLogging(log: Logger): RequestHandler {
  return (req, res, next) => {
    const requestId = requestIdFor(req);
    const started = performance.now();
    res.locals["requestId"] = requestId;
    res.set("X-Request-Id", requestId);
    res.once("finish", () => {
      // The route pattern, not the URL: query strings can carry secrets.
      log({
        event: "request",
        requestId,
        method: req.method,
        route: (req.route as { path?: string } | undefined)?.path ?? "unmatched",
        status: res.statusCode,
        durationMs: Math.round(performance.now() - started),
      });
    });
    next();
  };
}

function requireBearer(tokens: TokenTable): RequestHandler {
  return (req, res, next) => {
    const identity = authenticate(req.get("authorization"), tokens);
    if (identity === undefined) {
      res.set("WWW-Authenticate", 'Bearer realm="api"');
      sendProblem(res, 401);
      return;
    }
    res.locals["identity"] = identity;
    next();
  };
}

const requireJson: RequestHandler = (req, res, next) => {
  if (req.is("application/json") === false) {
    sendProblem(res, 415);
    return;
  }
  next();
};

function problemHandler(log: Logger): ErrorRequestHandler {
  return (error: unknown, req: Request, res: Response, next: NextFunction) => {
    if (res.headersSent) {
      // Too late for a problem body; Express closes the connection.
      next(error);
      return;
    }
    const status = exposedClientStatus(error);
    if (status === undefined) {
      log({
        event: "unhandled_error",
        requestId: res.locals["requestId"],
        method: req.method,
        ...errorFields(error),
      });
    }
    sendProblem(res, status ?? 500);
  };
}

export function createExpressApp(config: ExpressAppConfig): Express {
  const app = express();
  // Hop count, never `true`: with `true`, req.ip is whatever the client puts
  // first in X-Forwarded-For. Express 5 already uses the "simple" query parser.
  app.set("trust proxy", config.trustedProxyHops === 0 ? false : config.trustedProxyHops);

  app.use(requestLogging(config.log));
  // Helmet 8 defaults: CSP, HSTS, nosniff, frame options, and no X-Powered-By.
  app.use(helmet());

  app.get("/health/live", (_req, res) => {
    res.json({ status: "ok" });
  });
  app.get("/health/ready", (_req, res) => {
    if (config.isReady()) {
      res.json({ status: "ready" });
    } else {
      sendProblem(res, 503);
    }
  });

  // Everything below requires a token; bodies are parsed only after that.
  const api = express.Router();
  api.use(rateLimitByIp(config.rateLimit));
  api.use(requireBearer(config.tokens));
  api.use(
    express.json({
      limit: config.bodyLimitBytes,
      // No compressed request bodies (and so no decompression bombs).
      inflate: false,
      strict: true,
      type: "application/json",
    }),
  );

  api.post("/projects", requireJson, (req, res) => {
    const parsed = createProjectSchema.safeParse(req.body);
    if (!parsed.success) {
      sendProblem(res, 422, issuesToErrors(parsed.error.issues));
      return;
    }
    const project = config.store.create(identityOf(res), parsed.data);
    res.status(201).location(`/projects/${project.id}`).json(toView(project));
  });

  api.get("/projects/:id", (req, res) => {
    const id = projectIdSchema.safeParse(req.params["id"]);
    const project = id.success
      ? config.store.findForTenant(identityOf(res).tenantId, id.data)
      : undefined;
    if (project === undefined) {
      sendProblem(res, 404);
      return;
    }
    res.json(toView(project));
  });

  // Express 5 passes a rejected promise from an async handler to the error
  // handler; in Express 4 it was an unhandled rejection unless wrapped.
  api.get("/projects/:id/budget", async (req, res) => {
    const query = budgetQuerySchema.safeParse(req.query);
    if (!query.success) {
      sendProblem(res, 422, issuesToErrors(query.error.issues));
      return;
    }
    const id = projectIdSchema.safeParse(req.params["id"]);
    const project = id.success
      ? config.store.findForTenant(identityOf(res).tenantId, id.data)
      : undefined;
    if (project === undefined) {
      sendProblem(res, 404);
      return;
    }
    const signal = clientGoneSignal(res);
    try {
      const rate = await fetchExchangeRate(config.ratesBaseUrl, query.data.currency, {
        timeoutMs: config.upstreamTimeoutMs,
        signal,
      });
      res.json({
        currency: query.data.currency,
        amountMinor: Math.round(project.budgetCents * rate),
      });
    } catch (error) {
      if (error instanceof ClientGoneError) {
        return; // Nobody is waiting for the answer.
      }
      if (error instanceof UpstreamTimeoutError) {
        sendProblem(res, 504);
      } else if (error instanceof UpstreamError) {
        config.log({ event: "upstream_error", requestId: res.locals["requestId"], ...errorFields(error) });
        sendProblem(res, 502);
      } else {
        throw error;
      }
    }
  });

  app.use(api);
  app.use((_req, res) => {
    sendProblem(res, 404);
  });
  app.use(problemHandler(config.log));
  return app;
}
