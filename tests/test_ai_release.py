import json
import unittest
import hashlib
import tempfile
import shutil

import numpy as np
from PIL import Image
from pathlib import Path
from AI.studentchatbot import StudentChatbot, StudentKnowledgeStore
from AI.transit import visual_features

ROOT = Path(__file__).resolve().parents[1]

class StudentReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bot = StudentChatbot()

    def test_frozen_paraphrases(self):
        cases = json.loads((ROOT/"AI/studentchatbot/paraphrases.json").read_text())
        correct = 0
        for card, questions in cases.items():
            for q in questions:
                response = self.bot.answer({"question": q})
                correct += int(response["answer_mode"] == "learning_card" and
                               response["learning_cards"][0]["card_id"] == card and bool(response["citations"]))
        self.assertGreaterEqual(correct,33)

    def test_scope_and_empty_navigation(self):
        for q in ("How do I sign out?", "How do I contact another student?",
                  "Simulate a supermarket checkout", "Calculate the area of a circle"):
            with self.subTest(question=q):
                self.assertEqual(self.bot.answer({"question": q})["status"], "insufficient_evidence")

    def test_preserves_mission_inputs(self):
        first = "How much water for six astronauts staying two days?"
        r = self.bot.answer({"question":first})["simulation"]
        self.assertEqual((r["inputs"]["crewmembers"], r["inputs"]["duration_days"]), (6,2))
        r = self.bot.answer({"question":"Make that nine days instead.", "history":[first]})["simulation"]
        self.assertEqual((r["inputs"]["crewmembers"], r["inputs"]["duration_days"]), (6,9))
        r = self.bot.answer({"question":"How much oxygen for 3 astronauts for 7 days with a 25% reserve?"})
        self.assertIn("baseline 18.795 kg; with reserve 23.4938 kg",r["answer"])
        self.assertEqual(self.bot.answer({"question":"How much water for 20 astronauts for 5 days?"})["status"],"insufficient_evidence")
        self.assertEqual(self.bot.answer({"question":first,"mission_state":{"water_profile":"unknown"}})["status"],"insufficient_evidence")

    def test_contrast_invariant_on_real_transit_plot(self):
        with Image.open(ROOT / "AI/static/examples/planet.png") as image:
            gray = image.convert("L").point(lambda v: 90 + v * 165 / 255)
            np.testing.assert_array_equal(visual_features(image), visual_features(gray))
        with self.assertRaises(ValueError):
            visual_features(Image.new("L", (96, 64), 128))

    def test_new_card_and_corrupted_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "data"
            shutil.copytree(ROOT / "AI/data", root)
            path = root / "student/knowledge_cards.jsonl"
            card = dict(self.bot.store.cards[0], card_id="temporary_test_card", question="What is the photometry exercise for the science club?")
            with path.open("ab") as fh:
                fh.write((json.dumps(card) + "\n").encode())
            with self.assertRaisesRegex(ValueError, "checksum"):
                StudentKnowledgeStore(root)
            manifest = root / "manifest.json"
            hashes = json.loads(manifest.read_bytes())
            hashes["student/knowledge_cards.jsonl"] = hashlib.sha256(path.read_bytes()).hexdigest()
            manifest.write_text(json.dumps(hashes))
            response = StudentChatbot(StudentKnowledgeStore(root)).answer({"question": card["question"]})
            self.assertEqual(response["learning_cards"][0]["card_id"], card["card_id"])

    def test_audited_card_paraphrases(self):
        questions = json.loads((ROOT / "AI/evaluations/2026-12-05/student-audited-questions.json").read_bytes())
        for card, question in questions.items():
            with self.subTest(card=card):
                response = self.bot.answer({"question": question})
                self.assertEqual(response["learning_cards"][0]["card_id"], card)
                self.assertTrue(response["citations"])
