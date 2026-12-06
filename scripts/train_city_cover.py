"""Fit the city RGB model, select cutoffs on validation cities, then evaluate the frozen model."""

import argparse
import json
from pathlib import Path
import sys
from hashlib import sha256

import numpy as np
from PIL import Image
from sklearn.ensemble import ExtraTreesClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.city_cover import cover_scores, change_flags, features
from nvip_imagery.yolo_pairs import bits_from_cover


def pair(root, split, name):
    folder = root / ("train" if split == "train" else "test")
    images, labels = [], []
    for year in ("2019", "2024"):
        filename = name.replace("_2019_", f"_{year}_")
        with Image.open(folder / filename) as im:
            images.append(im.convert("RGB"))
        with Image.open(folder / ("m_" + filename)) as im:
            mask = np.asarray(im)
            if mask.shape != (256, 256) or not set(np.unique(mask)) <= {0, 1, 2, 3}:
                raise ValueError(filename)
            labels.append(np.take([2, 0, 1, 1], mask))
    return images, labels


def pack(model):
    arrays = {k: [] for k in ("left", "right", "feature", "threshold", "value")}
    roots, offset = [], 0
    for tree in model.estimators_:
        t = tree.tree_
        roots.append(offset)
        leaf = np.arange(t.node_count)
        for key, children in (("left", t.children_left), ("right", t.children_right)):
            arrays[key].append(
                (np.where(children == -1, leaf, children) + offset).astype(np.int32)
            )
        arrays["feature"].append(np.maximum(0, t.feature).astype(np.int32))
        arrays["threshold"].append(t.threshold)
        proportions = t.value[:, 0, :]
        arrays["value"].append(
            (proportions / proportions.sum(axis=1, keepdims=True)).astype(np.float32)
        )
        offset += t.node_count
    return dict(
        roots=np.asarray(roots),
        depth=np.array(model.max_depth),
        **{k: np.concatenate(v) for k, v in arrays.items()},
    )


def counts(bits, truth, labels):
    out = []
    for flag in (1, 2, 4, 8):
        p, t = bits & flag != 0, truth & flag != 0
        out.extend([int((p & t).sum()), int((p & ~t).sum()), int((~p & t).sum())])
    dry = (labels[0] != 2) & (labels[1] != 2)
    return np.array(out + [int((dry & (bits & 12 != 0)).sum()), int(dry.sum())])


def run(root, dest, report):
    cohorts = json.loads((root / "cohorts.json").read_bytes())
    x, y = [], []
    for name in cohorts["train"]:
        images, labels = pair(root, "train", name)
        for im, mask in zip(images, labels):
            x.append(features(im)[::4, ::4].reshape(-1, 12))
            y.append(mask[::4, ::4].ravel())
    trees = ExtraTreesClassifier(
        n_estimators=8, max_depth=12, min_samples_leaf=20, random_state=42, n_jobs=4
    )
    trees.fit(np.concatenate(x), np.concatenate(y))
    forest = pack(trees)
    np.testing.assert_allclose(
        cover_scores(im, forest)[::16, ::16],
        trees.predict_proba(features(im)[::16, ::16].reshape(-1, 12)).reshape(
            16, 16, 3
        ),
        atol=1e-6,
    )

    def cases(split):
        for name in cohorts[split]:
            images, labels = pair(root, split, name)
            yield (
                [cover_scores(im, forest) for im in images],
                bits_from_cover(*labels),
                labels,
            )

    val = list(cases("validation"))
    thresholds = []
    for idx in (0, 1):
        candidates = []
        for high in (0.45, 0.55, 0.65, 0.75, 0.85):
            for low in (0.1, 0.2, 0.3, 0.4):
                totals = sum(
                    counts(change_flags(*pred, [(high, low)] * 2), truth, labels)
                    for pred, truth, labels in val
                )
                tp, fp, fn = totals[6 * idx : 6 * idx + 6].reshape(2, 3).sum(axis=0)
                # F0.5 gives greater weight to the accuracy of a positive claim.
                candidates.append((5 * tp / max(1, 5 * tp + 4 * fp + fn), high, low))
        thresholds.append(max(candidates)[1:])
    np.savez_compressed(dest, thresholds=np.array(thresholds), **forest)
    results = {}
    for split, items in [("validation", val), ("test", cases("test"))]:
        totals = sum(
            counts(change_flags(*pred, thresholds), truth, labels)
            for pred, truth, labels in items
        )
        results[split] = {
            "counts": totals.tolist(),
            "dry_fpr": totals[-2] / max(1, totals[-1]),
        }
        for label, six in [("vegetation", totals[:6]), ("water", totals[6:12])]:
            tp, fp, fn = six.reshape(2, 3).sum(axis=0)
            results[split][label] = dict(
                precision=tp / max(1, tp + fp), recall=tp / max(1, tp + fn)
            )
    results.update(
        cohorts=cohorts,
        thresholds=thresholds,
        sha256=sha256(dest.read_bytes()).hexdigest(),
    )
    report.write_text(json.dumps(results, indent=2))
    print(results["test"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("products", "artifact", "report"):
        parser.add_argument(key, type=Path)
    a = parser.parse_args()
    run(a.products, a.artifact, a.report)
