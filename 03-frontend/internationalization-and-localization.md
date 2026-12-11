---
id: frontend.internationalization-and-localization
status: draft
owner: Frontend Engineering
last_reviewed: 2026-12-10
next_review: 2027-06-10
---
# Internationalization and localization

## Objective

Let a product work correctly for people in more than one language, region, script and time zone, by keeping user-facing text out of code, choosing plural and grammatical forms from locale data rather than from English rules, formatting numbers, money, dates and lists with the platform's locale services, and supporting right-to-left scripts, so that adding a locale is a translation task rather than a rewrite.

## Scope

Covers internationalization (i18n: building software so it can be localized) and localization (l10n: adapting it for a locale): message catalogs and keys, message formats and plurals, fallbacks and missing translations, locale negotiation and storage, formatting of numbers, currencies, dates, times, lists and relative times, time zones, sorting and searching, bidirectional text and layout mirroring, text expansion, fonts and input, and localized URLs. Money representation and rounding are in [money and ledgers](../04-backend/money-and-ledgers.md); search-engine handling of localized pages is in [SEO and discoverability](seo-and-discoverability.md); layout with logical properties is also covered in [responsive design](responsive-design-and-browser-compatibility.md); the language of a page for assistive technology is in [accessibility](accessibility-and-semantic-html.md). Framework libraries (i18next, FormatJS, Angular i18n, Flutter `intl`, Android and iOS resources) are implementation choices; the rules here apply to all of them.

## Current context (checked 2026-12-10)

- Locale data comes from the Unicode Common Locale Data Repository (CLDR), shipped in browsers and runtimes through ICU. Node.js 24.22.3 ships ICU 78.3 with CLDR 48.0. Plural rules, separators, currency digits and date patterns change between CLDR releases, so formatted output is data, not a constant.
- The ECMAScript Internationalization API (`Intl`: `PluralRules`, `NumberFormat`, `DateTimeFormat`, `RelativeTimeFormat`, `ListFormat`, `Collator`, `Segmenter`, `DisplayNames`, `Locale`) is available in all evergreen browsers and in Node.js with full ICU. ICU MessageFormat 2 is being standardized by the Unicode Consortium; the message syntax most libraries use today is ICU MessageFormat 1 (`{count, plural, one {...} other {...}}`).
- Languages need different numbers of plural forms: in CLDR, Japanese has one (`other`), English two, Polish four, and Arabic six. Code that picks a form with `count === 1` is wrong for most of the world's languages.

## Engineering principles

- **Text is data.** Every string a person reads lives in a catalog with a stable key, so it can be translated, reviewed and checked without changing code.
- **Locale data, not local assumptions.** Separators, plural rules, calendars, sorting and currency digits come from CLDR through the platform, not from code written for one language.
- **Whole messages, not fragments.** Word order differs between languages; translators need the full sentence with named placeholders.
- **Gaps are visible.** A missing translation falls back to a known locale and is reported, never rendered as an empty string or a raw key without anyone knowing.
- **Store neutral values; format at the edge.** Persist instants in UTC, amounts in minor units with a currency code, and language-neutral identifiers; format for the viewer's locale and time zone when displaying.

## Requirements

### Text and catalogs

1. User-facing text, including button labels, validation and error messages, accessible names, alt text, page titles, email and notification templates, MUST come from a message catalog, not from string literals in components or server handlers. Log messages and identifiers are not user-facing text.
2. Keys MUST be stable identifiers that describe purpose (`checkout.pay_button`), not the source text, so an edited source string does not orphan its translations.
3. Messages MUST be whole sentences with named placeholders (`"Hello, {name}!"`). Do not build sentences by concatenating translated fragments, and do not reuse one translation for different contexts (a "Save" button and a "Save" heading may translate differently); add a description for translators where meaning is ambiguous.
4. CI MUST check catalogs against the source locale: missing keys, keys that no longer exist in the source, plural messages missing a form the target language needs, and placeholders that differ from the source. A changed placeholder name is a runtime bug, not a translation preference.

