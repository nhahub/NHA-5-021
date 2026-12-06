"""Sample a label-stratified geographic partition after the original random sample contained no positives."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from zipfile import ZipFile
import numpy as np
from PIL import Image
from city_round_holdout import RemoteZip, STORE, URL, REV, fetch
from city_round_data import E, read, save


def acquire():
    path = E / "city-round-enriched-registry.json"
    if path.exists():
        raise FileExistsError(path)
    root = "HRSCD_D35/val"
    checked = []
    with ZipFile(RemoteZip()) as archive:
        names = {i.filename: i for i in archive.infolist()}
        prefix = root + "/landcovers1/"
        pool = sorted(
            (
                key[len(prefix) :]
                for key in names
                if key.startswith(prefix) and key.endswith(".tif")
            ),
            key=lambda n: sha256(("rennes-strata:" + n).encode()).digest(),
        )
        frozen = read(E / "city-round-holdout-registry.json")
        original = {r["tile"] for r in frozen["rows"]}
        known = {h for r in frozen["rows"] for h in r["hashes"].values()}
        positive = []
        stable = []

        def review(n):
            labelnames = [
                root + "/" + k + "/" + n for k in ("landcovers1", "landcovers2")
            ]
            checks = [fetch(names[f]) for f in labelnames]
            with (
                Image.open(STORE / labelnames[0]) as a,
                Image.open(STORE / labelnames[1]) as b,
            ):
                a, b = np.array(a), np.array(b)
            valid = np.isin(a, [1, 2, 3, 5]) & np.isin(b, [1, 2, 3, 5])
            delta = np.isin(a, [2, 3]) != np.isin(b, [2, 3])
            return dict(
                tile=n,
                root=root,
                valid=int(valid.sum()),
                changed=int((delta & valid).sum()),
                hashes=dict(zip(labelnames, checks)),
            )

        # ZIP CRC equality rules out class changes; stratification uses only reference files.
        groups = {True: [], False: []}
        for n in pool:
            if n in original:
                continue
            f, g = [
                names[root + "/" + k + "/" + n] for k in ("landcovers1", "landcovers2")
            ]
            groups[f.CRC != g.CRC].append(n)
        with ThreadPoolExecutor(max_workers=12) as workers:
            for differs, chosen in ((True, positive), (False, stable)):
                for start in range(0, min(256, len(groups[differs])), 16):
                    entries = workers.map(review, groups[differs][start : start + 16])
                    for row in entries:
                        checked.append({k: v for k, v in row.items() if k != "hashes"})
                        if (
                            len(chosen) < 12
                            and row["valid"] >= 32768
                            and (
                                row["changed"] >= 64 if differs else row["changed"] == 0
                            )
                        ):
                            chosen.append(row)
                    if len(chosen) >= 12:
                        break
            rows = positive + stable
            imgs = [
                root + "/" + k + "/" + r["tile"]
                for r in rows
                for k in ("images1", "images2")
            ]
            hashes = dict(zip(imgs, workers.map(fetch, [names[f] for f in imgs])))
            assert not known.intersection(hashes.values())
            for r in rows:
                r["hashes"].update(
                    {f: hashes[f] for f in imgs if f.endswith("/" + r["tile"])}
                )
    save(
        "enriched-registry",
        dict(
            source=URL,
            revision=REV,
            region="Rennes, publisher geographic validation partition",
            selected_positive=len(positive),
            selected_stable=len(stable),
            reviewed=checked,
            rows=rows,
        ),
    )


if __name__ == "__main__":
    acquire()
