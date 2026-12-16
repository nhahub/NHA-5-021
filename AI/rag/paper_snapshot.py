"""Validate and serve the bounded publication index pushed by the collector."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from hmac import compare_digest
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Lock
from urllib.parse import urlsplit

from AI.rag.corpus import STOP

ROUTE = "/api/internal/research/snapshot"
MAX_BYTES = 2 * 1024 * 1024
MAX_PAPERS = 400
MAX_PASSAGES = 1600
MAX_AGE = timedelta(hours=48)
SOURCES = {"arxiv-astronomy", "arxiv-imagery", "crossref-updates", "ntrs"}
HOSTS = {"arxiv": "arxiv.org", "crossref": "doi.org", "ntrs": "ntrs.nasa.gov"}
LICENSE = re.compile(r"https://creativecommons\.org/(?:licenses/by/4\.0|publicdomain/zero/1\.0)/?")
ID = re.compile(r"[0-9a-f]{64}")
WRITER = Lock()


def configured():
    return bool(os.getenv("NVIP_PAPER_SNAPSHOT_PATH"))


def authorized(header):
    token = os.getenv("NVIP_PAPER_PUSH_TOKEN", "")
    return len(token) >= 32 and compare_digest(
        sha256(header.encode()).digest(), sha256(("Bearer " + token).encode()).digest()
    )


def timestamp(value):
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError("Invalid snapshot time.")
    date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if date.tzinfo is None:
        raise ValueError("Snapshot times must include a timezone.")
    return date


def safe_text(value, limit):
    return isinstance(value, str) and 0 < len(value.strip()) <= len(value) <= limit


def safe_url(value, source):
    if not safe_text(value, 800) or re.search(r"\s|[\\<>]", value):
        return False
    parts = urlsplit(value)
    return parts.scheme == "https" and parts.netloc == HOSTS.get(source) and parts.path.startswith("/")


def validate(raw, now):
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) != {"captured_at", "papers", "citations", "sources"}:
        raise ValueError("Invalid snapshot format.")
    captured = timestamp(data["captured_at"])
    if captured > now + timedelta(minutes=5) or captured < now - MAX_AGE:
        raise ValueError("Snapshot timestamp is outside the accepted window.")
    papers, citations, sources = data["papers"], data["citations"], data["sources"]
    if not isinstance(papers, list) or len(papers) > MAX_PAPERS:
        raise ValueError("Invalid paper count.")
    if not isinstance(citations, list) or len(citations) > MAX_PASSAGES:
        raise ValueError("Invalid passage count.")
    if not isinstance(sources, list) or len(sources) > len(SOURCES):
        raise ValueError("Invalid source status.")
    seen_sources = set()
    for row in sources:
        if not isinstance(row, dict) or set(row) != {"source", "last_success", "last_error"}:
            raise ValueError("Invalid source status.")
        name = row["source"]
        if name not in SOURCES or name in seen_sources or type(row["last_error"]) is not bool:
            raise ValueError("Invalid source status.")
        if row["last_success"] is not None and timestamp(row["last_success"]) > now + timedelta(minutes=5):
            raise ValueError("Invalid source sync time.")
        seen_sources.add(name)
    by_id = {}
    for row in papers:
        if (not isinstance(row, dict) or set(row) != {
            "id", "title", "url", "publicationDate", "authors", "provenance"
        } or row["provenance"] not in HOSTS or not safe_text(row["id"], 300)
                or row["id"] in by_id or not safe_text(row["title"], 1000)
                or not safe_url(row["url"], row["provenance"])
                or not isinstance(row["publicationDate"], str)
                or (row["publicationDate"] and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["publicationDate"]))
                or not isinstance(row["authors"], list) or len(row["authors"]) > 20
                or not all(safe_text(author, 200) for author in row["authors"])):
            raise ValueError("Invalid publication.")
        by_id[row["id"]] = row
    seen_passages = set()
    for row in citations:
        if not isinstance(row, dict) or set(row) != {
            "document_id", "passage_id", "quote", "license_url", "required_notice"
        }:
            raise ValueError("Invalid passage.")
        paper = by_id.get(row["document_id"])
        if (not paper or paper["provenance"] != "arxiv" or not safe_text(row["passage_id"], 64)
                or not ID.fullmatch(row["passage_id"]) or row["passage_id"] in seen_passages
                or not safe_text(row["quote"], 4000) or not safe_text(row["required_notice"], 20000)
                or not isinstance(row["license_url"], str) or not LICENSE.fullmatch(row["license_url"])):
            raise ValueError("Passage lacks valid attribution or permitted reuse.")
        seen_passages.add(row["passage_id"])
    return data


def load(path):
    try:
        with path.open("rb") as stored:
            raw = stored.read(MAX_BYTES + 1)
        if len(raw) <= MAX_BYTES:
            return json.loads(raw)
    except (OSError, ValueError):
        pass
    return None


def publish(raw, now=None):
    if len(raw) > MAX_BYTES:
        raise ValueError("Snapshot exceeds 2 MiB.")
    data = validate(raw, now or datetime.now(timezone.utc))
    path = Path(os.environ["NVIP_PAPER_SNAPSHOT_PATH"])
    with WRITER:
        previous = load(path)
        if previous and timestamp(previous["captured_at"]) >= timestamp(data["captured_at"]):
            if previous == data:
                return {"status": "unchanged", "papers": len(data["papers"]), "passages": len(data["citations"])}
            raise FileExistsError("Snapshot is older than the active index.")
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            try:
                output.write(raw)
                output.flush()
                os.fsync(output.fileno())
                output.close()
                os.replace(temporary, path)
            finally:
                temporary.unlink(missing_ok=True)
    return {"status": "published", "papers": len(data["papers"]), "passages": len(data["citations"])}


def counts():
    if not configured():
        return None
    data = load(Path(os.environ["NVIP_PAPER_SNAPSHOT_PATH"]))
    if not data:
        return None
    captured = timestamp(data["captured_at"])
    return {"captured_at": data["captured_at"], "papers": len(data["papers"]),
            "passages": len(data["citations"]), "current": datetime.now(timezone.utc) - captured <= MAX_AGE}


def keywords(text):
    return {word for word in re.findall(r"[^\W_]+", text.casefold()) if len(word)>2 and word not in STOP}


def matches(query, title, more=""):
    title_words = keywords(title)
    title_hits = len(query & title_words)
    overlap = len(query & (title_words | keywords(more)))
    if not query or overlap < min(2, len(query)):
        return 0
    return overlap + title_hits


def request(route, params=None, *, question=None):
    if not configured():
        return None
    data = load(Path(os.environ["NVIP_PAPER_SNAPSHOT_PATH"]))
    if not data:
        return None
    now = datetime.now(timezone.utc)
    if route == "paper-sync":
        return {"expected_sources": sorted(SOURCES), "sources": data["sources"]}
    captured = timestamp(data["captured_at"])
    if now - captured > MAX_AGE:
        return None
    params = params or {}
    if route == "papers":
        papers = data["papers"]
        if "id" in params:
            record = next((p for p in papers if p["id"] == params["id"]), None)
            return {"record": record}
        query = keywords(params["q"])
        ranked = []
        if query:
            for paper in papers:
                score = matches(query, paper["title"], " ".join(paper["authors"]))
                if score:
                    ranked.append((score, paper))
        ranked.sort(key=lambda item: (item[0], item[1]["publicationDate"]), reverse=True)
        limit, offset = int(params.get("limit", 10)), int(params.get("offset", 0))
        return {"results": [row for _, row in ranked[offset:offset+limit]],
                "next_offset": offset + limit if len(ranked) > offset + limit else None}
    papers = {row["id"]: row for row in data["papers"]}
    if route == "passage":
        candidates = [row for row in data["citations"] if row["passage_id"] == params.get("id")]
    elif route == "evidence":
        query = keywords(question or "")
        aliases = re.findall(r"\b\d{4}\.\d{4,5}(?:v\d+)?\b", question or "")
        if not query and not aliases:
            return {"citations": []}
        ranked = []
        for row in data["citations"]:
            paper = papers[row["document_id"]]
            score = matches(query, paper["title"], row["quote"]) if query else 0
            if any(paper["url"].rsplit("/", 1)[-1].split("v", 1)[0] == alias.split("v", 1)[0] for alias in aliases):
                score += 100
            if score:
                ranked.append((score, row))
        ranked.sort(key=lambda item: item[0], reverse=True)
        candidates = [row for _, row in ranked]
    else:
        return None
    results, used = [], set()
    for row in candidates:
        doc = row["document_id"]
        if doc not in used:
            paper = papers[doc]
            used.add(doc)
            results.append({**row, "title": paper["title"], "source_url": paper["url"], "institution": "arXiv"})
        if len(results) == 3:
            break
    return {"citations": results}
