"""Same-origin sign-in, account management, private workspace membership and expiring invitations."""
from contextlib import closing
from hashlib import pbkdf2_hmac, sha256
from hmac import compare_digest
from http.cookies import SimpleCookie, CookieError
import json
import os
import re
import secrets
import time
import logging
from threading import BoundedSemaphore, Lock
from uuid import UUID

from AI.sql_catalog import catalog_connection, connect, is_transient_connection_error, sql_state
from AI.permissions import researcher_denial
from AI import account_security as protection
from AI.site_mode import test_site

COOKIE = "__Host-nvip-session"
EDIT_HEADER = "X-NVIP-Request"
PREPARE_LOGIN = "/api/web/auth/prepare"
ACCOUNT_PATHS = {
    *protection.MAIL, *protection.FACTOR,
    PREPARE_LOGIN,
    "/api/web/auth/me",
    "/api/web/auth/register",
    "/api/web/auth/login",
    "/api/web/auth/logout",
    "/api/web/auth/profile",
    "/api/web/auth/password",
    "/api/web/auth/delete",
    "/api/web/auth/delete-check",
    "/api/workspaces",
    "/api/workspaces/invites",
    "/api/workspaces/join",
}
HASH_SLOTS = BoundedSemaphore(2)
ACCOUNT_EDITS = {"/api/web/auth/profile": "PATCH", "/api/web/auth/password": "POST", "/api/web/auth/delete": "POST",
                 "/api/web/auth/delete-check": "POST"}
EDIT_UNAVAILABLE = "Account updates are temporarily unavailable. Try again later."


def digest(value):
    return sha256(value.encode("ascii")).hexdigest()


def session_hash(headers):
    header = headers.get("Authorization")
    if header is not None:
        parts = header.split()
        if len(parts) == 2 and parts[0].lower() == "bearer" and re.fullmatch(r"[!-~]{1,2048}", parts[1]):
            return digest(parts[1])
        return None
    cookie = SimpleCookie()
    try:
        cookie.load(headers.get("Cookie", ""))
    except CookieError:
        return None
    value = cookie.get(COOKIE)
    if value and re.fullmatch(r"[A-Za-z0-9_-]{43}", value.value):
        return digest(value.value)
    return None


def session_cookie(token):
    return f"{COOKIE}={token}; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age={43200 if token else 0}"


class RequestError(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def read_body(handler):
    if handler.headers.get(EDIT_HEADER) != "1":
        raise RequestError(403, "Submit through the website.")
    if handler.headers.get_content_type() != "application/json":
        raise RequestError(415, "Use application/json.")
    size = int(handler.headers.get("Content-Length", "0"))
    if not 0 < size <= 8192:
        raise RequestError(413, "Request size exceeds the limit.")
    body = json.loads(handler.rfile.read(size))
    if not isinstance(body, dict):
        raise ValueError
    return body


def validate_email(email):
    if not isinstance(email, str) or not email.isascii() or re.search(r'[\x00-\x1f\x7f,;<>\\():"\[\]]', email) or len(email) > 255 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email.strip()):
        raise RequestError(400, "Enter a valid email address.")
    return email.strip().lower()


def validate_name(name):
    if not isinstance(name, str) or not name.strip() or len(name.strip().encode("utf-16-le")) > 400:
        raise RequestError(400, "Enter a full name of up to 200 characters.")
    return name.strip()


def credential_form(body, register):
    if test_site() and not validate_email(body.get("email")).endswith("@example.test"):
        raise RequestError(400, "Use a fictional @example.test address.")
    password = body.get("password")
    if not register:
        try:
            email = validate_email(body.get("email"))
        except RequestError:
            raise RequestError(401, "Username or password is incorrect") from None
        if not isinstance(password, str) or not 1 <= len(password) <= 128:
            raise RequestError(401, "Username or password is incorrect")
        return email, password.encode("utf-8")
    email = validate_email(body.get("email"))
    if not isinstance(password, str) or not 1 <= len(password) <= 128 or (register and len(password) < 12):
        raise RequestError(400, "Use a password of 12 to 128 characters.")
    return email, password.encode("utf-8")


