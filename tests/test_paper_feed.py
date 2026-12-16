import os
from unittest import TestCase
from unittest.mock import patch
from AI.rag import feed, discovery
from AI.permissions import SCIENTIFIC_PERMISSIONS


class FeedTests(TestCase):
    def test_endpoint_is_opt_in_and_private(self):
        with patch.dict(os.environ, NVIP_PAPER_TOKEN="fixture", NVIP_PAPER_URL="http://127.0.0.1:8791"):
            self.assertTrue(feed.endpoint())
            for value in ("http://example.org", "https://user@example.org", "https://example.org/path"):
                os.environ["NVIP_PAPER_URL"] = value
                self.assertIsNone(feed.endpoint())
        self.assertEqual(SCIENTIFIC_PERMISSIONS["GET", "/api/research/paper-sync"], "researcher-literature")

    def test_feed_is_read_again_after_withdrawal(self):
        item = dict(title="Article", document_id="article", passage_id="p", quote="An eligible excerpt.",
                    required_notice="Attribution", source_url="https://example.org")
        with patch.object(feed, "request", side_effect=[
            {"citations": [item, {}, dict(item, withdrawn=True)]},
            {"citations": [dict(item, retracted=True)]}, None,
        ]):
            self.assertEqual(len(feed.evidence("question")), 1)
            self.assertEqual(feed.evidence("question"), [])
            self.assertEqual(feed.evidence("question"), [])

    def test_local_paper_search_and_fallback(self):
        hit = {"results": [{"id": "a", "title": "Kepler"}], "next_offset": None}
        with patch.object(feed, "request", return_value=hit):
            self.assertEqual(discovery.papers({"q": "Kepler"}), (200, hit))
        with patch.object(feed, "request", return_value=None), patch.object(discovery, "urlopen", side_effect=OSError):
            with self.assertRaises(OSError):
                discovery.papers({"q": "Kepler"})
