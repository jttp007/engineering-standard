---
id: workflow.git-and-change-management
status: draft
owner: Engineering Productivity
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Git and change management

## Objective

Make change history reviewable, recoverable and traceable to releases, without prescribing one branching model for every team.

## Scope

Covers commits and pull requests, branching and merge strategies, protecting shared history, secrets in history, commit message conventions, versioning and changelogs, signed commits, and review and release. Pipelines and supply-chain controls are in [CI pipelines and supply chain](../07-devops/ci-and-supply-chain.md); deployment and rollback are in [release and rollback](../07-devops/release-and-rollback.md). How people review pull requests (turnaround, comments, approval rules, code owners) is in [code review](code-review.md). How AI agents in this repository may commit and push is set by [AGENTS.md](../AGENTS.md) and [CONTRIBUTING.md](../CONTRIBUTING.md).

## Engineering principles

- **History is a record, not a draft.** Once others have a commit, change it by adding commits (a fix or a revert), not by rewriting it.
- **Small changes are cheaper to review, test, bisect and revert.**
- **Anything committed is published.** Deleting a file does not remove it from history or from clones.
- **Automation enforces what people forget**: protected branches, required checks, push protection, message and version rules.

## Requirements

### Commits and pull requests

- Keep each commit and pull request to one purpose. State the behaviour change, risk, tests run, migrations and rollout notes in the pull request. Do not mix unrelated formatting or generated output into it.
- Keep commits small enough that each builds and passes tests, so `git bisect` can find the change that broke something.

### Protect shared branches

- Protect the default branch and release branches: require review and the status checks appropriate to the risk, and refuse force pushes and deletion. On a self-hosted remote, `receive.denyNonFastForwards` refuses rewritten history; on a hosted platform, use its branch protection or rulesets.
- Do not rewrite history that others have fetched. If a rewrite is unavoidable (for example to purge a credential), agree it with everyone who has a clone, do it once, and have them re-clone.
- When you must update a branch you pushed but others may also have pushed to, use `git push --force-with-lease`, never `--force`: the lease refuses the push if the remote has commits you have not fetched, where `--force` silently drops them.

### Branching and merging

- Choose trunk-based development, short-lived feature branches, or release branches based on how the team releases. A long-lived branch needs a stated reason and an owner, because integration risk grows with its age.
- Choose one merge strategy per repository and record it. A merge commit keeps the branch's commits in history; a squash merge replaces them with one commit, so the branch commits are not ancestors of the default branch and their individual messages and signatures are lost; rebase-and-merge keeps the commits but rewrites them. Use squash when branch commits are noise, merge commits when they carry review or signature evidence.
- Undo a change on a shared branch with `git revert`. Reverting a merge needs `-m 1` to name the mainline, and the revert must itself be reverted before the same branch can be merged again.

### Secrets in history

- Never commit credentials. Check staged content before committing, and scan every commit a push introduces, not only the files at the tip: a key added and removed in the same push is still in history.
- When a credential reaches a shared repository, rotate it first. Removing it from the latest commit does not revoke it, and rewriting history does not reach clones, forks or caches that already have it.
- Enable the hosting platform's push protection or a server-side pre-receive check where available, and accept a push that only removes a known credential so the clean-up is not blocked.
- `.gitignore` does not stop tracking a file that is already committed; remove it from the index with `git rm --cached` and rotate anything it held.

### Commit messages, versions and changelogs

- Adopt a commit message convention per repository and check it in CI if you rely on it. If the repository uses Conventional Commits 1.0.0, follow its grammar exactly: `type(scope)!: description`, a blank line before the body, footers in the last paragraph, and `BREAKING CHANGE` in uppercase (`BREAKING-CHANGE` is a synonym).
- Use Semantic Versioning 2.0.0 when a project publishes a versioned API or package with a compatibility contract. Derive the bump from the changes (breaking is major, a feature minor, a fix patch), but choose explicitly during `0.y.z`, where the specification makes no compatibility promise, and for pre-releases. Pre-releases rank below their release, numeric identifiers compare as numbers, and build metadata does not affect precedence.
- Keep a human-readable changelog when users need a durable record of releases, with an `Unreleased` section that changes land in.

### Signed commits and tags

- When provenance of commits matters, sign them (GnuPG, SSH or X.509) and verify signatures where they are relied on, with the signers' public keys managed as configuration. A signature only proves something to a verifier that has and trusts the key.
- Tag releases with annotated, signed tags where the release process requires provenance.

### Review and release

- Review correctness, security, test evidence, compatibility, data migration and operations. Assign a release owner, verify the artifact's identity, watch rollout signals, and define rollback or forward-fix before release.

## Recommended practices

- Rebase a private branch on the default branch before review to keep the diff current; prefer a merge from the default branch once others share the branch.
- Use `git log --first-parent` to read the default branch as a sequence of merged changes.
- Run `git bisect run` with a script that exits 0 for good and 1 for bad, and write that check as carefully as a test.
- Generate release notes from commit messages only when the messages are checked; otherwise write them by hand.

## Implementation examples

A Conventional Commits message with a breaking change, and the bump it implies:

