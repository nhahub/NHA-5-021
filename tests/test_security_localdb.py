"""Opt-in isolated SQL Server integration. Cannot connect to Azure or an existing database."""
import base64
from contextlib import closing
from pathlib import Path
import os
import re
import secrets
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from AI import account_security as sec
from AI.web_accounts import authenticate, digest, run_action

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.getenv("NVIP_LOCALDB_SECURITY_TEST") == "1", "Windows LocalDB opt-in")
class AccountLifecycle(unittest.TestCase):
    def test_deletion_with_shared_and_private_workspaces(self):
        import pyodbc
        pyodbc.pooling = False
        dsn = (r"Driver={ODBC Driver 18 for SQL Server};Server=(localdb)\MSSQLLocalDB;"
               "Database=master;Trusted_Connection=yes;TrustServerCertificate=yes")
        name = "nvip_delete_" + uuid4().hex
        with closing(pyodbc.connect(dsn, autocommit=True)) as admin:
            admin.execute(f"CREATE DATABASE [{name}]")
            try:
                with closing(pyodbc.connect(dsn.replace("Database=master", "Database="+name),
                                            autocommit=True)) as db, closing(db.cursor()) as c:
                    c.execute("CREATE USER [ai-in-space] WITHOUT LOGIN")
                    for file in ("Database/Users.sql", "AI/sql/research_communication.sql",
                                 "AI/sql/workspace_accounts.sql", "AI/sql/account_management.sql",
                                 "AI/sql/delete_account.sql", "AI/sql/delete_account.sql",
                                 "tests/sql/delete_account.sql"):
                        text = (ROOT / file).read_text(encoding="utf-8-sig")
                        for batch in re.split(r"(?mi)^\s*GO\s*$", text.replace("N'NASA_DB'", "N'"+name+"'")):
                            if batch.strip():
                                c.execute(batch)
                                while c.nextset():
                                    pass
            finally:
                admin.execute(f"ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
                admin.execute(f"DROP DATABASE [{name}]")

    def test_authentication_verification_recovery_and_second_factor(self):
        import pyodbc
        # SQL Server rejects pooled connection resets under EXECUTE AS.
        # This opt-in suite runs in a dedicated process with local identities.
        pyodbc.pooling = False
        from cryptography.fernet import Fernet
        dsn = (r"Driver={ODBC Driver 18 for SQL Server};Server=(localdb)\MSSQLLocalDB;"
               "Database=master;Trusted_Connection=yes;TrustServerCertificate=yes")
        name = "nvip_test_" + uuid4().hex
        with closing(pyodbc.connect(dsn, autocommit=True)) as admin:
            admin.execute(f"CREATE DATABASE [{name}]")
            try:
                with closing(pyodbc.connect(dsn.replace("Database=master", "Database="+name))) as db:
                    with db, closing(db.cursor()) as c:
                        c.execute("CREATE USER [ai-in-space] WITHOUT LOGIN")
                        for file in ("Database/Users.sql", "AI/sql/research_communication.sql",
                                     "AI/sql/workspace_accounts.sql", "AI/sql/account_management.sql",
                                     "AI/sql/account_security.sql", "AI/sql/account_security.sql"):
                            text = (ROOT / file).read_text(encoding="utf-8-sig").replace("N'NASA_DB'", "N'"+name+"'")
                            for batch in re.split(r"(?mi)^\s*GO\s*$", text):
                                if batch.strip():
                                    c.execute(batch)
                                    while c.nextset():
                                        pass
                        c.execute("EXECUTE AS USER = 'ai-in-space'")
                        with patch.dict(os.environ, NVIP_ACCOUNT_SECURITY="1",
                                        NVIP_FACTOR_KEY=Fernet.generate_key().decode(),
                                        NVIP_SMTP_HOST="localhost", NVIP_SMTP_FROM="test@example.org",
                                        NVIP_SMTP_USER="fixture", NVIP_SMTP_PASSWORD="fixture",
                                        NVIP_MAIL_KEY=secrets.token_hex(32)):
                            self.lifecycle(c)
                        c.execute("REVERT")
                self.mail_round_trip(dsn.replace("Database=master", "Database="+name))
            finally:
                # Only the unique database created by this run, under the hard-coded local engine.
                admin.execute(f"ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
                admin.execute(f"DROP DATABASE [{name}]")

    def mail_round_trip(self, dsn):
        """Run the actual HTTP handlers, async worker, SQL and MIME encoding offline."""
        from email import message_from_bytes, policy
        from http.client import HTTPConnection
        import json
        import pyodbc
        from queue import Queue
        from urllib.parse import urlsplit
        from tests.test_role_access import application

        def local(*args, **kwargs):
            db = pyodbc.connect(dsn)
            db.execute("EXECUTE AS USER = 'ai-in-space'")
            db.commit()
            return db

        inbox = Queue()

        def capture(message, *, to_addrs):
            inbox.put((to_addrs, message.as_bytes(policy=policy.SMTP)))

        def receive():
            recipients, raw = inbox.get(timeout=12)
            self.assertEqual(recipients, [address])
            msg = message_from_bytes(raw, policy=policy.default)
            self.assertEqual(msg["To"], address)
            self.assertIn("15 minutes", msg.get_content())
            return msg.get_content()

        def request(action, payload=None, status=200, cookie=""):
            headers = {"Content-Type": "application/json", "X-NVIP-Request": "1"}
            if cookie:
                headers["Cookie"] = cookie
            with closing(HTTPConnection("127.0.0.1", urlsplit(url).port, timeout=15)) as conn:
                conn.request("GET" if payload is None else "POST", "/api/web/auth/"+action,
                             None if payload is None else json.dumps(payload), headers)
                resp = conn.getresponse()
                self.assertEqual(resp.status, status, action)
                self.assertEqual(resp.headers["Cache-Control"], "no-store")
                return json.loads(resp.read()), resp.getheader("Set-Cookie", "").split(";")[0]

        address = "mail-test@example.org"
        credentials = dict(email=address, password=secrets.token_hex(16))
        with (patch.dict(os.environ, NVIP_ACCOUNT_SECURITY="1", NVIP_SQL_SERVER="local.invalid",
                         NVIP_SQL_CONNECTION_STRING="", NVIP_SMTP_HOST="mail.invalid",
                         NVIP_SMTP_USER="fixture", NVIP_SMTP_PASSWORD="fixture",
                         NVIP_SMTP_FROM="test@example.org", NVIP_MAIL_KEY=secrets.token_hex(32)),
              patch("AI.database.connect", local), patch("AI.web_accounts.connect", local),
              patch("AI.web_accounts.catalog_connection", local),
              patch.object(sec.smtplib, "SMTP_SSL") as relay, application() as url):
            relay.return_value.__enter__.return_value.send_message.side_effect = capture
            result, cookie = request("register", dict(credentials, role="researcher", name="Test"), 202)
            self.assertTrue(result["verification_required"])
            self.assertFalse(cookie)
            code = re.search(r"verification code is ([0-9]{8})", receive()).group(1)
            check = dict(email=address, code=code)
            request("verify-email", check)
            request("verify-email", check, 400)
            _, cookie = request("login", credentials)
            self.assertTrue(cookie)
            self.assertTrue(request("me", cookie=cookie)[0]["user"])
            receipt, _ = request("forgot-password", dict(email=address), 202)
            self.assertTrue(receipt["accepted"])
            link = re.search(r"https://\S+", receive()).group()
            self.assertTrue(link.startswith(sec.ORIGIN + "/account/recover#token="))
            new_password = secrets.token_hex(18)
            change = dict(token=link.split("#token=")[1], new_password=new_password)
            request("reset-password", change)
            request("reset-password", change, 400)
            self.assertIsNone(request("me", cookie=cookie)[0]["user"])
            request("login", credentials, 401)
            self.assertTrue(request("login", dict(credentials, password=new_password))[1])
            self.assertEqual(relay.call_count, 2)
            self.assertTrue(relay.call_args.kwargs["context"].check_hostname)
            self.assertEqual(relay.call_args.args, ("mail.invalid", 465))
        with closing(pyodbc.connect(dsn)) as db, db, closing(db.cursor()) as c:
            c.execute("DELETE FROM auth.MailDispatch")
            c.execute("INSERT auth.MailDispatch(issued) SELECT TOP (280) SYSUTCDATETIME() FROM sys.all_objects")
            c.execute("EXECUTE AS USER = 'ai-in-space'")
            def reserve():
                return c.execute("EXEC auth.IssueChallenge ?,?,?", address, "reset", secrets.token_hex(32)).fetchone().issued
            self.assertEqual(reserve(), 0)
            c.execute("REVERT")
            c.execute("UPDATE auth.MailDispatch SET issued=DATEADD(hour,-25,issued)")
            c.execute("EXECUTE AS USER = 'ai-in-space'")
            self.assertEqual(reserve(), 1)
            c.execute("REVERT")

    def lifecycle(self, c):
        email = "fixture@example.org"
        body = dict(email=email, name="Test", password=secrets.token_hex(16), role="researcher")
        def login(**extra):
            return authenticate(c, {**body, **extra}, False)
        def token(result):
            self.assertEqual(result[0], 200)
            return digest(result[2].split(";")[0].split("=")[1])
        def issue(purpose, value):
            key = sec.token_hash(purpose, email+":"+value if purpose == "verify" else value)
            return c.execute("EXEC auth.IssueChallenge ?,?,?", email, purpose, key).fetchone().issued
        def code(secret, step):
            import hmac
            mac = hmac.digest(secret, step.to_bytes(8, "big"), "sha1")
            pos = mac[-1] & 15
            return f"{(int.from_bytes(mac[pos:pos+4],'big') & 0x7fffffff) % 1000000:06}"
        self.assertEqual(authenticate(c, body, True)[0], 202)
        self.assertIsNone(login()[2])
        self.assertIsNone(authenticate(c, body, False, browser=False)[2])
        verify = dict(email=email, code="12345678")
        def expire(purpose):
            c.execute("REVERT")
            c.execute("UPDATE auth.MailChallenges SET issued=DATEADD(minute,-20,SYSUTCDATETIME()) WHERE purpose=?", purpose)
            c.execute("EXECUTE AS USER = 'ai-in-space'")
        self.assertEqual(issue("verify", verify["code"]), 1)
        expire("verify")
        self.assertEqual(run_action(c, sec.MAIL[3], "POST", verify, None)[0], 400)
        self.assertEqual(issue("verify", verify["code"]), 1)
        for _ in range(5):
            self.assertEqual(run_action(c, sec.MAIL[3], "POST", dict(verify, code="00000000"), None)[0], 400)
        self.assertEqual(run_action(c, sec.MAIL[3], "POST", verify, None)[0], 400)
        expire("verify")
        self.assertEqual(issue("verify", verify["code"]), 1)
        self.assertEqual(issue("verify", "87654321"), 0)
        self.assertEqual(run_action(c, sec.MAIL[3], "POST", dict(verify, code="99999999"), None)[0], 400)
        self.assertEqual(run_action(c, sec.MAIL[3], "POST", verify, None)[0], 200)
        self.assertEqual(run_action(c, sec.MAIL[3], "POST", verify, None)[0], 400)
        first = token(login())
        existing = dict(body, email="existing@example.org", role="explorer")
        self.assertEqual(authenticate(c, existing, True)[0], 201)
        self.assertEqual(authenticate(c, existing, False)[0], 200)
        second = token(login())
        setup = run_action(c, sec.FACTOR[0], "POST", {}, second)[1]
        secret = base64.b32decode(setup["key"])
        step = int(time.time()) // 30
        clock = patch("AI.account_security.time.time", return_value=step * 30 + 10)
        clock.start()
        self.addCleanup(clock.stop)
        payload = dict(current_password=body["password"], setup=setup["setup"], code=code(secret, step-1))
        self.assertEqual(run_action(c, sec.FACTOR[1], "POST", payload, first)[0], 400)
        enabled = run_action(c, sec.FACTOR[1], "POST", payload, second)[1]
        self.assertTrue(enabled["enabled"])
        self.assertIsNone(run_action(c, "/api/web/auth/me", "GET", {}, first)[1]["user"])
        self.assertTrue(login()[1]["factor_required"])
        self.assertEqual(authenticate(c, body, False, browser=False)[0], 401)
        self.assertEqual(login(code=payload["code"])[0], 401)
        current = code(secret, step)
        active = token(login(code=current))
        self.assertEqual(login(code=current)[0], 401)
        value = secrets.token_urlsafe(32)
        self.assertEqual(issue("reset", value), 1)
        new = secrets.token_hex(16)
        reset = {"token": value, "new_password": new}
        expire("reset")
        self.assertEqual(run_action(c, sec.MAIL[1], "POST", reset, None)[0], 400)
        self.assertEqual(issue("reset", value), 1)
        self.assertEqual(run_action(c, sec.MAIL[1], "POST", reset, None)[0], 200)
        self.assertEqual(run_action(c, sec.MAIL[1], "POST", reset, None)[0], 400)
        self.assertIsNone(run_action(c, "/api/web/auth/me", "GET", {}, active)[1]["user"])
        self.assertEqual(login()[0], 401)
        body["password"] = new
        self.assertTrue(login()[1]["factor_required"])
        token(login(code=enabled["backup"]))
        self.assertIsNone(sec.state(c, email).factor)
        self.assertIsNone(sec.state(c, email).backup_hash)
        token(login())