### Plurals, gender and selection

5. Choose plural forms with CLDR plural rules (`Intl.PluralRules`, ICU MessageFormat or the library built on them), and provide every category the target language uses. Use exact matches (`=0`) for special cases such as "No files", in addition to, not instead of, the categories.
6. Use select messages for grammatical gender or other variants instead of separate keys chosen in code. Ordinal numbers ("1st", "2nd") use ordinal rules (`Intl.PluralRules` with `type: "ordinal"`), which differ from cardinal rules.

### Locale negotiation and fallback

7. Identify locales with BCP 47 language tags (`es-PA`, `pt-BR`, `zh-Hant`). Negotiate from an explicit user choice first, then a stored preference, then the request (`Accept-Language`, `navigator.languages`), then a documented default. Do not infer language from IP location alone; let people change it, and keep the choice across sessions.
8. Define a fallback chain (for example `es-PA` → `es` → `en`). A message missing from the selected locale MUST fall back along the chain and be reported to monitoring or the build, and the fallback message MUST be formatted with the fallback language's plural rules.
9. Set the document language (`<html lang="es-PA">`) and update it when the locale changes; mark passages in another language with their own `lang`. Screen readers, hyphenation, spell-checking and font selection depend on it.

### Formatting

10. Format numbers, percentages, currencies, dates, times, durations, relative times ("3 days ago") and lists ("A, B, and C") with locale services (`Intl.*`, ICU, or the platform's equivalent). Do not build them with string templates or fixed separators.
11. Hold money as integer minor units with an ISO 4217 currency code, and take the number of minor units from the currency (JPY has 0, USD 2, KWD 3), as in [money and ledgers](../04-backend/money-and-ledgers.md). Locale controls presentation, not the currency: a Spanish-speaking user in Panama paying in USD still sees USD.
12. Store instants in UTC with an offset-aware type, and store the IANA time zone name (`America/Panama`) where local time matters (schedules, business days, reminders). Format with the viewer's or the event's time zone explicitly; never rely on the server's default time zone. Dates without times (a birthday, a due date) are calendar dates, not instants, and must not shift with time zones.
13. Parse user-entered numbers and dates with the same locale that displayed them, or use input controls that produce a locale-neutral value. Accept the locale's decimal separator; never reject "1.234,5" in a locale that writes it that way.

### Sorting, searching and text handling

14. Sort text shown to people with a locale-aware collator (`Intl.Collator`, database collation chosen per locale), not by code point. Swedish sorts "ä" after "z"; German sorts it with "a".
15. Compare and search text with Unicode normalization and case folding appropriate to the language (for example the Turkish dotted and dotless i). Count, truncate and move the cursor by grapheme clusters (`Intl.Segmenter`), not by UTF-16 code units, so emoji and combining marks are not split.

### Direction, layout and media

16. Support right-to-left scripts (Arabic, Hebrew, Persian, Urdu) when they are in scope: set `dir` on the document from the locale, use CSS logical properties (`margin-inline-start`, `text-align: start`) instead of left and right, mirror directional icons (back and forward arrows) but not media controls or logos, and isolate user-supplied text of unknown direction (`<bdi>`, `dir="auto"`, Unicode isolates).
17. Design for text expansion and contraction: layouts must not depend on the length of the English string. Avoid text in images; where unavoidable, localize the image and its alternative text.
18. Fonts MUST cover the scripts of every supported locale, with fallbacks declared, and input fields MUST accept the characters of those scripts (names, addresses and phone numbers do not follow one country's format).

## Recommended practices

- Use pseudo-localization in development and CI: a generated locale that lengthens strings by 30 to 40 %, adds accents and wraps text in markers shows hard-coded strings, truncation and concatenation before translators see the product.
- Load catalogs per locale and per route or namespace instead of bundling every language into the first download.
- Give translators context: screenshots, descriptions, character limits where a layout truly has one, and the placeholders' meaning.
- Keep legal and regulated text (terms, consent wording, prices with tax) under the same review as code; a translation can change legal meaning.
- Where an exact list of languages matters, show each language name in its own language (`Intl.DisplayNames`), not only in the current UI language.

## Implementation examples

An ICU MessageFormat 1 message with a plural and a select, as libraries such as FormatJS and `intl-messageformat` accept it:

```text
{gender, select,
  female {{count, plural, =0 {She has no files} one {She has # file} other {She has # files}}}
  other  {{count, plural, =0 {They have no files} one {They have # file} other {They have # files}}}
}
```

Plural selection and formatting with the platform, from [`examples/i18n`](../examples/i18n/README.md):

```javascript
function selectPlural(message, count, locale) {
  const exact = `=${count}`;
  if (Object.hasOwn(message, exact)) return message[exact];
  const category = new Intl.PluralRules(locale).select(count); // "one", "few", "many", ...
  if (Object.hasOwn(message, category)) return message[category];
  return message.other;
}

export function formatMoney(minorUnits, currency, locale) {
  const format = new Intl.NumberFormat(locale, { style: "currency", currency });
  const digits = format.resolvedOptions().maximumFractionDigits; // 0 for JPY, 2 for USD, 3 for KWD
  return format.format(minorUnits / 10 ** digits);
}
```

Setting language and direction when the locale changes:

```javascript
const root = document.documentElement;
root.lang = locale;
const info = new Intl.Locale(locale).maximize();
root.dir = (info.getTextInfo?.() ?? info.textInfo).direction; // "rtl" for ar, he, fa, ur
```

## Evidence

[`examples/i18n`](../examples/i18n/README.md) runs 15 tests with `node --test` in CI. On 2026-12-10, on Node.js 24.22.3 (ICU 78.3, CLDR 48.0):

- `Intl.PluralRules` reported one plural category for Japanese, two for English, four for Polish and six for Arabic. Polish chose "pliki" for 22 and "plików" for 25; Arabic chose `zero`, `one`, `two`, `few`, `many` and `other` for 0, 1, 2, 3, 11 and 100.
- 1234567.8 formatted as `1,234,567.8` (en-US), `1.234.567,8` (de-DE), `1 234 567,8` with narrow no-break spaces (fr-FR) and `12,34,567.8` (en-IN).
- The same minor-unit formatter printed `$1,234.56`, `¥1,234` and `KWD 1.234` because it took the digits from each currency.
- 2026-12-31T23:30Z was Dec 31, 2026 in `America/Panama` and Jan 1, 2027 in `Asia/Tokyo`.
- A Swedish collator sorted "äpple" after "zebra"; a German collator sorted it before.
- The catalog check found a missing key, an extra key, a missing Polish `few` form and a renamed placeholder.
- Of 12 deliberate bugs, the first run caught 11; the survivor (using the requested language's plural rules on a fallback message) led to requirement 8's last clause and a test for it.

Browser rendering of right-to-left layouts is exercised in [`examples/frontend-a11y`](../examples/frontend-a11y/README.md), where `dir="rtl"` moves logical-property layout to the right; translation quality, fonts and input methods are not tested here.

## Anti-patterns

- `count === 1 ? "file" : "files"` or `"s"` appended to a noun.
- `t("welcome") + " " + name + "!"` and other sentences assembled from fragments.
- Keys that are the English text, so fixing a typo orphans every translation.
- `toFixed(2)` and a hard-coded "$" for money; `"/"`-joined dates.
- Formatting dates on the server in its own time zone, or storing local times without a zone.
- Sorting names with the default `Array.prototype.sort()` or a binary collation.
- `margin-left` and `left: 0` throughout a layout that must support Arabic or Hebrew.
- Detecting language from IP address and offering no way to change it.
- Missing translations rendered as empty strings, so the gap is invisible until a user reports it.

## Security considerations

Translations are untrusted input to rendering: a translator, a vendor or a compromised translation platform can introduce markup. Render messages as text, and allow rich text only through a structured format (tags mapped to components) rather than raw HTML from catalogs. Placeholders that carry user data must be escaped by the rendering layer, as in [frontend security](frontend-security.md). Right-to-left override characters (U+202E) in user-supplied text can disguise file names and links; isolate and display such text safely. Locale and language parameters taken from URLs or headers must be validated against the supported list before they are used in file paths or catalog loading.

## Performance considerations

Load only the catalogs a page needs and cache them with content-hashed URLs. Create `Intl` formatter objects once per locale and options and reuse them; constructing them in a render loop is measurably slower than formatting. Full ICU data is large: server runtimes and mobile apps that strip it must still include every supported locale's data. Web fonts for additional scripts should be subset and loaded on demand by `unicode-range`.

## Testing requirements

- CI runs the catalog check (missing and extra keys, plural forms, placeholders) for every supported locale.
- Unit tests cover plural edge cases for each supported language (0, 1, 2, 5, 11, 21, 22, 25, 100, 101), fallback behaviour, and missing placeholders.
- Formatting tests run on the same runtime and ICU version as production, because CLDR updates change output.
- A pseudo-locale build is exercised in end-to-end or visual tests to find hard-coded strings and truncation; a right-to-left locale is exercised if one is supported.
- Date and time logic is tested across a daylight-saving transition and with a viewer in a different time zone from the server.

## AI agent instructions

Do not add user-facing string literals; add keys to the source catalog with a description, and leave translation of other locales to the project's process unless asked. Use the platform's `Intl` services or the project's i18n library for plurals and formatting, never `count === 1` or string concatenation. Keep placeholders identical across locales. When editing layout, use logical CSS properties. Run the catalog check and report missing translations rather than inventing them.

## Verification checklist

- [ ] No user-facing string literals outside catalogs; keys are stable and purposeful.
- [ ] Every plural message provides the forms each target language needs; ordinals use ordinal rules.
- [ ] Catalogs are checked in CI for missing and extra keys, plural forms and placeholders.
- [ ] Fallback chain defined; fallbacks are reported; `lang` and `dir` follow the active locale.
- [ ] Numbers, money, dates, lists and relative times use locale services; money uses the currency's minor units.
- [ ] Instants stored in UTC with the relevant IANA time zone; calendar dates are not shifted.
- [ ] Sorting uses a locale-aware collator; text is truncated by grapheme.
- [ ] Right-to-left layout uses logical properties and mirrored directional icons, if RTL is in scope.

## References

- [Unicode CLDR](https://cldr.unicode.org/) and [CLDR language plural rules](https://www.unicode.org/cldr/charts/latest/supplemental/language_plural_rules.html); CLDR 48.0 observed in Node.js 24.22.3; checked 2026-12-10.
- [ECMAScript Internationalization API (ECMA-402)](https://tc39.es/ecma402/) and [MDN: Intl](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl).
- [Unicode MessageFormat](https://messageformat.unicode.org/) and [ICU User Guide: Formatting messages](https://unicode-org.github.io/icu/userguide/format_parse/messages/).
- [IETF BCP 47, Tags for Identifying Languages](https://www.rfc-editor.org/info/bcp47).
- [W3C Internationalization: Structural markup and right-to-left text in HTML](https://www.w3.org/International/questions/qa-html-dir) and [Inline markup and bidirectional text in HTML](https://www.w3.org/International/articles/inline-bidi-markup/).
- [W3C Internationalization: Language tags in HTML and XML](https://www.w3.org/International/articles/language-tags/).
- [Unicode Standard Annex #29, Text Segmentation](https://www.unicode.org/reports/tr29/) and [UTS #10, Unicode Collation Algorithm](https://www.unicode.org/reports/tr10/).
- [IANA Time Zone Database](https://www.iana.org/time-zones) and [ISO 4217 currency codes](https://www.iso.org/iso-4217-currency-codes.html).

## Last reviewed

2026-12-10
