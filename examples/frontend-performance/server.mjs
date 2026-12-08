// Serves the example pages. "?delay=ms" on a static file holds the response, so tests can make an
// image arrive after the text it would push down.
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL(".", import.meta.url));
const TYPES = { ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".png": "image/png", ".webp": "image/webp", ".avif": "image/avif" };
const PAGES = new Set(["good", "unsized", "lazy-hero", "blocking", "yielding"]);

export function createPerfServer() {
  return createServer(async (request, response) => {
    const url = new URL(request.url ?? "/", "http://localhost");
    let file;
    if (PAGES.has(url.pathname.slice(1))) file = join(root, "pages", `${url.pathname.slice(1)}.html`);
    else if (/^\/static\/[a-z0-9-]+\.(css|js|png|webp|avif)$/.test(url.pathname)) file = join(root, url.pathname);
    else return response.writeHead(404).end();
    const delay = Math.min(Number(url.searchParams.get("delay") ?? 0) || 0, 5000);
    if (delay > 0) await new Promise((resolve) => setTimeout(resolve, delay));
    try {
      const body = await readFile(file);
      response.writeHead(200, { "Content-Type": TYPES[extname(file)], "Cache-Control": "no-cache" }).end(body);
    } catch {
      response.writeHead(404).end();
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT ?? 4300);
  createPerfServer().listen(port, "127.0.0.1", () => console.log(`http://127.0.0.1:${port}/good`));
}
