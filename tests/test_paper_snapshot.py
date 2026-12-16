"""Synthetic fixtures for the optional collector-to-Azure snapshot transport."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from AI.rag import feed, paper_snapshot


class PaperSnapshotTests(TestCase):
    def test_publish_retrieve_and_remove_withdrawn_passage(self):
        now = datetime.now(timezone.utc)
        paper = {"id": "arxiv:2612.00001", "title": "Synthetic testing of lunar ejecta",
                 "publicationDate": "2026-12-16", "url": "https://arxiv.org/abs/2612.00001",
                 "provenance": "arxiv", "authors": ["Test author"]}
        passage = {"document_id": paper["id"], "passage_id": "1" * 64,
                   "quote": "The synthetic fixture addresses lunar ejecta.",
                   "required_notice": "Test author · CC BY 4.0",
                   "license_url": "https://creativecommons.org/licenses/by/4.0/"}
        data = {"captured_at": now.isoformat(), "papers": [paper], "citations": [passage], "sources": []}
        raw = json.dumps(data).encode()
        with TemporaryDirectory() as tmp, patch.dict("os.environ", {
            "NVIP_PAPER_URL": "", "NVIP_PAPER_SNAPSHOT_PATH": str(Path(tmp) / "papers.json"),
            "NVIP_PAPER_PUSH_TOKEN": "t" * 32,
        }):
            self.assertFalse(paper_snapshot.authorized("Bearer wrong"))
            self.assertTrue(paper_snapshot.authorized("Bearer " + "t" * 32))
            self.assertEqual(paper_snapshot.publish(raw)["passages"], 1)
            self.assertEqual(paper_snapshot.publish(raw)["status"], "unchanged")
            self.assertEqual(feed.evidence("How does lunar ejecta form?")[0]["quote"], passage["quote"])
            self.assertEqual(feed.request("papers", {"q": "lunar ejecta"})["results"], [paper])
            self.assertEqual(feed.evidence("What is the mass?"), [])
            invalid = deepcopy(data)
            invalid["citations"][0]["license_url"] = "https://example.org"
            with self.assertRaises(ValueError):
                paper_snapshot.publish(json.dumps(invalid).encode())
            self.assertEqual(paper_snapshot.counts()["passages"], 1)
            data.update(captured_at=(now + timedelta(seconds=1)).isoformat(), citations=[], papers=[])
            self.assertEqual(paper_snapshot.publish(json.dumps(data).encode())["passages"], 0)
            with self.assertRaises(FileExistsError):
                paper_snapshot.publish(raw)
            self.assertEqual(feed.evidence("lunar ejecta"), [])
