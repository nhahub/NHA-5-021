"""Fit matched vegetation-only heads. Training samples stay grouped by city across both dates."""

from functools import lru_cache
from hashlib import sha256
import numpy as np
from PIL import Image
from sklearn.ensemble import ExtraTreesClassifier
from city_round_data import (
    E,
    OUT,
    CACHE,
    SEEDS,
    read,
    save,
    files,
    folds,
    images,
    city,
    flags,
    counts,
    metrics,
    shadow,
)
from nvip_imagery.city_cover import features
from robustness_light import augment


def feature(a):
    return features(Image.fromarray(a))


def joined(a, b):
    return np.concatenate((a, b, b - a), axis=-1)


@lru_cache(maxsize=280)
def samples(folder, name, augmented, paired):
    rng = np.random.default_rng(
        int.from_bytes(sha256(name.encode()).digest()[:8], "little")
    )
    (a, b), (ma, mb) = images(folder, name)
    # Same original samples and second view in both training arms. Only its lighting differs.
    ax, bx = feature(a)[::8, ::8], feature(b)[::8, ::8]
    by = feature(augment(b, rng))[::8, ::8] if augmented else bx
    ay = feature(augment(a, rng))[::8, ::8] if augmented else ax
    if paired:
        change = flags(ma, mb)[::8, ::8]
        xs = [joined(ax, bx), joined(ax, by), joined(ax, ay)]
        ys = [change, change, np.zeros_like(change)]
    else:
        xs = [ax, bx, ay, by]
        ys = [ma[::8, ::8], mb[::8, ::8]] * 2
    return np.concatenate([x.reshape(-1, x.shape[-1]) for x in xs]), np.concatenate(
        [y.ravel() for y in ys]
    )


def fit(rows, seed, aug, paired):
    data = [samples(f, n, aug, paired) for f, n in rows]
    model = ExtraTreesClassifier(
        n_estimators=8, max_depth=12, min_samples_leaf=20, random_state=seed, n_jobs=3
    )
    model.fit(
        np.concatenate([x for x, _ in data]), np.concatenate([y for _, y in data])
    )
    model.n_jobs = 1
    return model


def predict(model, a, b, paired):
    if paired:
        x = joined(a, b)
        return model.predict(x.reshape(-1, x.shape[-1])).reshape(a.shape[:2])
    x = np.stack((a, b))
    probability = model.predict_proba(x.reshape(-1, x.shape[-1]))[:, 1].reshape(
        x.shape[:3]
    )
    return flags(*(probability >= 0.5))


def separate(name):
    return (
        int.from_bytes(sha256(("control-fold:" + name).encode()).digest()[:4], "little")
        % 3
    )


def phase0(train, val, rows, controls):
    train_ids = {city(n) for _, n in train}
    val_ids = {city(n) for _, n in val}
    assert not train_ids & val_ids
    assert not (train_ids | val_ids) & ({city(n) for _, n, _ in rows} | controls)
    seeds = []
    for seed in SEEDS:
        m = fit(train, seed, False, False)
        scores = []
        shadows = []
        for folder, n in val:
            (a, b), (ma, mb) = images(folder, n)
            valid = np.ones_like(ma)
            af = feature(a)
            scores.append(
                counts(predict(m, af, feature(b), False), flags(ma, mb), valid)
            )
            shadows.append(
                float((predict(m, af, feature(shadow(a)), False) != 0).mean() * 100)
            )
        seeds.append(dict(seed=seed, **metrics(scores), shadow=float(np.mean(shadows))))
    save(
        "audit",
        dict(
            seed_scores=seeds,
            noise_points={
                k: float(np.ptp([r[k] for r in seeds]))
                for k in ("f1", "localization", "stable", "shadow")
            },
            training_cities=sorted(train_ids),
            validation_cities=sorted(val_ids),
            counts=dict(
                train=len(train),
                validation=len(val),
                cv=len(rows),
                shadow=len(controls),
            ),
            definition="Phase 0 uses raw, unregistered validation observations. Floor is the observed range of this retrained reference, not a general seed guarantee.",
        ),
    )


def run():
    rows = files()
    ass = folds(rows)
    controls = {city(n) for n in read(OUT / "paired-vegetation-holdout/selection.json")}
    source = OUT / "city-cover-78"
    cohorts = read(source / "cohorts.json")
    train = [(source / "train", n) for n in cohorts["train"]]
    val = [(source / "test", n) for n in cohorts["validation"]]
    phase0(train, val, rows, controls)
    base = read(E / "city-round-frozen.json")
    out = []
    for i in range(3):
        extra = [(f, n) for f, n, _ in rows if ass[city(n)] != i]
        cohort = train + extra
        test = [
            r for r in base["pairs"] if ass.get(r["city"], separate(r["city"])) == i
        ]
        assert not {city(n) for _, n in cohort} & {r["city"] for r in test}
        models = {
            (k, seed): fit(cohort, seed, aug, paired)
            for k, aug, paired in [
                ("E0b-paired", False, True),
                ("E0b-paired-aug", True, True),
                ("E2", False, False),
                ("E2-aug", True, False),
            ]
            for seed in SEEDS
        }
        for r in test:
            name, panel = r["name"], r["panel"]
            with np.load(CACHE / (name + "-" + panel + ".npz")) as data:
                a, b = map(feature, data["pair"])
                support, truth = data["support"], data["truth"]
            stats = {}
            for (k, seed), model in models.items():
                pred = predict(model, a, b, k.startswith("E0b"))
                stats.setdefault(k, {})[str(seed)] = dict(
                    counts=counts(pred, truth, support),
                    raw_shadow_flags=int((pred != 0).sum())
                    if panel == "shadow"
                    else None,
                )
            out.append(
                dict(name=name, city=r["city"], panel=panel, fold=i, models=stats)
            )
        print("Completed fold", i, flush=True)
    save("crossfit", dict(seeds=SEEDS, rows=out))


if __name__ == "__main__":
    run()
