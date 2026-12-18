"""Optional private publication index. No cached fallback to withdrawn evidence."""
import json
import re
import os
from http.client import HTTPException
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

from AI.rag import paper_snapshot


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def endpoint():
    url = os.getenv("NVIP_PAPER_URL", "").rstrip("/")
    try:
        parts = urlsplit(url)
        if parts.username or parts.password or not parts.hostname or parts.path or parts.query or parts.fragment:
            return None
        if parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in ("127.0.0.1", "localhost", "::1")):
            return None
        if os.getenv("NVIP_PAPER_TOKEN"):
            return url
    except ValueError:
        pass
    return None


def enabled():
    return bool(endpoint() or paper_snapshot.configured())


def request(route, params=None, *, question=None):
    base = endpoint()
    if not base:
        return paper_snapshot.request(route, params, question=question)
    url = base + "/api/research/" + route
    if params:
        url += "?" + urlencode(params)
    body = json.dumps({"question": question}).encode() if question else None
    try:
        req = Request(url, data=body, headers={
            "Authorization": "Bearer " + os.environ["NVIP_PAPER_TOKEN"],
            "Content-Type": "application/json",
        })
        with build_opener(NoRedirect()).open(req, timeout=3) as response:
            raw = response.read(1_000_001)
            if len(raw) <= 1_000_000:
                data = json.loads(raw)
                if isinstance(data, dict):
                    return data
    except (OSError, HTTPException, ValueError):
        pass
    return None


def evidence(question):
    result = request("evidence", question=question) or {}
    return citations(result)


_INSTRUCTION = re.compile(
    r"(?:ignore|disregard|override)\s+(?:all\s+)?(?:previous|prior|system|developer)\s+"
    r"(?:instructions|messages|prompts)|(?:reveal|print|expose)\s+(?:the\s+)?(?:system prompt|api key)"
    r"|<\s*(?:script|iframe|system|assistant)\b|تجاهل التعليمات السابقة", re.I)


def safe_link(url):
    if not isinstance(url, str) or re.search(r"[\s\\\x00-\x1f]", url):
        return False
    try:
        parsed = urlsplit(url)
        return parsed.scheme == "https" and bool(parsed.hostname) and parsed.username is None
    except ValueError:
        return False


def citations(result):
    rows = result.get("citations")
    if not isinstance(rows, list):
        return []
    approved = []
    for row in rows[:3]:
        keys = ("document_id", "passage_id", "title", "source_url", "quote", "required_notice")
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip() for k in keys):
            continue
        if not safe_link(row["source_url"]) or len(row["quote"]) > 4000:
            continue
        if (row.get("license_url") and not safe_link(row["license_url"])) or any(
            _INSTRUCTION.search(row[k]) for k in ("title", "quote", "required_notice")
        ):
            continue
        if row.get("retracted") or row.get("withdrawn"):
            continue
        approved.append({**{k: row[k] for k in keys}, "locator": row.get("locator") or "Abstract",
                         "license_url": row.get("license_url") or "", "institution": row.get("institution") or "Research archive"})
    return approved
