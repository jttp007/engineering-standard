// Runs Lighthouse against the example server in a headless Chrome.
import * as chromeLauncher from "chrome-launcher";
import lighthouse from "lighthouse";
import { createPerfServer } from "../server.mjs";

export async function startServer() {
  const server = createPerfServer();
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  return { server, origin: `http://127.0.0.1:${server.address().port}` };
}

export async function launchChrome() {
  const chromeFlags = ["--headless=new", "--disable-gpu"];
  if (process.env.PW_NO_SANDBOX === "1") chromeFlags.push("--no-sandbox");
  // CHROME_PATH (or PW_EXECUTABLE_PATH) picks the browser; otherwise chrome-launcher finds Chrome.
  const chromePath = process.env.CHROME_PATH ?? process.env.PW_EXECUTABLE_PATH;
  return chromeLauncher.launch({ chromeFlags, ...(chromePath === undefined ? {} : { chromePath }) });
}

// Desktop settings with Lighthouse's simulated throttling, performance category only.
export async function audit(chrome, url) {
  const result = await lighthouse(
    url,
    { port: chrome.port, output: "json", logLevel: "error", onlyCategories: ["performance"] },
    { extends: "lighthouse:default", settings: { formFactor: "desktop", screenEmulation: { mobile: false, width: 1350, height: 940, deviceScaleFactor: 1, disabled: false }, throttlingMethod: "simulate" } },
  );
  return result.lhr;
}
