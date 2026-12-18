"""Optional SQL-backed account factors and transactional email. No email or code logging."""
from AI.site_mode import test_site

import base64
from concurrent.futures import ThreadPoolExecutor
from email.message import EmailMessage
import hashlib
import hmac
import logging
import os
import re
import secrets
import smtplib
import ssl
from threading import BoundedSemaphore
import time

MAIL = ("/api/web/auth/forgot-password", "/api/web/auth/reset-password",
        "/api/web/auth/send-verification", "/api/web/auth/verify-email")
FACTOR = ("/api/web/auth/factor/start", "/api/web/auth/factor/enable", "/api/web/auth/factor/disable")
POOL = ThreadPoolExecutor(max_workers=2)
SLOTS = BoundedSemaphore(12)
ORIGIN = "https://ai-in-space.azurewebsites.net"


def enabled():
    return not test_site() and os.getenv("NVIP_ACCOUNT_SECURITY") == "1"


def cipher():
    from cryptography.fernet import Fernet
    from AI.web_accounts import RequestError
    try:
        return Fernet(os.environ["NVIP_FACTOR_KEY"].encode("ascii"))
    except (KeyError, ValueError):
        raise RequestError(503, "Authenticator temporarily unavailable.") from None


def mail_enabled():
    return enabled() and all(os.getenv("NVIP_" + setting) for setting in
                             ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM", "MAIL_KEY")) and (
        len(os.environ["NVIP_MAIL_KEY"]) >= 32)


def capabilities():
    mail = mail_enabled()
    return {"recovery": mail, "resend_verification": mail, "verification_mode": "code" if mail else None,
            "researcher_registration": mail, "mfa": enabled() and bool(os.getenv("NVIP_FACTOR_KEY"))}


def state(cursor, email):
    return cursor.execute("EXEC auth.SecurityState ?", email).fetchone()


def token_hash(purpose, value):
    return hmac.new(os.environ["NVIP_MAIL_KEY"].encode(), (purpose + ":" + value).encode(), "sha256").hexdigest()


def deliver(email, purpose, value):
    message = EmailMessage()
    message["From"] = os.environ["NVIP_SMTP_FROM"]
    message["To"] = email
    message["Subject"] = "NVIP • " + ("Verify your email" if purpose == "verify" else "Reset your password")
    action = ("Your verification code is " + value if purpose == "verify" else
              "Choose a new password at " + ORIGIN + "/account/recover#token=" + value)
    message.set_content(action + "\nThis expires in 15 minutes. If you did not request it, ignore this email.")
    with smtplib.SMTP_SSL(os.environ["NVIP_SMTP_HOST"], 465, timeout=10,
                          context=ssl.create_default_context()) as smtp:
        smtp.login(os.environ["NVIP_SMTP_USER"], os.environ["NVIP_SMTP_PASSWORD"])
        smtp.send_message(message, to_addrs=[email])


def schedule(email, purpose):
    # Queue the lookup as well as delivery. A receipt never discloses account existence.
    from AI.database import app_cursor
    if not SLOTS.acquire(blocking=False):
        return False

    def work():
        try:
            value = f"{secrets.randbelow(100_000_000):08}" if purpose == "verify" else secrets.token_urlsafe(32)
            data = email + ":" + value if purpose == "verify" else value
            with app_cursor() as cursor:
                issued = cursor.execute("EXEC auth.IssueChallenge ?,?,?", email, purpose,
                                        token_hash(purpose, data)).fetchone()
                ok = issued.issued
                if ok:
                    recipient = issued.recipient
            if ok:
                from AI.web_accounts import validate_email
                recipient = validate_email(recipient)
                # Always send to the stored address, never an input alias that SQL
                # might consider equivalent under a case/accent-insensitive collation.
                deliver(recipient, purpose, value)
        except Exception as error:
            logging.error("security_event=delivery_failed class=%s", type(error).__name__)
        finally:
            SLOTS.release()

    POOL.submit(work)
    return True


