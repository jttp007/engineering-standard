---
id: backend.money-and-ledgers
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Money and ledgers

## Objective

Represent, compute, store, and record money so that every amount is exact, every rounding is deliberate, and the organization can show at any time where each unit came from and where it went.

## Scope

Covers money types, currencies and minor units, rounding, splitting amounts, currency conversion, double-entry ledgers, corrections, and audit history. Taking payments from customers is in [payment integration](payment-integration.md); database integrity and transactions are in [data modeling and integrity](../05-databases/data-modeling-and-integrity.md) and [transactions and concurrency](../05-databases/transactions-and-concurrency.md). Tax rates, accounting policies, and retention periods come from finance and legal; this page says how software applies them, not what they are.

## Current context (checked 2026-12-07)

- **ISO 4217 changes several times a year.** SIX maintains the list for ISO and publishes numbered amendments. Recent changes that break hard-coded tables: the Caribbean guilder (XCG, two decimals) replaced the Netherlands Antillean guilder (ANG) from 2025-03-31, and ANG stopped being legal tender on 2025-07-01; Bulgaria replaced BGN with EUR on 2026-01-01; Zimbabwe Gold (ZWG) replaced ZWL in 2024.
- **Not every currency has two decimals.** In the current list, 17 codes have none (for example JPY, KRW, CLP, ISK, VND, XAF, XOF), seven have three (BHD, IQD, JOD, KWD, LYD, OMR, TND), and two units of account have four (CLF, UYW). Provider APIs usually take integers in the currency's minor unit, but some differ for specific currencies; check each provider's currency table.
- **Some currencies circulate together.** Panama uses the US dollar alongside the balboa (`PAB`) at par; book in the currency the provider settles (see [regional payments](regional-payments.md)).
- **Floating point still causes money bugs.** `0.1 + 0.2 != 0.3` in binary floating point in every mainstream language; use integer minor units or a decimal type.

## Engineering principles

- **Money is an amount and a currency, always together.** An amount without a currency is a bug waiting for a second currency.
- **Store exact values; round at named points.** Every rounding is a business rule with a mode and a place (per line, per invoice, at conversion), written down and tested.
- **Nothing is created or destroyed.** Splits add up to the whole; every movement has a source and a destination; the books balance.
- **History is append-only.** A posted entry is never edited or deleted; corrections are new entries that reverse or adjust, so you can answer "what did we believe on that date?".

## Requirements

