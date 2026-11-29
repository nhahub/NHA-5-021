#!/usr/bin/env python3
"""Admin helper: inspect by default; --apply creates missing owner branches."""

import argparse
from pathlib import Path
import re
import subprocess
import sys

BRANCHES = ("fares-ahmed", "fares-hesham", "hassan-gebril", "shahd-usama", "zeina-emad")
REPOSITORY = "HassanG04/AI_in_Space"
ALLOWED_URLS = {
    f"https://github.com/{REPOSITORY}", f"https://github.com/{REPOSITORY}.git",
    f"git@github.com:{REPOSITORY}.git", f"ssh://git@github.com/{REPOSITORY}.git",
}


def git(repo, *args):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                            text=True, timeout=120, check=False)
    if result.returncode:
        # Do not echo stderr: configured remotes/errors may contain credentials.
        raise RuntimeError(f"Git {args[0]} failed (exit {result.returncode}); inspect locally.")
    return result.stdout.strip()


def check_origin(repo):
    fetch = git(repo, "remote", "get-url", "--all", "origin").splitlines()
    push = git(repo, "remote", "get-url", "--push", "--all", "origin").splitlines()
    if len(fetch) != 1 or len(push) != 1 or any(url not in ALLOWED_URLS for url in fetch + push):
        raise RuntimeError(f"Expected one fetch and one push URL for {REPOSITORY}; refusing.")
    # Custom push mappings, mirror and URL rewriting can redirect an otherwise safe command.
    config = git(repo, "config", "--list", "--name-only").lower().splitlines()
    if any(key in {"remote.origin.mirror", "remote.origin.push"} or
           (key.startswith("url.") and key.endswith((".insteadof", ".pushinsteadof")))
           for key in config):
        raise RuntimeError("Custom push/mirror/URL rewrite configuration requires manual admin review.")


def read_heads(repo):
    output = git(repo, "ls-remote", "--heads", "origin")
    heads = {}
    for line in output.splitlines():
        sha, ref = line.split()
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha) or not ref.startswith("refs/heads/"):
            raise RuntimeError("Unexpected remote ref response; refusing.")
        heads[ref.removeprefix("refs/heads/")] = sha
    if "main" not in heads:
        raise RuntimeError("Remote main is missing. Admin must initialize it first.")
    extra = set(heads) - {"main", *BRANCHES}
    if extra:
        raise RuntimeError("Unexpected remote branches; admin must review (nothing will be deleted).")
    return heads


def setup(repo, apply=False):
    check_origin(repo)
    heads = read_heads(repo)
    missing = [branch for branch in BRANCHES if branch not in heads]
    base = heads["main"]
    print(f"Repository: {REPOSITORY}; remote main: {base}")
    for branch in BRANCHES:
        print(f"{'CREATE' if branch in missing else 'KEEP'} {branch}")
    if not apply:
        print("DRY RUN: no local or remote changes. Admin may run --apply after review.")
        return
    if not missing:
        print("All owner branches already exist; nothing changed.")
        return
    if git(repo, "status", "--porcelain"):
        raise RuntimeError("Working tree is not clean; refusing apply.")
    # Fetch only the accepted base object. Do not switch or create local branches.
    git(repo, "fetch", "--no-tags", "origin", base)
    check_origin(repo)
    if read_heads(repo) != heads:
        raise RuntimeError("Remote changed during planning; rerun the dry run.")
    # Admin runs bootstrap exclusively. Never update main, delete, or force a ref.
    git(repo, "-c", "push.followTags=false", "push", "--atomic", "--no-follow-tags", "origin",
        *(f"{base}:refs/heads/{branch}" for branch in missing))
    after = read_heads(repo)
    if after.get("main") != base or any(after.get(branch) != heads[branch] for branch in heads):
        raise RuntimeError("Existing heads changed concurrently; admin must inspect. No rollback attempted.")
    if any(after.get(branch) != base for branch in missing):
        raise RuntimeError("Branch creation could not be verified; admin must inspect.")
    print("Verified missing owner heads at the reviewed main commit. Permissions are NOT configured.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--apply", action="store_true", help="Human admin only: create missing remote heads")
    args = parser.parse_args()
    try:
        setup(args.repo.resolve(), args.apply)
    except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
