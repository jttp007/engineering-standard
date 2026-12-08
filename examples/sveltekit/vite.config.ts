import adapter from "@sveltejs/adapter-node";
import { sveltekit } from "@sveltejs/kit/vite";
import { defineConfig } from "vite";

// SvelteKit 3 has no svelte.config.js: its options go to the Vite plugin.
export default defineConfig({
  plugins: [
    sveltekit({
      adapter: adapter(),
      compilerOptions: { runes: true },
      // SvelteKit adds a nonce (rendered pages) or a hash (prerendered pages) for the scripts and
      // styles it generates. No 'unsafe-inline'.
      csp: {
        mode: "auto",
        directives: {
          "default-src": ["self"],
          "script-src": ["self"],
          // SvelteKit's route announcer (for screen readers) is hidden with a style attribute.
          // 'unsafe-hashes' with its hash allows that one attribute and nothing else; without it
          // the announcer is blocked from hiding and shows each page title on screen.
          "style-src": ["self", "unsafe-hashes", "sha256-S8qMpvofolR8Mpjy4kQvEm7m1q8clzU4dfDH0AmvZjo="],
          "img-src": ["self", "data:"],
          "connect-src": ["self"],
          "object-src": ["none"],
          "base-uri": ["self"],
          "form-action": ["self"],
          "frame-ancestors": ["none"],
        },
      },
      // Cross-origin form posts are refused; no origin is trusted to make them.
      csrf: { trustedOrigins: [] },
    }),
  ],
});
