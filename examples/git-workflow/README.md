# Git workflow examples

Executable evidence for [Git and change management](../../13-git-and-workflows/git-and-change-management.md). Tests run real `git` in throwaway repositories (isolated from your own Git configuration) to show what history keeps, what a remote can refuse, and how merges, reverts, bisect and signatures behave; and check two small tools: a Conventional Commits parser with a Semantic Versioning bump, and a pre-receive hook that refuses pushes adding credentials.

## What it contains

| File | What it does |
| --- | --- |
| `changelab/commits.py` | Parses a Conventional Commits 1.0.0 message (type, scope, `!`, body, footers, `BREAKING CHANGE` and `BREAKING-CHANGE`), says which rule an invalid message breaks, and derives the bump: breaking is major, `feat` minor, `fix` patch, anything else nothing. |
| `changelab/semver.py` | Parses Semantic Versioning 2.0.0 with the specification's regular expression, orders versions by its precedence rules (pre-releases, numeric identifiers, build metadata ignored), and bumps a release. Major version zero and pre-releases need an explicit choice. |
| `changelab/secrets.py` | Scans the lines each commit adds for AWS access key IDs, private key headers and GitHub tokens, for every commit a push introduces (including new branches). |
| `hooks/pre_receive.py` | A server-side `pre-receive` hook that refuses the whole push when any new commit adds a credential, naming the commit and file. |
| `tests/conftest.py` | Runs `git` with its own `HOME`, global config and GnuPG home, so tests never read or write your settings. |

## What the tests check

46 test cases.

| Test file | Checks |
| --- | --- |
| `tests/test_commits.py` (20) | The specification's examples: a `BREAKING CHANGE` footer, `!` with and without a scope, body paragraphs and footers with `: ` and ` #` separators, the `BREAKING-CHANGE` synonym, case-insensitive types, a footer-shaped line in the body; six invalid messages each with the rule they break; the bump for five sets of commits; one invalid message stops the release calculation. |
| `tests/test_semver.py` (15) | The specification's precedence chain from `1.0.0-alpha` to `2.1.1`; numeric identifiers compare as numbers; build metadata is ignored; seven invalid versions; bumps reset lower fields; `0.y.z` and pre-releases refuse an automatic bump; the next version from commits. |
| `tests/test_history.py` (11, real `git`) | A deleted key stays in history and in every clone; reverting a merge needs `-m 1` and keeps history; `receive.denyNonFastForwards` refuses a forced push; `--force-with-lease` refuses to overwrite a commit it has not fetched, where `--force` drops it; a squash merge leaves the branch commits out of `main`'s history and a merge keeps them; `git bisect run` finds the first bad commit among 32 in at most 6 steps; a GPG-signed commit verifies, an unsigned one does not, and neither does a signature whose key the verifier lacks; `.gitignore` does not untrack a committed file; the hook refuses a key added and removed in one push, refuses a key on a new branch, accepts clean pushes and deletions, and accepts a push that removes a key already on the remote. |

## Run it

Python 3.12 or newer, Git, and GnuPG for the signing test (it is skipped without `gpg`).

```bash
cd examples/git-workflow
python -m venv .venv && . .venv/bin/activate
python -m pip install -r requirements.lock
python -m pytest
ruff format --check . && ruff check . && mypy
```

To use the hook on a server-side repository, make its `hooks/pre-receive` run `python3 /path/to/examples/git-workflow/hooks/pre_receive.py`. Hosted services such as GitHub do not run custom server hooks; use their push protection and secret scanning instead, and this hook as a model of what to check.

## Recorded result

On 2026-12-08 in a Linux container with Git 2.43.0 and GnuPG 2.4.4, all 46 test cases passed on Python 3.13 (pytest 9.2.0, with Ruff and mypy in strict mode clean) and on Python 3.12.

Findings from writing the tests:

- **A secret scan of the tip misses most leaks.** The key in the first test is gone from the files but found by `git log -S` in the clone. The hook scans every commit in the push, so a key added and then removed in the same push is still refused.
- **The hook must accept a push that removes a key already on the remote.** The first version of the deliberate bugs showed that a scanner reading removed lines as well as added ones would block the clean-up; a test now covers it. The key remains in the older commit, so it must still be rotated.
- **A careless pattern matches too much.** The first bisect test used `grep -q ok` as the check and "broken" contains "ok"; the check is now an exact-line match. Bisect scripts need the same care as tests.
- **Git's messages change between versions.** The first CI run failed on GitHub's runner because its newer Git prints "bisect found first 'bad' commit" where Git 2.43.0 prints "<hash> is the first bad commit". The test now reads `refs/bisect/bad`. Scripts should read refs and plumbing output, not porcelain messages.
- **Reverting a merge is not like reverting a commit.** Git refuses without `-m 1` to name the mainline; the revert keeps the merge in history.

Twenty-four deliberate bugs were run against the parser, the version rules, the scanner and the hook. Of the 19 that applied on the first run (five patterns needed updating after formatting), 18 were caught; the survivor, a scanner that also read removed lines, led to the removal test above. All 24 are now caught.

## Limits

- Hosted platforms enforce branch protection, required reviews and push protection in their own settings; these tests use a local bare repository, which shows the Git mechanisms but not a platform's rules.
- The secret patterns cover three common formats only. Use a maintained scanner with many rules and verified detectors in CI; this hook shows where to run it, not what to match.
- Signing is tested with GnuPG; SSH and X.509 signing are not exercised.
- No release automation runs here; the bump rules are tested as functions.
