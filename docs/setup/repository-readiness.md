# Repository preparation — 15–16 October 2026

This is a historical bootstrap audit. PRs #1 and #2 have since merged, all five
owner branches exist, and the root agent instruction files were removed.
See [current synchronization/protection status](branch-sync.md) and
[Hassan's next task](../research/hassan-gebril/Hassan.md). Old approval steps below describe the
original publication only, not an outstanding request to repeat it.

## Publication authorization — 16 October 2026

The human requester explicitly authorized creating `hassan-gebril` from the
verified `main` commit, applying this scaffold, committing/pushing the branch and
opening a draft PR. The authenticated GitHub account is `HassanG04`; the API
confirmed a private repository and admin/write access. This grants no instruction
to change access controls, merge, or publish the five research issues.

An isolated owner checkout was created from
`6709cc44d55714c9fdb996498496e29a91af4543`, and all 41 approved package files were
verified byte-for-byte after applying the patch. Git's automatic text line-ending
conversion was normalized back to the reviewed bytes. The original main checkout
and existing science assets remain unchanged. The draft PR records the resulting
commit and GitHub check status; the sections below preserve the preparation audit.

## Task and scope

**Task ID:** REPO-01 (local preparation; no GitHub issue number assigned).  
**Requester / owner lane:** Hassan / `hassan-gebril` for the proposed review branch.  
**Feature scope:** repository foundation supporting F1–F13; no scientific implementation.  
**Instruction:** read the project Markdown thoroughly and start preparing
[HassanG04/AI_in_Space](https://github.com/HassanG04/AI_in_Space).

Inputs were all twelve original Markdown files in `Work`, the adjacent checkout's
README/history, the original 13-feature notes, and all twelve pages of the proposal.
The source documents are preserved under [references](../references/README.md).
Embedded launch prompts were read as examples, not executed as new user requests.

Acceptance for this increment: preserve existing history/data, restore the missing
documentation scaffold, correct stale branch guidance, supply offline validation
and a dry-run branch helper, prepare five source issues, and record the exact
admin actions still needed. Output paths: root governance docs, `.github/`,
`docs/`, `scripts/`, `tests/` and `docs/research/` in this preparation folder.

## Project understanding

NVIP has two scientific journeys on a shared provenance and Bronze/Silver/Gold
foundation: dated NASA imagery comparison/change annotations, and Kepler/TESS
light curves with candidate confidence and a separate follow-up priority score.
Azure is the proposed target; [pipeline.md](../pipeline.md) allows a documented
local proof while resources are unapproved. The source feasibility gate precedes
models and broad UI work. Same-area image evidence and real candidate/light-curve
joins are the first critical dependencies. Source IDs, units, quality flags,
observation/retrieval dates and lineage must survive every transformation.

The five lanes are Fares Hesham (F1–F2), Hassan (F3–F5), Fares Ahmed (F6/F8), Zeina
(F7) and Shahd (F9–F13). Shahd's accessibility baseline starts early; advanced
collaboration, simulator and product monetization are outside this bootstrap.
The proposed source gate is 22 October, MVP 3 December and final review 24 December
2026; dates still require human confirmation.

## Observed repository state before publication

| Item | Observation |
|---|---|
| Preparation folder | `Work`; no `.git` directory, no local branch/remotes |
| Existing sibling checkout | `../AI_in_Space`; clean working tree, checked out on `main` |
| Origin | `https://github.com/HassanG04/AI_in_Space.git` |
| Live default branch and HEAD | `main`, `6709cc44d55714c9fdb996498496e29a91af4543` |
| Live remote heads | Only `main` observed; no engineer branches |
| History | Three commits: initial; proposal/README; initial datasets/data links |
| Existing assets | Root proposal PDF; three CSV catalogs (about 3.7–4.2 MB each); data-links document |
| GitHub web access | Anonymous fetch returned 404; authenticated Git read succeeded. Visibility is unverified. |
| Accounts and settings | At preparation time, identity/settings were unverified; publication account and visibility are now confirmed above. Engineer handles, plan and enforced rules remain unverified. |

Read-only recheck on 16 October confirmed the same clean checkout, default branch,
commit and single remote head. Local preparation remains separate from that checkout.

During preparation, no files were edited in the existing checkout and no commit,
push, branch creation, issue publication, invitation, protection change or PR occurred.
Existing CSVs were inventoried by path/size only; their scientific suitability
and provenance were not validated. Their existing tracked state is preserved.

## Prepared changes

- `.gitignore` and `.gitattributes` for credentials, generated assets and portable text.
- `.github/workflows/docs-ci.yml`: read-only token, no stored checkout credentials,
  pinned official action commits, bounded runtime, docs and helper tests.
- PR template, structured issue form and inactive `CODEOWNERS.example` with the
  admin placeholder retained until a real account is confirmed.
- `scripts/validate_docs.py`: required files, owner branch names, local inline
  Markdown link targets and unresolved active CODEOWNERS placeholder checks.
- `scripts/setup_branches.py` and shell wrapper: read-only default; human-admin
  apply creates missing owner refs from verified remote main; no main update,
  force push or deletion. See [limitations](../github.md).
- Reconstructed [Hassan plan](../research/hassan-gebril/Hassan.md), original references with hashes,
  source template, owner research directories, five [issue drafts](../issues/README.md),
  and the original launch prompt documentation, now retired from the working
  tree. Historical versions remain available in Git.
- Root README and GitHub guidance now identify the existing repository and avoid
  reinitializing its history. No shared science/API field was changed.

## Verification plan and boundaries

Run with Python 3.10+ (CI uses 3.12):

```text
python scripts/validate_docs.py
python -m unittest discover -s tests -v
bash -n scripts/setup_branches.sh
python scripts/setup_branches.py --repo ../AI_in_Space
```

The final command is a dry run against the existing checkout; it must not change
refs, fetch objects, switch branches or edit files. Tests use synthetic Git
responses to check existing-head preservation, repeat apply, wrong/multiple
remotes, unsafe config, missing main, extra heads, dirty worktrees, remote changes
and server refusal. Link tests cover missing/encoded/outside-root paths.

Documentation validation does not inspect external availability, heading anchors,
all possible Markdown syntax, scientific correctness or GitHub settings. Apply
is tested with synthetic responses only; no real remote push has been performed.

A review ZIP, complete patch and hash manifest are generated locally under ignored
`output/repository-preparation/`. The patch was checked against a temporary snapshot
of the observed commit, and documentation validation passed with the prepared
files overlaid on that snapshot. Existing PDF/data bytes are preserved. These
review outputs and temporary validation dependencies must not be committed.

## Exact next publication step for human approval

1. Confirm authorization to create/use `hassan-gebril` for this bootstrap PR and
   the account that will publish it. Other member handles and the designated admin
   are needed for assignment/access policy, but do not block drafting the PR.
2. Review this local scaffold and authorize its commit/push as one bootstrap PR on
   `hassan-gebril`. The existing checkout is on `main`; the agent must not switch or
   edit it without that explicit branch instruction. Prefer a separate authorized
   checkout from the current remote main; never reinitialize or replace history.
3. Transfer only the prepared root Markdown files, `.gitignore`, `.gitattributes`,
   `.github/`, `docs/`, `scripts/`, `tests/` and `docs/research/`. Preserve the existing
   root PDF and all `data/` contents; exclude caches and temporary files.
4. Run the checks, inspect the staged diff, then commit/push the authorized owner
   branch and open a draft PR. No direct `main` writes or automatic merge.
5. Human admin reviews access controls and completes the remaining branch setup
   from a reviewed clean checkout, starting with the dry run. Bootstrap must run
   without concurrent branch writers. Existing owner heads are kept as-is.
6. Confirm the first GitHub Actions run before selecting its actual `validate`
   check under workflow `docs` as required (UI may display `docs / validate`).
   Activate CODEOWNERS only with a confirmed real account and working review policy.
7. Publish the five issue drafts once reviewed and usernames confirmed. Record
   source acceptance evidence in each owner directory; do not mark G1 complete.

Repository rules reserve access changes, branch protections and merges for the
human administrator. A sole admin who authors a PR cannot independently approve
their own PR; arrange a qualified human reviewer and test the intended code-owner
policy instead of claiming self-approval satisfies it.

## Admin security checks still required

GitHub's [protected-branch documentation](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
explains that available push restrictions depend on ownership/plan. This report
does not establish which controls this account supports. Verify settings before
granting writers access; use the fork workflow in [github.md](../github.md) if
owner-specific restrictions cannot be enforced.

Record actual tests with a non-admin account: own-branch update succeeds;
another owner's branch update fails; direct main update fails; unauthorized merge
still fails after approval; force-push and deletion are blocked. Review trusted
admin exceptions and branch creation policy. This preparation has not executed
these tests and does not claim the repository is protected.

The workflow follows GitHub's [secure-use guidance](https://docs.github.com/en/actions/reference/security/secure-use)
with immutable action SHAs and minimal permissions; it does not use deployment
credentials, billing services or automatic publication.
