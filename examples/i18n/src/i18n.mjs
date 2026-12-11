// Small, dependency-free localization helpers built on the ECMAScript Intl API.
// They exist to test the rules in 03-frontend/internationalization-and-localization.md,
// not to replace a maintained library such as ICU MessageFormat, FormatJS or i18next.

const PLACEHOLDER = /\{(\w+)\}/g;

/** Plural categories a locale needs, from CLDR data shipped with the runtime. */
export function pluralCategories(locale) {
  return [...new Intl.PluralRules(locale).resolvedOptions().pluralCategories].sort();
}

/** "ltr" or "rtl" for a locale's script, from CLDR data shipped with the runtime. */
export function direction(locale) {
  const loc = new Intl.Locale(locale).maximize();
  const info = typeof loc.getTextInfo === "function" ? loc.getTextInfo() : loc.textInfo;
  return info.direction;
}

function interpolate(template, params, locale) {
  return template.replace(PLACEHOLDER, (match, name) => {
    if (!Object.hasOwn(params, name)) {
      throw new Error(`missing value for placeholder {${name}}`);
    }
    const value = params[name];
    return typeof value === "number" ? new Intl.NumberFormat(locale).format(value) : String(value);
  });
}

function selectPlural(message, count, locale) {
  const exact = `=${count}`;
  if (Object.hasOwn(message, exact)) return message[exact];
  const category = new Intl.PluralRules(locale).select(count);
  if (Object.hasOwn(message, category)) return message[category];
  return message.other;
}

/**
 * Returns t(key, params). A message is a string, or an object of plural forms keyed by
 * CLDR category ("one", "few", "many", "other", ...) or an exact value ("=0").
 * A key missing from the locale falls back to fallbackLocale and is reported through onMissing;
 * a key missing everywhere returns the key itself so the gap is visible, never an empty string.
 */
export function createTranslator({ catalogs, locale, fallbackLocale, onMissing = () => {} }) {
  return function t(key, params = {}) {
    let usedLocale = locale;
    let message = catalogs[locale]?.[key];
    if (message === undefined) {
      onMissing({ key, locale });
      usedLocale = fallbackLocale;
      message = catalogs[fallbackLocale]?.[key];
    }
    if (message === undefined) return key;
    if (typeof message === "object") {
      if (typeof params.count !== "number") {
        throw new Error(`plural message ${key} needs a numeric count`);
      }
      message = selectPlural(message, params.count, usedLocale);
    }
    return interpolate(message, params, usedLocale);
  };
}

function placeholdersOf(message) {
  const texts = typeof message === "string" ? [message] : Object.values(message);
  const names = new Set();
  for (const text of texts) for (const [, name] of text.matchAll(PLACEHOLDER)) names.add(name);
  return [...names].sort();
}

/**
 * Compares every catalog with the source locale's catalog and returns a sorted list of problems:
 * missing and extra keys, plural messages lacking a category the locale needs, and placeholders
 * that differ from the source message. Run it in CI so translations cannot drift silently.
 */
export function checkCatalogs(catalogs, sourceLocale) {
  const source = catalogs[sourceLocale];
  const problems = [];
  for (const [locale, catalog] of Object.entries(catalogs)) {
    for (const key of Object.keys(source)) {
      if (!Object.hasOwn(catalog, key)) problems.push(`${locale}: missing key ${key}`);
    }
    for (const [key, message] of Object.entries(catalog)) {
      if (!Object.hasOwn(source, key)) {
        problems.push(`${locale}: extra key ${key}`);
        continue;
      }
      if (typeof message === "object") {
        for (const category of pluralCategories(locale)) {
          if (!Object.hasOwn(message, category)) {
            problems.push(`${locale}: ${key} lacks plural form "${category}"`);
          }
        }
      }
      const expected = placeholdersOf(source[key]).join(",");
      const actual = placeholdersOf(message).join(",");
      if (expected !== actual) {
        problems.push(`${locale}: ${key} placeholders {${actual}} differ from source {${expected}}`);
      }
    }
  }
  return problems.sort();
}

/**
 * Formats an amount held in integer minor units (see 04-backend/money-and-ledgers.md).
 * The number of minor units per major unit comes from the currency, not from a hard-coded 100.
 */
export function formatMoney(minorUnits, currency, locale) {
  const format = new Intl.NumberFormat(locale, { style: "currency", currency });
  const digits = format.resolvedOptions().maximumFractionDigits;
  return format.format(minorUnits / 10 ** digits);
}

/** A locale-aware comparator for sorting text shown to people. */
export function compareText(locale) {
  return new Intl.Collator(locale).compare;
}