1. **Money type.** Amounts are integers of the currency's minor unit, or a decimal type with fixed scale, paired with an ISO 4217 code in one value type. Binary floating point (`float`, `double`, JavaScript `number` for computation) is never used for money; JSON payloads carry integers in minor units or decimal strings.
2. **Currency table.** Minor-unit exponents come from the current ISO 4217 list, loaded as data and updated when SIX publishes amendments. Unknown and replaced codes are rejected at the boundary, not passed through.
3. **No implicit cross-currency arithmetic.** Adding, comparing, or netting amounts in different currencies is an error; conversion is an explicit operation.
4. **Parsing.** Input is parsed exactly: more decimal places than the currency allows is an error, not silently rounded. Locale formats (thousands separators, decimal commas) are handled by a formatter at the edge, not by the money type.
5. **Rounding.** Each calculation that can produce fractions of a minor unit (tax, fees, interest, discounts, conversion, proration) names its rounding mode and rounds once at a documented point. Use the mode the applicable law, tax authority, or contract specifies; otherwise use half-even (banker's) for derived amounts and record the choice.
6. **Allocation.** Splitting an amount (instalments, revenue shares, multi-party payouts, discounts across lines) uses an allocation that distributes the leftover minor units deterministically, so the parts always add up to the whole.
7. **Conversion.** Every conversion records the rate, its source and timestamp, the direction, and the rounding, and lands in the target currency's scale. The rate used is stored with the transaction, not looked up again later.
8. **Double-entry ledger.** Financial effects (charges, captures, refunds, fees, payouts, disputes, adjustments) are recorded as balanced entries: two or more postings whose debits equal credits in each currency. Each entry has a unique ID derived from the business event, so re-posting the same event is a no-op and reusing the ID for different postings is an error.
9. **Immutability and corrections.** Posted entries are append-only: no updates or deletes in the application, enforced in the database where possible (for example no UPDATE or DELETE grants on the ledger table). Corrections are reversing or adjusting entries that reference the original and record who made them and why.
10. **Balances are derived.** Account balances are computed from postings, or cached with a check that the cache equals the sum of postings. A trial balance (the sum of all postings per currency) is zero, and that is checked continuously.
11. **Audit and retention.** Entries record the business reference, the time of the event and of posting, and the actor or system. They are kept for the period finance and legal set for the jurisdictions involved, and protected from alteration ([backup and disaster recovery](../08-infrastructure/backup-and-disaster-recovery.md)).
12. **Display.** Amounts are formatted for people with the currency's scale and the user's locale (for example with ICU or the platform's `Intl.NumberFormat`), never by string concatenation of a float.

## Recommended practices

- Use one shared money library across services, with the currency table as versioned data.
- Name accounts by what they mean (customer funds receivable, processing fees, refunds), and keep a chart of accounts agreed with finance.
- Post at the business event (capture, refund, payout), not at the end of a batch, so the ledger is always current; reconcile it with provider and bank data daily ([payment integration](payment-integration.md)).
- Keep the ledger in a relational database with constraints (non-zero postings, a unique entry ID, balanced entries checked in the same transaction), and consider a dedicated ledger service or database once volume or regulation requires it.
- Treat time zones explicitly: book by the event's time in UTC and report by the accounting period's time zone.
- For prices shown with tax, decide whether tax is computed per line or per invoice and test the totals both ways against examples from finance.

## Implementation examples

The tested [payments example](../examples/payments/README.md) contains a money type and a ledger. Allocation hands out the leftover minor units by largest remainder, earlier parts winning ties:

```python
shares = [amount * w // total for w in weights]
remainders = [amount * w % total for w in weights]
leftover = amount - sum(shares)
for index in sorted(range(len(weights)), key=lambda i: (-remainders[i], i))[:leftover]:
    shares[index] += 1
```

A capture, a payout net of fees, and a partial refund keep the trial balance at zero:

```python
ledger.post(Entry("cap-1", "capture order 1001",
    (debit("processor_receivable", usd("100.00")), credit("sales", usd("100.00")))))
ledger.post(Entry("payout-1", "provider pays out net of fees",
    (debit("bank", usd("96.80")), debit("processing_fees", usd("3.20")),
     credit("processor_receivable", usd("100.00")))))
assert ledger.trial_balance() == {"USD": usd("0.00")}
```

| Check in the example | Result on 2026-12-07 |
| --- | --- |
| Minor units | JPY has 0 decimals, KWD 3, CLF 4; `12.345 USD` and `10.5 JPY` are refused. |
| Replaced codes | ANG and BGN are refused, naming XCG and EUR. |
| Rounding | 7 % of 10.05 is 0.7035 and rounds once to 0.70; 2.665 rounds half-even to 2.66. |
| Conversion | 10.00 USD at 156.123 is 1561 JPY; at 0.30712 it is 3.071 KWD. |
| Allocation | 100 in three parts is 34, 33, 33; 5 by 3:7 is 2 and 3 (a tie); negative amounts and zero weights add up exactly. |
| Ledger | Unbalanced, single-posting, zero, and mixed-currency entries are refused; a reversal restores the balance without editing history. |

## Anti-patterns

- `price * 1.07` on a float, or `Math.round(amount * 100) / 100` to "fix" it.
- A database column `amount DECIMAL(10,2)` used for every currency, which cannot hold KWD's three decimals and invents two for JPY.
- Splitting 100 into three parts of 33 and losing a cent, or rounding each part up and creating one.
- Converting currencies with today's rate when reporting a transaction from last month.
- Updating a ledger row to fix a mistake, or deleting a test transaction from production books.
- Balances stored as a mutable number that is incremented by application code with no postings behind it.
- Hard-coding the list of currencies and their decimals in several services.

## Security considerations

Ledger and balance tables are fraud targets: restrict who and what can write them, separate the duty of posting adjustments from approving them, and log every manual adjustment with its approver. Integer overflow and negative amounts are attack inputs: validate ranges and signs at the boundary (a refund of a negative amount is a charge). Protect the rate source for conversions from tampering, and alert on rates outside an expected band.

## Performance considerations

Integer arithmetic is fast; decimal libraries are slower but rarely the bottleneck. Deriving balances from all postings becomes expensive at volume; keep periodic balance snapshots (per account and period) that are themselves checked against postings, and index postings by account and time. Append-only tables grow forever: plan partitioning by period and archival that keeps them queryable for the retention period.

## Testing requirements

- Unit tests for parsing, every currency exponent you support, rounding at each named point, conversion, and allocation (including ties, negative amounts, and zero weights), as in the example.
- Property tests that allocation always sums to the input and that every posted entry balances.
- Tests that the ledger refuses unbalanced entries and edits, and that re-posting an event is a no-op.
- Totals checked against worked examples from finance for tax, fees, and proration.
- A test that fails when the currency table is older than the latest ISO 4217 amendment you have reviewed.

## AI agent instructions

Never use floating point for money in generated code, and never round without stating the mode and the point. Keep amount and currency together in one type. Do not write code that updates or deletes ledger entries; propose a reversing entry. When adding a currency, take its exponent from the current ISO 4217 list and add tests. Ask finance or the code owner before changing a rounding rule, a chart-of-accounts mapping, or a retention period.

## Verification checklist

- [ ] One money type: integer minor units (or fixed-scale decimal) with an ISO 4217 code; no floats.
- [ ] Currency table from the current ISO 4217 list; unknown and replaced codes rejected.
- [ ] No implicit cross-currency arithmetic; conversion records rate, source, time, and rounding.
- [ ] Each rounding point has a named mode, documented and tested.
- [ ] Allocation always sums to the whole.
- [ ] Double-entry ledger: balanced entries, unique entry IDs from business events, append-only, corrections by reversal.
- [ ] Balances derived from postings or checked against them; trial balance zero per currency.
- [ ] Audit fields and retention agreed with finance and legal.

## References

- [ISO 4217: currency codes](https://www.iso.org/iso-4217-currency-codes.html) and [SIX: data standards (ISO 4217 maintenance agency)](https://www.six-group.com/en/products-services/financial-information/market-reference-data/data-standards.html), including [amendment 180](https://www.six-group.com/dam/download/financial-information/data-center/iso-currrency/amendments/dl-currency-iso-amendment-180.pdf)
- [Wikipedia: ISO 4217](https://en.wikipedia.org/wiki/ISO_4217) (current and historic code tables; checked 2026-12-07) and [Caribbean guilder](https://en.wikipedia.org/wiki/Caribbean_guilder)
- [Python `decimal` module](https://docs.python.org/3/library/decimal.html) (rounding modes)
- [ECMAScript Internationalization API: `Intl.NumberFormat`](https://tc39.es/ecma402/#numberformat-objects)

## Last reviewed

2026-12-07. Sources checked on that date. Review again when ISO 4217 amendments change a currency you support, and when finance changes a rounding or retention rule.