def profile(row):
    return {
        "user_id": row.user_id,
        "name": row.full_name,
        "email": getattr(row, "email", None),
        "role": row.role.lower(),
    }


def api_profile(row):
    role = {"researcher": "Researcher", "explorer": "Explorer"}.get(row.role.lower(), row.role)
    return {"user_id": row.user_id, "full_name": row.full_name, "email": row.email, "role": role}


def registration_policy(body):
    if body.get("role") == "researcher" and not protection.mail_enabled():
        raise RequestError(403, "New Researcher accounts are paused until email verification is available.")


def authenticate(cursor, body, register, *, browser=True):
    if register:
        registration_policy(body)
    email, password = credential_form(body, register)
    if not HASH_SLOTS.acquire(blocking=False):
        raise RequestError(429, "Sign-in is busy. Try again shortly.")
    try:
        if register:
            name = body.get("name")
            role = body.get("role")
            if not isinstance(name, str) or not name.strip() or len(name.strip().encode("utf-16-le")) > 400 or role not in ("explorer", "researcher"):
                raise RequestError(400, "Enter a name and choose an account type.")
            salt = secrets.token_bytes(16)
            verifier = pbkdf2_hmac("sha256", password, salt, 600000).hex()
            registered = cursor.execute("EXEC auth.RegisterWebUser ?,?,?,?,?", email, name.strip(), role, salt, verifier).fetchone()
            if role == "researcher":
                cursor.execute("EXEC auth.SecurityState ?,1", email).fetchone()
                return 202, {"user": None, "verification_required": True}, None
            if not browser:
                return 201, {"user": api_profile(registered)}, None
        verify_start = time.perf_counter()
        row = cursor.execute("EXEC auth.BeginWebLogin ?", email).fetchone()
        if not register or row is None:
            verifier = pbkdf2_hmac("sha256", password, bytes(row.salt) if row else bytes(16), 600000).hex()
        if row is None or not compare_digest(row.password_hash, verifier):
            # Caller commits the attempt counter even when verification fails.
            return 401, {"error": "Username or password is incorrect"}, None
        factor_checked = False
        if protection.enabled():
            state = protection.state(cursor, email)
            if state and state.pending:
                return 202, {"user": None, "verification_required": True}, None
            if state and state.factor:
                if not body.get("code") and browser:
                    return 200, {"user": None, "factor_required": True}, None
                if not protection.check_factor(cursor, state, email, body.get("code")):
                    return 401, {"error": "Username or password is incorrect"}, None
                factor_checked = True
                if len(body["code"]) == 32:
                    cursor.execute("EXEC auth.RecoverFactor ?", email)
                    state = protection.state(cursor, email)
        token = secrets.token_urlsafe(32)
        session_start = time.perf_counter()
        statement = "EXEC auth.OpenWebSession ?,?,?,1" if factor_checked else "EXEC auth.OpenWebSession ?,?,?"
        current = cursor.execute(statement, row.user_id, verifier, digest(token)).fetchone()
        if not register and os.environ.get("NVIP_LOGIN_TIMINGS") == "1":
            logging.getLogger(__name__).info("login verify_ms=%.1f session_ms=%.1f",
                1000 * (session_start - verify_start), 1000 * (time.perf_counter() - session_start))
        if not browser:
            return 200, {"user": api_profile(current), "session_token": token, "expires_in_seconds": 43200}, None
        user = profile(current)
        if protection.enabled():
            user.update(mfa_enabled=bool(state and state.factor), email_verified=bool(state and state.verified_at))
        return (201 if register else 200), {"user": user}, session_cookie(token)
    finally:
        HASH_SLOTS.release()


