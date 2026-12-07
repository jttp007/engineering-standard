---
id: backend.regional-payments
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-03-07
---
# Regional payment methods and rules

## Objective

Launch payments in a new market knowing which methods customers use, how money moves and settles there, and which local rules change the code: identifiers, payee checks, limits, refunds, tax documents, personal data, and anti-money-laundering duties. Panama is covered in depth; other major markets are summarized with the facts most likely to change an implementation.

## Scope

Covers local payment methods and rails, account and alias identifiers, payee-name checks, QR payments, limits, invoicing and tax touchpoints, and the regulations that shape them, for Panama, the EU, the UK, the US, Brazil, Mexico, and Colombia. General integration rules are in [payment integration](payment-integration.md), amounts and ledgers in [money and ledgers](money-and-ledgers.md), and card data in [payment card security](../06-security/payment-card-security.md). This is engineering guidance, not legal, tax, or regulatory advice. Payment regulation changes quickly, several items below are drafts or bills, and some facts come from news reports: confirm each with the regulator, a local lawyer or tax adviser, and your payment provider before launch.

## Current context (checked 2026-12-07)

### Panama

- **Currency.** The US dollar has been legal tender since 1903 and Panama has no central bank; Banco Nacional de Panamá (BNP) performs some central-bank functions. The balboa (ISO 4217 `PAB`, two decimals) is the national unit at par with the dollar and circulates as coins. Providers settle in US dollars.
- **Rails.** Telered, owned by a group of banks, operates the retail systems: cheques, ACH Directo, ACH Xpress, the ATM network, and the Clave debit-card scheme. BNP's clearing house settles them in five sessions a day. ACH Xpress has offered instant bank-to-bank transfers around the clock since 2022; in September 2024 its per-transaction maximum rose from $1,000 to $5,000 with 18 banks taking part, and by 2025 more than 20. In March 2025 Telered began rolling out Xpress transfers addressed by mobile number, bank by bank.
- **Wallets.** Yappy (Yappy S.A.) sends and receives money by mobile number; Banistmo joined in October 2026, alongside Banco General, Caja de Ahorros, Credicorp Bank, Davivienda, MetroBank, Banisi, and St. Georges Bank as listed by the press. Kuara offers instant interbank transfers by mobile number; Caja de Ahorros joined in October 2025.
- **Payment regulation.** A World Bank assessment (November 2023) found that Panama had no payment-systems law, no designated overseer of payment systems, and no licensing of non-bank payment providers. A fintech framework bill (Proyecto de Ley 487, presented on 2026-01-13) would license payment service providers, e-money issuers, and virtual-asset providers under the Superintendencia de Bancos (SBP) and the securities regulator; reports in May 2026 said it was still awaiting its first debate. The SBP has consulted on a draft rule requiring banks to check, instantly and free of charge, whether the payee name matches the account or mobile alias before a domestic transfer is authorized, to warn the payer on a mismatch, and to keep evidence; it would apply six months after it is issued.
- **Anti-money laundering.** Law 23 of 2015 sets the obligations, and the Financial Analysis Unit (UAF) receives suspicious-activity reports. Providers will ask merchants for beneficial-ownership and source-of-funds information; banks have tightened account opening for fintech and crypto businesses.
- **Personal data.** Law 81 of 2019 and Executive Decree 285 of 2021, enforced by ANTAI: consent or another listed basis, conditions for transfers abroad, access, rectification, cancellation, objection and portability rights, and notification of breaches to ANTAI and affected people within 72 hours. Fines currently range from $1,000 to $10,000; a bill would raise the maximum to $100,000. Banks must appoint a data protection officer.
- **Tax and invoices.** The ITBMS (sales tax) standard rate is 7 %. Electronic invoices go through the DGI's system (SFEP), authorized by a qualified provider (PAC) or, for small taxpayers, the DGI's free invoicer; from 2026-01-01 taxpayers above the thresholds must use a PAC. An invoice has no tax validity until authorized, when it receives a CUFE code. A bill sent to the Assembly in August 2026 (30-26) would apply ITBMS to foreign digital platforms; it is not law yet.

