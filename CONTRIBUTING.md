# Branch workflow

Use the existing owner branches. Do not create a branch for a feature, fix, integration or release. Do all work on Hassan’s behalf on `hassan-gebril`. Each teammate continues on their assigned branch.

1. Fetch the current remote branches. Preserve uncommitted work in existing checkouts.
2. Compare every remote branch with `main`. Review each contributor’s changes and run the tests that cover them. Resolve conflicts on an existing owner branch.
3. Test the combined changes on `hassan-gebril`. Open a pull request from that branch into `main` when the work is final. Merge the tested commit after its checks pass.
4. Before updating any owner branch from `main`, confirm that every reviewed branch tip is an ancestor of `main`. If a branch has moved, review and test the new commits first. Fast-forward the owner branches and verify the resulting commits.
5. Keep `main` and all five owner branches. Retire an obsolete branch only after its tip is included in `main`, its pull requests are closed, and its remote tip still matches the one that was reviewed.
