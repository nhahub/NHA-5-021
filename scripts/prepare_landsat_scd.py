#!/usr/bin/env python3
"""Validate original image pairs, preserve source bytes, and index training data.

The complete archive remains immutable. Augmented copies are kept in that archive
and excluded from the original-pair index. No accuracy is claimed by this script.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.landsat_scd import (CLASSES, parse_original, provisional_split,
                                      summarize, valid_pixels, validate_arrays)
from download_landsat_scd import MD5, SIZE, NAME, hashes


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data/Imagery_Data")
    args = parser.parse_args()
    data = args.data.resolve()
    raw = data / "bronze/raw/landsat-scd"
    archive = raw / NAME
    md5, archive_sha = hashes(archive)
    if archive.stat().st_size != SIZE or md5 != MD5:
        raise ValueError("Archive fails pinned publisher checksum")
    extracted = raw / "original_pairs"
    processed = data / "silver/processed/landsat-scd"
    masks = processed / "valid_masks"
    masks.mkdir(parents=True, exist_ok=True)
    rows, excluded = [], []
    all_counts = np.zeros(len(CLASSES), dtype=np.int64)
    split_counts = defaultdict(lambda: np.zeros(len(CLASSES), dtype=np.int64))
    observation_hashes = defaultdict(list)
    pair_hashes = {}
    with zipfile.ZipFile(archive) as z:
        members = {info.filename: info for info in z.infolist() if not info.is_dir()}
        if sum(i.file_size for i in members.values()) > 8 * 1024**3:
            raise ValueError("Archive exceeds bounded extraction size")
        paths = {}
        case_repairs = 0
        for member in members:
            p = PurePosixPath(member)
            if (p.is_absolute() or ".." in p.parts or "\\" in member or
                    len(p.parts) != 3 or p.parts[0] != "Landsat-SCD_dataset" or
                    p.parts[1] not in {"A", "B", "label"} or p.suffix != ".png"):
                raise ValueError(f"Unexpected archive member: {member}")
            # The publisher used ZheDang in A/B but Zhedang in label names.
            # Normalize this known augmented suffix for matching only; preserve
            # all archive names and bytes and never extract augmented copies.
            name = p.name.replace("ZheDang", "Zhedang")
            case_repairs += int(name != p.name)
            if p.parts[1] in paths.setdefault(name, {}):
                raise ValueError(f"Ambiguous normalized member: {member}")
            paths[name][p.parts[1]] = member
        if any(set(v) != {"A", "B", "label"} for v in paths.values()):
            raise ValueError("Unmatched source images or labels")
        originals = [(name, parse_original(name)) for name in sorted(paths)]
        originals = [(name, meta) for name, meta in originals if meta]
        for index, (name, meta) in enumerate(originals):
            blobs = {kind: z.read(paths[name][kind]) for kind in ("A", "B", "label")}
            arrays = {}
            for kind, blob in blobs.items():
                with Image.open(io.BytesIO(blob)) as image:
                    image.load()
                    if image.format != "PNG" or image.size != (416, 416):
                        raise ValueError(f"Unexpected image format/shape: {name}, {kind}")
                    if image.mode != ("L" if kind == "label" else "RGB"):
                        raise ValueError(f"Unexpected image mode: {name}, {kind}")
                    arrays[kind] = np.asarray(image)
            a, b, labels = arrays["A"], arrays["B"], arrays["label"]
            validate_arrays(a, b, labels)
            checksums = {k: hashlib.sha256(blob).hexdigest() for k, blob in blobs.items()}
            decoded_hashes = {k: hashlib.sha256(v.tobytes()).hexdigest() for k, v in arrays.items()}
            key = tuple(decoded_hashes[k] for k in ("A", "B", "label"))
            if key in pair_hashes:
                excluded.append({"pair": name, "duplicate_of": pair_hashes[key]})
                continue
            pair_hashes[key] = name
            valid = valid_pixels(a, b)
            counts = np.bincount(labels[valid], minlength=len(CLASSES))
            valid_count = int(valid.sum())
            split = provisional_split(meta["spatial_group"])
            for kind, blob in blobs.items():
                destination = extracted / kind / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                if destination.exists():
                    if hashlib.sha256(destination.read_bytes()).hexdigest() != checksums[kind]:
                        raise ValueError(f"Existing source bytes differ: {destination}")
                else:
                    destination.write_bytes(blob)
            Image.fromarray(valid.astype(np.uint8) * 255).save(masks / name)
            for kind, year in (("A", meta["year_before"]), ("B", meta["year_after"])):
                if valid_count:
                    observation_hashes[decoded_hashes[kind]].append(
                        {"pair": name, "side": kind, "year": year,
                         "group": meta["spatial_group"], "split": split})
            rows.append({"pair_id": Path(name).stem, **meta, "split": split,
                         "split_status": "provisional tile-ID grouping; no geographic independence claim",
                         "before_path": (extracted / "A" / name).relative_to(ROOT).as_posix(),
                         "after_path": (extracted / "B" / name).relative_to(ROOT).as_posix(),
                         "label_path": (extracted / "label" / name).relative_to(ROOT).as_posix(),
                         "valid_mask_path": (masks / name).relative_to(ROOT).as_posix(),
                         "sha256": checksums, "decoded_sha256": decoded_hashes,
                         "shape": [416, 416, 3], "dtype": "uint8",
                         "valid_pixels": valid_count,
                         "padding_excluded_pixels": int(valid.size - valid_count),
                         "labelled_changes_excluded_as_padding": int(((labels > 0) & ~valid).sum()),
                         "class_counts_valid": counts.tolist(), "reference_summary": summarize(counts),
                         "acquisition_time_utc": None, "crs": None,
                         "source_granule_ids": None, "provider_cloud_mask": None})
            all_counts += counts
            split_counts[split] += counts
            if index % 100 == 0:
                print(f"Validated {index + 1}/{len(originals)} original pairs", flush=True)
    collisions = [{"decoded_sha256": sha, "occurrences": occurrences}
                  for sha, occurrences in observation_hashes.items()
                  if len({x["split"] for x in occurrences}) > 1]
    catalogs = data / "gold/catalogs"
    catalogs.mkdir(exist_ok=True)
    (catalogs / "landsat-scd-pairs.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    for split in ("train", "validation", "test"):
        (processed / f"{split}.txt").write_text(
            "".join(row["pair_id"] + "\n" for row in rows if row["split"] == split), encoding="utf-8")
    report = {
        "dataset": "Landsat-SCD", "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "archive_sha256": archive_sha, "publisher_md5_verified": True,
        "archive_pairs": len(paths), "original_named_pairs": len(originals),
        "augmented_filename_case_normalizations_for_matching": case_repairs,
        "augmented_pairs_excluded": len(paths) - len(originals),
        "duplicate_original_pairs_excluded": excluded, "prepared_pairs": len(rows),
        "decoded_original_pngs": len(originals) * 3,
        "unique_decoded_observation_images": len(observation_hashes),
        "split_pairs": dict(Counter(row["split"] for row in rows)),
        "split_groups": {s: sorted({r["spatial_group"] for r in rows if r["split"] == s})
                         for s in ("train", "validation", "test")},
        "cross_split_exact_image_collisions": collisions,
        "classes": list(CLASSES), "class_counts_valid": all_counts.tolist(),
        "split_class_counts_valid": {s: c.tolist() for s, c in split_counts.items()},
        "pairs_with_zero_valid_pixels": [r["pair_id"] for r in rows if not r["valid_pixels"]],
        "padding_excluded_pixels": sum(r["padding_excluded_pixels"] for r in rows),
        "labelled_changes_excluded_as_padding": sum(r["labelled_changes_excluded_as_padding"] for r in rows),
        "limitations": ["One study region in China; no Nile Delta examples",
                        "Years from filenames only; exact dates and georeferencing unavailable",
                        "Rendered RGB; no calibrated NIR/SWIR or provider quality masks",
                        "Class zero does not identify unchanged land cover",
                        "Farmland transitions do not cover all vegetation changes",
                        "Tile-ID split is provisional; spatial overlap not established",
                        "Exact black/white exclusion is heuristic and may exclude genuine pixels"],
    }
    save_json(data / "gold/catalogs/landsat-scd-quality.json", report)
    save_json(data / "gold/catalogs/landsat-scd-labels.json", {
        "classes": list(CLASSES), "ignore_value": 255,
        "label_source": "https://raw.githubusercontent.com/DingLei14/SCanNet/5de0d5793dcbad767bbd31a9f956a1592a987d24/datasets/LandsatSCD/MCDlabel_to_SCDlabel.py",
        "zero_semantics": "unchanged, land-cover identity unknown",
        "summary_units": "pixels and percentage points of valid image area",
        "do_not_claim": ["total vegetation cover", "water volume", "exact georeferenced area"]})
    print(json.dumps({k: report[k] for k in ("archive_pairs", "prepared_pairs", "split_pairs",
                     "unique_decoded_observation_images", "augmented_pairs_excluded")}, indent=2))
    if collisions:
        raise ValueError("Exact image leakage detected across provisional splits; training blocked")


if __name__ == "__main__":
    main()
