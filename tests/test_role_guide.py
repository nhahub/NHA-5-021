import hashlib
import hmac
import json
import unittest
from unittest.mock import patch
from uuid import uuid4

from AI import guide
from AI.pilot_identity import edge_role


class RoleGuideTests(unittest.TestCase):
    def test_roles_and_navigation(self):
        self.assertEqual(guide.answer(None, {"question": "Where are the images?"})[0], 401)
        self.assertEqual(guide.answer("explorer", {"question": "Find a paper", "tool": "research"})[0], 403)
        self.assertEqual(guide.answer("researcher", {"question": "Find the catalog"})[1]["route_key"], "catalog")
        self.assertEqual(guide.answer("explorer", {"question": "أين مساحة الزملاء؟", "language": "ar"})[1]["status"], "unavailable")
        with self.assertRaises(ValueError):
            guide.answer("student", {"question":"hello","role":"researcher"})

    def test_specific_destinations_and_student_permissions(self):
        cases = [
            ("researcher", "How do I prioritize a catalog candidate?", "priority"),
            ("researcher", "Compare two papers for me", "papers"),
            ("student", "فين معرض صور الأقمار الصناعية؟", "gallery"),
            ("student", "افتح صفحَةَ الحِساب", "account"),
            ("student", "Open the stellar brightness lab", None),
            ("student", "اعرض التحليلات العلمية", None),
        ]
        for role, question, expected in cases:
            with self.subTest(question=question):
                result = guide.answer(role, {"tool":"navigate", "question":question})[1]
                self.assertEqual(result["route_key"], expected)
                self.assertEqual(result["status"], "answered" if expected else "unavailable")

    def test_arabic_cards_and_calculator_have_citations(self):
        reply = guide.answer("student", {"tool": "mission", "language": "ar",
                             "question":"كم ماء نحتاج ٤ رواد لمدة ٣٠ يوم؟"})[1]
        self.assertIn("537.6", reply["answer"])
        self.assertTrue(reply["citations"])
        self.assertEqual(guide.answer("student", {"tool":"cards","language":"ar","question":"اقترح رقما عشوائيا"})[1]["status"], "insufficient_evidence")

    def test_inventory_uses_calculator_in_both_languages(self):
        for lang, question in [
            ("en", "500 kg of water, 4 astronauts, 30 days, 10% reserve"),
            ("ar", "500 كجم مياه مع 4 رواد لمدة 30 يوم و10٪ احتياطي"),
        ]:
            result = guide.answer("student", dict(tool="mission", language=lang, question=question))[1]
            self.assertTrue(result["citations"])
            for value in ("537.6", "591.36", "91.36"):
                self.assertIn(value, result["answer"])

    def test_native_identity_is_scoped_and_single_use(self):
        secret = "test fixture identity material only" * 2
        body = b'{"question":"where is the catalog?"}'
        path = "/api/pilot/evidence"
        now, nonce = 1770000000, str(uuid4())
        text = "\n".join(["POST",path,"researcher",str(now),nonce,hashlib.sha256(body).hexdigest()])
        headers = {"X-NVIP-Edge-Role":"researcher","X-NVIP-Edge-Time":str(now),"X-NVIP-Edge-Nonce":nonce,
                   "X-NVIP-Edge-Signature":hmac.new(secret.encode(),text.encode(),hashlib.sha256).hexdigest()}
        self.assertIsNone(edge_role({}, "POST", path, body, now=now))
        with patch.dict("os.environ", NVIP_STAGING_EDGE_SECRET=secret):
            for method, target, value, stamp in [("GET",path,body,now),("POST","/api/assistant/ask",body,now),
                                                ("POST",path,body+b" ",now),("POST",path,body,now+46)]:
                with self.assertRaises(PermissionError):
                    edge_role(headers, method, target, value, now=stamp)
            self.assertEqual(edge_role(headers, "POST", path, body, now=now), "researcher")
            with self.assertRaises(PermissionError):
                edge_role(headers, "POST", path, body, now=now)

    def test_native_arabic_evidence_and_research_use_the_same_retriever(self):
        question = "إزاي نرصد عبور كوكب؟"
        payload = {"language": "ar", "question": question}
        citations = [{"passage_id": "synthetic-test-passage"}]
        for flag in ("", "0", "unexpected", "1"):
            settings = {"NVIP_MULTILINGUAL_INDEX": "synthetic-test-cache", "NVIP_ARABIC_RETRIEVAL_PILOT": flag}
            with self.subTest(flag=flag), patch.dict("os.environ", settings), patch("AI.rag.multilingual.get_index") as get_index:
                index = get_index.return_value
                index.evidence.return_value = index.arabic_evidence.return_value = citations
                self.assertEqual(guide.evidence(payload), citations)
                status, reply = guide.answer("researcher", {**payload, "tool": "research"})
                self.assertEqual((status, reply["status"], reply["citations"]), (200, "sources", citations))
                if flag == "1":
                    self.assertEqual(index.arabic_evidence.call_count, 2)
                    index.arabic_evidence.assert_called_with(question)
                    index.evidence.assert_not_called()
                else:
                    self.assertEqual(index.evidence.call_count, 2)
                    index.evidence.assert_called_with(question, full_attribution=True)
                    index.arabic_evidence.assert_not_called()

    def test_native_evidence_shape_and_absent_optional_index(self):
        with patch.dict("os.environ", NVIP_MULTILINGUAL_INDEX=""):
            self.assertEqual(guide.evidence({"language":"ar","question":"ما هو النجم؟"}), [])
        for values in ({"language":"en"},{"language":"en","question":"x","role":"researcher"}):
            with self.assertRaises(ValueError):
                guide.evidence(values)
