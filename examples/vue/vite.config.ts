/// <reference types="vitest/config" />
import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

// The policy the production server must send. `vite preview` sends it too, so the browser tests
// prove the build runs without inline scripts, inline styles or eval.
export const CSP = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self'",
  "img-src 'self' data:",
  "connect-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

export default defineConfig({
  plugins: [vue()],
  build: {
    // No source maps in the public output; upload them to the error tracker instead.
    sourcemap: false,
  },
  preview: {
    headers: { "Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff" },
  },
  test: {
    environment: "jsdom",
    include: ["tests/unit/**/*.test.ts"],
  },
});
