import { defineConfig } from "@playwright/test";

const PORT = 4173;
// Use the Chrome already installed on the machine or CI runner, so no browser download is needed.
// Chrome refuses to start its sandbox as root (common in containers); opt out only when asked to.
const args = process.env.PW_NO_SANDBOX === "1" ? ["--no-sandbox"] : [];
// PW_EXECUTABLE_PATH points at another Chromium build instead (for example in a container).
const executablePath = process.env.PW_EXECUTABLE_PATH;

export default defineConfig({
  testDir: "tests/e2e",
  fullyParallel: true,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    ...(executablePath === undefined ? { channel: "chrome" } : {}),
    launchOptions: { args, ...(executablePath === undefined ? {} : { executablePath }) },
  },
  webServer: {
    command: "node src/server.mjs",
    url: `http://127.0.0.1:${PORT}/signup`,
    env: { PORT: String(PORT) },
    reuseExistingServer: false,
  },
});
