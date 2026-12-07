import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    include: ["tests/react/**/*.test.jsx"],
    setupFiles: ["tests/react/setup.mjs"],
    globals: false,
  },
});
