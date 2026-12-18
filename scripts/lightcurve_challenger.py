"""Compare the released chart endpoint and a portable logistic candidate on common stars."""
import gzip
import hashlib
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
import pandas as pd
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from build_restored_lightcurves import DATA, ROOT, targets, attach_identity, physical_stars, IDENTIFIERS

sys.path.insert(0, str(ROOT))
from AI.inference import Classifier
from AI.transit import screen_plot, transit_image, visual_features

BASE = ROOT / "AI/models"
SEED = 42


def legacy(frame):
    for path in sorted((DATA / "legacy_sample").glob("*/*.parquet")):
        mission, star = path.stem.split("_")
        curve = pd.read_parquet(path)
        segment = curve["quarter" if mission == "Kepler" else "sector"]
        subset = frame[frame.star_id.eq(int(star)) & frame.mission.eq(mission)]
        for r in subset.itertuples():
            yield r, curve, segment


def compare(results):
    """Each reserved star contributes once. Inconclusive counts as incorrect in either class."""
    rng = np.random.default_rng(SEED)
    report = {}
    for mission in ("Kepler", "TESS"):
        rows = [r for r in results if r[0] == mission]
        strata = [np.array([r[2:] for r in rows if r[1] == label], dtype=float)
                  for label in ("planet", "not_planet")]
        counts = [len(x) for x in strata]
        stats = report[mission] = dict(positive=counts[0], negative=counts[1], passes=False)
        if min(counts) == 0:
            continue
        scores = np.mean([x.mean(axis=0) for x in strata], axis=0)
        stats.update(baseline=float(scores[0]), candidate=float(scores[1]))
        if min(counts) < 25:
            continue
        deltas = []
        for x in strata:
            difference = x[:, 1] - x[:, 0]
            deltas.append(rng.choice(difference, size=(5000, len(x))).mean(axis=1))
        ci = np.quantile(np.mean(deltas, axis=0), [.025, .975])
        stats.update(gain_ci95=ci.tolist(), passes=bool(ci[0] > 0))
    return report


def read_panel(root, number):
    panel = []
    for i in range(1, number):
        with zipfile.ZipFile(root / f"batch-{i:03}.zip") as z:
            panel.extend(json.loads(gzip.decompress(z.read("charts.json.gz"))))
    panel.extend(json.loads(gzip.decompress((root / f"{number:03}/charts.json.gz").read_bytes())))
    return panel


def evaluate(root, number, total):
    manifest = json.loads((BASE / "manifest.json").read_bytes())
    if hashlib.sha256((DATA / "bronze/targets.parquet").read_bytes()).hexdigest() != manifest["source_targets_sha256"]:
        raise ValueError("Catalog has drifted since training")
    t = targets()
    frame = attach_identity(t, physical_stars(t, IDENTIFIERS)[0])
    original, train, hold, seen, images = set(), [], [], set(), {}
    for r, curve, segment in legacy(frame):
        original.add(r.physical_group)
        if r.split_conflict or r.label == "to_score":
            continue
        try:
            image = transit_image(curve.time, curve.flux, curve.quality, segment,
                                  r.period_days, r.epoch_lk, r.duration_hr)
            x = visual_features(image)
        except ValueError:
            continue
        images[x.tobytes()] = "legacy"
        if r.split == "train":
            train.append((x, r.label))
    index = frame.set_index("signal_id")
    for item in read_panel(root, number):
        r = index.loc[item["signal"]]
        if (r.split_conflict or r.physical_group in original | seen or r.label == "to_score"
                or (r.physical_group, r.label, r.mission, r.split) !=
                (item["group"], item["label"], item["mission"], item["split"])):
            raise ValueError("Panel identity or split violation")
        seen.add(r.physical_group)
        if "excluded" in item:
            continue
        image = Image.frombytes("L", (96, 64), bytes.fromhex(item["pixels"]))
        x = visual_features(image)
        if x.tobytes() in images:
            raise ValueError("Duplicate chart across stars")
        images[x.tobytes()] = r.split
        if r.split == "train":
            train.append((x, r.label))
        elif r.split == "validation":
            hold.append((image, r))
        else:
            raise ValueError("Protected split")
    model = make_pipeline(StandardScaler(), LogisticRegression(
        C=1., class_weight="balanced", random_state=SEED, max_iter=2000))
    X = np.stack([x for x, _ in train])
    model.fit(X, [int(y == "planet") for _, y in train])
    scaler, clf = model.steps[0][1], model.steps[1][1]
    params = dict(kind="logistic", mean=scaler.mean_.tolist(), scale=scaler.scale_.tolist(),
                  intercept=float(clf.intercept_[0]), coef=clf.coef_[0].tolist())
    folder = root / f"{number:03}"
    path = folder / "candidate.json"
    path.write_text(json.dumps(params, allow_nan=False), encoding="utf8")
    baseline = Classifier("visual")
    candidate = Classifier("visual")
    candidate.model = json.loads(path.read_bytes())
    for k in ("mean", "scale", "coef"):
        setattr(candidate, k, np.asarray(candidate.model[k]))
    np.testing.assert_allclose([candidate.score(x) for x in X], model.decision_function(X), atol=1e-8)
    # The first batch exercises scoring. Never re-use these diagnostic stars for release.
    diagnostic = set()
    if number == total and number > 1:
        with zipfile.ZipFile(root / "batch-001.zip") as z:
            diagnostic = {item["group"] for item in json.loads(gzip.decompress(z.read("charts.json.gz")))}
    results = []
    for image, r in hold:
        if number != 1 and (number != total or r.physical_group in diagnostic):
            continue
        expected = "planet-like transit" if r.label == "planet" else "likely false positive"
        results.append((r.mission, r.label, *[screen_plot(m, image)["classification"] == expected
                                              for m in (baseline, candidate)]))
    scores = compare(results)
    review = number == total and number > 1 and all(v["passes"] for v in scores.values())
    report = dict(seed=SEED, train_charts=len(train), reserved=len(hold), scored=len(results),
                  diagnostic=number == 1, balanced_accuracy=scores,
                  baseline_sha256=manifest["models"]["visual"]["sha256"],
                  candidate_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                  decision="eligible for review" if review else "retain production")
    (folder / "evaluation.json").write_text(json.dumps(report, indent=2))
    return report
