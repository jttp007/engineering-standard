import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { request } from "node:http";
import type { AddressInfo } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { CSP, createAppServer } from "../../server.ts";

// A fake build next to a file outside it, to prove requests cannot leave the build folder.
const parent = mkdtempSync(join(tmpdir(), "angular-host-"));
const root = join(parent, "browser");
mkdirSync(root);
writeFileSync(join(parent, "secret.txt"), "outside the build");
writeFileSync(join(root, "index.html"), "<!doctype html><title>shell</title>");
writeFileSync(join(root, "main-ABCD1234.js"), "export {};");
writeFileSync(join(root, "chunk-DpJgYD-R.js"), "export {};");
writeFileSync(join(root, "styles-WXYZ_789.css"), "body{}");
writeFileSync(join(root, "3rdpartylicenses.txt"), "licenses");

const server = createAppServer(root);
let port = 0;
before(async () => {
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  port = (server.address() as AddressInfo).port;
});
after(() => server.close());

type Reply = { status: number; headers: Record<string, string | string[] | undefined>; body: string };
function get(path: string, method = "GET"): Promise<Reply> {
  return new Promise((resolve, reject) => {
    // path is sent as written, so "..", "%2e" and "%2f" reach the server unchanged.
    const req = request({ host: "127.0.0.1", port, path, method }, (res) => {
      let body = "";
      res.setEncoding("utf8");
      res.on("data", (chunk: string) => (body += chunk));
      res.on("end", () => resolve({ status: res.statusCode ?? 0, headers: res.headers, body }));
    });
    req.on("error", reject);
    req.end();
  });
}

test("client routes get the app shell with the CSP, Trusted Types and no caching", async () => {
  for (const path of ["/", "/projects", "/projects/new", "/projects/11111111-1111-4111-8111-111111111111"]) {
    const reply = await get(path);
    assert.equal(reply.status, 200, path);
    assert.match(reply.body, /<title>shell<\/title>/);
    assert.equal(reply.headers["cache-control"], "no-cache");
    assert.equal(reply.headers["content-type"], "text/html; charset=utf-8");
  }
  const { headers } = await get("/projects");
  assert.equal(headers["content-security-policy"], CSP);
  assert.equal(headers["x-content-type-options"], "nosniff");
  assert.equal(headers["referrer-policy"], "strict-origin-when-cross-origin");
});

test("the CSP allows no inline script, eval or framing, and requires Angular's Trusted Types policies", () => {
  const directives = new Map(CSP.split("; ").map((d) => [d.split(" ")[0], d.split(" ").slice(1)] as const));
  assert.deepEqual(directives.get("script-src"), ["'self'"]);
  assert.deepEqual(directives.get("style-src"), ["'self'"]);
  assert.deepEqual(directives.get("object-src"), ["'none'"]);
  assert.deepEqual(directives.get("frame-ancestors"), ["'none'"]);
  assert.deepEqual(directives.get("require-trusted-types-for"), ["'script'"]);
  assert.deepEqual(directives.get("trusted-types"), ["angular", "angular#bundler"]);
  assert.doesNotMatch(CSP, /unsafe-inline|unsafe-eval|unsafe-bypass/);
});

test("hashed files are cached for a year; other files are revalidated", async () => {
  const script = await get("/main-ABCD1234.js");
  assert.equal(script.status, 200);
  assert.equal(script.headers["cache-control"], "public, max-age=31536000, immutable");
  assert.equal(script.headers["content-type"], "text/javascript; charset=utf-8");
  assert.equal((await get("/styles-WXYZ_789.css")).headers["cache-control"], "public, max-age=31536000, immutable");
  assert.equal((await get("/chunk-DpJgYD-R.js")).headers["cache-control"], "public, max-age=31536000, immutable");
  assert.equal((await get("/3rdpartylicenses.txt")).headers["cache-control"], "no-cache");
});

test("a missing file is a 404, not the app shell", async () => {
  const reply = await get("/chunk-MISSING1.js");
  assert.equal(reply.status, 404);
  assert.doesNotMatch(reply.body, /shell/);
  assert.equal(reply.headers["content-security-policy"], CSP);
});

test("paths cannot leave the build folder", async () => {
  for (const path of ["/../secret.txt", "/%2e%2e/secret.txt", "/..%2fsecret.txt", "/%2e%2e%2fsecret.txt"]) {
    const reply = await get(path);
    assert.notEqual(reply.status, 200, path);
    assert.doesNotMatch(reply.body, /outside the build/, path);
  }
});

test("only GET and HEAD are served, and a malformed path is a 400", async () => {
  const post = await get("/projects", "POST");
  assert.equal(post.status, 405);
  assert.equal(post.headers["allow"], "GET, HEAD");
  const head = await get("/main-ABCD1234.js", "HEAD");
  assert.equal(head.status, 200);
  assert.equal(head.body, "");
  assert.equal((await get("/%E0%A4%A")).status, 400);
});
