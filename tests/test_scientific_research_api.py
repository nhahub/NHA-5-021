import json
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from AI.app import DemoServer
from AI.rag.discovery import conversation_query, paper
from AI.science_api import scientific_data


class ScienceResearchApiTests(unittest.TestCase):
    def test_catalog_pagination_preserves_order_and_original_response(self):
        with patch.dict("os.environ", {"NVIP_SQL_SERVER": ""}), DemoServer(("127.0.0.1", 0)) as server:
            thread = Thread(target=server.serve_forever)
            thread.start()
            url = f"http://127.0.0.1:{server.server_port}"
            def get(path, headers=None):
                with urlopen(Request(url + path, headers=headers or {}), timeout=5) as response:
                    return json.load(response)
            try:
                base = "/api/catalog?mission=TESS"
                old = get(base)
                self.assertEqual(set(old), {"results"})
                first = get(base + "&limit=3")
                second = get(base + "&limit=3&offset=" + str(first["next_offset"]))
                self.assertEqual(first["results"] + second["results"], old["results"][:6])
                with self.assertRaises(HTTPError) as error:
                    get(base + "&limit=-2")
                self.assertEqual(error.exception.code, 400)
                error.exception.close()
                with patch("AI.request_access.get_user_for_token", return_value={"role": "researcher"}), self.assertRaises(HTTPError) as error:
                    get("/api/research/papers?id=invalid", {"Authorization": "Bearer test-token"})
                self.assertEqual(error.exception.code, 400)
                error.exception.close()
                req = Request(url + "/api/research/conversations", data=b'{"history":[]}', headers={"Content-Type":"application/json","Authorization":"Bearer test-token"})
                with patch("AI.request_access.get_user_for_token", return_value={"role":"Researcher"}), self.assertRaises(HTTPError) as error:
                    urlopen(req, timeout=5)
                self.assertEqual(error.exception.code, 400)
                error.exception.close()
            finally:
                server.shutdown()
                thread.join()

    def test_parameter_boundaries(self):
        for query in ("label=a&label=b", "mission=unknown", "linked=maybe", "offset=-1"):
            with self.assertRaises(ValueError):
                scientific_data(None, "/api/science/signals", query)
        with self.assertRaises(ValueError):
            conversation_query({"question":"Why?", "history":["x"] * 5})
        self.assertIn("transit",conversation_query({"question":"How does it work?", "history":["Describe a transit"]}))
        self.assertEqual(conversation_query({"question":"Define a star", "history":["Previous topic"]}),"Define a star")

    def test_paper_metadata_does_not_imply_full_text(self):
        result = paper({"DOI":"10.1234/test","title":["Study"],"author":[{"name":"An observatory"}],
                        "published":{"date-parts":[[2022,3]]}})
        self.assertEqual(result["publicationDate"], "2022-03")
        self.assertEqual(result["authors"], ["An observatory"])
        self.assertEqual(result["url"], "https://doi.org/10.1234/test")
        self.assertNotIn("openAccess", result)
