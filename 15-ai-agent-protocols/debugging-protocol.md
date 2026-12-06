---
id: agent.debugging
status: current
owner: Reliability Engineering
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Debugging protocol

## Objective

Find and correct the cause of a defect using evidence while limiting unintended effects.

## Procedure

1. Capture the symptom, affected users, time range, environment, and expected behavior.
2. Reproduce safely or identify the strongest available logs, traces, metrics, and recent changes.
3. Narrow the fault domain with one hypothesis at a time; preserve relevant state and avoid speculative edits.
4. Assess data loss, security exposure, active incident, and rollback risk. Mitigate ongoing harm before pursuing a cosmetic fix.
5. Correct the root cause or state why only a mitigation is possible. Preserve a regression test when practical.
6. Verify the fix against the original failure and relevant neighboring behavior.
7. For production impact, use incident management and record timeline, impact, recovery, and follow-up work.

## Safety

Do not run destructive commands against production or user data without explicit authorization and a recovery plan. Redact sensitive values from diagnostic output.

## AI agent instructions

Separate observed facts, hypotheses, and conclusions. Do not suppress exceptions or weaken validation to silence symptoms. State what remains unverified.

## References

- [Incident management](../12-reliability-and-sre/incident-management.md)
- [Incident response checklist](../16-checklists/incident-response.md)

## Last reviewed

2026-12-05
