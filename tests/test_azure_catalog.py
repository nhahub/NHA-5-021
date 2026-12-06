import json
import os
import unittest
from threading import Thread
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen

from AI.app import CATALOG, MANIFEST, DemoServer
from AI.sql_catalog import CatalogUnavailable


class AzureCatalogTests(unittest.TestCase):
    def test_configured_endpoint_uses_sql_and_surfaces_failure(self):
        row = CATALOG[0]
        with patch.dict(os.environ, {"NVIP_SQL_SERVER": "test.database.windows.net"}), \
                patch("AI.app.search_sql_catalog", return_value=[row]) as search, \
                DemoServer(("127.0.0.1", 0)) as server:
            thread = Thread(target=server.serve_forever)
            thread.start()
            url = f"http://127.0.0.1:{server.server_port}/api/catalog?mission=TESS&q=TOI"
            try:
                with urlopen(url, timeout=5) as reply:
                    self.assertEqual(json.load(reply), {"source": "azure-sql", "results": [row]})
                search.assert_called_once_with("test.database.windows.net",
                    MANIFEST["priority_catalog"]["sha256"], "toi", "TESS", "")
                search.side_effect = CatalogUnavailable("test outage")
                with self.assertRaises(HTTPError) as raised:
                    urlopen(url, timeout=5)
                with raised.exception as reply:
                    self.assertEqual(reply.code, 503)
                    self.assertEqual(json.load(reply), {"error": "The catalog database is unavailable."})
            finally:
                server.shutdown()
                thread.join()
