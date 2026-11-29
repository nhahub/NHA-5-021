"""SYNTHETIC TEST FIXTURE: filesystem and Git responses; no NASA records."""

from contextlib import redirect_stdout
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


docs = load("validate_docs")
branches = load("setup_branches")
BASE = "a" * 40
EXISTING = "b" * 40


class DocumentationTests(unittest.TestCase):
    def test_scaffold_without_retired_agent_files_passes_but_dangling_link_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in docs.REQUIRED:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("SYNTHETIC TEST FIXTURE", encoding="utf-8")
            for branch, filename in docs.OWNERS.items():
                (root / filename).write_text(f"`{branch}`", encoding="utf-8")
                (root / "docs/research" / branch).mkdir(parents=True, exist_ok=True)
            self.assertFalse((root / "AGENTS.md").exists())
            self.assertFalse((root / "ANTIGRAVITY.md").exists())
            self.assertEqual(docs.validate(root), [])
            (root / "README.md").write_text("[retired](AGENTS.md)", encoding="utf-8")
            self.assertTrue(any("missing link target: AGENTS.md" in error
                                for error in docs.validate(root)))

    def test_missing_required_files_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            errors = docs.validate(Path(directory))
            self.assertTrue(any("README.md" in error for error in errors))
            self.assertTrue(any("research/hassan-gebril" in error for error in errors))

    def test_encoded_paths_and_fenced_examples(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "source file.md").write_text("source", encoding="utf-8")
            page = root / "README.md"
            page.write_text('[source](source%20file.md)\n[web](https://example.test)\n'
                            '```md\n[example](missing.md)\n```\n', encoding="utf-8")
            self.assertEqual(docs.validate_links(page, root), [])

    def test_broken_link_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            page = root / "README.md"
            page.write_text("[missing](no-file.md)", encoding="utf-8")
            self.assertIn("missing link target", docs.validate_links(page, root)[0])

    def test_links_outside_repository_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            page = root / "README.md"
            page.write_text("[outside](../private.md)", encoding="utf-8")
            self.assertIn("leaves repository", docs.validate_links(page, root)[0])

    def test_unresolved_active_codeowners_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".github").mkdir()
            (root / ".github/CODEOWNERS").write_text("* @ADMIN_GITHUB_HANDLE", encoding="utf-8")
            self.assertTrue(any("unresolved" in error for error in docs.validate(root)))

    def test_canonical_branch_is_not_a_stale_prefix(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "anti-gravity.md").write_text("My branch is hassan-gebril; never edit main.",
                                                 encoding="utf-8")
            self.assertFalse(any("stale Hassan" in error for error in docs.validate(root)))

    def test_old_branch_in_launch_prompt_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "anti-gravity.md").write_text("My branch is Hassan; never edit main.",
                                                 encoding="utf-8")
            self.assertTrue(any("stale Hassan" in error for error in docs.validate(root)))


class BranchHelperTests(unittest.TestCase):
    def setUp(self):
        output = redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def fake_git(self, *, dirty=False, remote=None, heads=None, changed=False,
                 push_fails=False, config="remote.origin.url"):
        state = dict(heads or {"main": BASE, "hassan-gebril": EXISTING})
        calls = []
        reads = 0

        def run(repo, *args):
            nonlocal reads
            calls.append(args)
            if args[0] == "remote":
                return remote or "https://github.com/HassanG04/AI_in_Space.git"
            if args[0] == "config":
                return config
            if args[0] == "ls-remote":
                reads += 1
                if changed and reads == 2:
                    state["main"] = "c" * 40
                return "\n".join(f"{sha}\trefs/heads/{name}" for name, sha in state.items())
            if args[0] == "status":
                return " M README.md" if dirty else ""
            if args[0] == "fetch":
                return ""
            if "push" in args:
                if push_fails:
                    raise RuntimeError("Synthetic server refusal")
                for arg in args:
                    if ":refs/heads/" in arg:
                        sha, name = arg.split(":refs/heads/")
                        state[name] = sha
                return ""
            raise AssertionError(f"Unexpected Git command: {args}")

        return run, calls, state

    def test_dry_run_never_fetches_or_pushes(self):
        run, calls, state = self.fake_git()
        with patch.object(branches, "git", side_effect=run):
            branches.setup(ROOT)
        self.assertFalse(any("push" in call or call[0] == "fetch" for call in calls))
        self.assertEqual(len(state), 2)

    def test_apply_skips_existing_heads_and_never_pushes_main(self):
        run, calls, state = self.fake_git()
        with patch.object(branches, "git", side_effect=run):
            branches.setup(ROOT, apply=True)
            branches.setup(ROOT, apply=True)
        pushes = [call for call in calls if "push" in call]
        self.assertEqual(len(pushes), 1)
        self.assertIn("--atomic", pushes[0])
        self.assertFalse(any("--force" in arg or arg.endswith(":refs/heads/main") for arg in pushes[0]))
        self.assertEqual(state["hassan-gebril"], EXISTING)
        self.assertEqual(state["main"], BASE)
        self.assertEqual(set(state), {"main", *branches.BRANCHES})

    def test_wrong_repository_rejected(self):
        run, calls, _ = self.fake_git(remote="https://github.com/other/repo.git")
        with patch.object(branches, "git", side_effect=run), self.assertRaises(RuntimeError):
            branches.setup(ROOT, apply=True)
        self.assertFalse(any("push" in call for call in calls))

    def test_multiple_push_urls_rejected(self):
        url = "https://github.com/HassanG04/AI_in_Space.git"
        run, _, _ = self.fake_git(remote=f"{url}\n{url}")
        with patch.object(branches, "git", side_effect=run), self.assertRaises(RuntimeError):
            branches.setup(ROOT, apply=True)

    def test_mirror_and_rewrite_configuration_rejected(self):
        for config in ("remote.origin.mirror", "remote.origin.push", "url.hidden.pushinsteadof"):
            with self.subTest(config=config):
                run, _, _ = self.fake_git(config=config)
                with patch.object(branches, "git", side_effect=run), self.assertRaises(RuntimeError):
                    branches.setup(ROOT, apply=True)

    def test_missing_main_and_unexpected_heads_rejected(self):
        for heads in ({"hassan-gebril": BASE}, {"main": BASE, "unexpected": EXISTING}):
            with self.subTest(heads=heads):
                run, _, _ = self.fake_git(heads=heads)
                with patch.object(branches, "git", side_effect=run), self.assertRaises(RuntimeError):
                    branches.setup(ROOT, apply=True)

    def test_dirty_checkout_and_remote_race_block_push(self):
        for options in ({"dirty": True}, {"changed": True}):
            with self.subTest(options=options):
                run, calls, _ = self.fake_git(**options)
                with patch.object(branches, "git", side_effect=run), self.assertRaises(RuntimeError):
                    branches.setup(ROOT, apply=True)
                self.assertFalse(any("push" in call for call in calls))

    def test_server_refusal_propagates_without_retry_or_rollback(self):
        run, calls, state = self.fake_git(push_fails=True)
        with patch.object(branches, "git", side_effect=run), self.assertRaises(RuntimeError):
            branches.setup(ROOT, apply=True)
        self.assertEqual(sum("push" in call for call in calls), 1)
        self.assertEqual(len(state), 2)


if __name__ == "__main__":
    unittest.main()
