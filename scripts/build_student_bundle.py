"""Package the Gold learning and simulation tables with their referenced evidence."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "data/last version chatbot/GOLD"
OUT = ROOT / "AI/data"
TABLES = {
    "student": ("student_learning", ("knowledge_cards.jsonl", "navigation_guides.jsonl", "glossary.csv", "curated_passages.jsonl")),
    "simulation": ("simulator", ("parameters.jsonl", "profiles.json", "worked_examples.jsonl")),
}

def evidence_ids(value):
    if isinstance(value, dict):
        yield from value.get("evidence_passage_ids", [])
        for child in value.values():
            yield from evidence_ids(child)
    elif isinstance(value, list):
        for child in value:
            yield from evidence_ids(child)

def main():
    required = set()
    digests = {}
    for target, (source, files) in TABLES.items():
        (OUT / target).mkdir(parents=True, exist_ok=True)
        for name in files:
            path = OUT / target / name
            path.write_bytes((GOLD / source / name).read_text(encoding="utf8").encode("utf8"))
            if path.suffix == ".jsonl":
                for line in path.read_text(encoding="utf8").splitlines():
                    required.update(evidence_ids(json.loads(line)))
            elif path.suffix == ".json":
                required.update(evidence_ids(json.loads(path.read_text(encoding="utf8"))))
            digests[f"{target}/{name}"] = hashlib.sha256(path.read_bytes()).hexdigest()
    evidence = {}
    for row in (GOLD.parent / "SILVER/passages/passages.jsonl").read_text(encoding="utf8").splitlines():
        p = json.loads(row)
        if p["passage_id"] in required:
            if hashlib.sha256(p["text"].encode()).hexdigest() != p["text_sha256"]:
                raise ValueError(f"Modified passage {p['passage_id']}")
            evidence[p["passage_id"]] = row
    # Historical nested provenance names a chunk explicitly removed as page chrome in the Silver crosswalk.
    required.discard("NASA_WATER_RECOVERY_2023:05d57e8ac908:p000:c004")
    if required != evidence.keys():
        raise ValueError(f"Missing evidence {required - evidence.keys()}")
    path = OUT / "student/evidence.jsonl"
    path.write_bytes(("\n".join(evidence[k] for k in sorted(evidence))+"\n").encode())
    digests["student/evidence.jsonl"] = hashlib.sha256(path.read_bytes()).hexdigest()
    (OUT / "manifest.json").write_bytes((json.dumps(digests, indent=2)+"\n").encode())

if __name__ == "__main__":
    main()
