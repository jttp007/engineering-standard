import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Only variables with this prefix are exposed to client code. Keep the default;
// never set envPrefix to "" (that would expose every variable).
export default defineConfig({
  plugins: [react()],
  build: {
    target: "baseline-widely-available",
    sourcemap: false, // publish maps only to your error tracker, not to the public
    manifest: true,
    assetsInlineLimit: 4096,
  },
  server: { host: "127.0.0.1", strictPort: true },
  preview: { host: "127.0.0.1", strictPort: true },
});
