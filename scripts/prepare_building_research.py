"""Verify high-resolution paired RGB and masks, build a half-scale development cache."""

import argparse
import hashlib
import io
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image


def direction_labels(gain, loss, changed):
    if gain.shape != changed.shape or loss.shape != changed.shape or not np.array_equal(gain | loss, changed):
        raise ValueError("Direction union differs from the binary mask")
    y = gain.astype(np.uint8) + 2 * loss.astype(np.uint8)
    y[y == 3] = 255
    return y


def decode(row, source, split, raw):
    name = row["image_name"]
    if not re.fullmatch(r"[a-zA-Z0-9_-]+\.png", name):
        raise ValueError("Invalid image name")
    imgs = [Image.open(io.BytesIO(row[k]["bytes"])) for k in ("t1_image", "t2_image", "change_mask")]
    if any(im.size != (1024, 1024) for im in imgs) or [im.mode for im in imgs] != ["RGB", "RGB", "L"]:
        raise ValueError("Unexpected resolution or channels")
    a, b, mask = imgs
    hashes = [hashlib.sha256(im.tobytes()).hexdigest() for im in (a, b)]
    m = np.asarray(mask)
    if ((m != 0) & (m != 255)).any():
        raise ValueError("Nonbinary source labels")
    y = (m > 0).astype(np.uint8)
    if source == "s2looking":
        folder = raw / "directions" / split
        if not np.array_equal(np.asarray(Image.open(folder / "label" / name)) > 0, m > 0):
            raise ValueError("Official union differs from mirror")
        gain, loss = [
            np.any(np.asarray(Image.open(folder / k / name).convert("RGB")) > 0, axis=2)
            for k in ("label1", "label2")
        ]
        y = direction_labels(gain, loss, m > 0)
    rgb = [np.asarray(im.resize((512, 512), Image.Resampling.BOX)) for im in (a, b)]
    labels = np.asarray(Image.fromarray(y).resize((512, 512), Image.Resampling.NEAREST))
    return np.dstack([*rgb, labels]), hashes


def distinct(rows):
    """Reserve validation first. Do not fit any image seen on either date."""
    seen, kept, excluded = {}, [], []
    for row in sorted(rows, key=lambda r: r["split"] != "val"):
        prior = {seen[h] for h in row["sha256"] if h in seen}
        if prior:
            excluded.append(
                [row["source"], row["split"], row["key"], "shared RGB with " + ",".join(sorted(prior))]
            )
            continue
        kept.append(row)
        for digest in row["sha256"]:
            seen[digest] = row["key"]
    return kept, excluded


def prepare(root, manifest):
    import pyarrow.parquet as pq

    raw, cache = root / "bronze/raw", root / "silver/processed"
    cache.mkdir(parents=True, exist_ok=True)
    excluded, rows, names = [], [], set()
    for shard in json.loads(manifest.read_text(encoding="utf-8")):
        source, split = shard["dataset"], shard["split"]
        if source not in ("levir", "s2looking") or split not in ("train", "val"):
            raise ValueError("Unexpected split or source")
        path = raw / shard["file"]
        if path.parent.resolve() != (raw / source).resolve() or not path.name.startswith(split + "-"):
            raise ValueError("Wrong shard path")
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != shard["sha256"]:
                raise ValueError("Shard checksum mismatch")
        from concurrent.futures import ThreadPoolExecutor

        def checked(row, source=source, split=split):
            try:
                return row, decode(row, source, split, raw), None
            except ValueError as problem:
                return row, None, str(problem)

        with ThreadPoolExecutor(3) as workers:
            stream = (
                row for batch in pq.ParquetFile(path).iter_batches(batch_size=6) for row in batch.to_pylist()
            )
            import itertools

            def batches(stream=stream):
                while group := list(itertools.islice(stream, 6)):
                    yield from workers.map(checked, group)

            for row, decoded, error in batches():
                if error:
                    excluded.append([source, split, row["image_name"], error])
                    continue
                data, hashes = decoded
                key = source + "_" + split + "_" + Path(row["image_name"]).stem
                if key in names:
                    raise ValueError("Duplicate name")
                names.add(key)
                np.save(cache / (key + ".npy"), data, allow_pickle=False)
                counts = np.bincount(data[:, :, 6].ravel(), minlength=256)
                rows.append(
                    {
                        "key": key,
                        "source": source,
                        "split": split,
                        "sha256": hashes,
                        "counts": counts[[0, 1, 2, 255]].tolist(),
                    }
                )
        print(path.name, len(rows), "accepted,", len(excluded), "excluded", excluded[-1:], flush=True)
    rows, duplicates = distinct(rows)
    excluded.extend(duplicates)
    print(
        "After de-duplication", len(rows), "kept", len(duplicates), "duplicates", duplicates[:3], flush=True
    )
    (cache / "index.json").write_text(json.dumps({"rows": rows, "excluded": excluded}, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("manifest", type=Path)
    args = cli.parse_args()
    if args.root.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        cli.error("Keep data outside the repository")
    prepare(args.root, args.manifest)
