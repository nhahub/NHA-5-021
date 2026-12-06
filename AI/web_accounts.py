"""Same-origin sign-in, private workspace membership and expiring invitations."""
from contextlib import closing
from hashlib import pbkdf2_hmac, sha256
from hmac import compare_digest
from http.cookies import SimpleCookie, CookieError
import json
import os
import re
import secrets
from threading import BoundedSemaphore
from uuid import UUID

from AI.sql_catalog import connect

COOKIE = "__Host-nvip-session"
EDIT_HEADER = "X-NVIP-Request"
ACCOUNT_PATHS = {"/api/web/auth/me", "/api/web/auth/register", "/api/web/auth/login", "/api/web/auth/logout",
                 "/api/workspaces", "/api/workspaces/invites", "/api/workspaces/join"}
HASH_SLOTS = BoundedSemaphore(2)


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


def credential_form(body, register):
    email = body.get("email")
    password = body.get("password")
    if not isinstance(email, str) or not email.isascii() or len(email)>255 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email.strip()):
        raise RequestError(400, "Enter a valid email address.")
    if not isinstance(password, str) or not 1 <= len(password) <= 128 or (register and len(password)<12):
        raise RequestError(400, "Use a password of 12 to 128 characters.")
    return email.strip().lower(), password.encode("utf-8")


def profile(row):
    return {"user_id": row.user_id, "name": row.full_name, "role": row.role.lower()}


def api_profile(row):
    role = {"researcher": "Researcher", "explorer": "Explorer"}.get(row.role.lower(), row.role)
    return {"user_id": row.user_id, "full_name": row.full_name, "email": row.email, "role": role}


def authenticate(cursor, body, register, *, browser=True):
    email, password = credential_form(body, register)
    if not HASH_SLOTS.acquire(blocking=False):
        raise RequestError(429, "Sign-in is busy. Try again shortly.")
    try:
        if register:
            name = body.get("name")
            role = body.get("role")
            if not isinstance(name,str) or not name.strip() or len(name.strip().encode("utf-16-le"))>400 or role not in ("explorer","researcher"):
                raise RequestError(400,"Enter a name and choose an account type.")
            salt = secrets.token_bytes(16)
            verifier = pbkdf2_hmac("sha256",password,salt,600000).hex()
            registered = cursor.execute("EXEC auth.RegisterWebUser ?,?,?,?,?",email,name.strip(),role,salt,verifier).fetchone()
            if not browser:
                return 201, {"user": api_profile(registered)}, None
        row = cursor.execute("EXEC auth.BeginWebLogin ?",email).fetchone()
        if not register or row is None:
            verifier = pbkdf2_hmac("sha256",password,bytes(row.salt) if row else bytes(16),600000).hex()
        if row is None or not compare_digest(row.password_hash,verifier):
            # Caller commits the attempt counter even when verification fails.
            return 401, {"error":"Unable to sign in with these credentials."}, None
        token = secrets.token_urlsafe(32)
        current = cursor.execute("EXEC auth.OpenWebSession ?,?,?",row.user_id,verifier,digest(token)).fetchone()
        if not browser:
            return 200, {"user": api_profile(current), "session_token": token, "expires_in_seconds": 43200}, None
        return (201 if register else 200), {"user": profile(current)}, session_cookie(token)
    finally:
        HASH_SLOTS.release()


def run_action(cursor, path, method, body, token):
    if path in ("/api/web/auth/login","/api/web/auth/register"):
        return authenticate(cursor,body,path.endswith("/register"))
    if path == "/api/web/auth/logout":
        if token:
            cursor.execute("EXEC auth.CloseWebSession ?",token)
        return 200, {"user":None}, session_cookie("")
    if path == "/api/web/auth/me":
        row = cursor.execute("EXEC auth.WebSession ?",token).fetchone()
        return 200, {"user":profile(row) if row else None}, None
    room = title = code_hash = invitation = None
    if path == "/api/workspaces" and method == "GET":
        action = "list"
    elif path == "/api/workspaces":
        action, title = "create", body.get("title")
        if not isinstance(title,str) or not title.strip() or len(title.encode("utf-16-le")) > 320:
            raise RequestError(400,"Use a workspace name of up to 160 characters.")
        title = title.strip()
    elif path.endswith("/invites"):
        action, room = "invite", str(UUID(str(body.get("workspace_id"))))
        invitation = secrets.token_urlsafe(32)
        code_hash = digest(invitation)
    else:
        action, code = "join", body.get("code")
        if not isinstance(code,str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",code):
            raise RequestError(400,"Enter the full invitation code.")
        code_hash = digest(code)
    records = cursor.execute("EXEC research.ManageRooms ?,?,?,?,?",token,action,room,title,code_hash)
    rooms = [{"id":str(r.workspace_id).lower(),"title":r.title,"owner":bool(r.is_owner)} for r in records]
    result = {"workspaces":rooms}
    if invitation:
        result["code"] = invitation
    return 200, result, None


def handle_account(handler, path):
    method = handler.command
    if method == "GET" and path not in ("/api/web/auth/me","/api/workspaces") or method == "POST" and path == "/api/web/auth/me":
        return handler.respond(405, {"error":"Unsupported method."})
    try:
        body = read_body(handler) if method == "POST" else {}
        token = session_hash(handler.headers)
        if not token and path == "/api/web/auth/me":
            return handler.respond(200, {"user":None})
        if not token and path.startswith("/api/workspaces"):
            raise RequestError(401,"Sign in to open private workspaces.")
        server = os.environ.get("NVIP_SQL_SERVER")
        if not server:
            raise RequestError(503,"Account services are unavailable.")
        import pyodbc
        try:
            with closing(connect(server)) as db, db, closing(db.cursor()) as cursor:
                db.timeout = 12
                status, data, cookie = run_action(cursor,path,method,body,token)
        except pyodbc.Error as exc:
            for n, code, message in ((2627,409,"Unable to create this account. Try signing in."),(2601,409,"Unable to create this account. Try signing in."),
                                      (51013,401,"Sign in again."),(51001,403,"Workspace access denied."),
                                      (51014,400,"Invitation invalid or expired.")):
                if f"({n})" in str(exc):
                    raise RequestError(code,message) from exc
            raise RequestError(503,"Account services are unavailable.") from exc
    except RequestError as e:
        return handler.respond(e.status, {"error":str(e)})
    except (ValueError, TypeError, RecursionError):
        return handler.respond(400, {"error":"Invalid request."})
    except (ImportError, OSError):
        return handler.respond(503, {"error":"Account services are unavailable."})
    return handler.respond(status,data, cookie=cookie)
