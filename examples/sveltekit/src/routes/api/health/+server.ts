import type { RequestHandler } from "./$types";

// Liveness only: it says the process serves requests. It reads no session and no data.
export const GET: RequestHandler = () => Response.json({ status: "ok" }, { headers: { "Cache-Control": "no-store" } });
