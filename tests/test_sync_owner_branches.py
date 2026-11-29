"""SYNTHETIC TEST FIXTURE: GitHub branch histories and responses, no NASA data."""

import importlib.util
import io
import os
from pathlib import Path
from contextlib import redirect_stderr
import unittest
from unittest.mock import patch
from urllib.error import URLError

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sync_owner_branches", ROOT / "scripts/sync_owner_branches.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)
MAIN = "a" * 40
OLD = "b" * 40
MERGED = "c" * 40


class FakeGitHub:
    def __init__(self, *, missing=2, error=None, no_content=False, retain_work=False, verify=True):
        self.refs = {"main": MAIN, **{b: OLD for b in sync.BRANCHES}}
        self.missing = missing
        self.error = error
        self.no_content = no_content
        self.retain_work = retain_work
        self.verify = verify
        self.calls = []

    def request(self, method, path, payload=None):
        self.calls.append((method, path, payload))
        if "/git/ref/heads/" in path:
            branch = path.rsplit("/", 1)[1]
            if branch not in self.refs:
                raise sync.APIError(404, method, path)
            return 200, {"object": {"sha": self.refs[branch]}}
        if "/compare/" in path:
            source, target = path.rsplit("/", 1)[1].split("...")
            assert source == MAIN
            return 200, {"behind_by": 0 if target in {MAIN, MERGED} else self.missing}
        if method == "POST" and path.endswith("/merges"):
            branch = payload["base"]
            assert branch in sync.BRANCHES and branch != "main"
            assert payload["head"] == MAIN
            if self.error and branch == sync.BRANCHES[0]:
                raise self.error
            if self.verify:
                self.refs[branch] = MERGED if self.retain_work else MAIN
            return (204, None) if self.no_content else (201, {"sha": self.refs[branch]})
        raise AssertionError((method, path, payload))


