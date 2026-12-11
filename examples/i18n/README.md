# Internationalization examples

Executable evidence for [internationalization and localization](../../03-frontend/internationalization-and-localization.md). A dependency-free module built on the ECMAScript `Intl` API shows plural selection from CLDR rules, visible fallbacks for missing translations, a catalog check that CI can run, and locale-aware numbers, money, dates, sorting and text direction. It is a test bed for the rules, not a replacement for a maintained message-format library.

## What is covered

| Path | Evidence |
| --- | --- |
| `src/i18n.mjs` | `createTranslator` (plural forms by CLDR category or exact value, interpolation with locale-formatted numbers, fallback that is reported), `checkCatalogs` (missing and extra keys, missing plural forms, changed placeholders), `formatMoney` (minor units from the currency), `compareText` (`Intl.Collator`), `direction` (script direction from CLDR). |
| `tests/i18n.test.mjs` | 15 tests: plural category counts for English, Japanese, Polish and Arabic; Polish 22 versus 25; all six Arabic forms; fallback reporting and fallback plural rules; missing placeholders; catalog drift; separators for `en-US`, `de-DE`, `fr-FR` and `en-IN`; USD, JPY, KWD and EUR minor units; the same instant on different days in two time zones; Swedish versus German sorting; right-to-left detection. |

## Run it

Requires Node.js 22 or newer with full ICU (the default for official builds). There are no dependencies to install.

```bash
cd examples/i18n
npm test
```

## Recorded result

On 2026-12-10 all 15 tests passed on Node.js 24.22.3 (ICU 78.3, CLDR 48.0). Twelve deliberate bugs were run against the module: replacing CLDR plural selection with `count === 1`, ignoring exact `=0` forms, dropping the plural-form, placeholder and extra-key checks, assuming 100 minor units, rendering a missing placeholder as `{name}`, returning an empty string for a missing key, not reporting fallbacks, leaving numbers unformatted, sorting with an English collator, and applying the requested locale's plural rules to a fallback message. The first run caught 11. The survivor, plural rules applied to the wrong language after a fallback, led to the Japanese-to-English fallback test; the second run caught all 12.

Exact output depends on the ICU and CLDR data shipped with the runtime. A CLDR update can change separators or spacing, which is why the tests normalize no-break spaces and why the formatting rules in the standard say to test with the runtime you ship.
