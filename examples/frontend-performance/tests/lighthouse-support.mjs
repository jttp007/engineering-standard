// Runs Lighthouse against the example server in a headless Chrome.
import * as chromeLauncher from "chrome-launcher";
import lighthouse from "lighthouse";
import desktopConfig from "lighthouse/core/config/desktop-config.js";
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

// Lighthouse's own desktop configuration (desktop screen, 40 ms RTT, 10 Mbit/s, no CPU slowdown)
// with simulated throttling, performance category only. Setting only formFactor to "desktop" keeps
// the mobile throttling (150 ms RTT, 1.6 Mbit/s, 4x CPU) while scoring against desktop thresholds.
export async function audit(chrome, url) {
  const config = { ...desktopConfig, settings: { ...desktopConfig.settings, throttlingMethod: "simulate" } };
  const result = await lighthouse(url, { port: chrome.port, output: "json", logLevel: "error", onlyCategories: ["performance"] }, config);
  return result.lhr;
}
