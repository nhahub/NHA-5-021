from email.message import Message
from hashlib import pbkdf2_hmac
from io import BytesIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch

from AI.web_accounts import (
    COOKIE,
    RequestError,
    credential_form,
    digest,
    handle_account,
    profile,
    session_cookie,
    session_hash,
    update_password,
    update_profile,
)


class FakeCursor:
    def __init__(self, rows):
        self.rows = list(rows)
        self.calls = []

    def execute(self, sql, *params):
        self.calls.append((sql, params))
        result = self.rows.pop(0) if self.rows else None
        return SimpleNamespace(fetchone=lambda: result)


class WebAccountTests(TestCase):
    def test_cookie_and_bearer_identity(self):
        token = "A" * 43
        self.assertEqual(session_hash({"Cookie": f"{COOKIE}={token}"}), digest(token))
        self.assertEqual(session_hash({"Authorization": "Bearer old-client"}), digest("old-client"))
        self.assertIsNone(session_hash({"Authorization": "invalid", "Cookie": f"{COOKIE}={token}"}))
        self.assertIsNone(session_hash({"Cookie": f"{COOKIE}=bad"}))
        for flag in ["HttpOnly", "Secure", "Path=/", "SameSite=Lax"]:
            self.assertIn(flag, session_cookie(token))
        self.assertIn("Max-Age=0", session_cookie(""))

    def test_preview_and_cross_site_requests(self):
        request = Mock(command="GET", headers=Message())
        handle_account(request, "/api/workspaces")
        self.assertEqual(request.respond.call_args.args[0], 401)
        handle_account(request, "/api/web/auth/me")
        self.assertEqual(request.respond.call_args.args, (200, {"user": None}))
        request.command = "POST"
        request.rfile = BytesIO(b"{}")
        handle_account(request, "/api/web/auth/logout")
        self.assertEqual(request.respond.call_args.args[0], 403)

    def test_one_login_request_recovers_from_a_resuming_database(self):
        body = b'{"email":"pilot@example.test","password":"fixture"}'
        headers = Message()
        headers["X-NVIP-Request"] = "1"
        headers["Content-Type"] = "application/json"
        headers["Content-Length"] = str(len(body))
        request = Mock(command="POST", headers=headers, rfile=BytesIO(body))
        db = MagicMock()
        salt = bytes(16)
        verifier = pbkdf2_hmac("sha256", b"fixture", salt, 600000).hex()
        user = SimpleNamespace(user_id="1", full_name="Pilot", role="Explorer")
        cursor = FakeCursor([SimpleNamespace(user_id="1", salt=salt, password_hash=verifier), user])
        cursor.close = Mock()
        db.cursor.return_value = cursor

        class DriverError(Exception):
            pass

        with patch.dict("os.environ", {"NVIP_SQL_SERVER": "test.database.windows.net"}), \
             patch.dict("sys.modules", {"pyodbc": SimpleNamespace(Error=DriverError)}), \
             patch("AI.sql_catalog.connect", side_effect=[DriverError("42000", "(40613)"), db]) as connect, \
             patch("AI.sql_catalog.time.sleep"):
            handle_account(request, "/api/web/auth/login")

        self.assertEqual(connect.call_count, 2)
        self.assertEqual(request.respond.call_args.args, (200, {"user": profile(user)}))
        self.assertIn(COOKIE + "=", request.respond.call_args.kwargs["cookie"])
        self.assertEqual([stmt for stmt, _ in cursor.calls],
                         ["EXEC auth.BeginWebLogin ?", "EXEC auth.OpenWebSession ?,?,?"])

    def test_registration_limits(self):
        for password in ["short", "a" * 129]:
            with self.assertRaises(RequestError):
                credential_form({"email": "user@example.org", "password": password}, True)

    def test_profile_includes_email(self):
        row = SimpleNamespace(user_id="u-1", full_name="Ada Lovelace", email="ada@example.org", role="Researcher")
        self.assertEqual(
            profile(row),
            {"user_id": "u-1", "name": "Ada Lovelace", "email": "ada@example.org", "role": "researcher"},
        )

    def test_profile_and_password_endpoints_require_auth_and_csrf(self):
        headers = Message()
        headers["X-NVIP-Request"] = "1"
        headers["Content-Type"] = "application/json"
        headers["Content-Length"] = "2"
        request = Mock(command="PATCH", headers=headers, rfile=BytesIO(b"{}"))
        handle_account(request, "/api/web/auth/profile")
        self.assertEqual(request.respond.call_args.args[0], 401)

        csrf_missing = Message()
        csrf_missing["Content-Type"] = "application/json"
        csrf_missing["Content-Length"] = "2"
        request2 = Mock(command="POST", headers=csrf_missing, rfile=BytesIO(b"{}"))
        handle_account(request2, "/api/web/auth/password")
        self.assertEqual(request2.respond.call_args.args[0], 403)
        for fetch_site in ("cross-site", "same-site"):
            request.headers["Sec-Fetch-Site"] = fetch_site
            request.headers["Cookie"] = f"{COOKIE}={'A' * 43}"
            with patch("AI.web_accounts.connect") as connect:
                handle_account(request, "/api/web/auth/profile")
                self.assertEqual(request.respond.call_args.args[0], 403)
                connect.assert_not_called()
            del request.headers["Sec-Fetch-Site"]
            del request.headers["Cookie"]

    def test_profile_updates_only_name_and_refuses_stale_email_and_role(self):
        updated = SimpleNamespace(user_id="u-1", full_name="Ada L.", email="current@example.org", role="explorer")

        with self.assertRaises(RequestError) as role_err:
            update_profile(FakeCursor([]), {"name": "Ada", "email": "ada@example.org", "role": "researcher"}, "t")
        self.assertEqual(role_err.exception.status, 403)

        cursor = FakeCursor([updated])
        status, data, cookie = update_profile(cursor, {"name": "Ada L."}, "t")
        self.assertEqual(status, 200)
        self.assertEqual(data["user"]["name"], "Ada L.")
        self.assertEqual(data["user"]["email"], "current@example.org")
        self.assertIsNone(cookie)
        self.assertEqual(cursor.calls, [("EXEC auth.UpdateWebProfile ?,?", ("t", "Ada L."))])

        cursor = FakeCursor([])
        with self.assertRaises(RequestError) as email_err:
            update_profile(cursor, {"name": "Ada L.", "email": "old@example.org"}, "t")
        self.assertEqual(email_err.exception.status, 403)
        self.assertEqual(cursor.calls, [])

    def test_password_wrong_and_throttled_attempts_never_reach_the_write(self):
        payload = {"current_password": "WrongPassword123", "new_password": "NewPassword5678"}
        blocked = FakeCursor([])
        self.assertEqual(update_password(blocked, payload, "t")[0], 429)
        wrong = FakeCursor([SimpleNamespace(salt=bytes(16), password_hash="a" * 64)])
        self.assertEqual(update_password(wrong, payload, "t"), (401, {"error": "Current password is incorrect."}, None))
        for cursor in (blocked, wrong):
            self.assertEqual(cursor.calls, [("EXEC auth.BeginWebReauth ?", ("t",))])

    def test_password_update_verifies_current_and_rotates_session(self):
        salt = b"\x02" * 16
        old_hash = pbkdf2_hmac("sha256", b"OldPassword1234", salt, 600000).hex()
        reauth = SimpleNamespace(user_id="u-1", full_name="Ada", email="ada@example.org", role="researcher", salt=salt, password_hash=old_hash)
        updated = SimpleNamespace(user_id="u-1", full_name="Ada", email="ada@example.org", role="researcher")

        with self.assertRaises(RequestError) as short_err:
            update_password(FakeCursor([]), {"current_password": "OldPassword1234", "new_password": "short"}, "t")
        self.assertEqual(short_err.exception.status, 400)

        with self.assertRaises(RequestError) as same_err:
            update_password(FakeCursor([]), {"current_password": "OldPassword1234", "new_password": "OldPassword1234"}, "t")
        self.assertEqual(same_err.exception.status, 400)

        cursor = FakeCursor([reauth, updated])
        status, data, cookie = update_password(cursor, {"current_password": "OldPassword1234", "new_password": "NewPassword5678"}, "t")
        self.assertEqual(status, 200)
        self.assertEqual(data["user"]["email"], "ada@example.org")
        self.assertIn(COOKIE + "=", cookie)
        self.assertIn("HttpOnly", cookie)
