"""Compare matched RGB and infrared training/evaluation samples from DynamicEarthNet."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from sklearn.ensemble import ExtraTreesClassifier

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.yolo_pairs import COVER, digest

from nvip_imagery.spectral_features import spectral_features
from train_city_cover import pack


def sample(root, catalog, destination):
    rng = np.random.default_rng(812)
    rows = [
        r
        for r in map(json.loads, catalog.read_text().splitlines())
        if r["status"] == "eligible_for_benchmark_experiment"
    ]
    owners = {}
    data = {}
    for index, row in enumerate(rows):
        split = row["split"]
        if owners.setdefault(row["aoi"], split) != split:
            raise ValueError("Location spans partitions")
        path = resolve_data_path(root, row["transition_path"])
        if digest(path) != row["transition_sha256"]:
            raise ValueError("Label integrity failure")
        with Image.open(path) as im:
            labels = np.asarray(im.resize((256, 256), Image.Resampling.NEAREST))
        a, b = [
            spectral_features(
                resolve_data_path(root, row[k + "_rgb_path"]),
                resolve_data_path(root, row[k + "_infrared_path"]),
            )
            for k in ("before", "after")
        ]
        valid = (
            (labels != 255)
            & (a[:, :, :3].max(axis=2) > 0)
            & (b[:, :, :3].max(axis=2) > 0)
        )
        ids = np.flatnonzero(valid)
        ids = rng.choice(
            ids, min(len(ids), 512 if split == "train" else 4096), replace=False
        )
        code = labels.ravel()[ids]
        data.setdefault(split, []).append(
            (
                a.reshape(-1, 12)[ids],
                b.reshape(-1, 12)[ids],
                COVER[code // 7],
                COVER[code % 7],
                np.full(len(ids), index),
            )
        )
    result = {
        k + str(i): np.concatenate(col)
        for k, items in data.items()
        for i, col in enumerate(zip(*items))
    }
    np.savez(destination, **result)


def measure(first, second, ca, cb, cover, high, low):
    pos = (second >= high) & (first <= low)
    neg = (first >= high) & (second <= low)
    gain = (ca != cover) & (cb == cover)
    loss = (ca == cover) & (cb != cover)
    tp = int((gain & pos).sum() + (neg & loss).sum())
    fp = int((pos & ~gain).sum() + (neg & ~loss).sum())
    fn = int(gain.sum() + loss.sum() - tp)
    dry = (ca != cover) & (cb != cover)
    return dict(
        tp=tp,
        fp=fp,
        fn=fn,
        precision=tp / max(1, tp + fp),
        recall=tp / max(1, tp + fn),
        f1=2 * tp / max(1, 2 * tp + fp + fn),
        stable_other_fpr=int((dry & (pos | neg)).sum()) / max(1, int(dry.sum())),
    )


def run(cache, output, catalog, artifacts):
    locations = np.array(
        [
            r["aoi"]
            for r in map(json.loads, catalog.read_text().splitlines())
            if r["status"] == "eligible_for_benchmark_experiment"
        ]
    )
    d = dict(np.load(cache))
    result = {}
    for mode, fields in (("RGB", 8), ("RGB_NIR", 12)):
        x = np.concatenate([d["train0"][:, :fields], d["train1"][:, :fields]])
        y = np.concatenate([d["train2"], d["train3"]])
        model = ExtraTreesClassifier(
            n_estimators=36,
            max_depth=17,
            min_samples_leaf=12,
            n_jobs=4,
            random_state=19,
        )
        model.fit(x, y)
        result[mode] = {}
        for split in ("val", "test"):
            a, b = [
                model.predict_proba(d[split + str(i)][:, :fields]) for i in range(2)
            ]
            for cover, key in ((1, "vegetation"), (2, "water")):

                def score(high, low):
                    return measure(
                        a[:, cover],
                        b[:, cover],
                        d[split + "2"],
                        d[split + "3"],
                        cover,
                        high,
                        low,
                    )

                if split == "val":
                    options = [
                        (score(h, l)["f1"], h, l)
                        for h in (0.35, 0.45, 0.55, 0.65, 0.75, 0.85)
                        for l in (0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65)
                        if l < h
                    ]
                    _, h, l = max(options)
                    result[mode][key] = dict(high=h, low=l)
                r = result[mode][key]
                r[split] = score(r["high"], r["low"])
                locs = locations[d[split + "4"]]
                r[split + "_locations"] = {}
                for loc in np.unique(locs):
                    take = locs == loc
                    r[split + "_locations"][loc] = measure(
                        a[take, cover],
                        b[take, cover],
                        d[split + "2"][take],
                        d[split + "3"][take],
                        cover,
                        r["high"],
                        r["low"],
                    )
        if mode == "RGB_NIR":
            np.savez_compressed(artifacts / "per-date-nir.npz", **pack(model))
    result["sample_counts"] = {s: len(d[s + "2"]) for s in ("train", "val", "test")}
    result["portable_model_sha256"] = sha256(
        (artifacts / "per-date-nir.npz").read_bytes()
    ).hexdigest()
    output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("data_root", "catalog", "cache", "output"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    sample(args.data_root, args.catalog, args.cache)
    run(args.cache, args.output, args.catalog, args.cache.parent)
