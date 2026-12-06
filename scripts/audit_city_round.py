"""Audit exact image reuse and reference labels before interpreting geographic results."""

from collections import defaultdict, Counter
from city_round_data import OUT, files, folds, read, city, sha, images, flags, save
import numpy as np


def main():
    pairs = files()
    source = OUT / "city-cover-78"
    cohorts = read(source / "cohorts.json")
    items = [(source / "train", n, "train") for n in cohorts["train"]]
    items.extend((source / "test", n, "noise") for n in cohorts["validation"])
    items.extend(pairs)
    fold = folds(pairs)
    used = defaultdict(set)
    seen = defaultdict(set)
    denominators = defaultdict(Counter)
    for folder, name, panel in items:
        identifier = city(name)
        seen[identifier].add(panel)
        for n in (name, name.replace("_2019_", "_2024_")):
            used[sha(folder / n)].add((identifier, panel))
        _, (a, b) = images(folder, name)
        for direction, n in zip(
            ("stable", "gain", "loss"), np.bincount(flags(a, b).ravel(), minlength=3)
        ):
            denominators[panel][direction] += int(n)
    shadows = read(OUT / "paired-vegetation-holdout/selection.json")
    control_overlap = []
    for name in shadows:
        other = used.get(sha(OUT / "paired-vegetation-holdout" / "test" / name), set())
        if other:
            control_overlap.append([name, sorted(other)])
    collisions = {h: sorted(v) for h, v in used.items() if len(v) > 1}
    if collisions or any(len(x) > 1 for x in seen.values()) or control_overlap:
        raise ValueError((collisions, control_overlap))
    save(
        "lineage",
        dict(
            unique_date_image_hashes=len(used),
            city_count=len(seen),
            exact_cross_city_collisions=collisions,
            control_image_matches=control_overlap,
            fold_sizes=dict(Counter(fold.values())),
            reference_cells=denominators,
            training_set=cohorts["train"],
            noise_validation=cohorts["validation"],
            qualification="Checks source bytes and provider city IDs across experiment partitions. Dates from the same tile stay together. It cannot establish historical exposure in upstream pretrained encoders.",
        ),
    )


if __name__ == "__main__":
    main()
