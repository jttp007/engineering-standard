// Fails when the compressed size of the initial JavaScript exceeds the budget.
import { readFileSync, readdirSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { join } from "node:path";

export function gzipTotal(dir, ext) {
  return readdirSync(dir).filter((f) => f.endsWith(ext)).reduce((n, f) => n + gzipSync(readFileSync(join(dir, f))).length, 0);
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const limit = Number(process.argv[2] ?? 170 * 1024);
  const total = gzipTotal("dist/assets", ".js");
  console.log(`JavaScript gzip total: ${total} bytes (limit ${limit})`);
  if (total > limit) { console.error("Budget exceeded"); process.exit(1); }
}
