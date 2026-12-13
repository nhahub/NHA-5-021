import json
from http.client import HTTPConnection
from threading import Thread
import unittest
from unittest.mock import patch

from AI.app import DemoServer
from AI.rag.assets import BASE
from AI.rag.assistant import ROUTE, MAX_CHARS

class ResearchContractTests(unittest.TestCase):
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

    def setUp(self):
        account = patch("AI.request_access.get_user_for_token", return_value={"role":"researcher"})
        account.start()
        self.addCleanup(account.stop)

    def ask(self, body, mime="application/json"):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=60)
        try:
            conn.request("POST", ROUTE, body=body, headers={"Content-Type":mime, "Authorization":"Bearer fixture-researcher"})
            response=conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_input_validation(self):
        for bad in ({}, {"question":" "}, {"question":[]}, {"question":"x"*(MAX_CHARS+1)},
                    {"question":"What is a moon?", "private_context":"unrequested"}):
            with self.subTest(bad_type=type(bad.get("question")).__name__):
                self.assertEqual(self.ask(json.dumps(bad))[0],400)
        self.assertEqual(self.ask("{")[0],400)
        self.assertEqual(self.ask("hello","text/plain")[0],415)
        self.assertEqual(self.ask("x"*32769)[0],413)

    def test_unavailable_model_is_a_service_error(self):
        with patch("AI.app.get_assistant", side_effect=FileNotFoundError()):
            self.assertEqual(self.ask(json.dumps({"question":"Where is the Moon?"}))[0],503)

    def test_busy_service_is_retryable(self):
        from AI.app import RESEARCH_SLOT
        with RESEARCH_SLOT:
            self.assertEqual(self.ask(json.dumps({"question":"What is Kepler?"}))[0],429)

    @unittest.skipUnless((BASE / "decoder.onnx").is_file(), "install base models with python -m AI.rag.assets")
    def test_real_model_via_http(self):
        status, reply=self.ask(json.dumps({"question":"What is a transit?"}))
        self.assertEqual(status,200)
        self.assertEqual(reply["status"],"answered")
        citation=reply["citations"][0]
        self.assertIn("transit",reply["answer"].lower())
        self.assertIn(reply["focus"], citation["quote"])
        self.assertTrue(citation["source_url"].startswith("https://"))
        self.assertTrue(citation["required_notice"])
        status, reply=self.ask(json.dumps({"question":"How do I bake a chocolate birthday cake?"}))
        self.assertEqual((status,reply["status"],reply["citations"]),(200,"insufficient_evidence",[]))