```text
feat(api)!: return amounts as decimal strings

Amounts were numbers and lost precision above 2^53.

BREAKING CHANGE: clients must parse "amount" as a decimal string.
Refs: #482
```

A server-side `pre-receive` hook (from [`examples/git-workflow`](../examples/git-workflow/README.md)) scans every commit a push introduces and refuses the whole push on a finding:

```python
def new_commits(repo, old, new):
    if new == ZERO:                     # branch deletion
        return []
    if old == ZERO:                     # new branch: everything not already on a ref
        return git(repo, "rev-list", "--reverse", new, "--not", "--all").split()
    return git(repo, "rev-list", "--reverse", f"{old}..{new}").split()
```

Updating a shared branch you pushed earlier:

```bash
git fetch origin
git rebase origin/main
git push --force-with-lease   # refused if the remote has commits you have not fetched
```

## Evidence

[`examples/git-workflow`](../examples/git-workflow/README.md) runs real Git 2.43.0 in throwaway repositories; 46 tests run in CI on Python 3.12 and 3.14. On 2026-12-08:

- A key deleted in a later commit was still found by `git log -S` in a fresh clone.
- `receive.denyNonFastForwards` refused a forced push. `--force-with-lease` refused to overwrite a collaborator's commit it had not fetched; a plain `--force` dropped that commit from the remote.
- After a squash merge, the branch tip was not an ancestor of `main`; after a merge commit it was.
- `git revert` of a merge failed without `-m 1` and kept the merge in history with it.
- `git bisect run` found the first bad commit among 32 in at most 6 steps.
- A GPG-signed commit verified; an unsigned commit did not, and neither did the signed one once the verifier no longer had the key.
- The pre-receive hook refused a key added and removed in the same push and a key on a new branch, and accepted clean pushes, branch deletions, and a push removing a key already on the remote.
- The Conventional Commits parser and Semantic Versioning ordering pass the specifications' own examples.
- Of 24 deliberate bugs, the first run caught 18 of the 19 that applied; the survivor (a scanner that also read removed lines) led to the clean-up rule above.
- Checked against this repository: 34 of the 45 commits in the local history follow Conventional Commits, but the 11 most recent did not, although AGENTS.md asks for them. Commits from this batch on follow the convention; a CI check of new commit messages would stop the drift.

Platform branch protection, rulesets and push protection are configured in the hosting service and are not exercised here.

## Anti-patterns

- `git push --force` to a shared branch, or "fixing" a leaked key by deleting it in a new commit without rotating it.
- Long-lived branches merged once a quarter.
- Pull requests that mix a refactor, a feature and formatting.
- A commit convention that nothing checks, feeding automated release notes.
- Squash-merging when reviewers rely on the individual signed commits.
- Bumping the major version for every change in `0.y.z`, or treating `1.0.0-rc.1` as newer than `1.0.0`.

## Security considerations

- Credentials in history are exposed to everyone with a clone, fork or cache; rotate first, then clean up.
- Protect the branches that deploy. Required checks and reviews only help if the branch cannot be pushed to directly.
- Hooks and CI that run on pushed content must treat it as untrusted: run scanners with fixed arguments and no shell interpolation of commit data.
- Verify signatures only against keys you manage; a valid signature from an unknown key proves nothing.

## Performance considerations

Large binaries and generated files make every clone and fetch slower and never leave history; keep them out, or use a large-file store. Use shallow or partial clones in CI when the job does not need full history, and full history when it does (bisect, changelog generation, version calculation).

## Testing requirements

- CI runs on every pull request and on the default branch, and is required before merging.
- Hooks, scanners and message or version checks have their own tests, including inputs that must be refused and clean-ups that must be accepted.
- A release process that derives versions or notes from history is tested against the specification's examples.

## AI agent instructions

Inspect the working tree and staged changes first, and preserve existing user edits. Stage only files related to the task. Commit only when the user or task authorizes it, push only with separate authorization, and never force-push or rewrite shared history. Use the repository's commit convention. Check staged content for secrets before committing. Report the commit hash only after Git confirms the commit.

## Verification checklist

- [ ] Default and release branches are protected: reviews, required checks, no force push or deletion.
- [ ] The merge strategy is chosen and recorded.
- [ ] Every pushed commit is scanned for credentials; exposed credentials are rotated.
- [ ] The commit convention, if any, is checked in CI.
- [ ] Versions follow Semantic Versioning where a compatibility contract exists; `0.y.z` and pre-release bumps are chosen explicitly.
- [ ] Signatures are verified against managed keys where provenance is required.

## References

- [Git documentation](https://git-scm.com/doc): `git-push` (`--force-with-lease`), `git-revert` (`-m`), `git-bisect`, `git-config` (`receive.denyNonFastForwards`), and `githooks` (`pre-receive`); Git 2.43.0 tested; checked 2026-12-08.
- [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/); checked 2026-12-08.
- [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html); checked 2026-12-08.
- [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/).
- [GitHub: About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) and [push protection](https://docs.github.com/en/code-security/secret-scanning/introduction/about-push-protection).

## Last reviewed

2026-12-08
