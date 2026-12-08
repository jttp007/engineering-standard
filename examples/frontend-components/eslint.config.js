import js from "@eslint/js";
import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

// Boundary rules for the component layers:
// - src/ui is the shared design system and may not import features;
// - a feature may use another feature only through that feature's index;
// - no raw HTML injection anywhere in components.
const noRawHtml = {
  selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']",
  message: "Raw HTML is not allowed in components. Render text, or add a reviewed sanitizing component.",
};

export default defineConfig(
  { ignores: ["dist/", "node_modules/", "test-results/", "playwright-report/"] },
  js.configs.recommended,
  tseslint.configs.recommended,
  {
    files: ["**/*.{js,mjs}"],
    languageOptions: { globals: { process: "readonly", console: "readonly", URL: "readonly" } },
  },
  {
    // Code passed to page.evaluate runs in the browser.
    files: ["tests/e2e/**/*.mjs"],
    languageOptions: { globals: { document: "readonly", getComputedStyle: "readonly" } },
  },
  {
    files: ["src/**/*.{ts,tsx}"],
    rules: { "no-restricted-syntax": ["error", noRawHtml] },
  },
  {
    files: ["src/ui/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-imports": ["error", {
        patterns: [{ group: ["**/features", "**/features/**"], message: "The design system (src/ui) must not depend on features." }],
      }],
    },
  },
  {
    files: ["src/features/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-imports": ["error", {
        patterns: [
          // "../projects/ProjectCard" reaches into another feature; "../projects" and "./ProjectCard" do not.
          { regex: "^\\.\\./(?!\\.\\.)[^/]+/.+", message: "Import another feature through its index (for example \"../projects\")." },
          { regex: "(^|/)ui/.+", message: "Import the design system through its index (\"../../ui\")." },
        ],
      }],
    },
  },
);
