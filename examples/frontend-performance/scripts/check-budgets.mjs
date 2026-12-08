// Fails when a route's JavaScript or CSS (compressed with gzip) or its largest image is over the
// budget for its route type. Usage: node scripts/check-budgets.mjs budgets.json
import { readFileSync, statSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";

export function checkBudgets(configPath) {
  const config = JSON.parse(readFileSync(configPath, "utf8"));
  const base = dirname(resolve(configPath));
  const problems = [];
  const report = [];
  for (const [route, entry] of Object.entries(config.routes)) {
    const limits = config.limits[entry.type];
    if (limits === undefined) {
      problems.push(`${route}: unknown route type "${entry.type}"`);
      continue;
    }
    const gzipKb = (files) => files.reduce((sum, file) => sum + gzipSync(readFileSync(resolve(base, file)), { level: 9 }).length, 0) / 1024;
    const js = gzipKb(entry.javascript ?? []);
    const css = gzipKb(entry.css ?? []);
    const image = Math.max(0, ...(entry.images ?? []).map((file) => statSync(resolve(base, file)).size / 1024));
    report.push({ route, js, css, image });
    if (js > limits.javascriptKb) problems.push(`${route}: JavaScript ${js.toFixed(1)} KB > ${limits.javascriptKb} KB`);
    if (css > limits.cssKb) problems.push(`${route}: CSS ${css.toFixed(1)} KB > ${limits.cssKb} KB`);
    if (image > limits.largestImageKb) problems.push(`${route}: largest image ${image.toFixed(1)} KB > ${limits.largestImageKb} KB`);
  }
  return { problems, report };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const { problems, report } = checkBudgets(process.argv[2] ?? "budgets.json");
  for (const line of report) console.log(`${line.route}: JS ${line.js.toFixed(1)} KB, CSS ${line.css.toFixed(1)} KB, largest image ${line.image.toFixed(1)} KB`);
  if (problems.length > 0) {
    console.error(problems.join("\n"));
    process.exit(1);
  }
}
