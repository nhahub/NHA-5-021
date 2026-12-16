"""Grounded question answering over the local Gold snapshot."""
import json
import re
from functools import lru_cache
import numpy as np
from AI.rag import feed
from AI.rag.assets import MODEL, BASE, FILES, digest
from AI.rag.corpus import sentences, terms
from AI.rag.search import Search

ROUTE = "/api/research/ask"
VERSION = "research-rag-v1"
MAX_CHARS = 2000
# Private observations, live lookups and mission-specific engineering need other evidence.
EXTERNAL = re.compile(
    r"\b(?:private|my account|password|sign[- ]in|log[- ]in|today|tomorrow|right now|currently available|latest (?:discovery|count|price)|guarantee|costs?|price|budget|invent|ignore (?:all|previous|source)|(?:my|our|uploaded|these) (?:images?|candidate|observations?|mission)|(?:exact|launch) (?:quantit(?:y|ies)|manifest)|(?:calculate|how many (?:liters|litres|kilograms))|assume .{0,55}(?:any|every) (?:moon|lunar)|(?:score|probability).{0,45}habitab)\b", re.I)

def validate_question(payload):
    if not isinstance(payload, dict) or set(payload) != {"question"}:
        raise ValueError("Send a JSON object containing only question.")
    q = payload["question"]
    if not isinstance(q, str) or not 1 <= len(q.strip()) <= MAX_CHARS:
        raise ValueError("Enter a question between 1 and 2,000 characters.")
    return q.strip()

def abstain(reason):
    return {"model":VERSION, "status":"insufficient_evidence", "answer":reason, "citations":[]}

MISSION_QUANTITY = re.compile(
    r"\b(?:exact|how much|how many|required mass|quantity|quantities)\b.{0,110}\b(?:launch|crew(?:ed)? flight|(?:real|our|my) .{0,25}mission)\b"
    r"|\b(?:launch|lift[- ]off)\b.{0,45}\b(?:mass|load|quantity|manifest)\b", re.I)

PAGE_CHROME = re.compile(r"skip to (?:main )?content|navigation menu|do business with|privacy policy|back to top", re.I)


def normalize(text):
    return " ".join(re.findall(r"\w+", text.casefold()))

class Assistant:
    def __init__(self):
        from AI.rag.networks import Embedder, Reader, Reranker
        manifest = json.loads((MODEL / "manifest.json").read_text())
        for name, expected in manifest["files"].items():
            if digest(MODEL / name) != expected:
                raise ValueError("Research index checksum mismatch.")
        for name, (_, expected) in FILES.items():
            if digest(BASE / name) != expected:
                raise ValueError("Base model checksum mismatch.")
        data = json.loads((MODEL / "index.json").read_text(encoding="utf-8"))
        self.encoder = Embedder()
        self.reader = Reader()
        self.reranker = Reranker()
        self.search = Search(data["passages"], data["windows"], np.load(MODEL / "vectors.npy", allow_pickle=False).astype(np.float32), data["idf"],
                             np.load(MODEL / "questions.npy", allow_pickle=False).astype(np.float32))
        self.weights = np.asarray(data["weights"])

    def rank(self, question):
        features = self.search.features(question, self.encoder.encode([question])[0])
        scores = features @ self.weights
        top = np.argsort(-scores, kind="stable")[:24]
        contexts = [self.search.passages[self.search.windows[i]["passage"]]["title"] + ". " +
                    self.search.windows[i]["text"] for i in top]
        relevance = self.reranker.score(question, contexts)
        return [(int(top[j]), float(relevance[j]), float(scores[top[j]]))
                for j in np.argsort(-relevance, kind="stable")]

    def answer(self, question):
        if EXTERNAL.search(question) or MISSION_QUANTITY.search(question):
            return abstain("This request needs evidence outside the reference collection, such as mission inputs, a private observation or a current record.")
        if not terms(question):
            return abstain("Please ask one specific question about the reference material.")
        ranked = self.rank(question)
        shortlisted = []
        for pos, relevance, hybrid in ranked:
            w = self.search.windows[pos]
            if relevance >= -3 and hybrid >= .21 and len(re.findall(r"<[^>]+>|\b\w+=\"", w["text"])) < 3:
                shortlisted.append((w, relevance))
            if len(shortlisted) == 3:
                break
        # Compare current and frozen sources on the same cross-encoder scale.
        current = feed.evidence(question)
        if current:
            scores = self.reranker.score(question, [p["title"] + ". " + p["quote"] for p in current])
            for passage, score in zip(current, scores):
                if score >= -3 and not PAGE_CHROME.search(passage["quote"]):
                    shortlisted.append(({"text": passage["quote"], "live": passage}, float(score)))
            shortlisted = sorted(shortlisted, key=lambda row: -row[1])[:3]
        if not shortlisted:
            return abstain("I could not find a passage that supports an answer. Try adding the mission, instrument or phenomenon you mean.")
        outputs = self.reader.generate([f"Answer the question from the context. Question: {question}\nContext: {w['text']}"
                                        for w, _ in shortlisted], 40)
        candidates = []
        for (window, relevance), generated in zip(shortlisted, outputs):
            p = ({**window["live"], "text": window["text"]} if "live" in window
                 else self.search.passages[window["passage"]])
            fragment = normalize(generated)
            parts = sentences(window["text"])
            for index, sentence in enumerate(parts):
                if len(sentence.split()) < 4 or sentence not in p["text"] or PAGE_CHROME.search(sentence):
                    continue
                # Neighboring text resolves acronyms and pronouns. Cite an exact span.
                context = " ".join(parts[max(0,index-1):index+2])
                quote = context if context in p["text"] and not PAGE_CHROME.search(context) else sentence
                anchored = bool(fragment and " " + fragment + " " in " " + normalize(sentence) + " ")
                candidates.append((p, quote, sentence, generated if anchored else "", relevance))
        if not candidates:
            return abstain("I found a related passage but could not verify an answer in its wording.")
        quality = self.reranker.score(question, [c[1] for c in candidates])
        focus_quality = self.reranker.score(question, [c[2] for c in candidates])
        rank = .6 * quality + .4 * focus_quality + np.array([0.35*c[4] + 1.3*bool(c[3]) for c in candidates])
        chosen = int(np.argmax(rank))
        if quality[chosen] < -3:
            return abstain("The closest source does not establish an answer to this question.")
        p, quote, sentence, generated, _ = candidates[chosen]
        citation = {k:p[k] for k in ("passage_id","document_id","title","locator","institution","source_url","license_url","required_notice")}
        citation["quote"] = quote
        # Only expose a generated answer on its own when it reproduces a full
        # evidence sentence. Partial spans can omit a negative or a qualification.
        complete = bool(generated) and generated.strip() == sentence.strip()
        answer = generated if complete else quote
        return {"model":VERSION, "status":"answered", "answer":answer, "focus":sentence, "citations":[citation],
                "answer_mode":"verified_generation" if complete else "source_excerpt"}

@lru_cache(maxsize=1)
def get_assistant():
    return Assistant()
