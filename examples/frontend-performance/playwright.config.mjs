import { defineConfig } from "@playwright/test";

const PORT = 4300;
const executablePath = process.env.PW_EXECUTABLE_PATH;
const args = process.env.PW_NO_SANDBOX === "1" ? ["--no-sandbox"] : [];

export default defineConfig({
  testDir: "tests",
  testMatch: "*.spec.mjs",
  // Lab measurements: one page at a time so tests do not compete for the CPU.
  workers: 1,
  forbidOnly: true,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    ...(executablePath === undefined ? { channel: "chrome" } : {}),
    launchOptions: { args, ...(executablePath === undefined ? {} : { executablePath }) },
  },
  webServer: {
    command: "node server.mjs",
    url: `http://127.0.0.1:${PORT}/good`,
    env: { PORT: String(PORT) },
    reuseExistingServer: false,
  },
});
