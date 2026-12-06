"""Opt-in auth API round trip against the configured SQL Server database."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys
from threading import Thread
import unittest
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest import skipUnless

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from AI.app import DemoServer
from AI.database import get_connection


@skipUnless(
    os.environ.get("NVIP_RUN_SQL_INTEGRATION") == "1",
    "Set NVIP_RUN_SQL_INTEGRATION=1 to opt into tests that write a temporary account.",
)
class AuthSqlIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.server = DemoServer(("127.0.0.1", 0))
        self.thread = Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.01},
        )
        self.thread.start()
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        self.user_id = None
        self.addCleanup(self._stop_server)

    def tearDown(self):
        self._delete_test_user()

    def _stop_server(self):
        self.server.shutdown()
        self.thread.join(timeout=5)
        self.server.server_close()

    def request(self, method, path, payload=None, token=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(
            self.origin + path,
            data=data,
            headers=headers,
            method=method,
        )
        try:
            response = urlopen(request, timeout=10)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def _delete_test_user(self):
        if self.user_id is None:
            return
        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "DELETE FROM auth.UserSessions WHERE user_id = ?",
                self.user_id,
            )
            cursor.execute(
                "DELETE FROM auth.UserPreferences WHERE user_id = ?",
                self.user_id,
            )
            cursor.execute(
                "DELETE FROM auth.Users WHERE user_id = ?",
                self.user_id,
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def test_registration_login_preferences_logout_and_expiry(self):
        email = f"nvip-step8-{uuid.uuid4().hex}@example.invalid"
        password = secrets.token_urlsafe(24)
        registration = {
            "full_name": "NVIP Step 8 Test",
            "email": email,
            "password": password,
            "role": "Researcher",
        }

        status, payload = self.request("POST", "/api/auth/register", registration)
        user = payload.get("user")
        if user is not None:
            self.user_id = user["user_id"]
        self.assertEqual(status, 201, payload)
        self.assertEqual(user["role"], "Explorer")

        status, payload = self.request("POST", "/api/auth/register", registration)
        self.assertEqual(status, 409, payload)

        status, payload = self.request(
            "POST",
            "/api/auth/login",
            {"email": email, "password": "incorrect-password"},
        )
        self.assertEqual(status, 401, payload)

        status, payload = self.request(
            "POST", "/api/auth/login", {"email": email, "password": password}
        )
        self.assertEqual(status, 200, payload)
        token = payload["session_token"]
        self.assertEqual(payload["expires_in_seconds"], 12 * 60 * 60)

        status, payload = self.request("GET", "/api/auth/me", token=token)
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["user"]["user_id"], self.user_id)

        status, payload = self.request(
            "GET", "/api/user/preferences", token=token
        )
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["preferences"]["audio_volume"], 70)

        changes = {"audio_muted": True, "audio_volume": 35, "text_scale": 1.25}
        status, payload = self.request(
            "PATCH", "/api/user/preferences", changes, token=token
        )
        self.assertEqual(status, 200, payload)
        self.assertTrue(payload["preferences"]["audio_muted"])
        self.assertEqual(payload["preferences"]["audio_volume"], 35)
        self.assertEqual(payload["preferences"]["text_scale"], 1.25)

        status, payload = self.request(
            "PATCH",
            "/api/user/preferences",
            {"audio_volume": 101},
            token=token,
        )
        self.assertEqual(status, 400, payload)

        status, payload = self.request(
            "POST", "/api/auth/logout", {}, token=token
        )
        self.assertEqual(status, 200, payload)
        status, payload = self.request("GET", "/api/auth/me", token=token)
        self.assertEqual(status, 401, payload)

        status, payload = self.request(
            "POST", "/api/auth/login", {"email": email, "password": password}
        )
        self.assertEqual(status, 200, payload)
        expired_token_hash = hashlib.sha256(
            payload["session_token"].encode("utf-8")
        ).hexdigest()
        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute(
                """
                UPDATE auth.UserSessions
                SET created_at = DATEADD(DAY, -2, SYSUTCDATETIME()),
                    expires_at = DATEADD(DAY, -1, SYSUTCDATETIME())
                WHERE user_id = ? AND token_hash = ? AND revoked_at IS NULL
                """,
                self.user_id,
                expired_token_hash,
            )
            self.assertEqual(cursor.rowcount, 1)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

        status, payload = self.request(
            "GET", "/api/auth/me", token=payload["session_token"]
        )
        self.assertEqual(status, 401, payload)


if __name__ == "__main__":
    unittest.main()
