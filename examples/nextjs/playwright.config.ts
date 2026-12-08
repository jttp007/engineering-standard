import { defineConfig } from "@playwright/test";

const PORT = 3100;
export const ORIGIN = `http://localhost:${PORT}`;
// CI uses the Chrome already installed on the runner, so no browser download is needed.
// PW_EXECUTABLE_PATH points at another Chromium build instead (for example in a container).
const executablePath = process.env.PW_EXECUTABLE_PATH;
// Chrome refuses to start its sandbox as root (common in containers); opt out only when asked to.
const args = process.env.PW_NO_SANDBOX === "1" ? ["--no-sandbox"] : [];

export default defineConfig({
  testDir: "tests/e2e",
  fullyParallel: true,
  forbidOnly: true,
  reporter: [["list"]],
  use: {
    // localhost, not 127.0.0.1: Chrome treats it as a secure context, so the __Host- cookie
    // (which must be Secure) works over plain HTTP in tests as it does over HTTPS in production.
    baseURL: ORIGIN,
    ...(executablePath === undefined ? { channel: "chrome" } : {}),
    launchOptions: { args, ...(executablePath === undefined ? {} : { executablePath }) },
  },
  webServer: {
    // Tests run against the production build: `npm run build` first.
    command: "next start",
    url: `${ORIGIN}/api/health`,
    env: { PORT: String(PORT), APP_ORIGIN: ORIGIN, NEXT_TELEMETRY_DISABLED: "1" },
    reuseExistingServer: false,
    stdout: "pipe",
  },
});