class SyncTests(unittest.TestCase):
    def setUp(self):
        sleeper = patch.object(sync.time, "sleep")
        self.sleep = sleeper.start()
        self.addCleanup(sleeper.stop)

    def test_dry_run_is_read_only(self):
        client = FakeGitHub()
        source, rows = sync.synchronize(client)
        self.assertEqual(source, MAIN)
        self.assertTrue(all(row[1] == "would-update" for row in rows))
        self.assertTrue(all(call[0] == "GET" for call in client.calls))

    def test_branch_that_contains_main_is_unchanged(self):
        client = FakeGitHub(missing=0)
        _, rows = sync.synchronize(client, apply=True)
        self.assertTrue(all(row[1] == "current" for row in rows))
        self.assertTrue(all(call[0] == "GET" for call in client.calls))

    def test_fast_forward_updates_only_owner_branches(self):
        client = FakeGitHub()
        _, rows = sync.synchronize(client, apply=True)
        self.assertTrue(all(row[1] == "updated" for row in rows))
        writes = [call for call in client.calls if call[0] != "GET"]
        self.assertEqual({call[2]["base"] for call in writes}, set(sync.BRANCHES))
        self.assertTrue(all(call[0] == "POST" and call[1].endswith("/merges") for call in writes))
        self.assertEqual(client.refs["main"], MAIN)

    def test_diverged_branch_uses_merge_and_preserves_its_result(self):
        client = FakeGitHub(retain_work=True)
        _, rows = sync.synchronize(client, apply=True)
        self.assertTrue(all(row[2] == MERGED for row in rows))
        self.assertEqual(client.refs["main"], MAIN)

    def test_concurrent_already_merged_response_is_verified(self):
        _, rows = sync.synchronize(FakeGitHub(no_content=True), apply=True)
        self.assertTrue(all(row[1] == "current" for row in rows))

    def test_conflict_and_permission_failure_leave_branch_and_continue(self):
        for status, expected in ((409, "conflict"), (403, "blocked"), (422, "failed")):
            with self.subTest(status=status):
                client = FakeGitHub(error=sync.APIError(status, "POST", "/merges"))
                _, rows = sync.synchronize(client, apply=True)
                self.assertEqual(rows[0][1], expected)
                self.assertEqual(client.refs[sync.BRANCHES[0]], OLD)
                self.assertTrue(all(row[1] == "updated" for row in rows[1:]))

    def test_missing_branch_is_not_created(self):
        client = FakeGitHub()
        del client.refs[sync.BRANCHES[0]]
        _, rows = sync.synchronize(client, apply=True)
        self.assertEqual(rows[0][1], "missing")
        self.assertNotIn(sync.BRANCHES[0], client.refs)

    def test_unknown_mutation_outcome_is_not_retried(self):
        client = FakeGitHub(error=URLError("timeout"))
        _, rows = sync.synchronize(client, apply=True)
        self.assertEqual(rows[0][1], "failed")
        writes = [call for call in client.calls if call[0] == "POST" and call[2]["base"] == sync.BRANCHES[0]]
        self.assertEqual(len(writes), 1)

    def test_unsuccessful_verification_is_reported(self):
        _, rows = sync.synchronize(FakeGitHub(verify=False), apply=True)
        self.assertTrue(all(row[1] == "failed" for row in rows))
        self.assertTrue(all("4 reads" in row[2] for row in rows))

    def test_stale_ref_after_successful_merge_is_rechecked_without_second_write(self):
        client = FakeGitHub()
        request = client.request
        stale_reads = set()

        def lagged(method, path, payload=None):
            if "/git/ref/heads/" in path:
                branch = path.rsplit("/", 1)[1]
                if branch != "main" and client.refs[branch] == MAIN and branch not in stale_reads:
                    stale_reads.add(branch)
                    return 200, {"object": {"sha": OLD}}
            return request(method, path, payload)

        with patch.object(client, "request", side_effect=lagged):
            _, rows = sync.synchronize(client, apply=True)
        self.assertTrue(all(row[1] == "updated" for row in rows))
        self.assertEqual(len(stale_reads), 5)
        self.assertEqual(sum(call[0] == "POST" for call in client.calls), 5)

    def test_transient_verification_failures_recover(self):
        for failure in (URLError("timeout"), sync.APIError(503, "GET", "/compare"),
                        sync.APIError(404, "GET", "/compare")):
            with self.subTest(failure=failure):
                client = FakeGitHub()
                request = client.request
                failures = []

                def transient(method, path, payload=None):
                    if "/compare/" in path and path.endswith(MAIN) and not failures:
                        failures.append(True)
                        raise failure
                    return request(method, path, payload)

                with patch.object(client, "request", side_effect=transient):
                    _, rows = sync.synchronize(client, apply=True)
                self.assertTrue(all(row[1] == "updated" for row in rows))
                self.assertEqual(sum(call[0] == "POST" for call in client.calls), 5)

    def test_lost_merge_response_is_confirmed_without_repeating_write(self):
        client = FakeGitHub()
        request = client.request

        def lost_response(method, path, payload=None):
            result = request(method, path, payload)
            if method == "POST":
                raise URLError("connection lost after server merged")
            return result

        with patch.object(client, "request", side_effect=lost_response):
            _, rows = sync.synchronize(client, apply=True)
        self.assertTrue(all(row[1] == "current" for row in rows))
        self.assertEqual(sum(call[0] == "POST" for call in client.calls), 5)

    def test_denied_verification_is_not_retried(self):
        client = FakeGitHub()
        with patch.object(client, "request", side_effect=sync.APIError(403, "GET", "/ref")), \
                self.assertRaises(sync.APIError):
            sync.verify_update(client, MAIN, sync.BRANCHES[0])
        self.sleep.assert_not_called()

    def test_missing_main_stops_before_any_write(self):
        client = FakeGitHub()
        del client.refs["main"]
        with self.assertRaises(sync.APIError):
            sync.synchronize(client, apply=True)
        self.assertTrue(all(call[0] == "GET" for call in client.calls))

    def test_workflow_cannot_run_from_other_branch_or_repository(self):
        for env in ({"GITHUB_REPOSITORY": "other/repo"},
                    {"GITHUB_ACTIONS": "true", "GITHUB_REF": "refs/heads/fares-ahmed"}):
            with self.subTest(env=env), patch.dict(os.environ, env, clear=True), \
                    patch("sys.argv", ["sync_owner_branches.py", "--apply"]), \
                    redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                sync.main()

    def test_failed_sync_returns_nonzero_and_reports_branch(self):
        from contextlib import redirect_stdout
        client = FakeGitHub(error=sync.APIError(409, "POST", "/merges"))
        output = io.StringIO()
        with patch.dict(os.environ, {"GH_TOKEN": "synthetic"}, clear=True), \
                patch("sys.argv", ["sync_owner_branches.py", "--apply"]), \
                patch.object(sync, "GitHub", return_value=client), redirect_stdout(output):
            self.assertEqual(sync.main(), 1)
        self.assertIn("fares-ahmed | conflict", output.getvalue())


if __name__ == "__main__":
    unittest.main()
