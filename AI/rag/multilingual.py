"""Optional, local multilingual evidence retrieval. Catalog and encoder hashes bind the index."""
from functools import cached_property, lru_cache
import hashlib
import json
from pathlib import Path
import re
import unicodedata

import numpy as np

MODEL = "intfloat/multilingual-e5-small"
REV = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
ASSETS = {"model_qint8_avx512_vnni.onnx": "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88",
          "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"}
INDEX = Path(__file__).resolve().parents[1] / "models/research-rag-v1/index.json"


EGYPTIAN_FORMS = {
    "إزاي": "كيف",
    "ازاي": "كيف",
    "ليه": "لماذا",
    "إيه": "ماذا",
    "ايه": "ماذا",
    "منين": "من أين",
    "بنسمي": "نسمي",
    "اللي": "الذي",
    "كام": "كم",
    "امبارح": "أمس",
    "النهارده": "اليوم",
    "مفيش": "لا يوجد",
    "مافيش": "لا يوجد",
    "من غير": "بدون",
    "قدام": "أمام",
    "ده": "هذا",
    "دي": "هذه",
    "ميه": "ماء",
    "الميه": "الماء",
    "ماوس": "فأرة",
    "الماوس": "الفأرة",
}
DIALECT_PATTERN = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, EGYPTIAN_FORMS)) + r")(?!\w)")
ARABIC_MARKS = re.compile(r"[\u0640\u064b-\u065f\u0670\u200e\u200f\u202a-\u202e]")


def normalize_arabic(question):
    """Normalize Arabic spelling and common Egyptian forms for query encoding."""
    text = ARABIC_MARKS.sub("", unicodedata.normalize("NFKC", question))
    return DIALECT_PATTERN.sub(lambda match: EGYPTIAN_FORMS[match[0]], text)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class Encoder:
    def __init__(self, directory):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        for name,digest in ASSETS.items():
            if sha(directory/name)!=digest:
                raise ValueError("Retrieval model checksum mismatch")
        self.tok=Tokenizer.from_file(str(directory/"tokenizer.json"))
        self.tok.enable_truncation(max_length=256)
        self.tok.enable_padding(pad_id=self.tok.token_to_id("<pad>"),pad_token="<pad>")
        settings=ort.SessionOptions()
        settings.intra_op_num_threads=3
        settings.inter_op_num_threads=1
        self.session=ort.InferenceSession(str(directory/"model_qint8_avx512_vnni.onnx"),settings,providers=["CPUExecutionProvider"])

    def encode(self,texts):
        result=[]
        for start in range(0,len(texts),8):
            enc=self.tok.encode_batch(texts[start:start+8])
            ids=np.asarray([e.ids for e in enc],dtype="int64")
            mask=np.asarray([e.attention_mask for e in enc],dtype="int64")
            inputs={"input_ids":ids,"attention_mask":mask,"token_type_ids":np.zeros_like(ids)}
            output=self.session.run(None,{n.name:inputs[n.name] for n in self.session.get_inputs()})[0]
            vec=(output*mask[:,:,None]).sum(1)/mask.sum(1)[:,None]
            result.append(vec/np.maximum(np.linalg.norm(vec,axis=1,keepdims=True),1e-12))
        return np.concatenate(result).astype("float32")


def remove_common_direction(vectors, direction):
    projected = vectors - (vectors @ direction)[:, None] * direction
    return projected / np.maximum(np.linalg.norm(projected, axis=1, keepdims=True), 1e-12)


class ArabicRanker:
    TITLE_WEIGHT = 0.5
    WINDOW_COUNT_WEIGHT = 0.006

    def __init__(self, index):
        titles = {}
        groups = {}
        for window_index, window in enumerate(index.windows):
            passage = index.passages[window["passage"]]
            document_id = passage["document_id"]
            titles[document_id] = passage["title"]
            groups.setdefault(document_id, []).append(window_index)
        self.window_groups = [np.asarray(group) for group in groups.values()]
        self.window_count_penalty = self.WINDOW_COUNT_WEIGHT * np.log([len(group) for group in self.window_groups])

        title_vectors = index.encoder.encode(["passage: " + title for title in titles.values()])
        # Remove the common direction of the English corpus before comparing an Arabic query.
        center = index.vectors.mean(axis=0)
        direction = center / max(np.linalg.norm(center), 1e-12)
        self.window_vectors = remove_common_direction(index.vectors, direction)
        self.title_vectors = remove_common_direction(title_vectors, direction)

    def rank(self, query):
        window_scores = self.window_vectors @ query
        best_windows = np.asarray([group[np.argmax(window_scores[group])] for group in self.window_groups])
        # A document gets one candidate. The count penalty reduces the advantage of more windows.
        scores = window_scores[best_windows] + self.TITLE_WEIGHT * (self.title_vectors @ query)
        scores -= self.window_count_penalty
        return best_windows[np.argsort(-scores, kind="stable")]


