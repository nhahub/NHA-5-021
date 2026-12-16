"""Public research retrieval and bibliographic metadata for Scientific Literature."""
from http.client import HTTPException
from threading import BoundedSemaphore
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
import json
import re

from AI.rag import feed
from AI.rag.assistant import get_assistant, validate_question
from AI.science_api import pagination, parameters

CONVERSATION = "/api/research/conversations"
KNOWLEDGE = "/api/research/knowledge"
PAPERS = "/api/research/papers"
PAPER_SLOTS = BoundedSemaphore(3)


def conversation_query(payload):
    if not isinstance(payload, dict) or set(payload) - {"question", "history"}:
        raise ValueError("Use question and optional history.")
    question = validate_question({"question": payload.get("question")})
    history = payload.get("history", [])
    if not isinstance(history, list) or len(history) > 4:
        raise ValueError("Supply up to four previous user questions.")
    history = [validate_question({"question": q}) for q in history]
    # Resolve short references with the previous topic. Earlier user input is never cited as evidence.
    dependent = re.search(r"\b(it|its|they|their|those|that method|this method|that mission|this mission)\b|^(and|what about|why\??$|how so)", question, re.I)
    if history and dependent:
        return question + " Previous topic: " + history[-1][:350]
    return question


def reference(passage, excerpt):
    return {"id": passage["passage_id"], "title": passage["title"], "documentId": passage["document_id"],
            "sourceType": "Reference passage", "institution": passage["institution"], "url": passage["source_url"],
            "approvedPassage": excerpt, "passageId": passage["passage_id"], "provenance": passage["required_notice"],
            "locator": passage["locator"], "licenseUrl": passage["license_url"]}


def knowledge(params):
    model = get_assistant()
    if "id" in params:
        passage = next((p for p in model.search.passages if p["passage_id"] == params["id"]), None)
        if passage is None:
            if re.fullmatch("[a-f0-9]{64}", params["id"]) and feed.enabled():
                records = feed.citations(feed.request("passage", {"id": params["id"]}) or {})
                if records and records[0]["passage_id"] == params["id"]:
                    return 200, {"record": reference(records[0], records[0]["quote"])}
            return 404, {"error": "Unknown passage."}
        return 200, {"record": reference(passage, passage["text"])}
    found = {}
    for index, relevance, hybrid in model.rank(params["q"]):
        if relevance < -3 or hybrid < .21:
            continue
        window = model.search.windows[index]
        passage = model.search.passages[window["passage"]]
        found.setdefault(passage["passage_id"], reference(passage, window["text"]))
    limit, offset = pagination(params, maximum=20)
    for item in feed.evidence(params["q"]):
        found.setdefault(item["passage_id"], reference(item, item["quote"]))
    records = list(found.values())
    return 200, {"results": records[offset:offset+limit], "next_offset": offset+limit if len(records)>offset+limit else None}


DOI = re.compile(r"10\.\d{4,9}/[^\s\x00-\x1f]+", re.I)


def paper(item):
    doi = item["DOI"]
    date = (item.get("published") or {}).get("date-parts") or [[]]
    authors = [" ".join(filter(None,(a.get("given"), a.get("family")))) or a.get("name","")
               for a in item.get("author",[])[:100]]
    return {"id": doi, "doi": doi, "title": next(iter(item.get("title", [])), doi),
            "authors": [a for a in authors if a], "publicationDate": "-".join(str(n).zfill(2) for n in date[0]),
            "venue": next(iter(item.get("container-title", [])), ""), "sourceType": item.get("type"),
            "url": "https://doi.org/" + quote(doi, safe="/"), "provenance": "Crossref bibliographic record"}


def papers(params):
    cached = feed.request("papers", params)
    if cached is None and feed.endpoint():
        raise OSError("Paper feed unavailable.")
    if cached is not None:
        if "id" in params:
            if isinstance(cached.get("record"), dict):
                return 200, cached
            if cached.get("record") is None and not feed.endpoint():
                return 404, {"error": "Unknown paper."}
        if "q" in params and isinstance(cached.get("results"), list):
            return 200, cached
        raise OSError("Invalid index response.")
    endpoint = "https://api.crossref.org/works"
    if "id" in params:
        doi = params["id"]
        if not DOI.fullmatch(doi):
            raise ValueError("Expected a DOI.")
        endpoint += "/" + quote(doi, safe="")
    else:
        limit, offset = pagination(params, maximum=20)
        if offset > 10000 - limit:
            raise ValueError("Refine the search to view more records.")
        endpoint += "?" + urlencode({"query.bibliographic":params["q"], "filter":"type:journal-article",
                                     "rows":limit, "offset":offset})
    req = Request(endpoint, headers={"User-Agent":"NVIP/1.0 (https://github.com/HassanG04/AI_in_Space)",
                                     "Accept":"application/json"})
    with urlopen(req, timeout=10) as response:
        raw = response.read(5_000_001)
        if len(raw) > 5_000_000:
            raise OSError("Metadata response too large.")
        message = json.loads(raw)["message"]
    if "id" in params:
        return 200, {"record":paper(message)}
    results = [paper(item) for item in message["items"]]
    following = offset+limit if len(results)==limit and offset+limit < min(10000,message["total-results"]) else None
    return 200, {"results":results, "next_offset":following}


def serve_discovery(handler, url, model_slot):
    try:
        params = parameters(url.query, {"q","id","limit","offset"})
        if "id" in params:
            if set(params) != {"id"} or not params["id"]:
                raise ValueError("Use a single source identifier.")
        elif not params.get("q"):
            raise ValueError("Enter a search query.")
        else:
            pagination(params, maximum=20)
    except ValueError as error:
        return handler.respond(400, {"error":str(error)[:120]})
    is_paper = url.path == PAPERS
    slot = PAPER_SLOTS if is_paper else model_slot
    if not slot.acquire(blocking=False):
        return handler.respond(429, {"error":"Search is busy. Try again shortly."})
    try:
        status, result = papers(params) if is_paper else knowledge(params)
    except HTTPError as error:
        status = {404:404, 429:429}.get(error.code, 503)
        result = {"error":"Paper metadata could not be retrieved."}
    except (OSError, HTTPException, URLError, KeyError, TypeError, RuntimeError, ImportError, json.JSONDecodeError):
        status, result = 503, {"error":"Research source unavailable."}
    except ValueError as error:
        status, result = 400, {"error":str(error)[:120]}
    finally:
        slot.release()
    return handler.respond(status, result)
