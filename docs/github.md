# GitHub Repository Setup & Governance — NVIP

**For:** repository administrator, all five engineers, Codex, and Antigravity.  
**Desired result:** a clean GitHub repository with `main` protected plus **exactly five named long-lived engineer branches**; each engineer contributes only through their own branch, and **only the designated admin performs a merge into `main`**.

> **Security reality:** Branch names, an `AGENTS.md` file, CODEOWNERS, and “do not push” instructions are **not access controls**. Enforce restrictions on GitHub. GitHub capabilities differ across personal vs organization repositories and paid/private vs public plans. A requirement that *each writer can push only to their specific branch* needs per-branch write restrictions / appropriate rulesets where supported, or a **fork-based alternative**. Requiring an admin's PR approval alone does **not** prevent another write user from clicking Merge after approval.

**Verified on 21 October 2026:**
[HassanG04/AI_in_Space](https://github.com/HassanG04/AI_in_Space) is private,
`HassanG04` has admin access, and all six intended branches exist. Automatic
main-to-owner synchronization is installed. All branches report `protected: false`;
GitHub rejects protection/ruleset access until the plan or visibility supports it.
Rechecked on 20 November 2026 with repository administrator access: both APIs
returned HTTP 403, requiring GitHub Pro or a public repository. Main protection
is **not enabled**. The owner must choose an eligible plan or visibility before
the requested rules can be applied; CI and branch synchronization are not access protection.

The prepared [main protection payload](setup/main-protection.json) requires a
pull request, one approval from someone other than the last pusher, fresh approval
after changes, an up-to-date passing `validate` check, and resolved conversations.
It covers administrators and disallows force pushes and deletion. It permits
merge commits. This payload is **prepared, not applied**: when the plan supports
private-repository protection, an administrator can apply it with
`PUT /repos/HassanG04/AI_in_Space/branches/main/protection`, then verify the returned
rule. Do not treat this file or workflow checks as enforced protection.
See the [current audit](setup/branch-sync.md). The restrictions below are
the intended design, not enforced access controls. Collaborator identities remain
unverified. Do not repeat the new-repository initialization example.

## 1. Accounts and branch-to-person mapping

| Human owner | Assigned branch | Instruction file | GitHub login |
|---|---|---|---|
| Fares Ahmed | `fares-ahmed` | [FaresAhmed.md](research/fares-ahmed/FaresAhmed.md) | **ADMIN TO FILL** |
| Fares Hesham | `fares-hesham` | [Fareshesham.md](research/fares-hesham/Fareshesham.md) | **ADMIN TO FILL** |
| Hassan Gebril | `hassan-gebril` | [Hassan.md](research/hassan-gebril/Hassan.md) | `HassanG04` |
| Shahd Usama | `shahd-usama` | [Shahd.md](research/shahd-usama/Shahd.md) | **ADMIN TO FILL** |
| Zeina Emad | `zeina-emad` | [Zeina.md](research/zeina-emad/Zeina.md) | **ADMIN TO FILL** |
| Repository administrator | `main` (merge/release authority) | This file | `HassanG04` |

Do not confuse *Fares Ahmed* with *Fares Hesham*: they have distinct features and branches. Do not manufacture GitHub handles from names.

## 2. Repository files: initial commit

```text
NVIP/
├── README.md                 # Public project home and setup
├── pipeline.md               # Unified data/ML/agent pipeline
├── roadmap.md                # Proposed dates, gates and priorities
├── github.md                 # This governance and setup document
├── FaresAhmed.md             # Features 6, 8
├── Fareshesham.md            # Features 1, 2
├── Hassan.md                 # Features 3, 4, 5
├── Shahd.md                  # Features 9, 10, 11, 12, 13
├── Zeina.md                  # Feature 7
├── docs/
│   ├── templates/source-investigation.md
│   └── references/          # Provided project proposal and features
├── research/                 # Each member stores verified source findings
├── scripts/
│   ├── setup_branches.sh     # Admin-only, dry-run by default
│   ├── sync_owner_branches.py # Automatic main-to-owner updates
│   └── validate_docs.py
└── .github/
    ├── workflows/docs-ci.yml
    ├── PULL_REQUEST_TEMPLATE.md
    └── CODEOWNERS.example    # Administrator substitutes real handle first
```

This is a **documentation/research scaffold**, not a completed runnable application. Future code structure is negotiated in [`pipeline.md`](pipeline.md); do not invent a working web/API pipeline in the README.

## 3. One-time initialization (admin only)

Prerequisites: install Git; optionally GitHub CLI (`gh`); authenticate your **own** admin account; set correct `origin` URL; ensure `main` exists and has the initial files. Works from ChatGPT's **desktop app**, a terminal, VS Code, Codex CLI or Antigravity—no requirement to run ChatGPT in a browser. GitHub repo settings may still need GitHub's website or a properly authenticated API/CLI session.

Create the empty repo in your GitHub account/organization. If `gh` is installed and you are authorized, one possible path is:

```bash
# Run this from this project's files folder. Choose OWNER and VISIBILITY intentionally.
git init -b main
git add .
git commit -m "docs: initialize NVIP project governance and research scaffold"

# Example only. Replace OWNER and use public/private as appropriate.
# gh repo create OWNER/NVIP --private --source=. --remote=origin --push

# Or connect the existing GitHub repository:
git remote add origin <GITHUB_REPOSITORY_URL>
git push -u origin main
```

**Do not run both repo-creation paths.** If the repo already has commits, fetch and inspect them instead of force pushing or replacing history. An AI agent **must stop and request admin approval** before creating a remote repository, configuring access, or pushing.

### Create the five engineer branches

`scripts/setup_branches.sh` wraps the cross-platform Python helper (Python 3.10+).
Both default to a read-only dry run and accept `--apply` for real execution.
After reviewing the existing `main`, **admin** executes:

```bash
bash scripts/setup_branches.sh           # inspect dry run
bash scripts/setup_branches.sh --apply   # create/push missing branches

git ls-remote --heads origin
```

On Windows without Git Bash, use `python scripts/setup_branches.py` and, only
after admin review, `python scripts/setup_branches.py --apply`.

The helper verifies the exact supplied repository for fetch and push, rejects
unexpected branches or custom push/mirror/URL-rewrite configuration, and skips
existing owner branches. It reads the live remote `main` SHA, fetches that object
only on apply, rechecks refs, and pushes missing heads atomically without deleting,
force-pushing, changing local branches or updating `main`. Apply requires a clean
checkout. Run bootstrap exclusively: ordinary Git pushes cannot guarantee that a
concurrent creator will not race the final check. Inspect remote heads on any
failure; there is no automatic rollback. It does not configure permissions;
complete the next section **before inviting engineers**.

## 4. Server-side restrictions — must configure

**Recommended:** use an **organization-owned repository** with a GitHub plan and settings that actually expose branch restrictions for your repository's visibility. Use one admin-only GitHub team/role and separate one-person teams or named individual writers as supported. Confirm available controls under **Settings → Rules → Rulesets** or **Settings → Branches**.

### `main`: only the admin may update/merge

Set a branch ruleset / branch protection on `main` with:

1. Require **pull request** before merging; require at least one review, resolve conversations, and require the `docs / validate` CI status once first run has completed; add future unit/integration checks when they exist.
2. Block force pushes and deletion; disallow non-admin bypasses; enable stale-review dismissal / last-push approval if practical.
3. **Critically**, limit **updates/merges into `main`** to the admin (or a **single-member admin team**), through a ruleset **Restrict updates** / allowlist bypass configured *for pull requests only*, or equivalent tested policy. Review the policy carefully; broad “admins”, “write” or “maintain” roles in a bypass list can expand access beyond one person.
4. Configure `.github/CODEOWNERS` only after replacing `ADMIN_GITHUB_HANDLE` in `.github/CODEOWNERS.example` with the *real* GitHub handle; require code-owner review for code paths if available. **CODEOWNERS is advisory unless repository settings require it**, and even required approval does **not** by itself enforce who clicks Merge.
5. **Test** with a non-admin engineer account: direct push and unauthorized merge to `main` must both fail, including after a PR has been approved. If they do not fail, the desired admin-only policy is **not implemented**.

**If the platform settings cannot enforce admin-only updates on `main`:** remove collaborators' shared-repo write permission and accept contributions via fork PRs. Only the admin has write access to upstream and merges there. This is the strongest simple fallback.

### Five engineer branches: owner-specific pushes

For each of `fares-ahmed`, `fares-hesham`, `hassan-gebril`, `shahd-usama`, `zeina-emad`:

- Create a separate *exact-branch* restriction that permits branch updates from **only that member plus any necessary administrator**. In supported organization branch-protection settings, use **Restrict who can push to matching branches** and an explicit username/team allowlist; or a ruleset whose `Restrict updates` exception/bypass list is limited to that owner. Test behavior before declaring success.
- Block force pushes and deletion, including accidental branch cleanup; keep direct commits on **their own** working branch allowed (do not require PRs just to update personal work branch unless intentional).
- Test using the engineer's credentials: their own branch update succeeds; another engineer's branch update fails; `main` update/merge fails.
- Protect against branch-name variants/unexpected new branches with a documented policy; if strict “only five” is essential, restrict branch creations/permissions too. Repository admins may retain inherent exception rights, so document them as trusted actors.

**GitHub plan caveat:** GitHub documentation states push restrictions are available for public repos owned by Free organizations and for organization repositories on Team/Enterprise tiers; not every personal/private repository plan has the same actor allowlist. Check live GitHub settings rather than treating this file as proof the option exists. If unavailable, use **forks**, not an unenforced pledge.

### Recommended fallback: forks (if branch isolation unsupported)

- Give each engineer **read/triage access**, not shared-repo write access; each forks NVIP and owns a branch with their assigned name **in their fork**.
- Each opens a PR from `their-fork:<assigned-branch>` into `upstream:main`.
- Admin alone retains write/merge authority on upstream `main` and can reject cross-owned changes. This **does not produce five writable branches in upstream**, so if the exact five upstream branches are non-negotiable, use supported organization restrictions instead.

## 5. Contributor routine

```bash
git clone <GITHUB_REPOSITORY_URL>
cd NVIP
git fetch origin
git switch --track origin/<ASSIGNED_BRANCH>
# Make a small change scoped to the assigned issue.
python scripts/validate_docs.py
git status
git add <ONLY_FILES_YOU_CHANGED>
git commit -m "feat(<lane>): explain change"
git push origin <ASSIGNED_BRANCH>

# Optional: when authorized, open a draft PR.
gh pr create --base main --head <ASSIGNED_BRANCH> --draft \
  --title "[F#] concise scope" --body-file .github/PULL_REQUEST_TEMPLATE.md
```

**Long-lived branches:** the [sync workflow](setup/branch-sync.md) brings main
into all five owner branches after each main push. Before working, fetch origin
and fast-forward your clean local branch from its remote owner branch. Preserve
any local commits by merging if it has diverged. Conflicts require inspection and
resolution. Never force-push to make a branch appear current. Ensure each PR
contains only the intended new delta.

The user requested automatic updates from main. Once its PR is human-merged,
[`sync-owner-branches.yml`](../.github/workflows/sync-owner-branches.yml) brings main
into the five owner branches after each main update. It preserves unique commits,
leaves conflicts for owners, and reports permission failures without bypassing
rules. It does not merge PRs or update main. Follow the
[runbook](setup/branch-sync.md), including its CI and protection limitations.

## 6. Pull request and admin review policy

A PR description must link an issue, feature ID(s), exact dataset source/sample evidence, changed interface contracts, tests executed/results, screenshot/demo where UI changed, known limitations and downstream reviewers affected. Template: [`.github/PULL_REQUEST_TEMPLATE.md`](../.github/PULL_REQUEST_TEMPLATE.md).

**No one except the admin merges or closes cross-owner work without agreement.** Admin verifies:

- Correct source/head branch, expected author and no unauthorized file overwrites.
- No `.env`, API keys, cloud secrets or huge raw datasets committed; GitHub Actions use least privilege.
- Correct scientific provenance, class imbalance evaluation, disclaimers, quality checks, data dictionary and no fabricated NASA content.
- Compatible contracts with consuming branches (especially `zeina-emad` → `fares-ahmed`).
- Required CI checks and reviews pass; findings resolved; final diff inspected.
- Only admin physically presses **Merge** or runs `gh pr merge`. Recommend squash merge after history inspection.

A CODEOWNERS requirement plus PR review is **not equivalent** to an admin-only merge rule. Enforcement should be verified by an actual permission test.

## 7. Codex × Antigravity collaboration without conflicts

| Step | Codex | Antigravity | Human owner |
|---|---|---|---|
| Scope | Turn accepted GitHub issue into implementation plan and tests | Review flow, scientific/UX constraints | Approves scope, branch and deliverables |
| Research | Make repeatable retrieval/validation scripts | Critique source evidence and user interactions | Checks real NASA samples |
| Build | Implement data/ML/API code within assigned paths | Produce UX/docs, or approved UI changes in **separate worktree** | Owns integration and commits |
| QA | Run tests, report exact pass/fail | Review usability, citations, accessibility, edge cases | Decide readiness |
| PR | Draft change summary; cannot claim deployment | Leave review/handoff notes | Open PR and request admin review |
| Merge | **Never** on `main` | **Never** on `main` | Admin only |

**Git worktrees example** (on one machine; only one worktree may check out a given branch unless special handling):

```bash
git worktree add ../NVIP-fares-ahmed fares-ahmed
# If both agents assist this same owner, use separate *working directories* and
# serialize writes on the branch; do not let both agents commit simultaneously.
```

If an agent cannot see the other agent's chat or filesystem, write the handoff into the repo (issue/PR or a short evidence file) first. Do not assume automated agent-to-agent synchronization.

## 8. GitHub admin bootstrap checklist

- [ ] Confirm repository OWNER/name/visibility and one admin account.
- [ ] Initialize + push `main`; confirm the 13-feature docs/references are in the repo.
- [ ] Run the branch-setup script after dry-run, verify five heads.
- [ ] Populate actual usernames, `.github/CODEOWNERS` (remove `.example`) and team invites.
- [ ] Configure + **test** admin-only `main` merges and per-branch engineer pushes.
- [ ] Enable `docs / validate` required status after a successful Actions run.
- [ ] Create 5 owner-scoped source-feasibility issues and approve W1 research plan.
- [ ] Record whether cloud deployment, private data, or API keys are authorized.

## 9. GitHub documentation (verify against current account plan)

- [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
- [Managing a branch protection rule](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/managing-a-branch-protection-rule)
- [Available rules for rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- [Creating rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository)
- [CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)

**External actions status:** this starter kit **does not** create the remote GitHub repository, assign user permissions, or install protections. These require credentials/administrator decisions and must be verified on GitHub before engineers work.
