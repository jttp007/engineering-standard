---
id: security.privacy-and-personal-data
status: draft
owner: Security and Privacy Engineering
last_reviewed: 2026-12-10
next_review: 2027-06-10
---
# Privacy and personal data

## Objective

Collect, use, keep and share personal data only as far as a stated purpose and legal basis allow, and build systems that can prove it: an inventory of what is held and why, minimal collection, recorded consent where consent is the basis, retention that ends, working access, correction, deletion and portability requests, controlled transfers to processors and other countries, and a tested breach response. Privacy law sets obligations; this standard turns the common ones into engineering requirements.

## Scope

Covers personal data in applications, analytics, logs, backups, test environments and third-party services: data inventory and classification, purpose and legal basis, data minimization, privacy by design and by default, consent and its records, cookies and tracking, retention and deletion (including conflicts with legal retention), data subject requests, pseudonymization and anonymization, processors and international transfers, breach handling, and privacy in logs, telemetry, AI prompts and test data. Card data is in [payment card security](payment-card-security.md); encryption and key handling in [secrets management](secrets-management.md); access control in [authorization](authorization.md); backup retention in [backup, recovery and retention](../05-databases/backup-recovery-and-retention.md); breach coordination in [incident management](../12-reliability-and-sre/incident-management.md).

This page is engineering guidance, not legal advice. Which laws apply, the legal basis for each processing activity, notice wording and deadlines are decisions for the organization's privacy or legal owner.

## Current context (checked 2026-12-10)

