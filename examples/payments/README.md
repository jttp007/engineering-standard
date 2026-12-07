# Payments examples

Executable evidence for [payment integration](../../04-backend/payment-integration.md), [money and ledgers](../../04-backend/money-and-ledgers.md), [payment card security](../../06-security/payment-card-security.md), and [regional payment methods and rules](../../04-backend/regional-payments.md). The code uses only the Python standard library and never contacts a payment provider. Each module isolates one rule the standards require, so the tests can show the rule holding and what breaks without it.

## What it contains

| File | What it does |
| --- | --- |
| `paylab/money.py` | Money as whole minor units with an ISO 4217 currency: exact parsing, explicit rounding modes, refusal of floats and of replaced codes (ANG, BGN), same-currency arithmetic, tax and fee multiplication rounded once, conversion into the target currency's scale, and allocation that never creates or loses a minor unit. |
| `paylab/ledger.py` | An append-only double-entry ledger: entries must balance per currency, an identical re-post is a no-op, a reused entry ID with other postings is a conflict, and corrections are reversing entries. |
| `paylab/payment.py` | The payment lifecycle as a guarded state machine (created, requires action, authorized, captured, canceled, failed): partial authorization and capture, refunds bounded by the captured amount and idempotent by refund ID, and provider events applied so that duplicates and late arrivals never move a payment backwards. |
| `paylab/idempotency.py` | Idempotency keys scoped to the caller, with a request fingerprint, a stored result, an expiry window, and the 400, 409, and 422 answers of the IETF Idempotency-Key draft. |
| `paylab/webhooks.py` | Verification of timestamped HMAC-SHA256 webhook signatures in the `Stripe-Signature` format (raw body, constant-time comparison, several active secrets during rotation, a recency window, unknown entries ignored), and an inbox that processes each event ID once. |
| `paylab/reconcile.py` | Reconciliation of internal records with a settlement report by provider reference: matched, mismatched, missing on either side, and duplicated lines, plus net settlement (gross minus fees). |
| `paylab/cards.py` | The Luhn check, masking to the last four digits, and redaction of card numbers from free text such as log lines. |
| `paylab/identifiers.py` | Bank-transfer identifiers and payee checks: IBAN (ISO 13616 mod 97) and its print form, the Mexican CLABE control digit, Panamanian mobile-number aliases in E.164, and a payee-name check that returns match, close match, or no match. |
| `paylab/emv_qr.py` | EMVCo merchant-presented QR payloads (the format of Pix's BR Code and other national QR schemes): building and parsing ID-length-value fields with the CRC-16/CCITT-FALSE check. |

## What the tests check

| Test file | Checks |
| --- | --- |
| `test_money.py` (35) | Exponents for USD, PAB, JPY (0), KWD (3), CLF (4), and XCG; ANG and BGN refused with their successors named; exact parsing and refusal of extra decimal places, exponent notation, separators, and whitespace; floats and booleans refused everywhere; rounding only when named, half-even by default; 7 % tax on 10.05 rounds once to 0.70; 10.00 USD converts to 1561 JPY and 3.071 KWD; a 5 % fee on 0.50 rounds half-even to 0.02; allocations add up exactly, including negative amounts, zero weights, and ties; three lines of 0.05 at 7 % give 0.00 tax per line and 0.01 per invoice. |
| `test_ledger.py` (8) | Balanced entries post; unbalanced, single-posting, zero, and cross-currency entries are refused; re-posting is a no-op and a reused ID is a conflict; a reversal brings the balance back without editing history; capture, payout net of fees, and a partial refund leave the trial balance at zero. |
| `test_payment.py` (13) | The challenge path; partial capture releases the rest and cannot repeat; capture within a partial authorization; steps out of order are refused; refunds cannot exceed the captured amount, including after a partial capture; a retried refund ID does not refund twice and a changed amount is a conflict; duplicate and late events are ignored; a capture event implies a missed authorization; conflicting final states raise for a person to investigate. |
| `test_idempotency.py` (16) | First request proceeds and a retry replays; a retry while running gets 409; the same key with another request gets 422; the fingerprint ignores key order; keys are scoped per caller; keys expire at the window's end; a claim with no effect can be released; malformed or missing keys get 400; 255 characters is the longest key. |
| `test_webhooks.py` (16) | A valid signature verifies; the MAC matches the documented construction; re-serialized or edited bodies fail; a wrong secret fails; deliveries older or newer than 300 seconds fail; a zero tolerance is refused; either secret verifies during rotation; `v0` and debug entries are ignored and never trusted; repeated or malformed timestamps and non-ASCII signatures fail closed; each event ID is processed once. |
| `test_reconcile.py` (6) | A clean report; every kind of difference reported at once; a one-cent difference and a currency difference are mismatches; net settlement equals gross minus fees; mixed currencies are refused. |
| `test_identifiers.py` (31) | Published example IBANs pass and changed digits, swapped check digits, short numbers, and missing country codes fail; the print form groups by four; the published CLABE's control digit is 9 and a sum ending in 0 gives 0; local, `+507`, and `00507` forms of a Panamanian mobile number give one alias while landlines, short numbers, and foreign numbers are refused; payee names match regardless of accents, case, punctuation, and spacing, reordered or slightly misspelled names are close matches, and different people (including similar names) are no match. |
| `test_emv_qr.py` (9) | The CRC matches the catalogue check value for `123456789`; payloads round-trip; a changed amount fails the CRC; a lowercase CRC is accepted; empty, short, truncated, and duplicate-field payloads are refused; field IDs and lengths are enforced when building. |
| `test_cards.py` (13) | Published test card numbers pass Luhn; wrong check digits, lengths, and characters fail; masks show only the last four; card numbers in log text are masked while order and phone numbers stay; a Luhn-valid tail of a longer digit run is not masked. |

## Run it

Python 3.12 or newer. The package itself has no dependencies; the lock file pins the test tools.

```bash
cd examples/payments
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy
```

## Recorded result

On 2026-12-07 in a Linux container: 147 passed on Python 3.14.6 (three consecutive runs) and on Python 3.12.3. The first 106 tests (before the identifier and QR modules) also passed in CI on Python 3.12 and 3.14 (commit ac1e299). Tools: pytest 9.2.0, Ruff 0.17.6, mypy 2.4.1 (strict).

Thirty-seven mutations each failed at least one test. The first twenty-four: removing the precision check; reversing the allocation tie-break; allowing mixed currencies; accepting replaced codes; accepting booleans as amounts; ignoring an entry-ID conflict; accepting unbalanced entries; bounding each refund by the capture instead of the running total; not ignoring late events; dropping refund-ID idempotency; capturing beyond the authorization; ignoring a fingerprint mismatch; not scoping keys to the caller; moving the expiry boundary by one second; moving the key-length boundary by one; accepting future timestamps; accepting `v0` signatures; accepting a repeated timestamp; accepting a zero tolerance; not reporting duplicate lines; ignoring fees in net settlement; doubling the wrong Luhn digits; showing the first six digits in masks; and letting redaction cut into longer digit runs. Three of them (`v0`, repeated timestamp, longer runs) survived the first version of the tests, which were then strengthened. The other thirteen cover the regional modules: the IBAN remainder and rearrangement, swapped CLABE weights, a CLABE control digit of 10 instead of 0, landlines accepted as mobile aliases, accents not ignored, word order not tolerated, looser name matching, an unchecked QR CRC, duplicate and truncated QR fields, a wrong CRC initial value, and half-up as the default rounding for fees. Two of them (looser name matching and half-up fee rounding) survived until tests with similar-but-different names and a 0.025 fee were added.

## Limits

- In-memory stores stand in for database tables. The concurrency guarantees (one winner for an idempotency key, one row per event ID, one posting per entry ID) come from unique constraints and transactions in a real system and are not exercised here; see [transactions and concurrency](../../05-databases/transactions-and-concurrency.md).
- No provider API, SDK, hosted page, 3-D Secure flow, or real settlement file is used. Verify against the provider's sandbox and its own test cards before going live.
- The currency table is a subset of ISO 4217. Production code loads the full, current list.
- IBAN checks do not verify country-specific lengths or bank codes, and the payee-name check is a simple illustration: real schemes (EU verification of payee, UK Confirmation of Payee, the draft Panamanian rule) define their own matching rules and answers, which come from the payee's bank.
- Card-number redaction is a safety net for logs, not a way to make storing card data acceptable, and it cannot find numbers split across fields or encoded.