### Other markets

| Market | Rails and methods | Dated facts that change code |
| --- | --- | --- |
| EU and EEA | SEPA credit transfers and SEPA Instant, cards, wallets, open-banking payments | Under the Instant Payments Regulation, euro-area payment providers must send instant euro transfers and verify the payee (name against IBAN) since 2025-10-09; non-euro member states follow on 2027-01-09 (receive) and 2027-07-09 (send and verification of payee). Strong customer authentication applies; PSD3 and the PSR are pending ([payment integration](payment-integration.md#current-context-checked-2026-12-07)). |
| United Kingdom | Faster Payments, CHAPS, Bacs, cards | Since 2024-10-07, victims of authorized push payment scams on Faster Payments and CHAPS must be reimbursed up to £85,000, mostly within five business days (35 when the provider stops the clock), with an optional excess of up to £100. Confirmation of Payee checks names before transfers. |
| United States | ACH (Nacha rules), FedNow, RTP, cards, wallets | Nacha fraud-monitoring rules: since 2026-03-20 all ODFIs, and originators, service providers, and senders with 6 million or more ACH entries in 2023, must run risk-based processes to detect fraudulent entries; from June 2026 the duty extends to all originators and all receiving banks. |
| Brazil | Pix (Banco Central do Brasil), boleto, cards | Pix Automático, recurring Pix with a one-time authorization, a per-payment cap set by the payer, a notice before each charge, and cancellation at any time, opened at all banks on 2025-06-16. Pix QR codes (BR Code) use the EMVCo merchant-presented format. |
| Mexico | SPEI (Banco de México), cards, cash vouchers | Accounts are addressed by an 18-digit CLABE: bank code, city code, 11-digit account, and a control digit computed with weights 3, 7, 1. |
| Colombia | Bre-B (Banco de la República), PSE, cards | Bre-B, the instant-payment system using registered keys such as a mobile number, settles around the clock since 2025-09-23 and opened to the public on 2025-10-06; 108 million keys were registered by 2026-06-30. |

## Engineering principles

- **The patterns repeat; the parameters do not.** Instant push transfers, aliases, payee-name checks, QR codes, and pull payments with mandates exist in most markets. Build them once as adapters with per-market configuration (limits, identifiers, cut-offs, rules), not as one-off code per country.
- **A push payment is final.** Instant transfers cannot be charged back like cards. Refunds are new outbound payments, and mistakes or fraud are hard to undo, so checks happen before the money moves.
- **Identifiers catch typos; names catch fraud.** A valid check digit means the number is well formed, not that it belongs to the intended person.
- **Local rules are dated facts.** Record where each rule came from and when it was checked, and re-check before every launch and on each review.

## Requirements

1. **Market sheet.** Before launching in a market, the team writes a dated sheet: currencies, methods offered and their share, the provider and rails used, settlement timing, limits, refund method for each method, invoicing and tax obligations, data-protection and anti-money-laundering duties, and open legislative changes, each with its source. A local adviser reviews the legal and tax lines.
2. **Currency in Panama.** Price, charge, and book Panamanian sales in US dollars unless the provider explicitly supports balboas. Never apply an exchange rate between USD and PAB. Show prices with ITBMS as local rules require.
3. **Identifier validation at entry.** IBANs are checked with mod 97 and the country's length from the IBAN registry; CLABEs with their control digit; mobile-number aliases normalized to E.164 (in Panama, `+507` and eight digits starting with 6). Invalid input is rejected before any provider call.
4. **Payee confirmation before sending.** When the product sends money (payouts, marketplace settlements, refunds to bank accounts), it shows the payer or operator the result of the payee-name check (match, close match with the registered name, or no match with a warning) before authorization, and keeps the query, answer, warning, and decision as evidence. This is required for euro transfers in the EU and is in draft for domestic transfers in Panama.
5. **Incoming transfers.** Match incoming push payments to orders by a unique reference, a per-order QR code, or a per-customer virtual account, never by amount alone, and handle overpayments, underpayments, late payments after expiry, and duplicates explicitly ([payment integration](payment-integration.md) reconciliation rules apply).
6. **QR payments.** Generate dynamic QR codes per order with the amount and an expiry, from server data. When reading a QR code, verify its CRC and fields before showing the payer an amount or name.
7. **Limits and monitoring.** Per-rail limits (for example ACH Xpress's $5,000 per transaction, which banks may lower) and velocity limits are configuration, enforced before submission, with a clear message to the user. Monitoring for fraud follows the rail's rules (for example Nacha's fraud-monitoring rules for US ACH origination).
8. **Refunds per method.** Each method has a documented refund path: card refunds through the provider; transfers and wallets as new outbound payments to a confirmed account or alias, with their own idempotency keys and ledger entries.
9. **Invoices and tax.** Where electronic invoicing applies (Panama's SFEP), the invoice is authorized through a PAC or the DGI tool before it is delivered, stored with its CUFE, and linked to the payment and ledger entries. Tax is computed with the rounding the tax authority requires ([money and ledgers](money-and-ledgers.md)).
10. **Personal data.** Payment and identity data follow the local data-protection law (Panama's Law 81 and its decree; GDPR in the EU): a lawful basis, notice, transfers abroad only under the law's conditions (check where the provider processes data), rights requests, and breach notification within the legal deadline (72 hours in Panama).
11. **Anti-money laundering and licensing.** If the product holds customer funds, pays out to third parties, issues stored value, or handles virtual assets, the team gets legal advice on licensing and obligated-subject status before building, and otherwise relies on a licensed provider for those functions. Customer-identification and transaction records are kept for the legal period (commonly five years from the end of the relationship; confirm locally).

## Recommended practices

- Offer the methods people use locally: in Panama that usually means cards (including Clave debit cards), Yappy, and bank transfers alongside each other, through a provider that supports all of them and reconciles them in one report.
- Choose providers that expose payee-name checks, alias resolution, and settlement reports through an API, and test their sandbox for every method you offer.
- Keep a per-market configuration file (methods, limits, cut-offs, tax rate, invoice provider, rounding rule) under review, rather than constants in code.
- Write user messages in the local language and explain irrevocability before a push payment is sent.
- Subscribe to the regulator's and provider's change notices (in Panama: SBP consultations, DGI resolutions, the National Assembly's bill tracker) and set a review reminder for each pending change listed on this page.

## Implementation examples

The tested [payments example](../examples/payments/README.md) includes identifiers and checks used by bank-transfer rails. The payee check ignores accents, case, punctuation, and word order, and treats small typing differences as a close match:

```python
assert check_payee("María José Pérez", "MARIA JOSE PEREZ") is PayeeMatch.MATCH
assert check_payee("Pérez María José", "María José Pérez") is PayeeMatch.CLOSE_MATCH
assert check_payee("Mario Pereira", "María José Pérez") is PayeeMatch.NO_MATCH
assert panama_mobile("6123-4567") == "+50761234567"
assert clabe_valid("032180000118359719")  # control digit 9 from weights 3, 7, 1
```

| Check in the example | Result on 2026-12-07 |
| --- | --- |
| IBAN | Published examples pass mod 97; one changed digit, swapped check digits, a short number, or a missing country code fail. |
| CLABE | The published example's control digit is 9; a weighted sum ending in 0 gives 0, not 10; wrong digits and lengths fail. |
| Panama mobile alias | Local, `+507`, and `00507` forms normalize to one alias; landlines, short numbers, and other countries are refused. |
| Payee name | Exact and accent-insensitive matches, close matches for reordered or slightly misspelled names, and no match for different people. |
| EMV QR | The CRC matches the standard check value; a changed amount, a truncated or duplicated field, or a bad CRC is refused before anything is shown. |
| Tax rounding | Three lines of 0.05 at 7 % give 0.00 tax rounded per line and 0.01 rounded per invoice, so the rule must be chosen deliberately. |

## Anti-patterns

- Launching a market with only international cards when most customers pay by wallet or transfer.
- Treating a valid IBAN or CLABE as proof that the account belongs to the intended payee.
- Matching incoming transfers to orders by amount and date.
- Converting between USD and PAB, or storing PAB amounts when the provider settles in USD.
- Hard-coding limits, tax rates, and cut-off times in code.
- Delivering a Panamanian invoice before it is authorized, or keeping invoices unlinked from payments.
- Holding customer balances or paying out to third parties without checking licensing and anti-money-laundering duties.
- Copying a rule from a news article into code without checking the official text.

## Security considerations

Push-payment fraud (impersonation, invoice redirection, account takeover) targets the moment before money moves: payee-name checks, warnings, cooling-off periods for new payees, and step-up authentication for changes to payout accounts are the main controls. Alias directories can be abused to enumerate names from phone numbers; rate-limit lookups and show only what the rules require. QR codes can be swapped on printed material; prefer dynamic per-order codes and show the merchant name from a verified source. Payout and refund endpoints need the same protections as checkout ([payment integration](payment-integration.md#security-considerations)).

## Performance considerations

Instant rails expect answers within seconds, and payee-name checks add a synchronous call before authorization; set timeouts and a clear fallback (for example, let the user retry or proceed only with an explicit warning, never silently). Batch rails such as ACH settle in sessions, so design user expectations and reconciliation around cut-off times. Per-market adapters should cache static configuration, not alias lookups or name-check results.

## Testing requirements

- Unit tests for identifier validation, alias normalization, payee-name matching, QR parsing, limits, and tax rounding, as in the example.
- Provider sandbox tests for each local method: success, rejection, limit exceeded, timeout, late or duplicate incoming transfers, and refunds.
- For payouts: tests that a no-match result shows a warning and requires an explicit decision, and that the evidence is stored.
- For Panama invoicing: an end-to-end test in the PAC's test environment that an invoice is authorized, receives a CUFE, and is linked to its payment.
- A review test or reminder that fails when a market sheet is older than its review date.

## AI agent instructions

Treat every regional rule on this page as dated and possibly changed: before relying on one, say when it was checked and recommend confirming it with the official source. Do not present bills or draft rules as law. Do not give legal, tax, or licensing conclusions; flag them for a qualified adviser. When generating payout or transfer code, include identifier validation, payee confirmation with stored evidence, idempotency, and reconciliation. Never send real transfers or create provider accounts on the user's behalf.

## Verification checklist

- [ ] Dated market sheet with methods, rails, limits, refunds, tax, data protection, AML, and pending changes, reviewed by a local adviser.
- [ ] Panama: USD pricing and booking; no USD-PAB conversion; ITBMS shown and computed with the required rounding.
- [ ] Identifiers validated at entry (IBAN, CLABE, E.164 aliases).
- [ ] Payee-name check with match, close match, and no match handling and stored evidence before sending money.
- [ ] Incoming transfers matched by reference, QR, or virtual account; exceptions handled.
- [ ] Dynamic QR codes from server data; CRC verified when reading.
- [ ] Limits and cut-offs in configuration; fraud monitoring per rail rules.
- [ ] Refund path documented and tested for each method.
- [ ] Electronic invoices authorized before delivery and linked to payments where required.
- [ ] Data-protection and AML duties confirmed; licensing checked before holding funds or paying out.

## References

Panama:

- [World Bank FSAP technical note on payments in Panama](https://www.superbancos.gob.pa/documentos/evaluaciones_fmi/NT-SPN-Pagos-Panama-Payments-TN.pdf) (November 2023, in Spanish, published by the SBP)
- [Telered: instant bank-to-bank transfers (ACH Xpress)](https://www.telered.com.pa/transferencias-instantaneas-de-banco-a-banco-llegan-al-sistema-bancario-nacional/) (September 2022); [Telemetro: ACH Xpress limit raised to $5,000](https://www.telemetro.com/nacionales/5000-es-el-nuevo-limite-ach-xpress-transacciones-inmediatas-18-bancos-n6004768) (September 2024); [La Prensa: Xpress transfers by mobile number](https://www.prensa.com/economia/activan-transferencias-bancarias-instantaneas-a-traves-del-numero-de-telefono-movil/) (2025)
- [La Estrella de Panamá: Yappy in Banistmo's app](https://www.laestrella.com.pa/economia/asi-funcionara-la-integracion-de-yappy-en-la-banca-movil-de-banistmo-DO26288649) (October 2026) and [Caja de Ahorros joins Kuara](https://www.laestrella.com.pa/economia/pagos-interbancarios-al-instante-caja-de-ahorros-se-integra-a-kuara-MK16946486) (October 2025)
- [SBP draft rule on verification of electronic funds transfers](https://www.superbancos.gob.pa/documentos/leyes_y_regulaciones/proyectos_normativos/ProyectoAcuerdo-VerificaciónTransferenciasElectrónicasFondos-Consulta.pdf) (consultation, 2026)
- [Diálogo Ciudadano: fintech bill 487 analysis](https://dialogociudadano.com/analisis/panama-anteproyecto-314-vasp-fintech-marco-integral-2026/) (updated May 2026) and [Velo Legal: fintech market overview 2026](https://velo-legal.com/blog/panorama-2026-del-mercado-fintech-en-panama/) (February 2026)
- [DLA Piper: data protection in Panama](https://www.dlapiperdataprotection.com/index.html?t=law&c=PA) (Law 81 of 2019 and Executive Decree 285 of 2021)
- [EDICOM: electronic invoicing in Panama](https://edicomgroup.com/es/blog/estado-factura-electronica-panama) (updated October 2025); [La Estrella: digital platforms and 7 % ITBMS](https://www.laestrella.com.pa/economia/panama-plataformas-digitales-deberan-emitir-factura-electronica-y-cobrar-7-de-itbms-BE25031819); [Telemetro: bill 30-26 on ITBMS for digital platforms](https://www.telemetro.com/nacionales/itbms-plataformas-digitales-quien-pagaria-el-7-panama-n6089045) (August 2026)

Other markets:

- [ECB: Instant Payments Regulation deadlines](https://www.ecb.europa.eu/paym/retail/instant_payments/html/instant_payments_regulation.ar.html)
- [UK Payment Systems Regulator: APP scam reimbursement starts](https://www.psr.org.uk/news-and-updates/latest-news/news/groundbreaking-new-protections-for-victims-of-app-scams-start-today/) (October 2024)
- [Nacha: risk management rules now in effect](https://www.nacha.org/news/new-nacha-risk-management-rules-now-effect) (March 2026)
- [Agência Brasil: Banco Central launches Pix Automático](https://agenciabrasil.ebc.com.br/economia/noticia/2025-06/banco-central-anuncia-o-pix-automatico) (June 2025)
- [Banco de la República: Bre-B continues to advance](https://www.banrep.gov.co/noticias/bre-b-continua-avanzando) (September 2025)
- [Wikipedia: CLABE](https://en.wikipedia.org/wiki/CLABE) (structure and control digit; checked 2026-12-07)

## Last reviewed

2026-12-07. Sources checked on that date. This page has a three-month review cycle because several items are pending: review again when Panama's fintech bill 487, the SBP payee-verification rule, or the digital-platform ITBMS bill is adopted, when PSD3 and the PSR are published, and before any launch in a listed market.
