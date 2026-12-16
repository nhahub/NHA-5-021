"""Full training/validation audit and deterministic native-grid chip cache. No test data."""

import argparse
import hashlib
import io
import json
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from download_building_directions import SIZE, Tail
from PIL import Image
from prepare_building_research import direction_labels

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "c529a0706c9fea9b727603f09af5bef6bbcfa5e1d91eebeebc84e8d1b687b5cf"
SEED = 20261215
SIDE = 128
VIEWS = 6


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified_labels(folder):
    manifest = json.loads((ROOT / "AI/evaluations/2026-12-15/building-labels.json").read_bytes())
    z = zipfile.ZipFile(Tail((folder / "official.tail").read_bytes(), SIZE))
    labels = {}
    for prefix, meta in manifest["groups"].items():
        _, split, kind = prefix.split("/")
        raw = (folder / f"{split}-{kind}.bin").read_bytes()
        if digest(raw) != meta["sha256"]:
            raise ValueError("Official labels changed")
        z.fp = Tail(raw, meta["end_exclusive"])
        for item in z.infolist():
            if item.filename.startswith(prefix + "/") and item.filename.endswith(".png"):
                labels[split, kind, Path(item.filename).name] = z.read(item)
    if len(labels) != 12000:
        raise ValueError("Incomplete labels")
    return labels


def chip_views(a, b, y, rng, binary):
    # Three uniform crops, two target crops and one wider context crop.
    centers = [None, None, None, 1, 1 if binary else 2, 0]
    changed = np.flatnonzero((y == 1) | (y == 2))
    chips = []
    for k, label in enumerate(centers):
        side = SIDE * 2 if k == 5 else SIDE
        coords = np.flatnonzero(y == label) if label else changed
        if not len(coords):
            coords = changed
        if label is None or not len(coords):
            top, left = rng.integers(1024 - side + 1, size=2)
        else:
            center = divmod(int(rng.choice(coords)), 1024)
            top, left = np.clip(
                np.array(center) - rng.integers(side // 4, 3 * side // 4, size=2), 0, 1024 - side
            )
        area = np.s_[top : top + side, left : left + side]
        x1, x2, m = a[area], b[area], y[area]
        if side != SIDE:
            x1, x2 = [
                np.asarray(Image.fromarray(x).resize((SIDE, SIDE), Image.Resampling.BOX)) for x in (x1, x2)
            ]
            m = m[1::2, 1::2]
        chips.append(np.dstack([x1, x2, m]))
    return np.stack(chips)


def unpack(row, src, split, labels):
    name = row["image_name"]
    key = f"{src}_{split}_{Path(name).stem}"

    def read(data):
        with Image.open(io.BytesIO(data)) as im:
            if im.size != (1024, 1024):
                raise ValueError("Unexpected resolution")
            return np.asarray(im)

    a, b, m = [read(row[k]["bytes"]) for k in ("t1_image", "t2_image", "change_mask")]
    if a.shape != b.shape or a.shape != (1024, 1024, 3) or m.shape != (1024, 1024):
        raise ValueError("Unexpected image shape")
    hashes = [digest(x.tobytes()) for x in (a, b)]
    info = {"key": key, "source": src, "split": split, "sha256": hashes}
    if ((m != 0) & (m != 255)).any():
        return {**info, "reject": "nonbinary"}, None
    y = (m != 0).astype("uint8")
    if src == "s2looking":
        if not np.array_equal(read(labels[split, "label", name]) > 0, m > 0):
            return {**info, "reject": "mask mismatch"}, None
        gain, loss = [read(labels[split, k, name]).any(axis=2) for k in ("label1", "label2")]
        y = direction_labels(gain, loss, m > 0)
    counts = np.bincount(y.ravel(), minlength=256)
    info["counts"] = counts[[0, 1, 2, 255]].tolist()
    if split == "val":
        data = np.dstack([a, b, y])
    else:
        rng = np.random.default_rng([SEED, int(digest(key.encode())[:8], 16)])
        data = chip_views(a, b, y, rng, src == "levir")
    return info, data


def screen(rows):
    reserved = {h for row in rows if row["split"] == "val" for h in row["sha256"]}
    kept, excluded, seen = [], [], set()
    for row in sorted(rows, key=lambda r: r["split"] != "val"):
        hashes = set(row["sha256"])
        reason = row.get("reject")
        if row["split"] == "train" and hashes & reserved:
            reason = "shared with validation"
        if not reason and hashes & seen:
            reason = "duplicate within split"
        if reason:
            excluded.append([row["key"], reason])
        else:
            kept.append(row)
            seen.update(hashes)
    return kept, excluded


def prepare(root):
    import pyarrow.parquet as pq

    raw = root / "bronze/raw"
    archive = (raw / "downloads.json").read_bytes()
    if (
        digest(archive) != MANIFEST
        and digest(archive.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")) != MANIFEST
    ):
        raise ValueError("Unrecognized training/validation inventory")
    folder = root / "silver/full"
    folder.mkdir(exist_ok=True, parents=True)
    masks = verified_labels(raw / "directions")
    rows = []
    for entry in json.loads(archive):
        src, split = entry["dataset"], entry["split"]
        if split not in ("train", "val") or src not in ("s2looking", "levir"):
            raise ValueError("Reserved source")
        path = raw / entry["file"]
        cache = folder / (src + "-" + path.stem)
        marker = cache.with_suffix(".json")
        target = cache.with_suffix(".bin")
        if marker.exists() and target.is_file():
            saved = json.loads(marker.read_bytes())
            if saved["source"] == entry["sha256"] and target.stat().st_size == saved["size"]:
                rows.extend(saved["rows"])
                print("Reused", path.name, len(rows), flush=True)
                continue
        packed = path.read_bytes()
        if digest(packed) != entry["sha256"]:
            raise ValueError("Checksum mismatch")
        batchfile = pq.ParquetFile(io.BytesIO(packed))
        partial = []
        with ThreadPoolExecutor(5) as pool, target.open("wb") as f:
            for batch in batchfile.iter_batches(batch_size=10):
                jobs = [pool.submit(unpack, r, src, split, masks) for r in batch.to_pylist()]
                for job in jobs:
                    row, block = job.result()
                    if block is not None:
                        row.update(file=target.name, offset=f.tell(), digest=digest(block))
                        f.write(block)
                    partial.append(row)
        if len(partial) != batchfile.metadata.num_rows:
            raise ValueError("Lost records")
        del batchfile, packed
        marker.write_text(
            json.dumps({"source": entry["sha256"], "size": target.stat().st_size, "rows": partial})
        )
        rows.extend(partial)
        print(src, path.name, len(rows), flush=True)
    if len(rows) != 4509 or len({r["key"] for r in rows}) != len(rows):
        raise ValueError("Incomplete inventory")
    kept, excluded = screen(rows)
    index = {"manifest": MANIFEST, "seed": SEED, "rows": kept, "excluded": excluded}
    (folder / "index.json").write_text(json.dumps(index, sort_keys=True) + "\n", encoding="utf8")
    print("Accepted", len(kept), "excluded", len(excluded), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    if args.root.resolve().is_relative_to(ROOT):
        parser.error("Keep imagery outside Git")
    prepare(args.root)
