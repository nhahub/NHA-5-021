#!/usr/bin/env python3
"""Version the split after overlap evidence; retain original experiment provenance."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data/Imagery_Data/gold/catalogs"


def main():
    original = CATALOG / "landsat-scd-pairs.jsonl"
    audit = json.loads((CATALOG / "landsat-scd-spatial-audit.json").read_text())
    if audit["index_sha256"] != hashlib.sha256(original.read_bytes()).hexdigest():
        raise ValueError("Spatial evidence does not match the original index")
    rows = [json.loads(line) for line in original.read_text().splitlines()]
    # Quarantine whole training groups touching a reserved group. Keep validation
    # and test identities fixed; never recycle their observations into training.
    quarantine = set()
    for evidence in audit["cross_split_verified_overlaps"]:
        for a, b in (("a", "b"), ("b", "a")):
            if evidence[f"split_{a}"] == "train" and evidence[f"split_{b}"] in {"validation", "test"}:
                quarantine.add(evidence[f"group_{a}"])
            if {evidence[f"split_{a}"], evidence[f"split_{b}"]} == {"validation", "test"}:
                raise ValueError("Reserved validation/test groups overlap; manual redesign required")
    for row in rows:
        row["original_split"] = row["split"]
        if row["spatial_group"] in quarantine:
            row["split"] = "excluded_overlap_buffer"
        row["split_status"] = "v2: whole overlapping training groups excluded; geographic independence still unproven"
    if not any(r["split"] == "train" for r in rows):
        raise ValueError("No independent training groups remain")
    target = CATALOG / "landsat-scd-pairs-v2.jsonl"
    target.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    group_splits = {r["spatial_group"]: r["split"] for r in rows}
    active_cross = []
    for evidence in audit["verified_overlaps"]:
        splits = [group_splits[evidence[f"group_{s}"]] for s in ("a", "b")]
        if "excluded_overlap_buffer" not in splits and splits[0] != splits[1]: active_cross.append(evidence)
    if active_cross:
        raise ValueError("Active cross-split overlaps remain")
    quality = json.loads((CATALOG / "landsat-scd-quality.json").read_text())
    groups = defaultdict(set); counts = defaultdict(lambda: [0] * 10)
    for row in rows:
        groups[row["split"]].add(row["spatial_group"])
        counts[row["split"]] = [a+b for a,b in zip(counts[row["split"]],row["class_counts_valid"])]
    quality.update({"split_version":2,"excluded_training_groups":sorted(quarantine),
        "split_pairs":dict(Counter(r["split"] for r in rows)),
        "split_groups":{s:sorted(g) for s,g in groups.items()},"split_class_counts_valid":dict(counts),
        "reason":"Train groups 20-22 share 137-pixel strips with test groups 30-32",
        "historical_test_contamination":"Models fitted on v1 training data cannot use v2 test groups as unseen evaluation"})
    quality["limitations"] = [
        "Verified overlapping training groups excluded; further geographic overlap is not ruled out"
        if text == "Tile-ID split is provisional; spatial overlap not established" else text
        for text in quality["limitations"]]
    (CATALOG / "landsat-scd-quality-v2.json").write_text(json.dumps(quality,indent=2)+"\n")
    corrected = {**audit,"index_sha256":hashlib.sha256(target.read_bytes()).hexdigest(),
                 "source_audit_sha256":hashlib.sha256((CATALOG/"landsat-scd-spatial-audit.json").read_bytes()).hexdigest(),
                 "original_cross_split_verified_overlaps":audit["cross_split_verified_overlaps"],
                 "cross_split_verified_overlaps":active_cross,"excluded_training_groups":sorted(quarantine),
                 "method":"Original image evidence reused; group exclusions applied without accessing test labels"}
    corrected["verified_overlaps"] = [{**e,
        "original_split_a": e["split_a"], "original_split_b": e["split_b"],
        "split_a": group_splits[e["group_a"]], "split_b": group_splits[e["group_b"]]}
        for e in audit["verified_overlaps"]]
    (CATALOG / "landsat-scd-spatial-audit-v2.json").write_text(json.dumps(corrected,indent=2)+"\n")
    print(json.dumps({"groups":quality["split_groups"],"pairs":quality["split_pairs"],
                      "active_verified_cross_split_overlaps":len(active_cross)},indent=2))


if __name__ == "__main__": main()