class EvidenceIndex:
    def __init__(self,directory,build=False):
        self.encoder=Encoder(directory)
        data=json.loads(INDEX.read_bytes())
        self.passages=data["passages"]
        self.windows=data["windows"]
        self.texts=[self.passages[w["passage"]]["title"]+". "+w["text"] for w in self.windows]
        path=directory/"nvip-research-vectors.npy"
        manifest=directory/"nvip-research-index.json"
        if build:
            vectors=self.encoder.encode(["passage: "+t for t in self.texts])
            part=path.with_suffix(".tmp")
            with part.open("wb") as file:
                np.save(file,vectors,allow_pickle=False)
            part.replace(path)
            manifest.write_text(json.dumps({"corpus":sha(INDEX),"encoder":REV,"vectors":sha(path)}))
        metadata=json.loads(manifest.read_bytes())
        if metadata!={"corpus":sha(INDEX),"encoder":REV,"vectors":sha(path)}:
            raise ValueError("Research index mismatch")
        self.vectors=np.load(path,allow_pickle=False,mmap_mode="r")
        if self.vectors.shape!=(len(self.windows),384):
            raise ValueError("Invalid research vector dimensions")

    def evidence(self, question, limit=3, *, full_attribution=False):
        if limit <= 0:
            return []
        scores = self.vectors @ self.encoder.encode(["query: " + question])[0]
        ranked = np.argsort(-scores, kind="stable")
        return self.from_ranking(ranked, limit, full_attribution=full_attribution)

    @cached_property
    def arabic_ranker(self):
        return ArabicRanker(self)

    def arabic_evidence(self, question, limit=3):
        if limit <= 0:
            return []
        query = self.encoder.encode(["query: " + normalize_arabic(question)])[0]
        return self.from_ranking(self.arabic_ranker.rank(query), limit, full_attribution=True)

    def contextual_evidence(self, question, limit=3):
        """Opt-in Arabic development arm. Never changes the default ranking."""
        if limit <= 0:
            return []
        raw = self.encoder.encode(["query: " + question])[0]
        normalized = normalize_arabic(question)
        other = raw if normalized == question else self.encoder.encode(["query: " + normalized])[0]
        scores = (self.vectors @ raw + self.vectors @ other) / 2
        return self.from_ranking(np.argsort(-scores, kind="stable"), limit,
                                 full_attribution=True, expand=True)

    def adjacent_quote(self, index, max_words=160):
        """Expand contiguously within the cited passage, keeping the selected window."""
        center = self.windows[index]
        start = end = int(index)
        remaining = max_words - len(center["text"].split())
        for j in (start - 1, end + 1):
            if j < 0 or j >= len(self.windows) or self.windows[j]["passage"] != center["passage"]:
                continue
            cost = len(self.windows[j]["text"].split())
            if cost <= remaining:
                start, end = min(start, j), max(end, j)
                remaining -= cost
        expanded = " ".join(w["text"] for w in self.windows[start:end + 1])
        source = self.passages[center["passage"]]["text"]
        if " ".join(expanded.split()) not in " ".join(source.split()):
            return center["text"]
        return expanded

    def from_ranking(self, ranked, limit, *, full_attribution=False, expand=False):
        fields = ("passage_id", "document_id", "title", "source_url", "locator", "required_notice")
        if full_attribution:
            fields += ("license_url", "institution")
        found = {}
        for i in ranked:
            window = self.windows[i]
            passage = self.passages[window["passage"]]
            if passage["passage_id"] in found:
                continue
            citation = {field: passage[field] for field in fields}
            citation["quote"] = self.adjacent_quote(i) if expand else window["text"]
            found[passage["passage_id"]] = citation
            if len(found) == limit:
                break
        return list(found.values())


@lru_cache(maxsize=1)
def get_index(directory):
    return EvidenceIndex(Path(directory))
