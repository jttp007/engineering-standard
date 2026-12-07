---
id: security.payment-card-security
status: draft
owner: Application Security Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Payment card security

## Objective

Accept card payments without becoming the weak point that leaks card data: keep card data out of our systems where possible, protect the payment page that customers type it into, authenticate customers where rules require it, and stay inside the smallest PCI DSS scope that the business allows.

## Scope

Covers the Payment Card Industry Data Security Standard (PCI DSS) as it applies to software teams: scope reduction, the self-assessment questionnaires for e-commerce, payment-page script security, card data handling, tokenization, strong customer authentication and 3-D Secure, and card-testing fraud. The payment lifecycle, webhooks, and reconciliation are in [payment integration](../04-backend/payment-integration.md). This page does not replace a qualified security assessor (QSA), the acquirer's instructions, or the PCI SSC documents; the acquirer or payment brand decides which validation applies to you.

## Current context (checked 2026-12-07)

- **PCI DSS v4.0.1 is the current standard.** It was published in June 2024 and replaced v4.0 on 2024-12-31; its future-dated requirements, including payment-page script controls (6.4.3) and change and tamper detection (11.6.1), became mandatory on 2025-03-31. In June and July 2026 the PCI SSC ran a request for comments on v4.0.1 to start the next version; no successor has been published yet.
- **SAQ A changed in January 2025.** For merchants that fully outsource card data handling, requirements 6.4.3 and 11.6.1 (and the related targeted risk analysis, 12.3.1) were removed from SAQ A and replaced by an eligibility criterion: the merchant has confirmed that its site is not susceptible to attacks from scripts that could affect its e-commerce systems. PCI SSC FAQ 1588 says a merchant whose page embeds the provider's payment form (for example in an iframe) can meet it either by applying techniques like those in 6.4.3 and 11.6.1, or by getting confirmation from its PCI DSS compliant provider that the embedded form includes script-attack protection when implemented as instructed. The PCI SSC stresses that the change alters reporting, not the underlying risk.
- **Tokenization is becoming the default.** Mastercard aims for 100 % tokenized e-commerce in Europe by 2030 and the end of manual card entry there, with payment passkeys replacing passwords and one-time codes for authentication.
- **EU strong customer authentication stays and is being revised.** PSD2 and its regulatory technical standards require strong customer authentication for most customer-initiated electronic payments in the EEA. The PSR (see [payment integration](../04-backend/payment-integration.md#current-context-checked-2026-12-07)) keeps two factors from different categories and adds rules on, for example, using two biometric factors.

## Engineering principles

- **The best card data is card data you never see.** Every system that stores, processes, or transmits card data, or can affect its security, is in PCI DSS scope. Design so that the provider's systems, not yours, touch the card number.
- **The payment page is part of the payment system.** Whoever can change the scripts on the page where customers enter card details can steal those details, even when the form itself is the provider's.
- **Some data may never be kept.** The security code, full track data, and PIN must not be stored after authorization, encrypted or not.
- **Scope is a design decision.** Choosing hosted fields over a direct API, or segmenting the network, changes the number of controls you must operate and prove.

## Requirements

1. **Integration choice and SAQ.** The team records how card data is collected and which validation applies, confirmed with the acquirer: a redirect to, or iframe from, a PCI DSS compliant provider (typically SAQ A); a page that sends card data to the provider through its own scripts or direct post (typically SAQ A-EP); or receiving card data on our servers (SAQ D or a full assessment). Moving to a wider scope needs a security review and an approved decision.
2. **No card data where it does not belong.** Card numbers (PANs) never appear in logs, analytics, error trackers, support tools, URLs, test fixtures from production, or AI prompts. Log pipelines redact card-number patterns as a safety net (the example's redaction masks Luhn-valid runs), and alerts fire when one is found.
3. **Sensitive authentication data.** Security codes (CVC, CVV), full track or chip data, and PINs are never stored after authorization, in any form, and are not written to logs or queues even briefly.
4. **Display and storage.** Interfaces show at most the last four digits unless a documented business need allows more (PCI DSS allows up to the BIN and last four). Where we must hold a PAN, it is rendered unreadable (strong encryption with managed keys, keyed hashing, or truncation) and its systems are fully in scope.
5. **Tokens instead of PANs.** Saved cards and recurring charges use the provider's tokens or network tokens. Tokens are treated as sensitive (they can charge the customer through our account) and are scoped to our merchant account.
6. **Payment-page integrity.** For every page that hosts or links to the payment form: an inventory of every script with its purpose and approval; integrity assured (Subresource Integrity, a strict Content Security Policy with `frame-src` and `script-src` allowlists, or an equivalent); and detection of unauthorized changes to scripts and security-relevant HTTP headers as the browser receives them, at least weekly or more often per a risk analysis. Where we rely on the provider's protections for SAQ A, we keep the provider's written confirmation and follow its implementation instructions exactly.
7. **Strong customer authentication.** Card payments use 3-D Secure (EMV 3DS) or the provider's equivalent where required (for example in the EEA and the UK) or where risk rules call for it. Exemptions (low value, transaction risk analysis, merchant-initiated and recurring payments) are requested through the provider, not assumed, and their use is monitored.
8. **Card-testing defence.** Checkout and payment-method endpoints have rate limits per IP, account, and card fingerprint, bot detection, and alerts on bursts of small or declined authorizations; the provider's fraud tools are enabled and tuned.
9. **Provider management.** Each payment provider's PCI DSS attestation of compliance (AOC) is collected yearly, and the responsibilities split between us and the provider are written down (PCI DSS 12.8 and 12.9).
10. **Access and change control.** Access to payment configuration, provider dashboards, and API keys uses single sign-on or phishing-resistant MFA, least privilege, and quarterly review. Changes to the payment page, its scripts, and its headers go through review and are monitored in production.
11. **Annual validation.** The SAQ or report on compliance is completed every year with evidence from the controls above, and quarterly external vulnerability scans by an approved scanning vendor are run when the SAQ requires them.

## Recommended practices

- Prefer a redirect or hosted payment page over embedded fields when design allows; it keeps the payment form off your page entirely.
- Serve checkout pages from a minimal template with no third-party tags (analytics, chat, A/B testing) and a strict CSP; load the provider's script from its official domain only.
- Use a CSP `report-to` endpoint and a script-monitoring service (or synthetic browser checks) to detect new or changed scripts on payment pages.
- Collect wallets (Apple Pay, Google Pay), network tokens, and passkey-based authentication where the provider supports them; they reduce fraud and manual card entry.
- Keep a sandbox-only test-card list (the provider's published numbers) and block those numbers in production.
- Run a tabletop exercise for a payment-page skimming incident: how to detect it, take the page down, and notify the acquirer.

## Implementation examples

The tested [payments example](../examples/payments/README.md) masks card numbers in free text, so a mistaken log line does not store a PAN:

```python
_CANDIDATE = re.compile(r"(?<!\d)(?:\d[ -]?){11,18}\d(?!\d)")

def redact(text: str) -> str:
    def replace(match: re.Match[str]) -> str:
        digits = _SEPARATORS.sub("", match.group())
        return mask(digits) if luhn_valid(digits) else match.group()
    return _CANDIDATE.sub(replace, text)
```

A checkout page that embeds a provider's fields restricts where scripts and frames may come from (adapt the host names to your provider's documentation; the [frontend security](../03-frontend/frontend-security.md) standard covers CSP in general):

```text
Content-Security-Policy: default-src 'self'; script-src 'self' js.provider.example;
  frame-src js.provider.example; connect-src 'self' api.provider.example;
  object-src 'none'; base-uri 'none'; form-action 'self'; report-to csp
```

| Check in the example | Result on 2026-12-07 |
| --- | --- |
| Luhn check | Published test numbers (Visa, Mastercard, American Express) pass; a changed check digit, wrong length, or letters fail. |
| Masking | `4242 4242 4242 4242` becomes `****4242`; showing the first six digits is caught by a test. |
| Redaction | Card numbers in a log line are masked; a 12-digit order number, a phone number, and a Luhn-invalid 16-digit reference are not; a Luhn-valid tail of a longer digit run is not masked. |

## Anti-patterns

- "We use Stripe (or another provider), so PCI does not apply to us." The payment page and its scripts are still yours.
- Loading analytics, tag managers, or chat widgets on checkout pages.
- Storing the security code "temporarily" to retry a payment.
- Logging full provider request and response bodies, or the raw form post, during debugging.
- Copying production card data into test or staging environments.
- Building your own card form that posts to the provider "to match the design", silently moving from SAQ A to SAQ A-EP.
- Asking customers for card details by email, chat, or phone into tools that are not in scope.

## Security considerations

Payment-page skimming (Magecart-style attacks) injects a script through a compromised third-party tag, dependency, CDN, or content-management account and copies card details as customers type them; protections are script inventories, integrity controls, CSP, change detection, and few scripts. Card testing uses your checkout to validate stolen cards and leaves you with fees and disputes. Stolen provider API keys or dashboard access allow refunds to attacker cards and payout changes; protect them with restricted keys, MFA, and alerts on payout and bank-account changes. Breaches involving card data have contractual reporting duties to the acquirer and card brands; include them in the [incident response](../12-reliability-and-sre/incident-management.md) plan and the [threat model](threat-modeling.md).

## Performance considerations

3-D Secure adds a round trip and sometimes a challenge; frictionless flows (sending complete device and transaction data) and exemptions keep most payments fast. Provider scripts and iframes add page weight to checkout; load them only on payment pages and measure their effect on the checkout's Core Web Vitals. Redaction in log pipelines adds CPU per line; apply it at the collector for payment services rather than everywhere.

## Testing requirements

- Tests that card numbers and security codes do not reach logs, error reports, or analytics (for example by sending a test card through checkout in staging and searching every sink).
- Automated checks that the checkout page's scripts and CSP match the approved inventory, run on every deployment and on a schedule in production.
- Provider sandbox tests for 3-D Secure frictionless, challenge, and failure paths, and for exemption handling.
- Rate-limit tests on checkout and payment-method endpoints.
- Annual review that the integration still matches the SAQ type recorded.

## AI agent instructions

Never handle, generate, or ask for real card numbers, security codes, or provider live keys; use the provider's published test cards and test keys. Do not add third-party scripts to payment pages. Do not change how card data is collected (for example replacing hosted fields with a custom form) without stating that it changes PCI DSS scope and getting the owner's approval. When writing logging code near payments, add redaction and tests. Present PCI DSS interpretations as guidance to confirm with the acquirer or a QSA, not as final compliance answers.

## Verification checklist

- [ ] Integration style and SAQ type recorded and confirmed with the acquirer.
- [ ] No PANs or security codes in logs, analytics, support tools, tests, or prompts; redaction and alerts in place.
- [ ] Interfaces show at most the last four digits; stored PANs (if any) unreadable and in scope.
- [ ] Saved cards use provider or network tokens.
- [ ] Payment pages: script inventory, integrity controls, strict CSP, change and tamper detection; provider confirmation kept for SAQ A.
- [ ] 3-D Secure where required; exemptions requested through the provider and monitored.
- [ ] Card-testing defences on checkout endpoints.
- [ ] Provider AOCs collected yearly; responsibility matrix written.
- [ ] MFA and least privilege for payment configuration and keys; changes reviewed.
- [ ] Annual SAQ and required scans completed.

## References

- [PCI SSC: just published, PCI DSS v4.0.1](https://blog.pcisecuritystandards.org/just-published-pci-dss-v4-0-1) (June 2024)
- [PCI SSC: important updates for merchants validating to SAQ A](https://blog.pcisecuritystandards.org/important-updates-announced-for-merchants-validating-to-self-assessment-questionnaire-a) (January 2025) and [FAQ clarifies new SAQ A eligibility criteria](https://blog.pcisecuritystandards.org/faq-clarifies-new-saq-a-eligibility-criteria-for-e-commerce-merchants) (February 2025, FAQ 1588)
- [PCI SSC: request for comments on PCI DSS v4.0.1](https://blog.pcisecuritystandards.org/request-for-comments-pci-data-security-standard-pci-dss-v4.0.1) (June 2026)
- [Mastercard: 100 % e-commerce tokenization in Europe by 2030](https://newsroom.mastercard.com/news/press/2024/june/mastercard-reimagines-online-checkout-commits-to-reaching-100-e-commerce-tokenization-by-2030-in-europe/) (June 2024) and [checkout transformation update](https://www.mastercard.com/gb/en/news-and-trends/press/2026/june/mastercard-checkout-transformation-europe.html) (June 2026)
- [Commission Delegated Regulation (EU) 2018/389](https://eur-lex.europa.eu/eli/reg_del/2018/389/oj) (PSD2 strong customer authentication standards)
- [W3C Content Security Policy Level 3](https://www.w3.org/TR/CSP3/) and [Subresource Integrity](https://www.w3.org/TR/SRI/)

## Last reviewed

2026-12-07. Sources checked on that date. Review again when the PCI SSC publishes the next PCI DSS version or new SAQs, when the PSR applies, and whenever the payment provider or checkout integration changes.
