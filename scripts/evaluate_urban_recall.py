"""Select a recall-oriented urban vegetation threshold on validation cities and test on new cities."""

import json
from pathlib import Path
import sys

import numpy as np
from train_city_cover import pair, cover_scores


def measure(cases, high, low):
    tp = fp = fn = 0
    for a, b, gain, loss in cases:
        inc = (b >= high) & (a <= low)
        dec = (a >= high) & (b <= low)
        ok = int(np.sum(inc & gain) + np.sum(dec & loss))
        tp += ok
        fp += int(inc.sum() + dec.sum()) - ok
        fn += int(gain.sum() + loss.sum()) - ok
    return dict(
        tp=tp, fp=fp, fn=fn, precision=tp / max(1, tp + fp), recall=tp / max(1, tp + fn)
    )


def cases(folder, names, forest):
    for name in names:
        images, covers = pair(folder, "test", name)
        a, b = [cover_scores(im, forest)[:, :, 1] for im in images]
        yield (
            a,
            b,
            (covers[0] != 1) & (covers[1] == 1),
            (covers[0] == 1) & (covers[1] != 1),
        )


def run(source, new, artifact, output):
    with np.load(artifact, allow_pickle=False) as f:
        forest = dict(f)
    groups = json.loads((source / "cohorts.json").read_text())
    new_names = json.loads((new / "selection.json").read_text())
    val = list(cases(source, groups["validation"], forest))
    options = []
    for high in np.arange(0.35, 0.81, 0.05):
        for low in np.arange(0.2, 0.76, 0.05):
            if low >= high - 0.001:
                continue
            v = measure(val, high, low)
            if v["precision"] >= 0.60:
                options.append((v["recall"], v["precision"], float(high), float(low)))
    _, _, h, l = max(options)
    old_h, old_l = forest["thresholds"][0]
    report = dict(
        new_cities=new_names,
        validation_precision_floor=0.60,
        new_thresholds=[h, l],
        old_thresholds=[old_h, old_l],
        panels={},
    )
    for name, rows in [
        ("validation", val),
        ("previous_test", list(cases(source, groups["test"], forest))),
        ("fresh_test", list(cases(new, new_names, forest))),
    ]:
        report["panels"][name] = dict(
            current=measure(rows, old_h, old_l), candidate=measure(rows, h, l)
        )
    output.write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]))