def update_profile(cursor, body, token):
    if "role" in body:
        raise RequestError(403, "Account roles cannot be changed from profile settings.")
    if "email" in body:
        raise RequestError(403, "Email changes are unavailable in account settings.")
    name = validate_name(body.get("name"))
    updated = cursor.execute("EXEC auth.UpdateWebProfile ?,?", token, name).fetchone()
    if updated is None:
        raise RequestError(401, "Sign in again.")
    return 200, {"user": profile(updated)}, None


def verify_current(cursor, token, current_password):
    reauth = cursor.execute("EXEC auth.BeginWebReauth ?", token).fetchone()
    if reauth is None:
        return None, (429, {"error": "Too many password attempts. Try again in 10 minutes."}, None)
    verifier = pbkdf2_hmac("sha256", current_password.encode("utf-8"), bytes(reauth.salt), 600000).hex()
    if not compare_digest(reauth.password_hash, verifier):
        # Return normally so the shared failed-attempt counter commits.
        return None, (401, {"error": "Current password is incorrect."}, None)
    return verifier, None


def delete_account(cursor, body, token):
    password, confirmation = body.get("current_password"), body.get("confirmation")
    if set(body) != {"current_password", "confirmation"} or not isinstance(password, str) or not 1 <= len(password) <= 128:
        raise RequestError(400, "Enter your current password and confirmation.")
    user = cursor.execute("EXEC auth.WebSession ?", token).fetchone()
    if user is None:
        raise RequestError(401, "Sign in again.")
    if confirmation != "YES I WANT TO DELETE " + user.full_name:
        raise RequestError(400, "Enter the confirmation exactly as shown.")
    if not HASH_SLOTS.acquire(blocking=False):
        raise RequestError(429, "Account service is busy. Try again shortly.")
    try:
        verifier, failure = verify_current(cursor, token, password)
        if failure:
            return failure
        result = cursor.execute("EXEC auth.DeleteWebAccount ?,?,?", token, verifier, confirmation).fetchone()
        if result is None or not result.deleted:
            raise RequestError(503, EDIT_UNAVAILABLE)
        return 200, {"deleted": True, "user": None}, session_cookie("")
    finally:
        HASH_SLOTS.release()


def update_password(cursor, body, token):
    current_password = body.get("current_password")
    new_password = body.get("new_password")
    if not isinstance(current_password, str) or not 1 <= len(current_password) <= 128:
        raise RequestError(400, "Enter your current password.")
    if not isinstance(new_password, str) or not 12 <= len(new_password) <= 128:
        raise RequestError(400, "Use a new password of 12 to 128 characters.")
    if new_password == current_password:
        raise RequestError(400, "Choose a new password different from your current password.")
    if not HASH_SLOTS.acquire(blocking=False):
        raise RequestError(429, "Account service is busy. Try again shortly.")
    try:
        old_verifier, failure = verify_current(cursor, token, current_password)
        if failure:
            return failure
        new_salt = secrets.token_bytes(16)
        new_verifier = pbkdf2_hmac("sha256", new_password.encode("utf-8"), new_salt, 600000).hex()
        new_token = secrets.token_urlsafe(32)
        updated = cursor.execute(
            "EXEC auth.UpdateWebPassword ?,?,?,?,?",
            token, old_verifier, new_salt, new_verifier, digest(new_token),
        ).fetchone()
        if updated is None:
            raise RequestError(401, "Sign in again.")
        return 200, {"user": profile(updated)}, session_cookie(new_token)
    finally:
        HASH_SLOTS.release()


