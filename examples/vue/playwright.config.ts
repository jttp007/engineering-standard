import { defineConfig } from "@playwright/test";

const PORT = 4180;
// CI uses the Chrome already installed on the runner; PW_EXECUTABLE_PATH points at another build.
const executablePath = process.env.PW_EXECUTABLE_PATH;
// Chrome refuses to start its sandbox as root (common in containers); opt out only when asked to.
const args = process.env.PW_NO_SANDBOX === "1" ? ["--no-sandbox"] : [];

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
    // The production build, served with the CSP from vite.config.ts. The API is mocked per test.
    command: `node node_modules/vite/bin/vite.js build && node node_modules/vite/bin/vite.js preview --port ${PORT} --strictPort`,
    url: `http://localhost:${PORT}/`,
    reuseExistingServer: false,
  },
});
