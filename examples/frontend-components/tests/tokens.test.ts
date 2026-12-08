// @vitest-environment node
/// <reference types="node" />
import { describe, expect, test } from "vitest";
import { readFileSync } from "node:fs";
import { buildTokens, contrastRatio, loadDocuments, THEMES } from "../scripts/build-tokens.mjs";

type Docs = { base: Record<string, unknown>; themes: Record<string, Record<string, unknown>>; pairs: unknown[] };
type Ratio = { foreground: string; background: string; ratio: number; minimum: number };

const docs = (): Docs => structuredClone(loadDocuments());
const color = (doc: Record<string, unknown>) => (doc as { color: Record<string, { $value: unknown }> }).color;
const palette = (d: Docs) => (d.base as { palette: Record<string, { $value: Record<string, unknown> }> }).palette;

describe("the committed tokens", () => {
  test("are valid, and tokens.css is exactly what the build produces", () => {
    const { css, problems } = buildTokens(loadDocuments());
    expect(problems).toEqual([]);
    expect(readFileSync(new URL("../src/ui/tokens.css", import.meta.url), "utf8")).toBe(css);
  });

  test("every declared pair meets its contrast minimum in every theme", () => {
    const { ratios } = buildTokens(loadDocuments()) as unknown as { ratios: Record<string, Ratio[]> };
    const pairs = loadDocuments().pairs.length;
    for (const theme of THEMES as string[]) {
      expect(ratios[theme]).toHaveLength(pairs);
      for (const { ratio, minimum } of ratios[theme]!) expect(ratio).toBeGreaterThanOrEqual(minimum);
    }
  });

  test("the palette stays private: only role and scale tokens become custom properties", () => {
    const { css } = buildTokens(loadDocuments());
    expect(css).not.toMatch(/--palette-/);
    expect(css).toMatch(/--color-action: #0b4f9e;/);
    expect(css).toMatch(/--space-4: 1rem;/);
  });

  test("dark applies by preference or attribute, and more contrast is declared after dark so it wins", () => {
    const { css } = buildTokens(loadDocuments());
    expect(css).toMatch(/@media \(prefers-color-scheme: dark\) \{\n {4}:root:not\(\[data-theme\]\)/);
    expect(css).toMatch(/:root\[data-theme="dark"\]/);
    expect(css.indexOf("prefers-contrast: more")).toBeGreaterThan(css.indexOf('[data-theme="dark"]'));
  });
});

describe("contrast", () => {
  test("matches the WCAG formula at known points", () => {
    expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 5);
    expect(contrastRatio("#ffffff", "#ffffff")).toBeCloseTo(1, 5);
    // #767676 is the lightest grey that passes 4.5:1 on white; #777777 fails.
    expect(contrastRatio("#767676", "#ffffff")).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio("#777777", "#ffffff")).toBeLessThan(4.5);
  });

  test("a role change that passes in one theme but fails in another is caught for that theme only", () => {
    const d = docs();
    color(d.themes.dark!)["action"]!.$value = "{palette.blue-700}";
    const { problems } = buildTokens(d);
    expect(problems).toContain("dark: action-text on action is 2.21:1, below 4.5:1");
    expect(problems.some((p: string) => p.startsWith("light:"))).toBe(false);
  });

  test("a non-text pair uses the 3:1 minimum", () => {
    const d = docs();
    color(d.themes.light!)["border"]!.$value = "{palette.gray-300}";
    expect(buildTokens(d).problems).toContain("light: border on surface is 1.66:1, below 3:1");
  });

  test("a pair naming a role that does not exist is a problem, not a silent pass", () => {
    const d = docs();
    d.pairs.push({ foreground: "link", background: "surface", minimum: 4.5 });
    expect(buildTokens(d).problems).toContain("light: contrast pair link on surface names an unknown role");
  });
});

describe("token validation", () => {
  test("an unknown reference is reported", () => {
    const d = docs();
    color(d.themes.light!)["text"]!.$value = "{palette.grey-900}";
    expect(buildTokens(d).problems).toContain("color.text: references unknown token {palette.grey-900}");
  });

  test("a circular reference is reported", () => {
    const d = docs();
    color(d.themes.light!)["text"]!.$value = "{color.focus}";
    color(d.themes.light!)["focus"]!.$value = "{color.text}";
    expect(buildTokens(d).problems.some((p: string) => p.endsWith("circular reference"))).toBe(true);
  });

  test("a reference to a token of another type is reported", () => {
    const d = docs();
    color(d.themes.light!)["text"]!.$value = "{space.4}";
    expect(buildTokens(d).problems).toContain("color.text: is a color but references a dimension");
  });

  test("a hex fallback that disagrees with the components is reported", () => {
    const d = docs();
    palette(d)["blue-700"]!.$value["hex"] = "#0b4f9f";
    expect(buildTokens(d).problems).toContain("palette.blue-700: hex fallback #0b4f9f does not match components (#0b4f9e)");
  });

  test("translucent colours are refused because their contrast depends on the background", () => {
    const d = docs();
    palette(d)["gray-600"]!.$value["alpha"] = 0.7;
    expect(buildTokens(d).problems).toContain(
      "palette.gray-600: translucent colours are not allowed; their contrast depends on what is behind them",
    );
  });

  test("a dimension in an unsupported unit is reported", () => {
    const d = docs();
    (d.base as { space: Record<string, { $value: unknown }> }).space["4"]!.$value = { value: 1, unit: "em" };
    expect(buildTokens(d).problems).toContain("space.4: a dimension needs a numeric value and a unit of px or rem");
  });

  test("a token without a type, and a name containing a dot, are reported", () => {
    const d = docs();
    (d.base as Record<string, unknown>)["misc"] = { "line.height": { $value: 1.5 }, shadow: { $value: "none" } };
    const { problems } = buildTokens(d);
    expect(problems).toContain('misc.line.height: a token or group name may not contain ".", "{" or "}"');
    expect(problems).toContain("misc.shadow: no $type on the token or any parent group");
  });

  test("a theme that leaves out a role is reported", () => {
    const d = docs();
    delete color(d.themes.contrast!)["danger"];
    expect(buildTokens(d).problems).toContain("contrast: defines different colour roles from light");
  });
});
