---
id: workflow.code-review
status: draft
owner: Engineering Productivity
last_reviewed: 2026-12-10
next_review: 2027-06-10
---
# Code review

## Objective

Use review to catch defects, spread knowledge and keep the codebase healthy without becoming the bottleneck: small changes with clear descriptions and evidence, automated checks before people look, reviewers who respond quickly and focus on what matters, explicit approval rules by risk, and the same bar for changes written by people and by AI agents.

## Scope

Covers how people and teams run code review on pull requests (merge requests, change lists): author responsibilities, reviewer responsibilities and turnaround, what to look at and in what order, writing and labelling comments, approval rules and code ownership, security-sensitive and emergency changes, resolving disagreement, and reviewing AI-generated changes. What a reviewer checks in detail is in the [code review checklist](../16-checklists/code-review.md); how an AI agent performs a review is in the [code review protocol](../15-ai-agent-protocols/code-review-protocol.md); commits, branches and merge strategy are in [Git and change management](git-and-change-management.md); the pull request description is in the [pull request template](../17-templates/pull-request.md).

## Current context (checked 2026-12-10)

- Google's published code review guidance sets the standard that a reviewer should approve a change once it definitely improves the overall health of the code, even if it is not perfect, and puts one business day as the maximum time to respond to a review request; a typical change should get several rounds within one day. It optimizes for the speed of the team, not of one developer.
- Hosted platforms enforce review rules on protected branches: GitHub can require a number of approvals, review from code owners listed in `CODEOWNERS`, dismissal of stale approvals when new commits are pushed, approval of the most recent push by someone other than its pusher, and resolution of conversations before merge. GitLab offers equivalent approval rules.
- AI coding assistants now produce a large share of changes in many teams. They produce plausible code quickly, which moves the bottleneck to review: the author must still understand and stand behind every line.

## Engineering principles

- **Review is for the codebase's health, not for perfection.** Approve changes that make things better; ask for follow-ups instead of blocking on preferences.
- **Small changes get good reviews.** Large diffs get skimmed; reviewers find more per line in small ones.
- **Machines check what machines can.** Formatting, lint, types, tests and scanners run before review, so people spend attention on design and behaviour.
- **Fast feedback keeps work flowing.** A slow review costs the author context and encourages larger, riskier batches.
- **The author owns the change.** Review shares responsibility; it does not transfer it, whoever or whatever wrote the code.

## Requirements

### Author

1. Keep a pull request to one purpose and small enough to review in one sitting; split refactoring, formatting and generated files from behaviour changes, and stack dependent changes rather than combining them.
2. Write a description that states what changes and why, the risk, how it was verified (commands and results, screenshots for UI), migrations, configuration and rollout or rollback notes, using the [pull request template](../17-templates/pull-request.md). Link the issue or decision record.
3. Review your own diff before requesting review, make all required automated checks pass, and request review only when the change is ready; mark work in progress as a draft.
4. Respond to every comment by changing the code, explaining why not, or agreeing on a follow-up recorded as an issue. Do not resolve a reviewer's blocking comment without their agreement.

### Reviewer

5. Respond to a review request within one business day at most, faster for small or blocking changes; if you cannot review properly, say so and suggest another reviewer rather than leaving it waiting.
6. Review in order of impact: first whether the change should be made and its design, then correctness, security, data integrity and failure handling, then tests and their evidence, then readability, naming and comments, then style that tools do not enforce. Read the tests, and run or check out the change when the diff alone cannot show behaviour.
7. Approve when the change improves code health and has no blocking defects, even if you would have written it differently. Do not approve what you do not understand or have not read; say which parts you reviewed if you reviewed only some.

### Comments

8. Make comments about the code, not the person, and explain the reason or the scenario that fails. Label severity so the author knows what must change: for example "blocking:", "suggestion:", "question:" and "nit:" (optional polish). Only blocking comments may hold up approval.
9. Prefer one comment on a pattern with "and elsewhere" over the same comment many times, and offer a concrete alternative where you can.

### Approval rules and ownership

10. Protect the default and release branches so that merging requires the agreed approvals and passing checks, as in [Git and change management](git-and-change-management.md). Authors MUST NOT approve their own changes, and a push after approval MUST be reviewed again (dismiss stale approvals, or require approval of the latest push).
11. Define code owners for areas with special risk or knowledge (authentication, payments, database migrations, infrastructure, CI configuration, security policy) and require their review for changes there. Keep ownership files current, and give each area at least two owners so review does not depend on one person.
12. Set the number of required approvals by risk: at least one for normal changes; two, including a security or domain owner, for changes to authentication, authorization, cryptography, payments, personal data handling, production infrastructure and the pipeline itself.

### Special cases

13. Emergency fixes may merge with reduced review only through a documented break-glass path that records who approved and why, and MUST receive full review within one business day after the incident is stable.
14. When author and reviewer disagree, resolve it by evidence (a test, a benchmark, a standard in this repository), then by the area's code owner or technical lead. Record significant design decisions in an [ADR](../01-architecture/architecture-decision-records.md) rather than in a review thread.
15. Changes produced with AI assistance get the same review as any other change. The author MUST have read and understood every line, removed unused or speculative code, and verified behaviour with tests; the description states which parts were generated when that helps reviewers focus. An AI review may add findings but does not replace the required human approval.

