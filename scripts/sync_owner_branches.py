#!/usr/bin/env python3
"""Bring main into the five existing owner branches; dry run unless --apply."""

import argparse
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPOSITORY = "HassanG04/AI_in_Space"
BRANCHES = ("fares-ahmed", "fares-hesham", "hassan-gebril", "shahd-usama", "zeina-emad")
PREFIX = f"/repos/{REPOSITORY}"
VERIFY_DELAYS = (0, 1, 2, 4)


class APIError(RuntimeError):
    def __init__(self, status, method, path):
        self.status = status
        super().__init__(f"GitHub {method} {path}: HTTP {status}")


class GitHub:
    def __init__(self, token):
        self.token = token

    def request(self, method, path, payload=None):
        request = Request(
            "https://api.github.com" + path, method=method,
            data=None if payload is None else json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {self.token}",
                     "Accept": "application/vnd.github+json", "Content-Type": "application/json",
                     "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "NVIP-branch-sync"})
        try:
            with urlopen(request, timeout=30) as response:
                content = response.read()
                return response.status, json.loads(content) if content else None
        except HTTPError as error:
            # Response text can contain repository content; never log credentials/body.
            raise APIError(error.code, method, path) from None


def branch_sha(client, branch):
    _, data = client.request("GET", f"{PREFIX}/git/ref/heads/{branch}")
    sha = data["object"]["sha"]
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
        raise ValueError("Unexpected branch SHA")
    return sha


def behind(client, source, target):
    _, data = client.request("GET", f"{PREFIX}/compare/{source}...{target}")
    count = data["behind_by"]
    if type(count) is not int or count < 0:
        raise ValueError("Unexpected comparison result")
    return count


class VerificationError(RuntimeError):
    pass


def verify_update(client, source, branch):
    """Retry only reads: the ref/compare service may lag a completed merge."""
    detail = "unverified"
    for delay in VERIFY_DELAYS:
        if delay:
            time.sleep(delay)
        try:
            updated = branch_sha(client, branch)
            missing = behind(client, source, updated)
            if not missing:
                return updated
            detail = f"branch still reports {missing} missing main commits"
        except APIError as error:
            if error.status not in {404, 429, 500, 502, 503, 504}:
                raise
            detail = str(error)
        except (URLError, OSError):
            detail = "network error during verification"
        except (ValueError, KeyError, TypeError):
            detail = "invalid API response during verification"
    raise VerificationError(f"Unverified after {len(VERIFY_DELAYS)} reads: {detail}; inspect/rerun")


def synchronize(client, apply=False):
    # Pin one main snapshot per run; a later main push queues another run.
    source = branch_sha(client, "main")
    results = []
    for branch in BRANCHES:
        try:
            current = branch_sha(client, branch)
            missing = behind(client, source, current)
            if not missing:
                results.append((branch, "current", current))
                continue
            if not apply:
                results.append((branch, "would-update", current))
                continue
            # Server-side merge preserves branch work and refuses conflicts.
            # Never PATCH/reset refs, force-push, delete branches or merge PRs.
            try:
                status, _ = client.request("POST", f"{PREFIX}/merges", {
                    "base": branch, "head": source,
                    "commit_message": f"chore: sync main into {branch}"})
            except (URLError, OSError):
                # The server may have merged before the connection failed.
                # Confirm through reads only; never repeat the write blindly.
                updated = verify_update(client, source, branch)
                results.append((branch, "current", updated))
                continue
            if status not in (201, 204):
                raise ValueError("Unexpected merge response")
            updated = verify_update(client, source, branch)
            results.append((branch, "updated" if status == 201 else "current", updated))
        except APIError as error:
            state = {409: "conflict", 403: "blocked", 404: "missing"}.get(error.status, "failed")
            results.append((branch, state, f"{error}; owner/admin action required"))
        except VerificationError as error:
            results.append((branch, "failed", str(error)))
        except (URLError, OSError, ValueError, KeyError, TypeError):
            # A timeout after a merge can have an unknown outcome. Do not retry or
            # roll back blindly; a rerun re-reads the branch before any mutation.
            results.append((branch, "failed", "Network or invalid API response; inspect and rerun"))
    return source, results


def render_summary(source, results, apply):
    lines = [f"Main snapshot: `{source}`", "", "Mode: apply" if apply else "Mode: dry run",
             "", "| Branch | Result | Details |", "|---|---|---|"]
    lines.extend(f"| {branch} | {state} | {details} |" for branch, state, details in results)
    lines.extend(["", "Conflicts or access failures need owner/admin attention; other branches continue.",
                  "This synchronizes Git history, not scientific correctness or CI validation."])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if os.environ.get("GITHUB_REPOSITORY", REPOSITORY) != REPOSITORY:
        parser.error("This helper is restricted to HassanG04/AI_in_Space")
    if os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("GITHUB_REF") != "refs/heads/main":
        parser.error("Workflow execution is allowed only from main")
    token = os.environ.get("GH_TOKEN")
    if not token:
        parser.error("GH_TOKEN is required; do not store it in a file")
    try:
        source, results = synchronize(GitHub(token), apply=args.apply)
    except (APIError, URLError, OSError, ValueError, KeyError, TypeError):
        print("Unable to read main; no owner updates attempted.", file=sys.stderr)
        return 1
    report = render_summary(source, results, args.apply)
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
            summary.write(report)
    return int(any(state not in {"current", "updated", "would-update"} for _, state, _ in results))


if __name__ == "__main__":
    sys.exit(main())
