---
id: reliability.incident-management
status: draft
owner: Reliability Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Incident management

## Objective

Reduce harm, restore service, preserve evidence, and learn without blame.

## Response

1. Confirm the signal and establish an incident lead and communication channel.
2. Assess user impact, data exposure or loss, safety risk, affected systems, and timeline.
3. Mitigate first: rollback, disable a risky path, isolate a dependency, or fail over when safe.
4. Preserve logs and evidence with access controls and retention appropriate to privacy and investigation.
5. Communicate known impact, actions, and next update time through authorized channels.
6. Verify recovery against user-facing SLIs and data integrity; monitor for recurrence.
7. Close with owner, timeline, and follow-up review.

## Post-incident review

Record impact, detection, response timeline, contributing conditions, what worked, what made recovery harder, and prioritized follow-up actions with owners and due dates. Focus on system conditions rather than blame. Separate confirmed cause from hypothesis. Track actions until complete.

Security and privacy incidents must follow applicable legal, contractual, and organizational notification procedures. An agent must not independently notify external parties.

## AI agent instructions

Treat active service harm as urgent. Do not execute production changes without authorization. Preserve evidence, avoid exposing sensitive logs, and state uncertainty.

## References

- Google SRE incident response: https://sre.google/sre-book/managing-incidents/
- CISA incident response resources: https://www.cisa.gov/topics/cyber-threats-and-advisories/incident-detection-response-and-prevention

## Last reviewed

2026-12-05
