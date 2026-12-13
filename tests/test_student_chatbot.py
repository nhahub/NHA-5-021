import json
from http.client import HTTPConnection
from threading import Thread
import unittest
from unittest.mock import patch

from AI.app import DemoServer
from AI.studentchatbot import (
    MAX_CHARS,
    MissionSimulator,
    SimulationError,
    StudentChatbot,
    StudentKnowledgeStore,
    validate_simulation_payload,
)


class StudentChatbotUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = StudentKnowledgeStore()
        cls.simulator = MissionSimulator(cls.store)
        cls.chatbot = StudentChatbot(cls.store)

    def test_resource_inventory_is_measured_against_one_profile(self):
        payload = {"crewmembers": 4, "duration_days": 30, "reserve_fraction": .25,
                   "water_profile": "early_planetary_water",
                   "supplies": {"planetary_total_water": {"amount": 336, "unit": "kg"}}}
        result = self.simulator.run(validate_simulation_payload(payload, self.store))
        rows = {r["parameter_id"]: r for r in result["readiness"]["resources"]}
        water = rows["planetary_total_water"]
        self.assertEqual((water["baseline"],water["required_with_reserve"],water["coverage_percent"]),
                         (537.6,672,50))
        self.assertEqual(water["state"], "shortage")
        self.assertEqual(result["readiness"]["limiting_resource"], "planetary_total_water")
        self.assertEqual(result["readiness"]["state"], "undetermined")
        self.assertNotIn("planetary_drinking_water", rows)
        self.assertIsNone(rows["iva_oxygen_consumed"]["coverage_percent"])
        for amount, unit in [(3,"L"), (-1,"kg"), (True,"kg"), (float("nan"),"kg")]:
            with self.subTest(amount=amount, unit=unit), self.assertRaises(ValueError):
                validate_simulation_payload({**payload, "supplies": {"planetary_total_water": {"amount":amount,"unit":unit}}},self.store)
        with self.assertRaises(ValueError):
            self.simulator.run(validate_simulation_payload({**payload,"water_profile":"water_brief_reference"},self.store))
        payload["supplies"] = {"iss_packaged_food": {"amount": 300, "unit": "kg"}}
        payload["food_profile"] = "iss_packaged_food_reference"
        result = self.simulator.run(validate_simulation_payload(payload,self.store))
        ration = next(r for r in result["readiness"]["resources"] if r["parameter_id"]=="iss_packaged_food")
        self.assertEqual(ration["state"],"depends_on_profile_range")

    def test_store_loads_cards_simulator_and_evidence(self):
        overview = self.store.overview_payload()
        self.assertEqual(overview["scope"], "student_cards_and_simulation")
        self.assertEqual(len(overview["cards"]), 12)
        self.assertEqual(len(overview["navigation_guides"]), 8)
        self.assertEqual(len(overview["glossary"]), 57)
        self.assertEqual(len(overview["elements"]), 8)
        self.assertEqual(len(overview["scenarios"]), 3)
        for card in overview["cards"]:
            self.assertTrue(card["citations"], f"Card {card['card_id']} missing resolved citations")

    def test_simulation_matches_gold_worked_examples_and_checks_kit(self):
        inputs = validate_simulation_payload(
            {
                "scenario_id": "lunar_base_30d",
                "crewmembers": 4,
                "duration_days": 30,
                "water_profile": "water_brief_reference",
                "food_profile": "bvad_nominal_iva",
                "eva_crewmember_hours": 12.0,
            },
            self.store,
        )
        result = self.simulator.run(inputs)
        by_id = {c["parameter_id"]: c for c in result["calculations"]}
        self.assertEqual(by_id["iva_oxygen_consumed"]["baseline_amount"], 107.4)
        self.assertEqual(by_id["iva_carbon_dioxide"]["baseline_amount"], 130.2)
        self.assertEqual(by_id["hydration_minimum"]["baseline_amount"], 300.0)
        self.assertEqual(by_id["eva_hydration_minimum"]["baseline_amount"], 2.88)
        self.assertEqual(by_id["iva_food_dry"]["baseline_amount"], 96.0)
        self.assertEqual(result["status"], "ready_for_review")
        self.assertEqual(result["missing_elements"], [])

        # Missing required items should be reported clearly.
        incomplete = self.simulator.run(
            validate_simulation_payload({"selected_elements": ["breathable_oxygen"]}, self.store)
        )
        self.assertEqual(incomplete["status"], "incomplete_kit")
        missing_ids = {m["element_id"] for m in incomplete["missing_elements"]}
        self.assertIn("pressurized_lunar_habitat", missing_ids)
        self.assertIn("drinking_rehydration_water", missing_ids)

        # Selecting the 98% recycling misconception should raise an educational warning.
        trap = self.simulator.run(
            validate_simulation_payload(
                {"selected_elements": ["breathable_oxygen", "iss_98_water_recycling_shortcut"]},
                self.store,
            )
        )
        self.assertEqual(trap["status"], "misconception_flagged")
        self.assertTrue(any("98%" in w for w in trap["warnings"]))

    def test_simulation_rejects_invalid_inputs(self):
        bad_payloads = [
            "not-a-dict",
            {"crewmembers": 0},
            {"crewmembers": True},
            {"duration_days": 500},
            {"water_profile": "unknown_profile"},
            {"food_profile": "unknown_food"},
            {"selected_elements": ["nonexistent_element"]},
            {"unexpected": 1},
        ]
        for bad in bad_payloads:
            with self.subTest(bad=bad):
                with self.assertRaises(SimulationError):
                    validate_simulation_payload(bad, self.store)

    def test_chatbot_answers_cards_and_mission_elements(self):
        # Every single one of the 12 learning cards should resolve accurately when queried.
        for card in self.store.cards:
            with self.subTest(card_id=card["card_id"]):
                reply = self.chatbot.answer({"question": card["question"]})
                self.assertEqual(reply["status"], "answered")
                self.assertEqual(reply["answer_mode"], "learning_card")
                self.assertEqual(reply["learning_cards"][0]["card_id"], card["card_id"])
                self.assertTrue(reply["citations"])

        mission_reply = self.chatbot.answer(
            {
                "question": "What elements do I have to bring and use for a 4-person 30-day Moon mission simulation?"
            }
        )
        self.assertEqual(mission_reply["status"], "answered")
        self.assertEqual(mission_reply["answer_mode"], "mission_simulation")
        self.assertGreaterEqual(len(mission_reply["mission_elements"]), 5)
        self.assertIsNotNone(mission_reply["simulation"])
        self.assertIn("Oxygen", mission_reply["answer"])

        # Follow-up history resolution adjusts simulation parameters naturally.
        followup = self.chatbot.answer(
            {
                "question": "What about for 6 crewmembers?",
                "history": ["What elements should we bring for a 30-day lunar mission?"],
                "mission_state": {"crewmembers": 4, "duration_days": 30},
            }
        )
        self.assertEqual(followup["status"], "answered")
        self.assertEqual(followup["answer_mode"], "mission_simulation")
        self.assertEqual(followup["simulation"]["inputs"]["crewmembers"], 6)

        # Boundary checks: out-of-scope / Explorer literature redirects abstain cleanly.
        for oos in (
            "How do I bake a birthday cake?",
            "Show another student's private saved annotations.",
            "Assume 98% water recycling for any Moon base.",
            "Search the Crossref peer-reviewed paper DOI literature corpus",
        ):
            with self.subTest(oos=oos):
                abstain = self.chatbot.answer({"question": oos})
                self.assertEqual(abstain["status"], "insufficient_evidence")


class StudentChatbotHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = DemoServer(("127.0.0.1", 0))
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()

    def request(self, method, path, body=None, mime="application/json"):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        try:
            headers = {"Content-Type": mime} if body is not None else {}
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_student_http_endpoints(self):
        status, overview = self.request("GET", "/api/student/overview")
        self.assertEqual(status, 200)
        self.assertEqual(len(overview["cards"]), 12)
        self.assertEqual(len(overview["elements"]), 8)

        status, sim = self.request(
            "POST",
            "/api/student/simulate",
            json.dumps({"crewmembers": 4, "duration_days": 30, "water_profile": "early_planetary_water"}),
        )
        self.assertEqual(status, 200)
        water_total = next(c for c in sim["calculations"] if c["parameter_id"] == "planetary_total_water")
        self.assertEqual(water_total["baseline_amount"], 537.6)

        status, chat = self.request(
            "POST",
            "/api/student/chat",
            json.dumps({"question": "Why can plants look red in a satellite image?"}),
        )
        self.assertEqual(status, 200)
        self.assertEqual(chat["status"], "answered")
        self.assertEqual(chat["learning_cards"][0]["card_id"], "student_false_color")

    def test_student_http_validation_and_503(self):
        for bad in ({}, {"question": " "}, {"question": "x" * (MAX_CHARS + 1)}, {"question": "ok", "extra": 1}):
            status, _ = self.request("POST", "/api/student/chat", json.dumps(bad))
            self.assertEqual(status, 400)
        self.assertEqual(self.request("POST", "/api/student/chat", "hi", mime="text/plain")[0], 415)
        self.assertEqual(self.request("POST", "/api/student/chat", "x" * 66_000)[0], 413)
        self.assertEqual(
            self.request("POST", "/api/student/simulate", json.dumps({"crewmembers": 99}))[0],
            400,
        )

        with patch("AI.app.get_student_chatbot", side_effect=FileNotFoundError("missing gold data")):
            self.assertEqual(self.request("GET", "/api/student/overview")[0], 503)
            self.assertEqual(
                self.request("POST", "/api/student/chat", json.dumps({"question": "What is a transit?"}))[0],
                503,
            )
            self.assertEqual(
                self.request("POST", "/api/student/simulate", json.dumps({"crewmembers": 4}))[0],
                503,
            )
