---
id: reliability.incident-management
status: draft
owner: Reliability Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Incident management

## Objective

Limit harm to users and the business when something goes wrong: declare incidents early, give one person command, mitigate before diagnosing, communicate on a schedule, meet legal reporting deadlines, preserve evidence, and learn from every significant incident without blame, with follow-up actions that are owned and finished.

## Scope

Covers declaring incidents, severity levels, roles, the incident channel and record, mitigation, communications, evidence, regulatory and contractual reporting clocks, recovery, post-incident reviews, on-call health, and exercises, including a tabletop scenario. Alerting and paging rules are in [SLOs and alerting](slos-and-alerting.md); rollback mechanics in [release and rollback](../07-devops/release-and-rollback.md); restores in [backup and disaster recovery](../08-infrastructure/backup-and-disaster-recovery.md). Use the [incident response checklist](../16-checklists/incident-response.md) during an incident and the [postmortem template](../17-templates/incident-postmortem.md) afterwards.

## Current context (checked 2026-12-07)

- **Declare on simple criteria, and early.** The Google SRE book treats an event as an incident if any of these is true: a second team is needed to fix it, the outage is visible to customers, or it is unsolved after an hour's concentrated analysis; it advises declaring early, because a declared incident can be closed quickly if a simple fix appears.
- **Separate command from repair.** PagerDuty's public incident response guide defines an Incident Commander who delegates all repair work ("the Incident Commander is NOT a resolver"), a Deputy, a Scribe, Subject Matter Experts, a Customer Liaison, and an Internal Liaison. Its severity levels run from SEV-1 to SEV-5, and it says to treat an incident as the higher level when unsure and not to argue about severity during the incident.
- **On-call load has known limits.** The Google SRE book caps on-call at 25 % of an SRE's time, sets a maximum of 2 incidents per 12-hour shift, and gives minimum rotation sizes of 8 engineers for a single site and 6 per site for two sites.
- **Reporting clocks are short and start at awareness.** EU NIS2 requires an early warning within 24 hours of becoming aware of a significant incident, a notification within 72 hours, and a final report within one month of the notification. EU DORA's delegated regulation (2025/301) requires financial entities to send an initial notification within 4 hours of classifying an incident as major and no later than 24 hours after becoming aware of it, an intermediate report within 72 hours of the initial notification, and a final report within one month of the latest intermediate report. GDPR requires notifying the supervisory authority without undue delay and, where feasible, within 72 hours of becoming aware of a personal data breach. US public companies file Form 8-K Item 1.05 within four business days of determining that a cybersecurity incident is material.
- **US CIRCIA is not in force yet.** CISA sent the final rule to the Office of Management and Budget for review on 1 October 2026; when checked it had not been published, and reporting is not required until the final rule takes effect. The proposed deadlines are 72 hours for covered cyber incidents and 24 hours for ransom payments.

## Engineering principles

- **Declaring is cheap; declaring late is expensive.** Anyone may declare an incident, and nobody is criticized for declaring one that turns out to be small.
- **One commander, many hands.** One person decides and coordinates; the people fixing the problem are not also running the response.
- **Mitigate first.** Stop the harm with the fastest safe action, then find the cause.
- **Facts, not guesses.** Communicate what is known, what is not, and when the next update will come; keep hypotheses separate from confirmed facts.
- **Blameless learning.** Reviews look at the conditions that made the failure possible and the response hard, on the assumption that people acted reasonably with what they knew.

## Requirements

