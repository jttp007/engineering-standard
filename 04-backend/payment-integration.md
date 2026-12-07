---
id: backend.payment-integration
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Payment integration

## Objective

Take payments through a provider so that every customer is charged exactly what they agreed to, exactly once; every refund and dispute is traceable to its payment; and the organization's records agree with the provider's and the bank's, to the minor unit, every day.

## Scope

Covers integrating with a payment service provider (card acquirer, payment gateway, or wallet and bank-transfer provider): choosing the integration style, the payment lifecycle, idempotent requests, webhooks, refunds and disputes, reconciliation, sandbox testing, and going live. How amounts are represented and booked is in [money and ledgers](money-and-ledgers.md). Card data, PCI DSS scope, and strong customer authentication are in [payment card security](../06-security/payment-card-security.md). General rules for idempotency keys and webhooks are in [API design](api-design.md); this page adds what payments need on top. Regional payment methods and regulation (Panama and other markets) are planned for the next Phase 8 batch (see [PROGRESS.md](../PROGRESS.md#planned-scope)). This is engineering guidance, not legal or tax advice.

## Current context (checked 2026-12-07)

- **Providers send webhooks at least once and in any order.** Stripe, for example, retries live-mode deliveries for up to three days, allows manual resends for up to 30 days, does not guarantee event order, and records event times in whole seconds, so it tells integrations to de-duplicate by event ID and not to order by timestamp. It signs each delivery with a timestamped HMAC-SHA256 header, checks freshness with a default tolerance of five minutes, and during a secret rotation sends one signature per active secret for up to seven days.
- **Idempotency keys are standardizing.** The IETF `Idempotency-Key` header is an active HTTP API working-group draft (draft-ietf-httpapi-idempotency-key-header-09, November 2026): 400 for a missing key, 409 while the first request is still running, 422 for a key reused with a different payload, and a published expiry policy. Stripe keys are up to 255 characters and may be pruned after 24 hours, after which a reused key creates a new request.
- **EU payment rules are being replaced.** The third Payment Services Directive (PSD3) and the Payment Services Regulation (PSR) were agreed in 2025, and their final texts were published by the Council in April 2026. As of November 2026 they were awaiting the European Parliament's final vote and are not yet in the Official Journal; most provisions apply 21 months after entry into force. They extend payee-name verification to all credit transfers, add refund rights for some impersonation fraud, and tighten fraud monitoring and open-banking consent dashboards. Euro credit transfers already require verification of payee under the Instant Payments Regulation (EU) 2024/886 since 9 October 2025.
- **Card checkouts are moving to tokens.** Mastercard's stated goal is 100 % tokenized e-commerce in Europe by 2030 and the phasing out of manual card entry; in June 2026 it reported about three in five of its European e-commerce transactions as tokenized.

## Engineering principles

- **The provider is the system of record for what happened to the money; your ledger is the system of record for what you owe and are owed.** Reconcile the two; never assume either is right.
- **Every money-moving call can have an unknown outcome.** A timeout does not mean the charge failed. Design for "maybe happened": idempotency keys on the way out, state queries and webhooks on the way back.
- **Events are facts that arrive late, twice, or out of order.** Apply them so that a duplicate has no effect and a late one never moves a payment backwards.
- **Keep card data out.** The cheapest card data to protect is the card data you never receive. Use the provider's hosted page or embedded fields and store only tokens.
- **Exactly is the only tolerance.** A one-cent difference in reconciliation is a defect to explain, not rounding noise.

## Requirements

1. **Integration style.** Collect card and bank details with the provider's hosted checkout, redirect, or embedded fields (iframes or the provider's SDK), so raw card numbers never reach your servers. A direct API integration that handles card numbers needs a recorded decision and the full PCI DSS scope in [payment card security](../06-security/payment-card-security.md).
2. **Server-side amounts.** The server computes the amount and currency from its own order data; the client never sends a price that the server charges unchecked. Amounts are integers in minor units with an ISO 4217 code ([money and ledgers](money-and-ledgers.md)).
3. **A payment record before the provider call.** Create your own payment record (with an internal ID, the order, amount, currency, and status `created`) before calling the provider, and pass your ID to the provider as metadata or a reference, so every provider object can be traced back.
4. **Idempotency on every money-moving request.** Send an idempotency key derived from your payment or refund record (not a random key per attempt) on create, capture, cancel, and refund calls, and reuse it on every retry of the same operation. Retry only on network errors, timeouts, 409, 429, and 5xx, with backoff and a total deadline ([timeouts and retries](../09-networking/timeouts-retries-and-load-balancing.md)).
5. **Explicit lifecycle.** Model the payment as a state machine with named states (for example created, requires action, authorized, captured, canceled, failed) and allowed transitions. Refunds and disputes are child records of a captured payment. Capture never exceeds the authorization; the sum of refunds never exceeds the captured amount.
6. **Webhooks.** Verify the signature on the raw request body with a constant-time comparison and a positive freshness window; accept every active secret during rotation; reject anything else with a 400 and no detail. Persist the event ID (read from the verified body, not from an unsigned header) with a unique constraint before acknowledging, acknowledge with a 2xx quickly, and process asynchronously. A duplicate event ID has no second effect. Unknown event types are acknowledged and logged, not failed.
7. **Out-of-order safety.** Applying an event never moves a payment to an earlier state. Conflicting final states (captured and failed) stop processing for that payment and alert a person. When an event's data may be stale, fetch the current object from the provider before acting.
8. **Fulfilment on confirmed payment.** Ship goods, grant access, or credit balances only after the payment is confirmed by a verified webhook or a server-side status query, never on the browser's redirect back to your site.
9. **Refunds and disputes.** A refund has its own record and idempotency key, references the payment, and is bounded by what remains refundable. Disputes (chargebacks) are tracked with their deadlines, evidence, and outcome, and their amounts and fees are booked in the ledger.
10. **Reconciliation.** At least daily, match every provider transaction in the settlement report to your records by provider reference, compare amounts and currencies exactly, and check that the payout equals gross minus fees and the bank received it. Every difference gets an owner and a resolution; unexplained differences block closing the period.
11. **Sandbox and go-live.** Every flow, including declines, challenges, refunds, disputes, and webhook retries, is tested in the provider's sandbox with its published test cards. Live keys exist only in production secret storage ([secrets management](../06-security/secrets-management.md)); test and live webhook secrets differ.
12. **Observability.** Log payment IDs, provider references, states, amounts, and decline codes, never card numbers, security codes, or full bank details. Alert on webhook signature failures, processing lag, rising decline or failure rates, and reconciliation differences ([observability](observability.md)).

## Recommended practices

- Wrap the provider behind a small internal interface (create, confirm, capture, cancel, refund, fetch) so business code does not depend on one provider's object model, but do not hide the provider's states: map them explicitly and test the mapping.
- Verify webhooks with the provider's official library where one exists. The example implements the documented steps by hand only so that each rule can be tested.
- Use the provider's own hosted checkout first; move to embedded fields when design needs require it, and to a direct API only with a strong reason.
- Prefer authorize-then-capture for goods shipped later, and capture before the authorization expires (often seven days for cards, but it varies by network and method; check the provider).
- Store the provider's event payload for audit, but drive state from your own transitions and current provider objects.
- Keep the event inbox (processed event IDs) at least as long as the provider can redeliver, including manual resends (30 days for Stripe).
- Run reconciliation as code with a report people can read, and alert on new differences rather than reviewing the whole report daily.
- Expose payment status to the customer in plain terms (pending, paid, failed, refunded) and send receipts from your system, with your order reference.
- When adding a provider or method, write down its settlement timing, currencies, refund limits, dispute process, and fees before building.

## Implementation examples

The tested [payments example](../examples/payments/README.md) shows the rules on this page in code. Applying provider events never moves a payment backwards, and two different final states need a person:

```python
def apply_event(self, status: Status, amount: Money | None = None) -> bool:
    if status is self.status:
        return False  # duplicate delivery
    if self.status in TERMINAL:
        if status in TERMINAL:
            raise InvalidTransition(f"{self.payment_id} is {self.status}; provider reports {status}")
        return False  # an earlier step arriving late
    if _RANK[status] < _RANK[self.status]:
        return False
    ...
```

Webhook verification uses the raw body, every active secret, a constant-time comparison, and a freshness window that cannot be zero:

```python
timestamp, signatures = _parse(header)  # t=..., one or more v1=...; v0 and debug entries ignored
signed = f"{timestamp}.".encode() + payload  # raw bytes, never re-serialized JSON
expected = [hmac.new(s, signed, hashlib.sha256).hexdigest().encode() for s in secrets]
if not any(hmac.compare_digest(e, s) for e in expected for s in signatures):
    raise SignatureError("no valid signature")
if abs(now - timestamp) > tolerance:
    raise SignatureError("signature timestamp outside the tolerance window")
```

| Check in the example | Result on 2026-12-07 |
| --- | --- |
| Refunds after a partial capture | A refund of 60.01 after capturing 60.00 is refused; the same refund ID with a different amount is a conflict. |
| Late and duplicate events | An authorization or challenge event after capture is ignored; a capture event without a prior authorization records both. |
| Idempotency keys | Same key and request replays the stored result; a changed amount under the same key gets 422; a retry while running gets 409. |
| Webhooks | Re-serialized JSON fails verification; deliveries 301 seconds old or ahead fail; a correct MAC labelled `v0` is not accepted. |
| Reconciliation | A one-cent difference, a currency difference, a duplicate line, and missing items on either side are all reported. |

## Anti-patterns

- Marking an order paid when the customer lands on the success URL.
- A new random idempotency key on each retry, which makes every retry a new charge.
- Treating a timeout as a failure and charging again, or as a success and shipping.
- Parsing the webhook body as JSON, re-serializing it, and verifying the signature over that.
- Returning 500 for unknown event types, so the provider retries them for days.
- Updating a payment's status from whatever event arrived last.
- Floating-point amounts, or amounts sent from the browser and charged as received.
- Refund logic that checks each refund against the original amount instead of what remains refundable.
- Reconciling totals only, so an over-charge and an under-charge cancel out.
- Logging the provider's full request or response objects, which can contain personal data and payment details.

## Security considerations

Payment endpoints attract fraud: card testing (many small authorizations), refund abuse, and forged webhooks. Rate-limit and add bot protection to checkout and payment-method endpoints, require authentication for refunds and payment-method changes, and keep refunds to the original payment method unless policy and a second approval allow otherwise. Webhook endpoints need signature verification, which is what proves authenticity; IP allowlists from the provider's published list are an extra layer. Exempt webhook routes from CSRF checks only because the signature replaces them. Provider API keys are high-value secrets: use restricted keys with only the permissions each service needs. Card data and authentication rules are in [payment card security](../06-security/payment-card-security.md); record the provider as a dependency in the [threat model](../06-security/threat-modeling.md).

## Performance considerations

Provider calls are slow and variable compared with your own database. Keep them out of request paths that do not need them, set explicit timeouts, and avoid holding database transactions open across a provider call (write your record, commit, call, then record the result). Acknowledge webhooks quickly and process them from a queue ([background processing](background-processing.md)) so bursts (for example monthly subscription renewals) do not time out the provider's deliveries. Reconciliation over large reports should stream and compare by key rather than load everything into memory.

## Testing requirements

- Unit tests for the state machine, amount limits, idempotency outcomes, webhook verification, and reconciliation, including the failure cases in the example.
- Integration tests in the provider's sandbox for success, decline, challenge (3-D Secure), timeout and retry, partial capture, full and partial refunds, disputes, and webhook redelivery.
- A test that a retried create with the same key produces one provider object, and that the browser redirect alone does not fulfil an order.
- Contract tests or recorded fixtures for every provider event type you handle, refreshed when you change the provider API version.
- Reconciliation tested with a report containing each kind of difference, and run against real sandbox settlement data before going live.

## AI agent instructions

Never put live provider keys, card numbers, or bank details in code, tests, logs, or prompts; use the provider's test keys and published test cards. Do not mark an order as paid from a client redirect. When generating webhook handlers, verify the signature on the raw body, de-duplicate by event ID, and acknowledge before slow work. When changing payment code, state how retries, duplicate events, and out-of-order events are handled, and run the payment tests. Do not issue refunds, captures, or payouts against a live account without the owner's explicit approval.

## Verification checklist

- [ ] Hosted checkout or embedded fields; no raw card numbers reach our servers (or a recorded decision and full PCI DSS scope).
- [ ] Amounts computed server-side in minor units with a currency code.
- [ ] Payment record created before the provider call; provider objects carry our reference.
- [ ] Idempotency keys derived from our records on every money-moving call and reused on retry.
- [ ] State machine with allowed transitions; capture within authorization; refunds within the refundable amount.
- [ ] Webhooks: raw-body signature check, positive tolerance, rotation support, unique event IDs, fast 2xx, asynchronous processing.
- [ ] Fulfilment only on a verified webhook or server-side status check.
- [ ] Daily reconciliation by reference with exact amounts; payout equals gross minus fees; differences owned.
- [ ] Sandbox tests for declines, challenges, refunds, disputes, and redelivery; live keys only in production secret storage.
- [ ] No card numbers, security codes, or full bank details in logs; alerts on signature failures and reconciliation differences.

## References

- [Stripe: receive events in your webhook endpoint](https://docs.stripe.com/webhooks) (signatures, retries, ordering, duplicates, secret rotation; checked 2026-12-07)
- [Stripe API: idempotent requests](https://docs.stripe.com/api/idempotent_requests) (checked 2026-12-07)
- [IETF draft-ietf-httpapi-idempotency-key-header-09: The Idempotency-Key HTTP Header Field](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/09/) (November 2026, work in progress)
- [Matheson: PSD3 and PSR final compromise texts published](https://www.matheson.com/insights/psd3-and-psr-published-whats-changing-for-eu-payment-services/) and [Addleshaw Goddard: PSD3, a new era of EU payment services regulation](https://www.addleshawgoddard.com/en/insights/insights-briefings/2026/financial-regulation/financial-regulation-in-the-know-payments-september-2026/psd3-new-era-eu-payment-services-regulation/) (September 2026)
- [Fintech Passport: PSD3 and PSR tracker](https://fintechpassport.eu/psd3-and-payment-services-regulation-tracker/) (status as of 2026-11-10; confirm against EUR-Lex once published)
- [Mastercard: checkout transformation in Europe](https://www.mastercard.com/gb/en/news-and-trends/press/2026/june/mastercard-checkout-transformation-europe.html) (June 2026)
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (idempotent methods, status codes)

## Last reviewed

2026-12-07. Sources checked on that date. Review again when PSD3 and the PSR are published in the Official Journal, when the Idempotency-Key draft becomes an RFC, and whenever the payment provider or its API version changes.
