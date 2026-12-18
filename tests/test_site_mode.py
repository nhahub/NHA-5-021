"""Public science data and isolated NVIP account testing."""
from datetime import datetime, timezone
from http.client import HTTPConnection
import json
import os
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from AI.app import MANIFEST
from AI import account_security, site_mode, web_accounts
from tests.test_role_access import application


class SiteModeTests(unittest.TestCase):
    def test_test_site_uses_no_production_identity_or_email(self):
        with patch.dict(os.environ, WEBSITE_SITE_NAME="nvip-test-lab", NVIP_ACCOUNT_SECURITY="1"):
            self.assertEqual(site_mode.database_name(), "NVIP_TestLab")
            self.assertFalse(account_security.enabled())
            self.assertFalse(site_mode.quota_pause())
            for register in (False, True):
                with self.assertRaises(web_accounts.RequestError):
                    web_accounts.credential_form({"email": "real@example.org"}, register)
                email, _ = web_accounts.credential_form(
                    {"email": "test@example.test", "password": "fixture-only-pass"}, register)
                self.assertEqual(email, "test@example.test")
        with patch.dict(os.environ, WEBSITE_SITE_NAME="ai-in-space"):
            self.assertEqual(site_mode.database_name(), "NASA_DB")

    def test_recovery_writer_is_isolated_and_survives_quota_renewal(self):
        with patch.dict(os.environ, WEBSITE_SITE_NAME="ai-in-space",
                        NVIP_SQL_SERVER="depiserver5645.database.windows.net",
                        NVIP_SQL_RECOVERY="NASA_DB_Review"), \
                patch.object(site_mode, "datetime", wraps=datetime) as clock:
            for when in (datetime(2026, 12, 18, tzinfo=timezone.utc),
                         datetime(2027, 1, 1, tzinfo=timezone.utc)):
                clock.now.return_value = when
                self.assertEqual(site_mode.database_name(), "NASA_DB_Review")
                self.assertFalse(site_mode.quota_pause())
            with patch.dict(os.environ, WEBSITE_SITE_NAME="nvip-test-lab"):
                self.assertEqual(site_mode.database_name(), "NVIP_TestLab")
            with patch.dict(os.environ, NVIP_SQL_SERVER="other.database.windows.net"):
                self.assertEqual(site_mode.database_name(), "NASA_DB")
            with patch.dict(os.environ, NVIP_SQL_RECOVERY="NVIP_TestLab"):
                clock.now.return_value = datetime(2026, 12, 18, tzinfo=timezone.utc)
                self.assertEqual(site_mode.database_name(), "NASA_DB")
                self.assertTrue(site_mode.quota_pause())

    def test_exhaustion_window_expires_and_catalog_is_available_without_sql(self):
        with patch.dict(os.environ, WEBSITE_SITE_NAME="ai-in-space",
                        NVIP_SQL_SERVER="depiserver5645.database.windows.net"), \
                patch.object(site_mode, "datetime", wraps=datetime) as clock, \
                patch("AI.app.search_sql_catalog") as sql, application() as url:
            clock.now.return_value = datetime(2026, 12, 17, tzinfo=timezone.utc)
            self.assertTrue(site_mode.quota_pause())

            def get(path, status=200):
                client = HTTPConnection("127.0.0.1", urlsplit(url).port, timeout=4)
                try:
                    client.request("GET", path)
                    response = client.getresponse()
                    self.assertEqual(response.status, status)
                    return json.loads(response.read())
                finally:
                    client.close()

            self.assertEqual(get("/api/web/auth/me"), {"user": None})
            self.assertEqual(get("/api/workspaces", 503)["code"], "database_paused")
            for mission in ["Kepler", "TESS"]:
                data = get("/api/catalog?limit=3&mission=" + mission)
                self.assertEqual(data["source"], "release-snapshot")
                self.assertEqual(data["release_sha"], MANIFEST["priority_catalog"]["sha256"])
                self.assertEqual(data["next_offset"], 3)
                self.assertTrue(all(row["mission"] == mission for row in data["results"]))
            clock.now.return_value = datetime(2027, 1, 1, tzinfo=timezone.utc)
            self.assertFalse(site_mode.quota_pause())
            self.assertEqual(get("/api/catalog/snapshot")["source"], "release-snapshot")
            sql.assert_not_called()
            sql.return_value = []
            self.assertEqual(get("/api/catalog")["source"], "azure-sql")
            sql.assert_called_once()
