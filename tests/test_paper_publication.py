from datetime import datetime, timedelta, timezone
from unittest import TestCase

from automation.verify_receipt import verify


class PublicationTests(TestCase):
    def setUp(self):
        self.snapshot = dict(papers=3, passages=4, status="published",
                             captured_at=datetime.now(timezone.utc).isoformat())
        self.receipt = dict(state="ok", snapshot=self.snapshot)
        self.live = dict(self.snapshot, current=True)

    def test_exact_receipt_is_required_even_for_a_current_index(self):
        self.assertEqual(verify(self.receipt, {"paper_snapshot": self.live}), self.snapshot)
        for change in (dict(papers=2), dict(passages=0), dict(current=False), dict(captured_at="other")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify(self.receipt, {"paper_snapshot": dict(self.live, **change)})

    def test_missing_stale_and_malformed_receipts_fail(self):
        old = (datetime.now(timezone.utc) - timedelta(hours=12)).isoformat()
        for change in (dict(status="failed"), dict(captured_at=old), dict(captured_at=None),
                       dict(papers=0), dict(papers=True), dict(passages=1601)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify(dict(state="ok", snapshot=dict(self.snapshot, **change)))
        with self.assertRaises(ValueError):
            verify(dict(state="ok"))

    def test_safe_diagnostics_and_deferred_sources(self):
        with self.assertRaisesRegex(ValueError, "publication .*503"):
            verify(dict(state="failed", stage="publication", http=503))
        with self.assertRaisesRegex(ValueError, "unknown$"):
            verify(dict(state="failed", stage="secret", http="secret"))
        self.snapshot["status"] = "unchanged"
        self.assertEqual(verify(dict(self.receipt, state="deferred")), self.snapshot)