1. **Low bar to declare.** Declare an incident when any of these holds: users or customers are affected beyond a brief blip, a second team is needed, the problem is not understood after an hour, data loss or corruption is possible, a security compromise or personal data exposure is suspected, or a page fires for an SLO burn rate. Anyone may declare, through one documented command or form that opens the channel and record.
2. **Severity levels with criteria.** The organization defines its levels in writing, with examples, the response each requires, and the update cadence (see the example table below). When unsure, choose the higher level; reclassify in the review, not during the response. Severity can be raised or lowered by the incident commander as facts change, and every change is recorded.
3. **Roles assigned at once.** Every incident has an incident commander from the first minutes. For the two highest levels, also assign a deputy, a scribe, a communications lead (customer and internal liaisons in larger organizations), and subject matter experts as needed. The commander coordinates, decides, and approves external messages, and does not do hands-on repair; only the people assigned to operations change production. In a small team one person can hold several roles, but the commander and the hands-on fixer are different people for the two highest levels. Handovers are explicit ("you are now incident commander") and recorded.
4. **One channel and one record.** Each incident has one dedicated channel and one incident record that holds the severity, roles, impact, a timestamped timeline of observations, decisions and actions, the current hypotheses (marked as such), and the next update time. The scribe keeps it current; it becomes the basis for the review.
5. **Mitigate before diagnosing.** Prefer fast, reversible actions: roll back the last change, turn off a feature flag, fail over, shed or rate-limit load, disable a non-critical dependency, or block abusive traffic. Record each action and its observed effect. Actions that are hard to reverse (deleting data, rotating credentials used by many systems, restoring over current data) need the commander's explicit approval.
6. **Communication on a schedule.** Send updates at the cadence the severity requires, even when nothing has changed. Each update states the user impact, what is being done, what is not yet known, and the time of the next update. External messages (status page, customers, social media) are drafted by the customer liaison and published only after the commander approves them, without speculation about cause or blame. Customer-facing support teams get the same facts at the same time.
7. **Evidence preserved.** Before changing or restarting affected systems, when it does not delay mitigation, keep logs, metrics, traces, configuration, deployment records, and timestamps. For suspected security incidents, follow the security handling below: preserve with chain of custody, restrict access, and do not destroy evidence.
8. **Reporting clocks identified at the start.** At declaration and whenever the facts change, the commander asks whether personal data, a security compromise, a regulated service, a customer contract, or card data is involved. If so, record the time the organization became aware, page the security and privacy or legal lead, and track each applicable deadline in the incident record (see the table below). The legal or privacy lead decides on notifications; responders and agents never notify regulators, customers, or the public on their own.
9. **Verified recovery.** An incident is resolved only when user-facing SLIs are back within objective, data integrity has been checked (reconciliation, counts, checksums), backlogs and queues have drained, temporary mitigations are recorded with an owner for removal, and the system has been watched for long enough to catch a recurrence.
10. **Reviews for every significant incident.** Hold a blameless review for every incident at the two highest levels and whenever any of these occurred: user-visible degradation beyond the agreed threshold, data loss of any kind, an on-call intervention such as a rollback or traffic rerouting, resolution time beyond the threshold, or detection by people instead of monitoring. Publish a draft within five working days using the [postmortem template](../17-templates/incident-postmortem.md).
11. **Owned follow-up.** Each follow-up action has one owner, a due date, a priority, and a way to verify it is done, and is tracked in the normal work system until closed. Actions that prevent recurrence of a highest-level incident take priority over feature work. Review open actions monthly; an action is closed only when verified, never just "won't fix" without the risk owner's sign-off.
12. **Sustainable on-call.** Rotations have at least 8 people at one site or 6 per site across two sites, a documented escalation path, and handovers at shift change. Track pages and incidents per shift; when on-call regularly exceeds 2 incidents per 12-hour shift or 25 % of the team's time, reduce the load (fix noisy alerts, fix causes, add people) instead of accepting it. Page only for problems that need a human now ([SLOs and alerting](slos-and-alerting.md)).
13. **Practiced response.** Run a tabletop exercise or game day at least twice a year for each critical service and after major changes to the team or architecture, including one that involves a security or personal data incident. Every page links to a runbook; test paging, escalation, status-page access, and break-glass access as part of the exercise.

## Recommended practices

- Use a chat command or form that opens the channel, creates the record from a template, pages the on-call commander, and posts the first status message.
- Keep a list of "safe to do without asking" mitigations per service (roll back, disable flag X, scale out), so responders do not wait for approval for routine actions.
- Ask subject matter experts to report in a fixed form: current condition, actions they want to take, and what they need.
- Keep status-page and customer message templates prepared in advance, approved by legal and communications, for outages, degradation, and data incidents.
- Measure time to detect, time to declare, time to mitigate, and time to first update per incident and look at the distribution over time; do not set targets on mean time to recovery alone.
- Share reviews widely and hold a regular reading of recent reviews; recurring contributing factors are more useful than individual causes.

