import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { badFixturePage, cspDemoPage, listPage, signupPage, welcomePage } from "./pages.mjs";
import { safeRedirect } from "./redirect.mjs";
import { validateSignup } from "./validate.mjs";

const PUBLIC_DIR = join(dirname(fileURLToPath(import.meta.url)), "..", "public");
const MAX_BODY = 10_000;

export const SECURITY_HEADERS = {
  "Content-Security-Policy": [
    "default-src 'none'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self'",
    "connect-src 'self'",
    "form-action 'self'",
    "base-uri 'none'",
    "frame-ancestors 'none'",
    "object-src 'none'",
  ].join("; "),
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "Cross-Origin-Opener-Policy": "same-origin",
  // Strict-Transport-Security belongs on the HTTPS terminator, not on this local HTTP server.
};

const STATIC = {
  "/static/app.css": "text/css; charset=utf-8",
  "/static/app.js": "text/javascript; charset=utf-8",
  "/static/bad.css": "text/css; charset=utf-8",
  "/static/logo.svg": "image/svg+xml",
};

function send(res, status, body, type = "text/html; charset=utf-8", extra = {}) {
  res.writeHead(status, {
    "Content-Type": type,
    "Cache-Control": "no-store",
    ...(status === 413 ? { Connection: "close" } : {}),
    ...SECURITY_HEADERS,
    ...extra,
  });
  res.end(body);
}

function readForm(req) {
  return new Promise((resolve, reject) => {
    if (!String(req.headers["content-type"] ?? "").startsWith("application/x-www-form-urlencoded")) {
      return reject(Object.assign(new Error("unsupported media type"), { status: 415 }));
    }
    let size = 0;
    let tooLarge = false;
    const chunks = [];
    req.on("data", (chunk) => {
      if (tooLarge) return; // keep draining so the client can read the 413, but store nothing more
      size += chunk.length;
      if (size > MAX_BODY) {
        tooLarge = true;
        chunks.length = 0;
        reject(Object.assign(new Error("payload too large"), { status: 413 }));
        return;
      }
      chunks.push(chunk);
    });
    req.on("end", () => resolve(Object.fromEntries(new URLSearchParams(Buffer.concat(chunks).toString("utf8")))));
    req.on("error", reject);
  });
}

export function createApp() {
  return createServer(async (req, res) => {
    try {
      const url = new URL(req.url, "http://localhost");
      const path = url.pathname;

      if (STATIC[path] && req.method === "GET") {
        const file = await readFile(join(PUBLIC_DIR, path.replace("/static/", "")));
        return send(res, 200, file, STATIC[path], { "Cache-Control": "no-cache" });
      }
      if (path === "/" && req.method === "GET") return send(res, 303, "", "text/plain", { Location: "/signup" });
      if (path === "/signup" && req.method === "GET") return send(res, 200, signupPage({}));
      if (path === "/signup" && req.method === "POST") {
        const result = validateSignup(await readForm(req));
        if (!result.valid) {
          // Return the form with errors. The password is never echoed back.
          const state = { values: result.values, errors: result.errors };
          return send(res, 422, signupPage(state));
        }
        const next = safeRedirect(url.searchParams.get("next"), "/list");
        const target = `/welcome?${new URLSearchParams({ name: result.values.name, next })}`;
        return send(res, 303, "", "text/plain", { Location: target });
      }
      if (path === "/welcome" && req.method === "GET") {
        const name = (url.searchParams.get("name") ?? "").slice(0, 100);
        const next = safeRedirect(url.searchParams.get("next"), "/list");
        return send(res, 200, welcomePage({ name, next }));
      }
      if (path === "/list" && req.method === "GET") return send(res, 200, listPage(url.searchParams.get("state")));
      if (path === "/fixtures/bad-signup" && req.method === "GET") return send(res, 200, badFixturePage());
      if (path === "/fixtures/csp-demo" && req.method === "GET") return send(res, 200, cspDemoPage());
      return send(res, 404, "Not found", "text/plain; charset=utf-8");
    } catch (error) {
      const status = error.status ?? 500;
      return send(res, status, status === 500 ? "Server error" : error.message, "text/plain; charset=utf-8");
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT ?? 4173);
  // Bind to loopback only: this is a local example, not a deployable service.
  createApp().listen(port, "127.0.0.1", () => console.log(`http://127.0.0.1:${port}`));
}
