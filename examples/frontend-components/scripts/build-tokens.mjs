// Builds src/ui/tokens.css from the design tokens in tokens/ (Design Tokens Format Module 2025.10)
// and checks every declared colour pair for contrast in every theme.
//   node scripts/build-tokens.mjs           write the stylesheet
//   node scripts/build-tokens.mjs --check   fail if the stylesheet is out of date
// Both exit 1 when a token is invalid or a pair fails its contrast minimum.
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
export const THEMES = ["light", "dark", "contrast"];
const REFERENCE = /^\{([^{}]+)\}$/;

// Flattens a token document into a map from dotted path to { type, value }, applying group $type
// inheritance. Names may not start with "$" or contain ".", "{" or "}".
export function flatten(doc, problems, prefix = "", inheritedType = undefined, out = new Map()) {
  const groupType = doc.$type ?? inheritedType;
  for (const [name, node] of Object.entries(doc)) {
    if (name.startsWith("$")) continue;
    const path = prefix === "" ? name : `${prefix}.${name}`;
    if (/[.{}]/.test(name)) {
      problems.push(`${path}: a token or group name may not contain ".", "{" or "}"`);
      continue;
    }
    if (node === null || typeof node !== "object") {
      problems.push(`${path}: expected a token or a group`);
    } else if ("$value" in node) {
      const type = node.$type ?? groupType;
      if (type === undefined) problems.push(`${path}: no $type on the token or any parent group`);
      out.set(path, { type, value: node.$value });
    } else {
      flatten(node, problems, path, groupType, out);
    }
  }
  return out;
}

// Follows {alias} references to a concrete value; reports unknown targets, type mismatches and loops.
export function resolveToken(tokens, path, problems, seen = []) {
  const token = tokens.get(path);
  if (token === undefined) {
    problems.push(`${seen.at(-1) ?? path}: references unknown token {${path}}`);
    return undefined;
  }
  if (seen.includes(path)) {
    problems.push(`${[...seen, path].join(" -> ")}: circular reference`);
    return undefined;
  }
  const match = typeof token.value === "string" ? REFERENCE.exec(token.value) : null;
  if (match === null) return { ...token, path };
  const target = resolveToken(tokens, match[1], problems, [...seen, path]);
  if (target !== undefined && target.type !== token.type) {
    problems.push(`${path}: is a ${token.type} but references a ${target.type}`);
    return undefined;
  }
  return target;
}

const channel = (component) => Math.round(component * 255).toString(16).padStart(2, "0");

export function colorToHex(value, path, problems) {
  if (value?.colorSpace !== "srgb" || !Array.isArray(value.components) || value.components.length !== 3) {
    problems.push(`${path}: only srgb colours with three components are supported`);
    return undefined;
  }
  if (value.components.some((c) => typeof c !== "number" || c < 0 || c > 1)) {
    problems.push(`${path}: srgb components must be numbers from 0 to 1`);
    return undefined;
  }
  if ((value.alpha ?? 1) !== 1) {
    problems.push(`${path}: translucent colours are not allowed; their contrast depends on what is behind them`);
    return undefined;
  }
  const hex = `#${value.components.map(channel).join("")}`;
  if (value.hex !== undefined && value.hex.toLowerCase() !== hex) {
    problems.push(`${path}: hex fallback ${value.hex} does not match components (${hex})`);
  }
  return hex;
}

export function dimensionToCss(value, path, problems) {
  if (typeof value?.value !== "number" || !["px", "rem"].includes(value.unit)) {
    problems.push(`${path}: a dimension needs a numeric value and a unit of px or rem`);
    return undefined;
  }
  return `${value.value}${value.unit}`;
}

// WCAG 2.2 relative luminance and contrast ratio.
function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = Number.parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrastRatio(a, b) {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
}

const cssName = (path) => `--${path.replaceAll(".", "-")}`;

export function loadDocuments(dir = join(ROOT, "tokens")) {
  const read = (name) => JSON.parse(readFileSync(join(dir, name), "utf8"));
  return {
    base: read("base.tokens.json"),
    themes: Object.fromEntries(THEMES.map((theme) => [theme, read(`${theme}.tokens.json`)])),
    pairs: read("contrast-pairs.json").pairs,
  };
}