- **European Union.** The General Data Protection Regulation (Regulation (EU) 2016/679) requires data protection by design and by default (Article 25), records of processing activities (Article 30), security of processing (Article 32), notification of a personal data breach to the supervisory authority without undue delay and, where feasible, within 72 hours of becoming aware of it (Article 33), and impact assessments for high-risk processing (Article 35). The European Data Protection Board's guidance treats data protection by design as an obligation for all controllers regardless of size.
- **Panama.** Law 81 of 26 March 2019 on personal data protection became enforceable on 29 March 2021 and is regulated by Executive Decree 285 of 28 May 2021. It applies to databases in Panama and to entities domiciled there, requires informed consent for processing, grants access, rectification, cancellation and opposition (ARCO) rights and portability, regulates international transfers, and is enforced by the National Authority for Transparency and Access to Information (ANTAI), which publishes guidance for the private sector. Check the decree's current text and ANTAI guidance for deadlines and sanctions before relying on them.
- Other regimes (for example the California Consumer Privacy Act as amended, Brazil's LGPD, and sector rules for health and finance) differ in scope, legal bases and deadlines. Design for the common controls below and record which regimes apply to each processing activity.

## Engineering principles

- **Collect less.** Data never collected cannot leak, be subpoenaed or need deleting.
- **Every field has a purpose and an end date.** Personal data without a recorded purpose, legal basis, owner and retention period is a defect.
- **Defaults protect people.** Optional processing is off until a person turns it on.
- **Requests are features.** Access, correction, export and deletion are product capabilities with tests, not manual database work.
- **Pseudonymized data is still personal data.** Only data that cannot reasonably be linked back to a person is anonymous.

## Requirements

### Inventory and purpose

1. Maintain a data inventory (record of processing) listing, for each processing activity: the personal data categories, the people concerned, purpose, legal basis, systems and locations where it is stored, processors and recipients, international transfers, retention period and owner. Update it in the same change that adds a field, a store or a vendor.
2. Classify fields, at least as personal, sensitive (health, biometric, government identifiers, financial account, precise location, children's data, and other special categories under applicable law) or not personal, and apply stricter access, encryption and retention to sensitive data.
3. Each new collection of personal data MUST name its purpose and legal basis before it ships. Do not reuse data for an unrelated purpose (marketing, model training, profiling) without a new basis and, where required, a new notice or consent.

### Minimization and privacy by design and by default

4. Collect only the fields the purpose needs; prefer coarser data (birth year instead of date of birth, city instead of coordinates) when it is enough. Do not collect government identifiers unless law or the service requires them.
5. Optional processing (marketing email, non-essential cookies and analytics, public profiles, data sharing) MUST be off by default and enabled only by the person's affirmative action.
6. Run a privacy impact assessment before high-risk processing: large-scale sensitive data, systematic monitoring, automated decisions with legal or similar effects, or new technology applied to personal data.

### Consent and transparency

7. Where consent is the legal basis, it MUST be a specific, informed, unambiguous affirmative action: no pre-ticked boxes, no consent bundled into terms of service for unrelated purposes, and withdrawal as easy as giving it. Record each consent and withdrawal with the person's identifier, the purpose, the exact version of the notice or wording shown, the time (UTC) and the method, and keep the record for as long as the processing it supports plus the period needed to prove it.
8. Non-essential cookies, local storage and tracking scripts MUST NOT load before consent where the applicable law requires consent; the consent choice must actually block them, and rejecting must be as easy as accepting.
9. Publish a privacy notice that matches the inventory: what is collected, why, legal basis, recipients and processors, international transfers, retention, rights and how to exercise them, and a contact. When processing changes materially, update the notice and, where consent is the basis, ask again.

### Retention and deletion

10. Every store of personal data MUST have a retention period and an automated mechanism that deletes or anonymizes data when it ends, including derived copies: search indexes, caches, analytics exports, data warehouses, object storage, logs and backups (backups may expire on their own schedule if restored data is re-deleted before use).
11. When a person's deletion request conflicts with a legal duty to keep records (tax, accounting, anti-money-laundering, dispute evidence), delete or anonymize everything not covered by that duty, restrict what is kept to the required records, separate it from active use, and delete it when the legal period ends. Record which duty justified keeping what.

### Data subject requests

12. Provide authenticated, auditable ways for people to access, correct, export (in a structured, machine-readable format) and delete their data, and to object to or withdraw from processing. Verify the requester's identity in proportion to the data's sensitivity, without collecting more data than the request needs. Track each request to completion within the applicable deadline.
13. Deletion and export MUST cover every system in the inventory, including processors; build them from the inventory rather than from memory, and test them.

### Processors, sharing and international transfers

14. Share personal data with a vendor only under a written agreement that limits use to your instructions and sets security, sub-processor, breach-notification, deletion and audit terms. Keep a list of processors and the data each receives, and send them only what their task needs.
15. Before personal data leaves the country or region of collection, including through cloud regions, CDNs, email, analytics and AI providers, confirm the transfer mechanism the applicable law requires and record it in the inventory; disclose transfers in the privacy notice.

### Security, breaches and incidental exposure

16. Protect personal data with access control on least privilege, encryption in transit and at rest, and audit logging of access to sensitive data and of administrative actions, as in the [security baseline](security-baseline.md).
17. Keep personal data out of logs, traces, metrics labels, error reports, URLs, analytics events and AI prompts unless the purpose requires it; redact or hash at the source. Log identifiers, not contents.
18. Treat suspected exposure of personal data as a security incident. The incident process MUST decide, within the legal deadline, whether to notify the authority and the people affected, and keep a record of every breach, including those not notified.
19. Do not copy production personal data into development, test, analytics sandboxes or demos. Use synthetic data, or masked data whose re-identification risk has been assessed.

### Pseudonymization and anonymization

20. Pseudonymize (replace identifiers with keyed tokens or keyed hashes, with the key held separately) to reduce exposure in analytics and processing. Keep treating pseudonymized data as personal data. Unkeyed hashes of emails or phone numbers are reversible by guessing and are not pseudonymization.
21. Call data anonymous only after assessing re-identification by singling out, linking and inference across the fields kept; aggregate with minimum group sizes, and remove or generalize rare combinations.

## Recommended practices

- Tag personal-data fields in schemas (comments, annotations or a data catalog) so inventories, exports, deletion jobs and log redaction can be generated and checked.
- Give each user-facing purpose its own consent flag rather than one "accept all" boolean.
- Run a quarterly job that compares the inventory with actual tables, buckets and vendors and reports drift.
- Prefer privacy-preserving analytics (no cross-site identifiers, IP truncation, short retention) that may not need consent under some laws, and confirm with the privacy owner.
- Keep the deletion job idempotent and resumable; record what it deleted by identifier, not by content.

## Implementation examples

A consent record that can prove what was agreed:

```sql
CREATE TABLE consent_event (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  subject_id       uuid        NOT NULL,
  purpose          text        NOT NULL CHECK (purpose IN ('marketing_email', 'analytics', 'profile_public')),
  granted          boolean     NOT NULL,          -- false records a withdrawal
  notice_version   text        NOT NULL,          -- e.g. 'privacy-2026-11'
  method           text        NOT NULL,          -- 'signup_form', 'settings_page', 'cookie_banner'
  occurred_at      timestamptz NOT NULL DEFAULT now()
);
-- The current state is the latest event per (subject_id, purpose); events are never updated.
```

Deletion that respects a legal retention duty (pseudocode):

```text
on erasure request(subject):
  verify identity
  delete sessions, tokens, preferences, marketing lists, analytics profiles, uploads
  for each record under a retention duty (invoices, ledger entries):
      keep the record, replace the name/email/phone with a tombstone reference
      set legal_hold_until = issue_date + retention_period
  ask each processor in the inventory to delete; record confirmations
  record request id, systems touched, duties applied, completion time
nightly: delete tombstoned records whose legal_hold_until has passed
```

Keyed pseudonymization of an identifier for analytics (the key lives in the secret manager, not with the data):

```python
import hmac, hashlib

def pseudonym(user_id: str, key: bytes) -> str:
    return hmac.new(key, user_id.encode(), hashlib.sha256).hexdigest()
```

## Anti-patterns

- "We might need it later" fields; collecting a full date of birth to check age over 18.
- Pre-ticked consent boxes; analytics that load before the cookie banner is answered.
- Deletion implemented as `deleted_at` with the data left in place forever.
- Production database dumps in developer laptops or test environments.
- Emails, tokens or national IDs in URLs, logs and error trackers.
- Unkeyed SHA-256 of email addresses called "anonymized".
- A vendor or AI tool receiving customer records without an agreement or an entry in the inventory.
- Refusing all deletion because invoices must be kept, instead of deleting what the duty does not cover.

## Security considerations

Personal data stores are attractive targets; apply the [security baseline](security-baseline.md), [authorization](authorization.md) and [secrets management](secrets-management.md) controls in full. Data subject request endpoints are themselves an attack path: an attacker who passes weak identity checks can export someone else's data, so authenticate requests, rate-limit them, notify the account owner, and deliver exports only to the verified account. Audit logs of access to personal data are personal data too; protect and retain them accordingly.

## Performance considerations

Deletion and export across many systems can be slow; run them as background jobs with progress tracking and deadlines, as in [background processing](../04-backend/background-processing.md). Retention jobs on large tables should delete in bounded batches using an index on the retention column, or drop whole time partitions, to avoid long locks. Consent checks on hot paths should read a cached current state rather than replay events.

## Testing requirements

- Tests prove that optional processing is off by default and that rejecting consent blocks the related scripts and events.
- Export and deletion tests create a subject with data in every inventoried system and assert it is exported and removed or anonymized, and that legally retained records stay but no longer identify the person.
- Retention jobs are tested with records on both sides of the boundary.
- Log and telemetry tests assert that known personal fields are redacted.
- Tests and fixtures use synthetic personal data only.

## AI agent instructions

Before adding a field, table, log statement, analytics event or vendor call that touches personal data, state its purpose and check the inventory; update the inventory in the same change. Collect the minimum, default optional processing to off, and never log personal data or put it in URLs or prompts. Do not copy production data into tests. Do not decide legal bases, notice wording or breach notification; flag them for the privacy owner. Never claim compliance with a law; report which controls were implemented and tested.

## Verification checklist

- [ ] Data inventory lists purpose, legal basis, systems, processors, transfers, retention and owner for every personal-data store.
- [ ] Optional processing off by default; consent recorded with version, time, method; withdrawal works.
- [ ] Non-essential cookies and trackers load only after consent where required.
- [ ] Retention enforced automatically across primary stores and derived copies; legal-retention conflicts handled by minimization.
- [ ] Access, correction, export and deletion are implemented, authenticated, tested and tracked to deadline.
- [ ] Processor agreements and transfer mechanisms recorded; notice matches practice.
- [ ] Logs, URLs, telemetry, prompts and test data are free of personal data; breach process tested.

## References

- [Regulation (EU) 2016/679, General Data Protection Regulation (EUR-Lex)](https://eur-lex.europa.eu/eli/reg/2016/679/oj); Articles 5, 6, 7, 17, 20, 25, 28, 30, 32, 33 and 35; checked 2026-12-10.
- [EDPB Guidelines 4/2019 on Article 25, Data Protection by Design and by Default](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-42019-article-25-data-protection-design-and_en) and [EDPB Guidelines 05/2020 on consent](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-052020-consent-under-regulation-2016679_en).
- [EDPB data protection guide for small business](https://www.edpb.europa.eu/sme-data-protection-guide/home_en).
- [ANTAI (Panama): Guía para el sector privado sobre protección de datos personales](https://www.antai.gob.pa/wp-content/uploads/2024/01/GUIA-SECTOR-PRIVADO-1.pdf) — Law 81 of 2019 and Executive Decree 285 of 2021; checked 2026-12-10.
- [Superintendencia de Bancos de Panamá: Ley 81 de 2019 (text)](https://www.superbancos.gob.pa/documentos/sac/leyes/ley_2019_645_3008.pdf).
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
- [OWASP User Privacy Protection Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/User_Privacy_Protection_Cheat_Sheet.html) and [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

## Last reviewed

2026-12-10
