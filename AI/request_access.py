"""Resolve the caller through the existing browser or bearer session contract."""

from contextlib import closing
import os

from AI.auth import get_user_for_token
from AI.permissions import researcher_denial
from AI.sql_catalog import connect
from AI.web_accounts import session_hash


def verified_role(headers):
    token_hash = session_hash(headers)
    if not token_hash:
        return None
    if headers.get("Authorization") is not None:
        user = get_user_for_token(headers["Authorization"].split()[1])
        return user.get("role") if user else None
    server = os.environ.get("NVIP_SQL_SERVER")
    if not server:
        raise RuntimeError("Browser account database unavailable")
    with closing(connect(server)) as db, closing(db.cursor()) as cursor:
        db.timeout = 10
        row = cursor.execute("EXEC auth.WebSession ?", token_hash).fetchone()
        return row.role if row else None


def scientific_denial(handler, permission):
    try:
        return researcher_denial(verified_role(handler.headers), permission)
    except Exception as error:
        handler.log_error("Scientific authorization unavailable: %s", type(error).__name__)
        return 503, {"error": "Authentication is temporarily unavailable."}
