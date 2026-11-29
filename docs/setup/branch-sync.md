# Keeping owner branches current with main

On 16 October 2026, the user requested that the owner branches be updated and
preferably kept current whenever `main` changes. All five branches were advanced
without force to the human-merged bootstrap commit
`7a110a1f4ca2a2d45c2f945fcc159c5104686cd4`. Existing work was preserved.

## Automatic synchronization

The automation was installed by merged PR #2. The
[`Sync owner branches` workflow](../../.github/workflows/sync-owner-branches.yml)
runs on every push to `main` and can also be run manually from `main` in Actions.
Runs are serialized, and each run captures the latest `main` SHA once.

The [helper](../../scripts/sync_owner_branches.py) uses GitHub's branch merge API
to bring that captured commit into exactly these existing branches:
`fares-ahmed`, `fares-hesham`, `hassan-gebril`, `shahd-usama`, and `zeina-emad`.

| Branch state | Behavior |
|---|---|
| Already contains main, including a branch with additional commits | Leave it unchanged |
| Behind without unique work | Advance to include main |
| Has unique work compatible with main | Merge main into the branch, preserving both histories |
| Conflicting changes | Leave that branch unchanged; report a conflict |
| Missing branch or denied access | Report the problem; do not create branches or bypass rules |
| Delayed ref/compare result after a merge | Recheck through bounded read-only requests |
| Lost merge response | Try to verify the live branch through reads; never repeat the write |
| Outcome still uncertain | Fail with the verification reason; inspect/re-run |

The helper rechecks that each updated branch contains the captured main commit.
Verification has four attempts, with delays of 0, 1, 2 and 4 seconds. Only reads
are retried; permission errors stop immediately. A successful response alone is
insufficient unless the live branch comparison confirms that main is included.
It continues with unaffected branches after a failure, then marks the job failed
so a human can inspect the per-branch Actions summary. A later change to main
queues another synchronization. It never modifies main, resets/force-pushes refs,
deletes branches, approves reviews or merges pull requests.

The writer job uses the repository's short-lived `GITHUB_TOKEN` with
`contents: write`. Checkout credentials are not persisted, and only code from
main is executed. No owner-branch scripts/tests run with this write token.
There are no extra secrets, paid services or scheduled polling jobs.

## CI and conflicts

GitHub does not automatically start a new **push** workflow for changes made by
`GITHUB_TOKEN`. Therefore, branch synchronization is not a claim that CI or science
validation passed for the resulting branch. PR checks remain necessary; actions
triggered on an existing PR by token changes may require a human to approve the
workflow run. See [GitHub's workflow-trigger rules](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow).

For a conflict, the owner should use a clean checkout of their assigned branch,
fetch origin, merge `origin/main`, resolve/test the conflicts, commit and push
their branch normally. Never discard work or force push to make it look current.
After resolution, rerun the workflow if needed.

For local inspection, supply an authorized token through the environment without
saving it in source control, then run:

```text
python scripts/sync_owner_branches.py
```

This is a dry run. `--apply` is the explicit mutation switch used by the workflow.
Within GitHub Actions, the script refuses execution outside the intended
repository or from a ref other than `main`.

## Failure investigation — 21 October 2026

At main `ea9ec63`, the documentation job failed because the deleted `AGENTS.md`
and `ANTIGRAVITY.md` were still required and linked. Those requirements and stale
links were removed; required project files and local-link validation remain.

The [sync run](https://github.com/HassanG04/AI_in_Space/actions/runs/39064219747)
reported an unverified result for `shahd-usama`, although its merge was present
and all five branches subsequently compared at zero commits behind main. The
old generic error did not distinguish stale reads from a network/response error.
The repair adds bounded verification retries and specific sanitized diagnostics;
it does not assume the exact cause of that old response is recoverable.

## Protection audit — rechecked 21 October 2026

Authenticated API inspection reported `protected: false` for all six branches,
including `main`. The classic-protection and ruleset-list endpoints returned
HTTP 403 with:

> Upgrade to GitHub Pro or make this repository public to enable this feature.

The repository is private and owned by the personal account `HassanG04`. The
documented admin-only policy is not server-enforced protection. `.github/CODEOWNERS.example`
is still an inactive template. No protection, collaborator, plan or visibility
setting was changed by this work.

GitHub documents [private-repository protection availability](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).
The human admin must select a supported plan/ownership model and configure/test
the policy in [github.md](../github.md). Keep the repository private unless the
owner deliberately decides otherwise. Per-owner actor restrictions may require
an organization or the documented fork model; Pro alone is not proof that every
restriction in the governance design is supported.

If future rules block the sync bot, this workflow must report that restriction.
It must not weaken rules or bypass main protections. The admin should explicitly
review how branch synchronization fits the owner-only write policy.

## Validation

The unit suite covers dry run, current/ahead branches, branch merges, conflict and
permission failures, missing branches, concurrent no-op results, timeouts, result
verification and workflow-origin restrictions. It uses synthetic API responses.
Regression cases also cover stale refs, temporary comparison failures, lost merge
responses, exhausted verification retries and a scaffold without retired agent
files. Live workflow results must be inspected separately from these unit tests.
