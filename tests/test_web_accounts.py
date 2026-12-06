from email.message import Message
from io import BytesIO
from unittest import TestCase
from unittest.mock import Mock

from AI.web_accounts import COOKIE, credential_form, digest, handle_account, session_cookie, session_hash, RequestError


class WebAccountTests(TestCase):
    def test_cookie_and_bearer_identity(self):
        token = "A"*43
        self.assertEqual(session_hash({"Cookie":f"{COOKIE}={token}"}), digest(token))
        self.assertEqual(session_hash({"Authorization":"Bearer old-client"}), digest("old-client"))
        self.assertIsNone(session_hash({"Authorization":"invalid", "Cookie":f"{COOKIE}={token}"}))
        self.assertIsNone(session_hash({"Cookie":f"{COOKIE}=bad"}))
        for flag in ["HttpOnly","Secure","Path=/","SameSite=Lax"]:
            self.assertIn(flag,session_cookie(token))
        self.assertIn("Max-Age=0",session_cookie(""))

    def test_preview_and_cross_site_requests(self):
        request=Mock(command="GET", headers=Message())
        handle_account(request,"/api/workspaces")
        self.assertEqual(request.respond.call_args.args[0],401)
        handle_account(request,"/api/web/auth/me")
        self.assertEqual(request.respond.call_args.args,(200,{"user":None}))
        request.command="POST"
        request.rfile=BytesIO(b"{}")
        handle_account(request,"/api/web/auth/logout")
        self.assertEqual(request.respond.call_args.args[0],403)

    def test_registration_limits(self):
        for password in ["short","a"*129]:
            with self.assertRaises(RequestError):
                credential_form({"email":"user@example.org","password":password},True)
