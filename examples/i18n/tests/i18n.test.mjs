import assert from "node:assert/strict";
import { describe, test } from "node:test";

import {
  checkCatalogs,
  compareText,
  createTranslator,
  direction,
  formatMoney,
  pluralCategories,
} from "../src/i18n.mjs";

// Intl output uses no-break and narrow no-break spaces; compare with plain spaces.
const plain = (text) => text.replace(/[  ]/g, " ");

const catalogs = {
  en: {
    greeting: "Hello, {name}!",
    files: { "=0": "No files", one: "{count} file", other: "{count} files" },
  },
  pl: {
    greeting: "Cześć, {name}!",
    files: { "=0": "Brak plików", one: "{count} plik", few: "{count} pliki", many: "{count} plików", other: "{count} pliku" },
  },
  ar: {
    greeting: "مرحبًا، {name}!",
    files: {
      zero: "zero:{count}",
      one: "one:{count}",
      two: "two:{count}",
      few: "few:{count}",
      many: "many:{count}",
      other: "other:{count}",
    },
  },
};

describe("plural rules come from CLDR, not from `count === 1`", () => {
  test("locales need different numbers of plural forms", () => {
    assert.deepEqual(pluralCategories("en"), ["one", "other"]);
    assert.deepEqual(pluralCategories("ja"), ["other"]);
    assert.deepEqual(pluralCategories("pl"), ["few", "many", "one", "other"]);
    assert.deepEqual(pluralCategories("ar"), ["few", "many", "one", "other", "two", "zero"]);
  });

  test("Polish picks few/many by the last digits, so 22 and 25 differ", () => {
    const t = createTranslator({ catalogs, locale: "pl", fallbackLocale: "en" });
    assert.equal(t("files", { count: 1 }), "1 plik");
    assert.equal(t("files", { count: 2 }), "2 pliki");
    assert.equal(t("files", { count: 5 }), "5 plików");
    assert.equal(t("files", { count: 22 }), "22 pliki");
    assert.equal(t("files", { count: 25 }), "25 plików");
    assert.equal(t("files", { count: 0 }), "Brak plików");
  });

  test("Arabic uses all six categories", () => {
    const t = createTranslator({ catalogs, locale: "ar", fallbackLocale: "en" });
    const forms = [0, 1, 2, 3, 11, 100].map((count) => t("files", { count }).split(":")[0]);
    assert.deepEqual(forms, ["zero", "one", "two", "few", "many", "other"]);
  });

  test("numbers inside messages are formatted for the locale", () => {
    const t = createTranslator({ catalogs, locale: "en", fallbackLocale: "en" });
    assert.equal(t("files", { count: 1234 }), "1,234 files");
  });
});

describe("missing translations are visible, not silent", () => {
  test("a key missing in the locale falls back and is reported", () => {
    const missing = [];
    const t = createTranslator({
      catalogs: { en: { save: "Save" }, es: {} },
      locale: "es",
      fallbackLocale: "en",
      onMissing: (entry) => missing.push(entry),
    });
    assert.equal(t("save"), "Save");
    assert.deepEqual(missing, [{ key: "save", locale: "es" }]);
  });

  test("a fallback message uses the fallback language's plural rules", () => {
    // Japanese has only "other"; applying its rules to the English fallback would print "1 files".
    const t = createTranslator({ catalogs: { en: catalogs.en, ja: {} }, locale: "ja", fallbackLocale: "en" });
    assert.equal(t("files", { count: 1 }), "1 file");
  });

  test("a key missing everywhere shows the key rather than an empty string", () => {
    const t = createTranslator({ catalogs: { en: {} }, locale: "en", fallbackLocale: "en" });
    assert.equal(t("checkout.title"), "checkout.title");
  });

  test("a placeholder without a value throws instead of rendering {name}", () => {
    const t = createTranslator({ catalogs, locale: "en", fallbackLocale: "en" });
    assert.throws(() => t("greeting"), /missing value for placeholder \{name\}/);
  });
});

describe("catalog check for CI", () => {
  test("clean catalogs pass", () => {
    assert.deepEqual(checkCatalogs(catalogs, "en"), []);
  });

  test("finds missing and extra keys, missing plural forms and changed placeholders", () => {
    const broken = {
      en: catalogs.en,
      pl: {
        greeting: "Cześć, {imie}!",
        files: { one: "{count} plik", many: "{count} plików", other: "{count} pliku" },
        stale: "Stary tekst",
      },
      es: { greeting: "¡Hola, {name}!" },
    };
    assert.deepEqual(checkCatalogs(broken, "en"), [
      "es: missing key files",
      "pl: extra key stale",
      'pl: files lacks plural form "few"',
      "pl: greeting placeholders {imie} differ from source {name}",
    ]);
  });
});

describe("formatting uses the locale, not string templates", () => {
  test("decimal and grouping separators differ by locale", () => {
    assert.equal(new Intl.NumberFormat("en-US").format(1234567.8), "1,234,567.8");
    assert.equal(new Intl.NumberFormat("de-DE").format(1234567.8), "1.234.567,8");
    assert.equal(plain(new Intl.NumberFormat("fr-FR").format(1234567.8)), "1 234 567,8");
    assert.equal(new Intl.NumberFormat("en-IN").format(1234567.8), "12,34,567.8");
  });

  test("minor units per currency come from the currency, not a fixed 100", () => {
    assert.equal(formatMoney(123456, "USD", "en-US"), "$1,234.56");
    assert.equal(formatMoney(1234, "JPY", "en-US"), "¥1,234");
    assert.equal(plain(formatMoney(1234, "KWD", "en-US")), "KWD 1.234");
    assert.equal(plain(formatMoney(123456, "EUR", "de-DE")), "1.234,56 €");
  });

  test("the same instant is a different calendar day in different time zones", () => {
    const instant = new Date("2026-12-31T23:30:00Z");
    const day = (timeZone) =>
      new Intl.DateTimeFormat("en-US", { timeZone, dateStyle: "medium" }).format(instant);
    assert.equal(day("America/Panama"), "Dec 31, 2026");
    assert.equal(day("Asia/Tokyo"), "Jan 1, 2027");
  });

  test("sorting is language-specific: Swedish puts ä after z, German does not", () => {
    const words = ["zebra", "äpple", "apa"];
    assert.deepEqual([...words].sort(compareText("sv")), ["apa", "zebra", "äpple"]);
    assert.deepEqual([...words].sort(compareText("de")), ["apa", "äpple", "zebra"]);
    assert.deepEqual([...words].sort(), ["apa", "zebra", "äpple"]); // code-point order, right only by accident
  });
});

describe("text direction", () => {
  test("Arabic and Hebrew are right-to-left; English and Spanish are left-to-right", () => {
    assert.equal(direction("ar"), "rtl");
    assert.equal(direction("he"), "rtl");
    assert.equal(direction("en"), "ltr");
    assert.equal(direction("es-PA"), "ltr");
  });
});
