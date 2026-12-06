"""Train a directional water-change classifier with urban hard negatives and freeze on validation."""

import json
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from train_city_cover import pair, features, counts
from nvip_imagery.yolo_pairs import bits_from_cover


def temporal(a, b):
    return np.concatenate((a, b, b - a), axis=-1).reshape(-1, 36)


def evaluate(model, cases, cuts):
    totals = {cut: np.zeros(14, np.int64) for cut in cuts}
    for images, covers in cases:
        a, b = map(features, images)
        forward = model.predict_proba(temporal(a, b))[:, 1].reshape(covers[0].shape)
        reverse = model.predict_proba(temporal(b, a))[:, 1].reshape(covers[0].shape)
        truth = bits_from_cover(*covers)
        for cut in cuts:
            gain = (forward >= cut) & (forward > reverse)
            loss = (reverse >= cut) & (reverse > forward)
            totals[cut] += counts((4 * gain + 8 * loss).astype(np.uint8), truth, covers)
    return totals


def metrics(total):
    tp, fp, fn = total[6:12].reshape(2, 3).sum(axis=0)
    return dict(
        precision=float(tp / max(1, tp + fp)),
        recall=float(tp / max(1, tp + fn)),
        dry_fpr=float(total[-2] / max(1, total[-1])),
        f05=float(5 * tp / max(1, 5 * tp + 4 * fp + fn)),
        counts=total.tolist(),
    )


def run(root, new, output):
    rng = np.random.default_rng(42)
    cohorts = json.loads((root / "cohorts.json").read_bytes())
    x, y = [], []
    for name in cohorts["train"]:
        imgs, covers = pair(root, "train", name)
        a, b = map(features, imgs)
        for first, second, f, t in ((a, b, *covers), (b, a, *covers[::-1])):
            z = temporal(first, second)
            gain = ((f != 2) & (t == 2)).ravel()
            stable_water = ((f == 2) & (t == 2)).ravel()
            dry_change = ((f != 2) & (t != 2) & (f != t)).ravel()
            for mask, cap in (
                (gain, 1800),
                (stable_water, 900),
                (dry_change, 1200),
                (~gain & ~stable_water & ~dry_change, 2000),
            ):
                ids = np.flatnonzero(mask)
                if len(ids) > cap:
                    ids = rng.choice(ids, size=cap, replace=False)
                x.append(z[ids])
                y.append(gain[ids])
    model = ExtraTreesClassifier(
        n_estimators=24, max_depth=16, min_samples_leaf=6, random_state=42, n_jobs=4
    )
    model.fit(np.concatenate(x), np.concatenate(y))
    thresholds = np.arange(0.05, 0.91, 0.05)

    def cases(source, split, names):
        return (pair(source, split, n) for n in names)

    val = evaluate(model, cases(root, "test", cohorts["validation"]), thresholds)
    valid = {t: metrics(v) for t, v in val.items()}
    eligible = [t for t in thresholds if valid[t]["recall"] >= 0.10]
    chosen = max(eligible or thresholds, key=lambda t: valid[t]["f05"])
    selection = json.loads((new / "selection.json").read_bytes())
    frozen = evaluate(model, cases(new, "test", selection), [chosen])[chosen]
    report = dict(
        threshold=chosen,
        validation=valid[chosen],
        test=metrics(frozen),
        new_cities=selection,
    )
    output.write_text(json.dumps(report, indent=2))
    print(report["test"])
    # A replayable release candidate is retained outside the serving bundle.
    import joblib

    joblib.dump(model, output.with_suffix(".joblib"))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]))