def run_action(cursor, path, method, body, token):
    if path in protection.MAIL:
        return protection.mail_action(cursor, path, body, token)
    if path in protection.FACTOR:
        return protection.factor_action(cursor, path, body, token)
    if path in ("/api/web/auth/login", "/api/web/auth/register"):
        return authenticate(cursor, body, path.endswith("/register"))
    if path == "/api/web/auth/logout":
        if token:
            cursor.execute("EXEC auth.CloseWebSession ?", token)
        return 200, {"user": None}, session_cookie("")
    if path == "/api/web/auth/me":
        row = cursor.execute("EXEC auth.WebSession ?", token).fetchone()
        result = profile(row) if row else None
        if row and protection.enabled():
            state = protection.state(cursor, row.email)
            result.update(mfa_enabled=bool(state and state.factor), email_verified=bool(state and state.verified_at))
        return 200, {"user": result}, None
    if path == "/api/web/auth/profile":
        return update_profile(cursor, body, token)
    if path == "/api/web/auth/delete-check":
        if not cursor.execute("EXEC auth.WebSession ?", token).fetchone():
            raise RequestError(401, "Sign in again.")
        # Check only when opening account settings. Deployment may precede DBA migration.
        capability = cursor.execute(
            "SELECT HAS_PERMS_BY_NAME(N'auth.DeleteWebAccount', 'OBJECT', 'EXECUTE'), "
            "HAS_PERMS_BY_NAME(N'auth.BeginWebReauth', 'OBJECT', 'EXECUTE')"
        ).fetchone()
        return 200, {"available": bool(capability and tuple(capability) == (1, 1))}, None
    if path == "/api/web/auth/delete":
        return delete_account(cursor, body, token)
    if path == "/api/web/auth/password":
        return update_password(cursor, body, token)
    current = cursor.execute("EXEC auth.WebSession ?", token).fetchone()
    if denial := researcher_denial(current.role if current else None, "research-workspaces"):
        return (*denial, None)
    room = title = code_hash = invitation = None
    if path == "/api/workspaces" and method == "GET":
        action = "list"
    elif path == "/api/workspaces":
        action, title = "create", body.get("title")
        if not isinstance(title, str) or not title.strip() or len(title.encode("utf-16-le")) > 320:
            raise RequestError(400, "Use a workspace name of up to 160 characters.")
        title = title.strip()
    elif path.endswith("/invites"):
        action, room = "invite", str(UUID(str(body.get("workspace_id"))))
        invitation = secrets.token_urlsafe(32)
        code_hash = digest(invitation)
    else:
        action, code = "join", body.get("code")
        if not isinstance(code, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", code):
            raise RequestError(400, "Enter the full invitation code.")
        code_hash = digest(code)
    records = cursor.execute("EXEC research.ManageRooms ?,?,?,?,?", token, action, room, title, code_hash)
    rooms = [{"id": str(r.workspace_id).lower(), "title": r.title, "owner": bool(r.is_owner)} for r in records]
    result = {"workspaces": rooms}
    if invitation:
        result["code"] = invitation
    return 200, result, None


# Share a short-lived, anonymous connection check across concurrent page opens.
# No worker runs in the background and no account or credential is read here.
_probe_lock = Lock()
_probe_cache = None


def prepare_login(server, driver):
    global _probe_cache
    if not _probe_lock.acquire(blocking=False):
        return 202, {"ready": False}
    try:
        if _probe_cache:
            host, until, ready = _probe_cache
            if server == host and time.monotonic() < until:
                return (200 if ready else 202), {"ready": ready}
        try:
            with closing(catalog_connection(server, driver, verify=True)):
                ready = True
        except driver.Error as exc:
            if not is_transient_connection_error(exc):
                raise
            ready = False
        _probe_cache = (server, time.monotonic() + (15 if ready else 2), ready)
        return (200 if ready else 202), {"ready": ready}
    finally:
        _probe_lock.release()


def handle_account(handler, path):
    method = handler.command
    if path in ACCOUNT_EDITS:
        if method != ACCOUNT_EDITS[path]:
            return handler.respond(405, {"error": "Unsupported method."})
    elif method == "GET" and path not in ("/api/web/auth/me", "/api/workspaces") or method == "POST" and path == "/api/web/auth/me" or method == "PATCH":
        return handler.respond(405, {"error": "Unsupported method."})
    try:
        if method in ("POST", "PATCH") and handler.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site"):
            raise RequestError(403, "Submit through the website.")
        token = session_hash(handler.headers)
        if not token and path.startswith("/api/workspaces"):
            return handler.respond(401, {"error": "Sign in to open private workspaces."})
        body = read_body(handler) if method in ("POST", "PATCH") else {}
        if path == "/api/web/auth/register":
            registration_policy(body)
        if path in protection.MAIL and not protection.mail_enabled():
            raise RequestError(503, "Email services are unavailable.")
        if path in protection.FACTOR and not protection.capabilities()["mfa"]:
            raise RequestError(503, "Authenticator settings unavailable.")
        if path == PREPARE_LOGIN and body:
            raise RequestError(400, "Expected an empty object.")
        if not token and path == "/api/web/auth/me":
            return handler.respond(200, {"user": None})
        if not token and path in ACCOUNT_EDITS:
            raise RequestError(401, "Sign in to manage your account or open private workspaces.")
        server = os.environ.get("NVIP_SQL_SERVER")
        if not server:
            raise RequestError(503, EDIT_UNAVAILABLE if path in ACCOUNT_EDITS else "Account services are unavailable.")
        import pyodbc
        try:
            if path == PREPARE_LOGIN:
                return handler.respond(*prepare_login(server, pyodbc))
            if path == "/api/web/auth/login":
                try:
                    connect_start = time.perf_counter()
                    db = catalog_connection(server, pyodbc, verify=True)
                    if os.environ.get("NVIP_LOGIN_TIMINGS") == "1":
                        handler.log_message("login connect_ms=%.1f", 1000 * (time.perf_counter() - connect_start))
                except pyodbc.Error as exc:
                    if not is_transient_connection_error(exc):
                        raise
                    handler.log_error("Sign-in connection unavailable before verification (SQLSTATE %s)", sql_state(exc))
                    return handler.respond(503, {
                        "error": "Account service is starting. Please try again shortly.",
                        "code": "login_not_started",
                    })
            else:
                db = connect(server)
            with closing(db), db, closing(db.cursor()) as cursor:
                db.timeout = 12
                status, data, cookie = run_action(cursor, path, method, body, token)
            if data.get("verification_required") and protection.mail_enabled():
                if not protection.schedule(validate_email(body["email"]), "verify"):
                    raise RequestError(429, "Email service busy. Sign in again shortly.")
        except pyodbc.Error as exc:
            conflict_msg = "Unable to create this account. Try signing in."
            for n, code, message in (
                (2627, 409, conflict_msg),
                (2601, 409, conflict_msg),
                (51013, 401, "Sign in again."),
                (51015, 401, "Current password is incorrect."),
                (51016, 409, "Your name changed. Refresh and confirm again."),
                (51017, 409, "Ask an administrator to transfer your shared workspaces before deleting this account."),
                (51001, 403, "Workspace access denied."),
                (51014, 400, "Invitation invalid or expired."),
            ):
                if f"({n})" in str(exc):
                    raise RequestError(code, message) from exc
            if path in ACCOUNT_EDITS:
                code = next((n for n in (2812, 229, 8144, 201, 1205) if f"({n})" in str(exc)), "unknown")
                handler.log_error("Account edit failed: %s SQL code %s", path, code)
                raise RequestError(503, EDIT_UNAVAILABLE) from exc
            if path == "/api/web/auth/login":
                handler.log_error("Sign-in database unavailable (SQLSTATE %s)", sql_state(exc))
            raise RequestError(503, "Account services are unavailable.") from exc
    except RequestError as e:
        return handler.respond(e.status, {"error": str(e)})
    except (ValueError, TypeError, RecursionError):
        return handler.respond(400, {"error": "Invalid request."})
    except (ImportError, OSError):
        return handler.respond(503, {"error": "Account services are unavailable."})
    return handler.respond(status, data, cookie=cookie)
