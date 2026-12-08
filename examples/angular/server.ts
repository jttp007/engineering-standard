// A small static host for the built app: what a CDN or web server must do for this app.
// Strict CSP with Trusted Types, security headers, immutable caching for hashed files only,
// index.html for client routes, and 404 for missing files. No API: tests answer /api/* in the browser.
import { createReadStream } from "node:fs";
import { stat } from "node:fs/promises";
import { type Server, createServer } from "node:http";
import { basename, extname, join, normalize, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

export const CSP = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self'",
  "img-src 'self' data:",
  "connect-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
  // Only Angular's own policies may create HTML or script URLs; a bypassSecurityTrust* call
  // would need 'angular#unsafe-bypass', which is deliberately absent.
  "require-trusted-types-for 'script'",
  "trusted-types angular angular#bundler",
].join("; ");

const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
  ".svg": "image/svg+xml",
  ".ico": "image/x-icon",
};
// Angular's output names: main-HASH.js, chunk-HASH.js, styles-HASH.css. The eight-character hash
// can contain "-" and "_" (chunk-DpJgYD-R.js).
export const HASHED = /^(?:main|polyfills|styles|chunk)-[A-Za-z0-9_-]{8}\.(?:js|css)$/;

export function createAppServer(root: string): Server {
  const base = resolve(root);
  return createServer(async (request, response) => {
    const headers: Record<string, string> = {
      "Content-Security-Policy": CSP,
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "strict-origin-when-cross-origin",
      "Cross-Origin-Opener-Policy": "same-origin",
    };
    if (request.method !== "GET" && request.method !== "HEAD") {
      response.writeHead(405, { ...headers, Allow: "GET, HEAD" }).end();
      return;
    }
    let pathname: string;
    try {
      pathname = decodeURIComponent(new URL(request.url ?? "/", "http://localhost").pathname);
    } catch {
      response.writeHead(400, headers).end();
      return;
    }
    const target = normalize(join(base, pathname));
    if (target !== base && !target.startsWith(base + sep)) {
      response.writeHead(404, headers).end();
      return;
    }
    const extension = extname(pathname);
    let file = target;
    if (extension === "") {
      // A client route: serve the app shell, never cached, so a deploy takes effect at once.
      file = join(base, "index.html");
    }
    try {
      const info = await stat(file);
      if (!info.isFile()) throw new Error("not a file");
    } catch {
      response.writeHead(404, { ...headers, "Content-Type": "text/plain; charset=utf-8" }).end("Not found");
      return;
    }
    const cache = HASHED.test(basename(file)) ? "public, max-age=31536000, immutable" : "no-cache";
    response.writeHead(200, { ...headers, "Content-Type": TYPES[extname(file)] ?? "application/octet-stream", "Cache-Control": cache });
    if (request.method === "HEAD") {
      response.end();
      return;
    }
    createReadStream(file).pipe(response);
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.env["PORT"] ?? 4280);
  const root = fileURLToPath(new URL("./dist/browser", import.meta.url));
  createAppServer(root).listen(port, "localhost", () => console.log(`Serving ${root} on http://localhost:${port}`));
}
