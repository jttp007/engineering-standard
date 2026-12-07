import {
  type ArgumentsHost,
  Catch,
  type ExceptionFilter,
  HttpException,
  Inject,
} from "@nestjs/common";
import type { Response } from "express";

import { errorFields } from "../shared/http.ts";
import {
  exposedClientStatus,
  issuesToErrors,
  PROBLEM_CONTENT_TYPE,
  problem,
  type FieldError,
  type SchemaIssue,
} from "../shared/problems.ts";
import { ClientGoneError } from "../shared/upstream.ts";
import { APP_CONFIG, type NestAppConfig } from "./config.ts";

/** Thrown by the validation pipe; carries issues, never the input. */
export class SchemaValidationException extends HttpException {
  readonly errors: FieldError[];

  constructor(issues: readonly SchemaIssue[]) {
    super("Unprocessable Content", 422);
    this.errors = issuesToErrors(issues);
  }
}

/**
 * Turns every exception into RFC 9457 problem details. Messages from
 * exceptions are not sent: they can quote input or internal state.
 */
@Catch()
export class ProblemFilter implements ExceptionFilter {
  constructor(@Inject(APP_CONFIG) private readonly config: NestAppConfig) {}

  catch(exception: unknown, host: ArgumentsHost): void {
    const res = host.switchToHttp().getResponse<Response>();
    const requestId = res.locals["requestId"] as string | undefined;
    if (exception instanceof ClientGoneError) {
      return; // The connection is closed; nothing to send or report.
    }
    if (res.headersSent) {
      res.destroy();
      return;
    }
    let status: number;
    if (exception instanceof HttpException) {
      status = exception.getStatus();
    } else {
      const exposed = exposedClientStatus(exception);
      if (exposed === undefined) {
        this.config.log({ event: "unhandled_error", requestId, ...errorFields(exception) });
      }
      status = exposed ?? 500;
    }
    if (status === 401) {
      res.set("WWW-Authenticate", 'Bearer realm="api"');
    }
    const errors = exception instanceof SchemaValidationException ? exception.errors : undefined;
    res
      .status(status)
      .type(PROBLEM_CONTENT_TYPE)
      .json(problem(status, { requestId, ...(errors === undefined ? {} : { errors }) }));
  }
}