## Recommended practices

- Aim for a first response within a few hours during working hours; track time to first review and time to merge as team health measures, not individual performance targets.
- Rotate reviewers so knowledge spreads; pair a newcomer with an experienced reviewer on risky areas.
- For large changes, review the design (a short document, diagram or draft pull request) before the code is written.
- Use suggested-change features for small fixes so the author can apply them in one click.
- Run an AI or static review as an extra pass before human review, and treat its findings as leads to verify, not verdicts.

## Implementation examples

Code owners for high-risk areas (GitHub `CODEOWNERS`, read from the default branch):

```text
# Each area has at least two owners.
/src/auth/                  @org/identity-team
/src/payments/              @org/payments-team @org/security-team
/db/migrations/             @org/data-platform
/.github/workflows/         @org/platform-team @org/security-team
/infrastructure/            @org/platform-team
```

Labelled review comments:

```text
blocking: this query runs inside the loop, so a list of 500 projects makes 500 round trips.
          Load the owners in one query (see 05-databases/indexing-and-query-performance.md).
suggestion: `isEligible` reads better than `checkFlag` here, since it returns a decision.
question: what should happen if the webhook arrives before the order row is committed?
nit: trailing "Utils" in the file name is not used elsewhere in this package.
```

## Anti-patterns

- Two-thousand-line pull requests that mix a refactor, a feature and reformatting, approved with "LGTM" minutes later.
- Review requests that wait for days, so authors batch more into each one.
- Blocking approval over personal style that no tool or standard enforces.
- Reviewers debating formatting that a formatter could settle.
- Self-approval, approvals that survive new commits, or one person who must approve everything.
- Approving AI-generated code nobody on the team can explain.
- Design disagreements settled in a long comment thread and never recorded.

## Security considerations

Review is a security control only if it cannot be bypassed: require it on protected branches, prevent self-approval and stale approvals, and protect the `CODEOWNERS` file and CI configuration with their own owners. Reviewers of security-sensitive changes follow the [security review protocol](../15-ai-agent-protocols/security-review-protocol.md) and [checklist](../16-checklists/security-review.md). Watch for changes that weaken checks (skipped tests, widened scanner allowlists, disabled linters, new dependencies, workflow permission changes), which are easy to miss in a large diff. Review content from forks and outside contributors as untrusted: do not run their code with secrets.

## Performance considerations

Review latency is part of delivery speed: measure time to first review and time to merge, and fix the causes (large pull requests, too few reviewers, unclear ownership) rather than skipping review. Reviewers should flag performance-sensitive changes (queries in loops, unbounded lists, synchronous calls on hot paths, bundle size increases) and ask for measurements when a change claims to improve performance.

## Testing requirements

- Required automated checks (format, lint, types, unit and integration tests, security scans) pass before human review starts.
- Reviewers check that tests cover the changed behaviour and important failure cases, and that test evidence in the description matches CI results.
- Branch protection and code-owner rules are verified after any change to repository settings, for example by a test pull request that must be refused.

## AI agent instructions

When authoring, keep pull requests focused, fill in the description with real verification output, and never mark review comments resolved on a reviewer's behalf. When reviewing, follow the [code review protocol](../15-ai-agent-protocols/code-review-protocol.md), label findings by severity, and report only defects you can describe with a concrete scenario. An agent's approval never replaces a required human approval, and an agent must not change branch protection or code-owner rules unless explicitly asked.

## Verification checklist

- [ ] Pull requests are focused and described with purpose, risk, verification and rollout notes.
- [ ] Automated checks run and pass before review.
- [ ] Reviews start within one business day; review latency is measured.
- [ ] Comments are labelled by severity; only blocking comments hold up approval.
- [ ] Protected branches require approvals by risk, forbid self-approval and re-review after new pushes.
- [ ] Code owners defined for high-risk areas, with at least two owners each.
- [ ] Emergency changes follow a recorded break-glass path and get full review afterwards.
- [ ] AI-assisted changes are understood by their author and approved by a human.

## References

- [Google Engineering Practices: How to do a code review](https://google.github.io/eng-practices/review/reviewer/), [The standard of code review](https://google.github.io/eng-practices/review/reviewer/standard.html) and [Speed of code reviews](https://google.github.io/eng-practices/review/reviewer/speed.html); checked 2026-12-10.
- [Google Engineering Practices: The CL author's guide](https://google.github.io/eng-practices/review/developer/) and [Small CLs](https://google.github.io/eng-practices/review/developer/small-cls.html).
- [Software Engineering at Google, chapter 9: Code Review](https://abseil.io/resources/swe-book/html/ch09.html).
- [GitHub: About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) and [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).
- [GitLab: Merge request approval rules](https://docs.gitlab.com/user/project/merge_requests/approvals/rules/).
- [Conventional Comments](https://conventionalcomments.org/).

## Last reviewed

2026-12-10
