import json
from pathlib import Path
import sys
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from AI.app import DemoServer
from AI.auth import DuplicateEmailError


class AuthApiTests(unittest.TestCase):
    def setUp(self):
        self.server = DemoServer(("127.0.0.1", 0))
        self.thread = Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.01},
        )
        self.thread.start()
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        self.addCleanup(self._stop_server)

    def _stop_server(self):
        self.server.shutdown()
        self.thread.join(timeout=5)
        self.server.server_close()

    def request(self, method, path, body=None, token=None):
        encoded = None if body is None else json.dumps(body).encode("utf-8")
        headers = {}
        if encoded is not None:
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(
            self.origin + path,
            data=encoded,
            headers=headers,
            method=method,
        )
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            payload = json.loads(response.read().decode("utf-8"))
            return response.status, payload

    def test_registration_returns_explorer_and_rejects_duplicate_email(self):
        user = {
            "user_id": "user-1",
            "full_name": "Example Researcher",
            "email": "researcher@example.org",
            "role": "Explorer",
        }
        with patch("AI.app.register_user", return_value=user) as register:
            status, payload = self.request(
                "POST",
                "/api/auth/register",
                {
                    "full_name": "Example Researcher",
                    "email": "researcher@example.org",
                    "password": "long-demo-password",
                },
            )
        self.assertEqual(status, 201)
        self.assertEqual(payload, {"user": user})
        self.assertEqual(register.call_args.args[0], "Example Researcher")

        with patch(
            "AI.app.register_user", side_effect=DuplicateEmailError
        ):
            status, payload = self.request(
                "POST",
                "/api/auth/register",
                {
                    "full_name": "Example Researcher",
                    "email": "researcher@example.org",
                    "password": "long-demo-password",
                },
            )
        self.assertEqual(status, 409)
        self.assertEqual(payload["error"], "Email already registered.")

    def test_login_returns_session_and_invalid_credentials_are_401(self):
        login_result = {
            "user": {
                "user_id": "user-1",
                "full_name": "Example Researcher",
                "email": "researcher@example.org",
                "role": "Explorer",
            },
            "session_token": "opaque-token",
            "expires_in_seconds": 43200,
        }
        with patch("AI.app.login_user", return_value=login_result):
            status, payload = self.request(
                "POST",
                "/api/auth/login",
                {"email": "researcher@example.org", "password": "password"},
            )
        self.assertEqual(status, 200)
        self.assertEqual(payload, login_result)

        with patch("AI.app.login_user", return_value=None):
            status, payload = self.request(
                "POST",
                "/api/auth/login",
                {"email": "researcher@example.org", "password": "wrong"},
            )
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"], "Username or password is incorrect")

    def test_logout_requires_session_and_revokes_valid_session(self):
        status, payload = self.request("POST", "/api/auth/logout", {})
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"], "Authentication required.")

        with patch("AI.app.logout_user", return_value=True) as logout:
            status, payload = self.request(
                "POST", "/api/auth/logout", {}, token="opaque-token"
            )
        self.assertEqual(status, 200)
        self.assertEqual(payload["message"], "Logged out.")
        logout.assert_called_once_with("opaque-token")

    def test_me_and_preferences_require_valid_session(self):
        status, payload = self.request("GET", "/api/auth/me")
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"], "Authentication required.")

        user = {
            "user_id": "user-1",
            "full_name": "Example Researcher",
            "email": "researcher@example.org",
            "role": "Explorer",
        }
        preferences = {
            "audio_muted": False,
            "audio_volume": 70,
            "high_contrast": False,
            "reduced_motion": False,
            "color_palette": "default",
            "text_scale": 1.0,
            "updated_at": None,
        }
        with (
            patch("AI.app.get_user_for_token", return_value=user),
            patch("AI.app.get_user_preferences", return_value=preferences),
        ):
            status, payload = self.request(
                "GET", "/api/auth/me", token="opaque-token"
            )
            self.assertEqual(status, 200)
            self.assertEqual(payload, {"user": user})

            status, payload = self.request(
                "GET", "/api/user/preferences", token="opaque-token"
            )
        self.assertEqual(status, 200)
        self.assertEqual(payload, {"preferences": preferences})

    def test_preferences_patch_saves_only_authenticated_user_settings(self):
        user = {
            "user_id": "user-1",
            "full_name": "Example Researcher",
            "email": "researcher@example.org",
            "role": "Explorer",
        }
        update = {"audio_muted": True, "text_scale": 1.25}
        saved = {**update, "audio_volume": 70}
        with (
            patch("AI.app.get_user_for_token", return_value=user),
            patch("AI.app.update_user_preferences", return_value=saved) as save,
        ):
            status, payload = self.request(
                "PATCH",
                "/api/user/preferences",
                update,
                token="opaque-token",
            )
        self.assertEqual(status, 200)
        self.assertEqual(payload, {"preferences": saved})
        save.assert_called_once_with("user-1", update)

        with patch("AI.app.get_user_for_token", return_value=None):
            status, payload = self.request(
                "PATCH",
                "/api/user/preferences",
                update,
                token="expired-token",
            )
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"], "Invalid or expired session.")


if __name__ == "__main__":
    unittest.main()
