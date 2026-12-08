import { defineConfig } from "@playwright/test";

const PORT = 4280;
// CI uses the Chrome already installed on the runner; PW_EXECUTABLE_PATH points at another build.
const executablePath = process.env["PW_EXECUTABLE_PATH"];
// Chrome refuses to start its sandbox as root (common in containers); opt out only when asked to.
const args = process.env["PW_NO_SANDBOX"] === "1" ? ["--no-sandbox"] : [];

export default defineConfig({
  testDir: "tests/e2e",
  fullyParallel: true,
  forbidOnly: true,
  reporter: [["list"]],
  use: {
    baseURL: `http://localhost:${PORT}`,
    ...(executablePath === undefined ? { channel: "chrome" } : {}),
    launchOptions: { args, ...(executablePath === undefined ? {} : { executablePath }) },
  },
  webServer: {
    // The production build, served by server.ts with the CSP and Trusted Types. The API is mocked per test.
    command: `node node_modules/@angular/cli/bin/ng.js build && node server.ts`,
    url: `http://localhost:${PORT}/`,
    env: { PORT: String(PORT) },
    reuseExistingServer: false,
  },
});
