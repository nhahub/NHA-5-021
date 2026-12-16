"""Private CPU-only E5 encoder and offline monthly candidate trainer."""
import hashlib
import json
import os
import random
import re
import tempfile
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = "e5-614241f6"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
NATIVE = os.getenv("NVIP_NATIVE_HOST") == "1"
ROOT = Path("/var/lib/nvip-encoder" if NATIVE else "/models")
current = None
lock = threading.Lock()


def load(name):
    from sentence_transformers import SentenceTransformer
    if name == BASE:
        return SentenceTransformer("intfloat/multilingual-e5-small", revision=REVISION,
                                   device="cpu", trust_remote_code=False)
    if not re.fullmatch("candidate-[0-9a-f]{32}", name):
        raise ValueError("Unknown candidate")
    return SentenceTransformer(str(ROOT / name), local_files_only=True,
                               device="cpu", trust_remote_code=False)


def embed(model, texts, kind):
    global current
    if kind not in ("query", "passage") or not isinstance(texts, list) or not 1 <= len(texts) <= 128:
        raise ValueError("Invalid embedding request")
    if any(not isinstance(t, str) or not t.strip() or len(t) > 8000 for t in texts):
        raise ValueError("Invalid text")
    with lock:
        if not current or current[0] != model:
            current = (model, load(model))
        return current[1].encode([kind + ": " + t for t in texts], normalize_embeddings=True,
                                 batch_size=8, show_progress_bar=False).tolist()


def reviewed(rows, previous=()):
    """Use audited reviews only. Reject conflicting families or chronological leakage."""
    families, answers, questions, dates = {}, set(), set(), {"train": [], "validation": [], "test": []}
    training = []
    for r in rows:
        split = r["split"]
        if split not in dates or r.get("approved") is not True or not r.get("reviewer", "").strip():
            raise ValueError("Unreviewed dataset")
        for field in ("family", "question", "passage_id", "passage"):
            if not r.get(field, "").strip():
                raise ValueError("Missing reviewed evidence")
        if families.setdefault(r["family"], split) != split:
            raise ValueError("Publication family crossed splits")
        key = " ".join(r["question"].casefold().split())
        if key in questions:
            raise ValueError("Duplicate question")
        questions.add(key)
        dates[split].append(date.fromisoformat(r["published"][:10]))
        if split != "train":
            continue
        answer = hashlib.sha256((key + "\n" + r["passage_id"]).encode()).hexdigest()
        training.append((answer, r))
        answers.add(answer)
    for a, b in (("train", "validation"), ("train", "test"), ("validation", "test")):
        if dates[a] and dates[b] and max(dates[a]) >= min(dates[b]):
            raise ValueError("Publication dates crossed splits")
    return training, len(answers.difference(previous))


def family_batches(pairs, seed):
    """Cover even a dominant family without treating two of its positives as negatives."""
    rng = random.Random(seed)
    groups = {}
    for _, row in pairs:
        groups.setdefault(row["family"], []).append(row)
    if len(groups) < 2:
        return
    anchors = {key: values[0] for key, values in groups.items()}
    for values in groups.values():
        rng.shuffle(values)
    while groups:
        batch = []
        for family in rng.sample(list(groups), min(8, len(groups))):
            batch.append(groups[family].pop())
            if not groups[family]:
                del groups[family]
        if len(batch) == 1:
            other = rng.choice([key for key in anchors if key != batch[0]["family"]])
            batch.append(anchors[other])
        yield batch


def train(rows):
    state = ROOT / "last-training.json"
    previous = json.loads(state.read_text()) if state.exists() else []
    pairs, added = reviewed(rows, previous)
    if added < 100:
        return {"status": "skipped", "new_positives": added, "minimum": 100}
    if len({row["family"] for _, row in pairs}) < 2:
        return {"status": "skipped", "reason": "need multiple publication families"}
    from sentence_transformers import losses
    import torch
    seed = 41
    random.seed(seed)
    torch.manual_seed(seed)
    model = load(BASE)
    model.train()
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-5)
    criterion = losses.MultipleNegativesRankingLoss(model)
    # In-batch negatives come from other publication families only.
    steps = 0
    for batch in family_batches(pairs, seed):
        features = [model.tokenize([kind + ": " + r[kind if kind == "passage" else "question"]
                                    for r in batch]) for kind in ("query", "passage")]
        optimizer.zero_grad()
        loss = criterion(features, labels=None)
        if not torch.isfinite(loss):
            raise RuntimeError("Training diverged")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        steps += 1
    ids = sorted(set(previous).union(key for key, _ in pairs))
    name = "candidate-" + hashlib.sha256(json.dumps(ids).encode()).hexdigest()[:32]
    if not (ROOT / name).exists():
        tmp = Path(tempfile.mkdtemp(dir=ROOT))
        model.save(str(tmp))
        (tmp / "lineage.json").write_text(json.dumps(dict(base=REVISION, seed=seed, steps=steps, hashes=ids)))
        tmp.rename(ROOT / name)
    state.with_suffix(".tmp").write_text(json.dumps(ids))
    state.with_suffix(".tmp").replace(state)
    return {"status": "review_required", "model": name, "steps": steps, "new_positives": added}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        try:
            length = int(self.headers["Content-Length"])
            if not 0 < length <= 16_000_000:
                raise ValueError("Request too large")
            data = json.loads(self.rfile.read(length))
            if self.path == "/embed":
                result = embed(data["model"], data["texts"], data["kind"])
            elif self.path == "/train":
                result = train(data["reviews"])
            else:
                raise ValueError("Unknown operation")
            encoded = json.dumps(result, allow_nan=False).encode()
        except (ValueError, TypeError, KeyError):
            self.send_error(400, "Invalid training or encoder input")
            return
        except Exception as error:
            print(type(error).__name__, flush=True)
            self.send_error(503, "Encoder unavailable")
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1" if NATIVE else "0.0.0.0", 8793), Handler).serve_forever()
