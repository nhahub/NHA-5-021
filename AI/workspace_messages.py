"""Private workspace messages served by the app identity through Azure SQL."""
from contextlib import closing
import json
import os
import re
from urllib.parse import parse_qs
from uuid import UUID

from AI.sql_catalog import connect
from AI.permissions import researcher_denial
from AI.web_accounts import EDIT_HEADER, session_hash


MESSAGE_ROUTE = re.compile(r"/api/workspaces/([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})/messages")


def handle_messages(handler, workspace_id, query):
    token_hash = session_hash(handler.headers)
    if not token_hash:
        return handler.respond(401, {"error": "A researcher session is required."})
    write = handler.command == "POST"
    if write and not handler.headers.get("Authorization") and handler.headers.get(EDIT_HEADER) != "1":
        return handler.respond(403, {"error": "Submit through the website."})
    try:
        if write:
            if handler.headers.get_content_type() != "application/json":
                return handler.respond(415, {"error": "Use application/json."})
            size = int(handler.headers.get("Content-Length", "0"))
            if not 0 < size <= 32768:
                return handler.respond(413, {"error": "Expected a message of up to 32 KiB."})
            payload = json.loads(handler.rfile.read(size))
            if not isinstance(payload, dict) or payload.keys() != {"client_id", "body"}:
                raise ValueError
            body = payload["body"]
            if not isinstance(body, str) or not body.strip() or len(body.encode("utf-16-le")) > 4000:
                raise ValueError
            args = (token_hash, workspace_id, str(UUID(str(payload["client_id"]))), body)
        else:
            params = parse_qs(query, strict_parsing=True, keep_blank_values=True, max_num_fields=1)
            if set(params) - {"after"}:
                raise ValueError
            after = int(params.get("after", ["0"])[0])
            if not 0 <= after < 2**63:
                raise ValueError
            args = (token_hash, workspace_id, after)
    except (ValueError, TypeError, RecursionError):
        return handler.respond(400, {"error": "Invalid message or pagination cursor."})

    server = os.environ.get("NVIP_SQL_SERVER")
    if not server:
        return handler.respond(503, {"error": "Workspace database unavailable."})
    try:
        import pyodbc
    except ImportError:
        return handler.respond(503, {"error": "Workspace database unavailable."})
    try:
        with closing(connect(server)) as db, db:
            db.timeout = 10
            with closing(db.cursor()) as cursor:
                current = cursor.execute("EXEC auth.WebSession ?", token_hash).fetchone()
                if denial := researcher_denial(current.role if current else None, "research-workspaces"):
                    return handler.respond(*denial)
                if write:
                    message_id = cursor.execute("EXEC research.PostMessage ?,?,?,?", *args).fetchval()
                    result = {"message_id": str(message_id)}
                else:
                    rows = cursor.execute("EXEC research.ReadMessages ?,?,?", *args)
                    result = {"messages": [
                        {"message_id": str(r.message_id), "author_id": r.author_id, "author_name": r.author_name,
                         "body": r.body, "created_at": r.created_at.isoformat() + "Z"} for r in rows
                    ]}
    except (pyodbc.Error, OSError, ValueError) as error:
        for number, status, reason in ((51001, 403, "Workspace access denied."),
                                       (51002, 400, "Invalid message."),
                                       (51003, 409, "Message ID already used for different text.")):
            if f"({number})" in str(error):
                return handler.respond(status, {"error": reason})
        handler.log_error("Workspace database unavailable: %s", type(error).__name__)
        return handler.respond(503, {"error": "Workspace database unavailable."})
    return handler.respond(200, result)
