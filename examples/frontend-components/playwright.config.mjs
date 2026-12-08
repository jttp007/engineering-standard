import { defineConfig } from "@playwright/test";

const PORT = 4310;
const executablePath = process.env.PW_EXECUTABLE_PATH;
const args = process.env.PW_NO_SANDBOX === "1" ? ["--no-sandbox"] : [];

export default defineConfig({
  testDir: "tests/e2e",
  forbidOnly: true,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    ...(executablePath === undefined ? { channel: "chrome" } : {}),
    launchOptions: { args, ...(executablePath === undefined ? {} : { executablePath }) },
  },
  webServer: {
    command: "npx vite preview",
    url: `http://127.0.0.1:${PORT}/`,
    reuseExistingServer: false,
  },
});
