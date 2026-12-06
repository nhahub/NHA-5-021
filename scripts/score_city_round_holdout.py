"""Apply the pre-specified full-development refits once on the independent French region."""

import numpy as np
from city_round_train import fit, feature, predict
from city_round_data import E, OUT, CACHE, SEEDS, read, files, counts, save, metrics


def main(panel="holdout"):
    if (E / ("city-round-" + panel + ".json")).exists():
        raise FileExistsError("Holdout predictions already recorded")
    source = OUT / "city-cover-78"
    cohort = [(source / "train", n) for n in read(source / "cohorts.json")["train"]]
    cohort.extend((f, n) for f, n, _ in files())
    models = {
        (k, s): fit(cohort, s, aug, paired)
        for k, aug, paired in [
            ("E0b-paired", False, True),
            ("E0b-paired-aug", True, True),
            ("E2", False, False),
            ("E2-aug", True, False),
        ]
        for s in SEEDS
    }
    results = []
    for row in read(E / ("city-round-" + panel + "-frozen.json")):
        rec = {}
        with np.load(CACHE / (row["city"] + ".npz")) as d:
            a, b = map(feature, d["pair"])
            valid = d["valid"]
            for (key, s), model in models.items():
                pred = predict(model, a, b, key.startswith("E0b"))
                rec.setdefault(key, []).append(
                    counts(pred[valid], d["truth"][valid], d["support"][valid])
                )
        for key, c in row["counts"].items():
            rec[key] = [c] * len(SEEDS)
        results.append(dict(tile=row["city"], counts=rec))
    scores = {}
    for key in results[0]["counts"]:
        sm = [
            metrics([r["counts"][key][i] for r in results]) for i in range(len(SEEDS))
        ]
        scores[key] = {
            metric: float(np.mean([v[metric] for v in sm]))
            if all(v[metric] is not None for v in sm)
            else None
            for metric in sm[0]
        }
    save(
        panel,
        dict(
            region="Rennes, France",
            refit_cities=len(cohort),
            scores=scores,
            rows=results,
            geographic_ci=None,
            reason="One independent region. Resampling its tiles as separate regions would understate geographic uncertainty.",
        ),
    )


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--panel", choices=("holdout", "enriched"), default="holdout")
    main(p.parse_args().panel)