def mail_action(cursor, path, body, token):
    from AI.web_accounts import validate_email, RequestError, HASH_SLOTS, session_cookie
    if not mail_enabled():
        raise RequestError(503, "Email services are unavailable.")
    if path.endswith("forgot-password") or path.endswith("send-verification"):
        if path.endswith("send-verification") and not body.get("email"):
            row = cursor.execute("EXEC auth.WebSession ?", token).fetchone() if token else None
            if not row:
                raise RequestError(401, "Sign in again.")
            email = row.email
        else:
            email = validate_email(body.get("email"))
        if not schedule(email, "reset" if path.endswith("forgot-password") else "verify"):
            raise RequestError(429, "Email service busy. Try again later.")
        return 202, {"accepted": True}, None

    reset = path.endswith("reset-password")
    if reset:
        value, password = body.get("token"), body.get("new_password")
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", value):
            raise RequestError(400, "Invalid recovery link.")
        if not isinstance(password, str) or not 12 <= len(password) <= 128:
            raise RequestError(400, "Use 12 to 128 characters.")
        if not HASH_SLOTS.acquire(blocking=False):
            raise RequestError(429, "Please retry shortly.")
        try:
            salt = secrets.token_bytes(16)
            verifier = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000).hex()
            used = cursor.execute("EXEC auth.UseChallenge 'reset',?,NULL,?,?",
                                  token_hash("reset", value), salt, verifier).fetchone().accepted
        finally:
            HASH_SLOTS.release()
    else:
        address = validate_email(body.get("email"))
        code = body.get("code")
        if not isinstance(code, str) or not re.fullmatch("[0-9]{8}", code):
            raise RequestError(400, "Invalid code.")
        used = cursor.execute("EXEC auth.UseChallenge 'verify',?,?",
                              token_hash("verify", address + ":" + code), address).fetchone().accepted
    if not used:
        return 400, {"error": "Invalid or expired link or code."}, None  # commit failed attempt
    return 200, {"ok": True}, session_cookie("") if reset else None


def matching_step(secret, code, now=None):
    if not isinstance(code, str) or not re.fullmatch("[0-9]{6}", code):
        return None
    current = int(time.time() if now is None else now) // 30
    for step in (current, current - 1, current + 1):
        if step < 0:
            continue
        mac = hmac.digest(secret, step.to_bytes(8, "big"), "sha1")
        offset = mac[-1] & 15
        number = (int.from_bytes(mac[offset:offset+4], "big") & 0x7fffffff) % 1000000
        if hmac.compare_digest(f"{number:06}", code):
            return step
    return None


def check_factor(cursor, row, email, code):
    if not isinstance(code, str):
        return False
    backup = hashlib.sha256(code.encode()).hexdigest()
    if row.backup_hash and hmac.compare_digest(row.backup_hash, backup):
        step = None
    else:
        backup = None
        from cryptography.fernet import InvalidToken
        try:
            step = matching_step(cipher().decrypt(bytes(row.factor)), code)
        except InvalidToken:
            from AI.web_accounts import RequestError
            raise RequestError(503, "Authenticator temporarily unavailable.") from None
        if step is None:
            return False
    return bool(cursor.execute("EXEC auth.UseFactor ?,?,?", email, step, backup).fetchone().accepted)


def factor_action(cursor, path, body, token):
    from AI.web_accounts import verify_current, RequestError, HASH_SLOTS
    if not capabilities()["mfa"]:
        raise RequestError(503, "Authenticator settings unavailable.")
    user = cursor.execute("EXEC auth.WebSession ?", token).fetchone() if token else None
    if not user:
        raise RequestError(401, "Sign in again.")
    row = state(cursor, user.email)
    active = bool(row and row.factor)
    disable = path.endswith("/disable")
    if disable != active:
        raise RequestError(409, "Reload your account settings.")
    if path.endswith("/start"):
        secret = secrets.token_bytes(20)
        setup = cipher().encrypt(token.encode() + b":" + secret)
        return 200, {"key": base64.b32encode(secret).decode(), "setup": setup.decode()}, None
    password = body.get("current_password")
    if not isinstance(password, str) or not 1 <= len(password) <= 128:
        raise RequestError(400, "Enter your current password.")
    if not HASH_SLOTS.acquire(blocking=False):
        raise RequestError(429, "Try again shortly.")
    try:
        verifier, failure = verify_current(cursor, token, password)
        if failure:
            return failure
    finally:
        HASH_SLOTS.release()
    invalid = 400, {"error": "Check the code or restart setup."}, None
    if disable:
        if not check_factor(cursor, row, user.email, body.get("code")):
            return invalid
        factor, step, backup = None, -1, None
    else:
        from cryptography.fernet import InvalidToken
        try:
            decoded = cipher().decrypt(body.get("setup", ""), ttl=600)
        except (InvalidToken, TypeError):
            return invalid
        identity, _, secret = decoded.partition(b":")
        if identity != token.encode() or len(secret) != 20:
            return invalid
        step = matching_step(secret, body.get("code"))
        if step is None:
            return invalid
        factor, backup = cipher().encrypt(secret), secrets.token_hex(16)
    cursor.execute("EXEC auth.SecurityFactor ?,?,?,?,?", token, verifier, factor, step,
                   hashlib.sha256(backup.encode()).hexdigest() if backup else None)
    return 200, {"enabled": not disable, "backup": backup}, None
