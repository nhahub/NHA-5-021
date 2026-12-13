"""Retrieval contract checks using a synthetic test fixture."""
import unittest
from unittest.mock import Mock

import numpy as np

from AI.rag.multilingual import EvidenceIndex, normalize_arabic


class MultilingualEvidenceTests(unittest.TestCase):
    def test_query_normalization_preserves_unmatched_words_and_identifiers(self):
        self.assertEqual(
            normalize_arabic("إِزّاي أستخدم K2 من غير الماوس؟"),
            "كيف أستخدم K2 بدون الفأرة؟",
        )
        self.assertEqual(normalize_arabic("كيف يعمل جهاز MouseKeys قدامى؟"), "كيف يعمل جهاز MouseKeys قدامى؟")

    def test_arabic_ranking_selects_one_attributed_excerpt_per_document(self):
        index = EvidenceIndex.__new__(EvidenceIndex)
        index.passages = [
            {
                "passage_id": f"p{i}",
                "document_id": document,
                "title": f"Title {document}",
                "source_url": f"https://example.org/{document}",
                "locator": f"p. {i}",
                "required_notice": "Synthetic test fixture",
                "license_url": "https://example.org/license",
                "institution": "Example institution",
            }
            for i, document in enumerate(["a", "a", "b"])
        ]
        index.windows = [{"passage": i, "text": f"Original excerpt {i}."} for i in range(3)]
        index.vectors = np.eye(3, dtype=np.float32)
        index.encoder = Mock()
        index.encoder.encode.side_effect = [
            np.array([[0, 1, 0]], dtype=np.float32),
            np.array([[0, 1, 0], [0, 0, 1]], dtype=np.float32),
            np.array([[0, 1, 0]], dtype=np.float32),
        ]

        self.assertEqual(index.arabic_evidence("إيه؟", limit=0), [])
        results = index.arabic_evidence("إيه؟", limit=3)
        self.assertEqual([ref["passage_id"] for ref in results], ["p1", "p2"])
        self.assertEqual(results[0], {**index.passages[1], "quote": index.windows[1]["text"]})
        self.assertEqual(index.encoder.encode.call_count, 2)
        self.assertEqual(index.encoder.encode.call_args_list[0].args, (["query: ماذا؟"],))
        self.assertEqual(index.arabic_evidence("إيه؟", limit=1), results[:1])
        self.assertEqual(index.encoder.encode.call_count, 3)