## Implementation examples

Example severity levels (adapted from PagerDuty's public guide; the update cadence is this standard's default and should be set in the organization's policy):

| Level | Criteria (any of) | Response | Updates |
| --- | --- | --- | --- |
| SEV-1 | Critical service down or badly degraded for many customers; data loss or corruption; confirmed exposure of customer data; payments failing broadly | Full response: commander, deputy, scribe, liaisons; executives informed; public status update; legal and privacy lead paged when data is involved | Every 30 minutes |
| SEV-2 | Major feature unavailable or degraded for many users; monitoring, alerting, or paging impaired; suspected security compromise | Full response with commander and roles; status update when customer-visible | Every 60 minutes |
| SEV-3 | Partial loss of function or minor customer impact; service running without redundancy; could become SEV-2 | Service team works it as top priority; roll back if a recent change caused it; commander assigned if coordination is needed | When status changes |
| SEV-4 | No customer impact yet: one failed host, a failed non-critical job, slow but within objective | Low-urgency page or ticket worked before normal tasks | Not required |
| SEV-5 | Cosmetic defect with no effect on use | Ticket to the owning team | Not required |

Reporting clocks to check during an incident (a summary, not legal advice; counsel decides what applies):

| Obligation | Applies to | Deadlines |
| --- | --- | --- |
| EU NIS2, Article 23 | Essential and important entities, significant incidents | Early warning within 24 hours of awareness; notification within 72 hours; intermediate report on request; final report within one month of the notification |
| EU DORA (Delegated Regulation 2025/301) | Financial entities, major ICT-related incidents | Initial notification within 4 hours of classifying as major and within 24 hours of awareness; intermediate report within 72 hours of the initial notification; final report within one month of the latest intermediate report |
| GDPR, Article 33 | Controllers, personal data breaches likely to result in risk | Supervisory authority without undue delay and where feasible within 72 hours of awareness; processors tell the controller without undue delay; every breach documented |
| Panama, Law 81 of 2019 | Personal data breaches | Notify ANTAI and affected people within 72 hours (see [regional payments](../04-backend/regional-payments.md)) |
| EU Cyber Resilience Act | Manufacturers of products with digital elements | From 2026-09-11, actively exploited vulnerabilities and severe incidents: early warning within 24 hours, notification within 72 hours (see [CI and supply chain](../07-devops/ci-and-supply-chain.md)) |
| US SEC, Form 8-K Item 1.05 | Public companies, material cybersecurity incidents | Within four business days of determining materiality |
| US CIRCIA | Covered critical infrastructure entities | Not yet in force (final rule under review when checked); proposed 72 hours for covered incidents and 24 hours for ransom payments |
| Card brands and acquirer | Merchants and service providers handling card data | As set by contract; see [payment card security](../06-security/payment-card-security.md) |

An incident record started from a template:

```markdown
# INC-2026-0142: Checkout errors (SEV-2)
Declared 14:05 UTC by on-call (burn-rate page). Commander: A. Deputy: B. Scribe: C. Comms: D.
Impact: about 8 % of checkout requests failing since 13:52 UTC. Data involved: under review.
Aware time for reporting clocks: not applicable yet.
Next update: 14:35 UTC.

## Timeline (UTC)
- 13:52 Error rate rises (dashboard link).
- 14:05 Declared SEV-2. Rollback of order-service 4.18.0 proposed by B; approved by A.
- 14:11 Rollback complete. Errors falling (graph link).

## Hypotheses (unconfirmed)
- 4.18.0 changed the payment-intent retry logic.
```

### Tabletop scenario: checkout errors that become a data incident

Run it in 60 to 90 minutes with the people who would really respond. A facilitator reveals one inject at a time and asks the questions; a note-taker records decisions and the times they would happen. Do not touch real systems.

| Time | Inject | Questions and expected decisions |
| --- | --- | --- |
| T+0 | A burn-rate page fires: 8 % of checkout requests fail. A deploy of the order service finished 40 minutes ago. | Who declares, and at what level? (SEV-2; on-call declares and takes command until handover.) Who is commander and who fixes? What is the first mitigation? (Roll back.) When is the first update due? |
| T+10 min | Rollback is available but takes 10 minutes; a feature flag could turn off the new payment retry path in 1 minute. | Which first? (The flag, then roll back if needed.) Who approves? What is recorded? |
| T+25 min | Support forwards two tickets: customers received order confirmations showing another customer's name and address. One customer is in the EU. | Raise to SEV-1? (Yes: confirmed personal data exposure.) Who is paged? (Security lead, privacy or legal lead.) Which clocks may start, and from what time? (GDPR 72 hours from awareness; Panama 72 hours if Panamanian customers; NIS2 or DORA if the organization is in scope.) Who decides on notification? (Legal or privacy lead, not responders.) |
| T+45 min | Errors have stopped after the flag change, but the e-mail queue still holds 3,000 unsent confirmations, some with wrong recipients. | Pause the queue or delete it? (Pause and preserve as evidence; deleting destroys evidence and the count of affected people.) How do we find everyone affected? |
| T+2 h | A customer posts a screenshot on social media; a journalist asks for comment. | Who answers, with what approved wording? What must not be said? (No speculation on cause or numbers.) Is the status page updated? |
| T+1 day | The fix is deployed and the queue cleaned. | Is the incident resolved? (Only after SLIs, data checks, and the affected-person list are verified.) Who owns the review and by when? What follow-up actions are likely, and who owns each? |

Score the exercise on: time to declare, time to first mitigation, time to first update, whether the reporting clocks and the awareness time were recorded, whether evidence was preserved, and whether any external message was sent without approval. Turn every gap into a tracked action.

## Anti-patterns

- Waiting to declare until the cause is known, or debating severity while users are affected.
- The most senior engineer acting as commander and fixer at the same time.
- Several people changing production in parallel without telling the commander.
- Investigating the root cause while a rollback would stop the harm.
- Silence between updates; external messages that speculate about cause or blame individuals.
- Deleting logs, queues, or data during a security or data incident before evidence is preserved.
- Reviews that name a person as the cause, or end with "be more careful".
- Follow-up actions without owners or due dates, closed without verification.
- On-call rotations of three people paged several times a night for months.

## Security considerations

### Security incident handling

For suspected credential exposure, unauthorized access, malware, data disclosure, destructive activity, or an exploitable vulnerability, involve the security incident lead and system owner. Use the approved incident severity and communications policy; this generic standard does not replace jurisdiction-specific notification timelines.

Preserve relevant logs, identity and access events, artifact digests, configuration, and timestamps with chain of custody appropriate to the investigation. Restrict access and redact personal or secret data in working copies. Contain with reversible, scoped measures where possible; credential revocation, account lockout, firewall changes, tenant isolation, production patching, and evidence deletion can interrupt service or destroy evidence and require an authorized incident commander or owner. Emergency authority must be defined in the organization's incident plan, not assumed by an AI agent.

Assess the need to revoke sessions, rotate keys, block egress, disable a vulnerable path, preserve backups, and notify affected parties. Verify containment and recovery through independent evidence, then monitor for recurrence. Record confirmed facts separately from hypotheses and feed root causes into [vulnerability management](../06-security/vulnerability-management.md) and [threat models](../06-security/threat-modeling.md).

### Protecting the response itself

Incident channels and records often contain personal data, secrets pasted by mistake, and details of weaknesses: restrict access to the people involved, redact before sharing widely, and apply retention rules. Use an out-of-band channel when the normal chat or identity system may be compromised. Break-glass accounts are audited, alert on use, and are reviewed after every incident.

## Performance considerations

Response speed depends on preparation more than on heroics: runbooks linked from alerts, dashboards that show user impact first, deploy history that is one click away, and mitigations that are tested and fast (flags, rollbacks, failover). Track the time from first signal to declaration and to mitigation; long gaps point at detection or decision problems rather than repair speed.

## Testing requirements

- Tabletop exercises and game days as in requirement 13, with results and actions recorded.
- Paging and escalation tested end to end at least quarterly, including the secondary on-call.
- Rollback, feature-flag kill switches, and failover exercised regularly in production-like environments ([release and rollback](../07-devops/release-and-rollback.md), [backup and disaster recovery](../08-infrastructure/backup-and-disaster-recovery.md)).
- Status-page and break-glass access checked during exercises.

## AI agent instructions

Treat active user harm as urgent and say so. Do not change production, revoke credentials, delete data, or contact anyone outside the team without explicit authorization from the incident commander or owner. Propose mitigations with their expected effect, risk, and how to reverse them. Preserve evidence and avoid copying secrets or personal data from logs into chat. Keep confirmed facts and hypotheses clearly separate, give timestamps in UTC, and state what you have not checked. When drafting a review, describe conditions and decisions, never blame individuals, and make each action specific, owned, and verifiable.

## Verification checklist

- [ ] Declaration criteria written down; anyone can declare through one command or form.
- [ ] Severity levels defined with criteria, response, and update cadence; higher level when unsure.
- [ ] Commander assigned at once; commander does not do hands-on repair at the two highest levels; roles and handovers recorded.
- [ ] One channel and one record with a timestamped timeline and separated hypotheses.
- [ ] Mitigation before diagnosis; risky actions approved by the commander.
- [ ] Updates on schedule; external messages approved by the commander.
- [ ] Evidence preserved; security incidents handled with chain of custody.
- [ ] Data, security, regulatory, contractual, and card-data questions asked; awareness time and deadlines tracked; legal decides on notification.
- [ ] Recovery verified by SLIs, data integrity checks, and drained backlogs.
- [ ] Blameless review published within five working days when triggered; actions owned, dated, verified.
- [ ] On-call rotations sized and load tracked against the limits.
- [ ] Exercises at least twice a year, including a security or data scenario.

## References

- [Google SRE book: Managing incidents](https://sre.google/sre-book/managing-incidents/) (checked 2026-12-07)
- [Google SRE book: Being on-call](https://sre.google/sre-book/being-on-call/) (checked 2026-12-07)
- [Google SRE book: Postmortem culture](https://sre.google/sre-book/postmortem-culture/) (checked 2026-12-07)
- [PagerDuty incident response guide: roles](https://docs.pagerduty.com/ops-guides/incident-response-guide/different-roles) and [severity levels](https://docs.pagerduty.com/ops-guides/incident-response-guide/severity-levels) (checked 2026-12-07)
- [NIS2 Directive (EU) 2022/2555, Article 23](https://eur-lex.europa.eu/eli/dir/2022/2555/oj/eng) (checked 2026-12-07)
- [Commission Delegated Regulation (EU) 2025/301 (DORA incident reporting time limits)](https://eur-lex.europa.eu/eli/reg_del/2025/301/oj/eng) (checked 2026-12-07)
- Article texts as rendered by [Springlex (NIS2 Article 23)](https://www.springlex.eu/en/packages/nis2/nis2-directive/article-23/) and [Advisera (Delegated Regulation 2025/301 Article 5)](https://advisera.com/cdr-2025-301/time-limits-for-the-initial-notification-and-for-the-intermediate-and-final-reports/) (checked 2026-12-07)
- [GDPR Article 33](https://gdpr-info.eu/art-33/) (checked 2026-12-07)
- [SEC press release 2023-139: cybersecurity disclosure rules](https://www.sec.gov/news/press-release/2023-139) (26 July 2023; checked 2026-12-07)
- [Covington Inside Privacy: CISA submits final CIRCIA rule for OMB review](https://www.insideprivacy.com/critical-infrastructure/cisa-submits-final-circia-rule-for-omb-review/) (8 October 2026; checked 2026-12-07)
- [CISA incident detection, response, and prevention](https://www.cisa.gov/topics/cyber-threats-and-advisories/incident-detection-response-and-prevention)

## Last reviewed

2026-12-07. Sources checked on that date, except the CISA resources page, which is kept as a general pointer. The EU legal texts were read through secondary renderings of the articles (Springlex for NIS2 Article 23, Advisera for Delegated Regulation 2025/301 Article 5) because the EUR-Lex pages did not render. Review again when the CIRCIA final rule is published, when the organization's regulatory scope changes, and after any SEV-1 review that changes the process.