// Returns { css, problems, ratios }. Only dimensions from the base file and the colour roles from
// the theme files become custom properties; the palette stays private to the token files.
export function buildTokens({ base, themes, pairs }) {
  const problems = [];
  const baseTokens = flatten(base, problems);
  const declarations = (tokens, keep) => {
    const lines = [];
    for (const path of tokens.keys()) {
      if (!keep(path)) continue;
      const token = resolveToken(tokens, path, problems);
      if (token === undefined) continue;
      // Problems are reported at the token that holds the value, so a bad palette entry is
      // reported once, at the palette, however many roles use it.
      const value = token.type === "color" ? colorToHex(token.value, token.path, problems)
        : token.type === "dimension" ? dimensionToCss(token.value, token.path, problems)
        : (problems.push(`${token.path}: unsupported type ${token.type}`), undefined);
      if (value !== undefined) lines.push([cssName(path), value]);
    }
    return lines;
  };
  // Every base token is checked, including palette entries no role uses yet.
  declarations(baseTokens, () => true);
  const scales = declarations(baseTokens, (path) => baseTokens.get(path).type !== "color");

  const themeLines = {};
  const ratios = {};
  let roleNames;
  for (const theme of THEMES) {
    const own = flatten(themes[theme], problems);
    const names = [...own.keys()].sort().join(",");
    if (roleNames === undefined) roleNames = names;
    else if (names !== roleNames) problems.push(`${theme}: defines different colour roles from ${THEMES[0]}`);
    const merged = new Map([...baseTokens, ...own]);
    themeLines[theme] = declarations(merged, (path) => own.has(path));
    const colours = Object.fromEntries(themeLines[theme].map(([name, value]) => [name, value]));
    ratios[theme] = [];
    for (const { foreground, background, minimum } of pairs) {
      const fg = colours[`--color-${foreground}`];
      const bg = colours[`--color-${background}`];
      if (!own.has(`color.${foreground}`) || !own.has(`color.${background}`)) {
        problems.push(`${theme}: contrast pair ${foreground} on ${background} names an unknown role`);
        continue;
      }
      if (fg === undefined || bg === undefined) continue; // the invalid value is already reported
      const ratio = contrastRatio(fg, bg);
      ratios[theme].push({ foreground, background, ratio, minimum });
      if (ratio < minimum) {
        problems.push(`${theme}: ${foreground} on ${background} is ${ratio.toFixed(2)}:1, below ${minimum}:1`);
      }
    }
  }

  const block = (selector, lines, indent = "  ") =>
    `${indent}${selector} {\n${lines.map(([name, value]) => `${indent}  ${name}: ${value};`).join("\n")}\n${indent}}`;
  const css = [
    "/* Generated by scripts/build-tokens.mjs from tokens/*.tokens.json. Do not edit by hand. */",
    "@layer tokens {",
    block(":root", [...scales, ...themeLines.light]),
    "  @media (prefers-color-scheme: dark) {",
    block(":root:not([data-theme])", themeLines.dark, "    "),
    "  }",
    block(':root[data-theme="dark"]', themeLines.dark),
    // Later in the layer, so more contrast wins when a user asks for both dark and more contrast.
    "  @media (prefers-contrast: more) {",
    block(":root:not([data-theme])", themeLines.contrast, "    "),
    "  }",
    block(':root[data-theme="contrast"]', themeLines.contrast),
    "}",
    "",
  ].join("\n");
  return { css, problems: [...new Set(problems)], ratios };
}

if (process.argv[1] !== undefined && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const target = join(ROOT, "src/ui/tokens.css");
  const { css, problems } = buildTokens(loadDocuments());
  for (const problem of problems) console.error(problem);
  if (problems.length > 0) process.exit(1);
  if (process.argv.includes("--check")) {
    let current = "";
    try {
      current = readFileSync(target, "utf8");
    } catch {
      // A missing file is out of date.
    }
    if (current !== css) {
      console.error("src/ui/tokens.css is out of date: run npm run tokens");
      process.exit(1);
    }
    console.log("Tokens valid, contrast pairs pass, stylesheet up to date.");
  } else {
    writeFileSync(target, css);
    console.log(`Wrote ${target}`);
  }
}
