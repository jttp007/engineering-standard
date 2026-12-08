import { loadConfig } from "../../../lib/config";
import { json, problem } from "../../../lib/http";
import { UnauthenticatedError } from "../../../lib/server/auth";
import { createProject, listProjects, RateLimitedError } from "../../../lib/server/projects";
import { parseProject } from "../../../lib/validation";

const MAX_BODY_BYTES = 16 * 1024;

export async function GET(): Promise<Response> {
  try {
    return json(200, { projects: await listProjects() });
  } catch (error) {
    if (error instanceof UnauthenticatedError) return problem(401, "Sign in to continue");
    throw error;
  }
}

export async function POST(request: Request): Promise<Response> {
  // Next.js compares Origin with Host for Server Functions only. A route handler that accepts a
  // cookie must reject cross-site requests itself.
  if (request.headers.get("origin") !== loadConfig().appOrigin) return problem(403, "Cross-site request refused");
  const contentType = request.headers.get("content-type") ?? "";
  if (!/^application\/json(\s*;|$)/i.test(contentType)) return problem(415, "Send application/json");

  const body = await request.text();
  if (Buffer.byteLength(body) > MAX_BODY_BYTES) return problem(413, "Request body is too large");
  let input: unknown;
  try {
    input = JSON.parse(body);
  } catch {
    return problem(400, "Request body is not valid JSON");
  }
  const parsed = parseProject(input);
  if (!parsed.ok) return problem(422, "The project is not valid", { errors: parsed.errors });

  try {
    const project = await createProject(parsed.data);
    return json(201, project, { Location: `/api/projects/${project.id}` });
  } catch (error) {
    if (error instanceof UnauthenticatedError) return problem(401, "Sign in to continue");
    if (error instanceof RateLimitedError) return problem(429, error.message, {}, { "Retry-After": "60" });
    throw error;
  }
}
