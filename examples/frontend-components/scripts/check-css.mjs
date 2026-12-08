// Checks component stylesheets against the token rules:
// - no raw colours (hex, colour functions, named colours) outside the generated tokens.css;
// - spacing, radius and font-size properties use var(--…), 0, auto or inherit;
// - every var(--name) is defined in tokens.css or in the same file (an unknown name falls back silently);
// - no !important.
// Exits 1 with one line per problem.
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const TOKENS = "src/ui/tokens.css";
const NAMED = /\b(white|black|red|green|blue|gray|grey|silver|navy|orange|yellow|purple|pink)\b/i;
const COLOR_FUNCTION = /\b(rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(/i;
const SCALED = /^(padding|margin|gap|row-gap|column-gap|border-radius|font-size|inset)(-|$)/;
// System colours are allowed: they are what forced-colours mode uses.
const SYSTEM = /\b(Canvas|CanvasText|LinkText|ButtonFace|ButtonText|ButtonBorder|Highlight|HighlightText|GrayText|Field|FieldText|Mark|MarkText|AccentColor|AccentColorText|currentColor|transparent)\b/;

const definedIn = (css) => new Set([...css.matchAll(/(--[a-z0-9-]+)\s*:/gi)].map((m) => m[1]));

function stripComments(css) {
  return css.replace(/\/\*[\s\S]*?\*\//g, (comment) => comment.replace(/[^\n]/g, " "));
}

// Declarations are read from the innermost { } blocks, so one-line rules and rules inside
// @media or @layer are checked the same way as multi-line ones.
export function checkCss(file, source, tokenNames) {
  const problems = [];
  const css = stripComments(source);
  const local = definedIn(css);
  const lineOf = (offset) => css.slice(0, offset).split("\n").length;
  for (const [, name] of css.matchAll(/var\(\s*(--[a-z0-9-]+)/gi)) {
    if (!tokenNames.has(name) && !local.has(name)) problems.push(`${file}: ${name} is not a defined token`);
  }
  for (const block of css.matchAll(/\{([^{}]*)\}/g)) {
    let offset = block.index + 1;
    for (const part of block[1].split(";")) {
      const where = `${file}:${lineOf(offset + part.length - part.trimStart().length)}`;
      offset += part.length + 1;
      const declaration = /^\s*([a-z-]+)\s*:\s*([\s\S]+?)\s*$/i.exec(part);
      if (declaration === null || declaration[1].startsWith("--")) continue;
      const [, property, rawValue] = declaration;
      if (/!important/.test(rawValue)) problems.push(`${where}: !important`);
      const value = rawValue.replace(/var\([^)]*\)/g, "");
      if (/#[0-9a-f]{3,8}\b/i.test(value) || COLOR_FUNCTION.test(value) || (NAMED.test(value) && !SYSTEM.test(value))) {
        problems.push(`${where}: raw colour in ${property}; use a colour role token`);
      }
      if (SCALED.test(property) && /\d*\.?\d+(px|rem|em)\b/.test(value)) {
        problems.push(`${where}: raw length in ${property}; use a space, radius or font-size token`);
      }
    }
  }
  return problems;
}

function cssFiles(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return cssFiles(path);
    return entry.name.endsWith(".css") ? [path] : [];
  });
}

export function checkAll(root = ROOT) {
  const tokenNames = definedIn(readFileSync(join(root, TOKENS), "utf8"));
  return cssFiles(join(root, "src"))
    .map((path) => relative(root, path))
    .filter((file) => file !== TOKENS)
    .flatMap((file) => checkCss(file, readFileSync(join(root, file), "utf8"), tokenNames));
}

if (process.argv[1] !== undefined && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const problems = checkAll();
  for (const problem of problems) console.error(problem);
  if (problems.length > 0) process.exit(1);
  console.log("Component styles use tokens only.");
}
