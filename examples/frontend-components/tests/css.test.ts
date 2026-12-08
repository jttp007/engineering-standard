// @vitest-environment node
import { describe, expect, test } from "vitest";
import { checkAll, checkCss } from "../scripts/check-css.mjs";

const tokens = new Set(["--color-text", "--color-action", "--space-2", "--radius-1", "--color-scrim"]);
const check = (css: string) => checkCss("x.css", css, tokens);

describe("component styles", () => {
  test("the example's own stylesheets pass", () => {
    expect(checkAll()).toEqual([]);
  });

  test("colours and spacing from tokens pass, as do system colours and color-mix over a token", () => {
    expect(check(`.a {\n  color: var(--color-text);\n  padding: var(--space-2) 0;\n}`)).toEqual([]);
    expect(check(`.b::backdrop { background: color-mix(in srgb, var(--color-scrim) 50%, transparent); }`)).toEqual([]);
    expect(check(`@media (forced-colors: active) { .c { border-color: ButtonText; } }`)).toEqual([]);
    expect(check(`.d { min-height: 2.75rem; }`)).toEqual([]);
  });

  test("raw colours are reported in multi-line and one-line rules, and inside @media", () => {
    expect(check(`.a {\n  color: #1b1b1b;\n}`)).toEqual(["x.css:2: raw colour in color; use a colour role token"]);
    expect(check(`.b { background: rgb(0 0 0 / 0.5); }`)).toEqual(["x.css:1: raw colour in background; use a colour role token"]);
    expect(check(`@media (prefers-color-scheme: dark) {\n  .c { border: 1px solid white; }\n}`)).toEqual([
      "x.css:2: raw colour in border; use a colour role token",
    ]);
  });

  test("raw lengths in spacing, radius and font-size properties are reported", () => {
    expect(check(`.a { padding: 8px var(--space-2); border-radius: 4px; font-size: 0.9rem; }`)).toEqual([
      "x.css:1: raw length in padding; use a space, radius or font-size token",
      "x.css:1: raw length in border-radius; use a space, radius or font-size token",
      "x.css:1: raw length in font-size; use a space, radius or font-size token",
    ]);
  });

  test("a misspelt token is reported: var() with an unknown name falls back silently in the browser", () => {
    expect(check(`.a { color: var(--colour-text); }`)).toEqual(["x.css: --colour-text is not a defined token"]);
  });

  test("a custom property defined in the same file counts as defined", () => {
    expect(check(`.a { --local-gap: var(--space-2); gap: var(--local-gap); }`)).toEqual([]);
  });

  test("!important is reported", () => {
    expect(check(`.a { color: var(--color-text) !important; }`)).toEqual(["x.css:1: !important"]);
  });

  test("comments are ignored", () => {
    expect(check(`/* color: #fff; */\n.a { color: var(--color-text); }`)).toEqual([]);
  });
});
