/** RFC 9457 problem details, shared by the Express and NestJS examples. */
export const PROBLEM_CONTENT_TYPE = "application/problem+json";

const TITLES: Readonly<Record<number, string>> = {
  400: "Bad Request",
  401: "Unauthorized",
  403: "Forbidden",
  404: "Not Found",
  405: "Method Not Allowed",
  408: "Request Timeout",
  413: "Content Too Large",
  415: "Unsupported Media Type",
  422: "Unprocessable Content",
  429: "Too Many Requests",
  500: "Internal Server Error",
  502: "Bad Gateway",
  503: "Service Unavailable",
  504: "Gateway Timeout",
};

export interface FieldError {
  /** RFC 6901 JSON Pointer to the field in the request. */
  readonly pointer: string;
  readonly detail: string;
}

export interface Problem {
  readonly type: "about:blank";
  readonly title: string;
  readonly status: number;
  readonly errors?: readonly FieldError[];
  readonly requestId?: string;
}

export function problem(
  status: number,
  extra: { errors?: readonly FieldError[]; requestId?: string | undefined } = {},
): Problem {
  const title = TITLES[status] ?? (status >= 500 ? "Internal Server Error" : "Bad Request");
  return {
    type: "about:blank",
    title,
    status,
    ...(extra.errors === undefined ? {} : { errors: extra.errors }),
    ...(extra.requestId === undefined ? {} : { requestId: extra.requestId }),
  };
}

/** The shape of a Standard Schema issue; zod issues match it. */
export interface SchemaIssue {
  readonly message: string;
  readonly path?: ReadonlyArray<PropertyKey | { readonly key: PropertyKey }> | undefined;
}

const MAX_ERRORS = 20;

function escapeSegment(segment: PropertyKey | { readonly key: PropertyKey }): string {
  const key = typeof segment === "object" ? segment.key : segment;
  return String(key).replaceAll("~", "~0").replaceAll("/", "~1");
}

/**
 * Field errors carry the location and the validator's message only. The
 * submitted value is never copied into the response.
 */
export function issuesToErrors(issues: readonly SchemaIssue[]): FieldError[] {
  return issues.slice(0, MAX_ERRORS).map((issue) => ({
    pointer: (issue.path ?? []).map((s) => `/${escapeSegment(s)}`).join(""),
    detail: issue.message,
  }));
}

/**
 * The status of an error that is safe to show to the client: an http-errors
 * style error (body-parser, Express) with a 4xx status and `expose: true`.
 * Its message is still never sent, because body-parser messages can quote the
 * request body.
 */
export function exposedClientStatus(error: unknown): number | undefined {
  if (typeof error !== "object" || error === null) {
    return undefined;
  }
  const { status, expose } = error as { status?: unknown; expose?: unknown };
  return typeof status === "number" && status >= 400 && status < 500 && expose === true
    ? status
    : undefined;
}
