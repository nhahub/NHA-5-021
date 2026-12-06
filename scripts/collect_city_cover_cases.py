"""Freeze geographically grouped samples from the pinned TERRA-CD archive before model fitting."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import sys

import requests

REV = "594292967d250b2e8e7fa577f2ec4b730e40819f"
REPO = "omkarsoak/TERRA-CD"


def city(name):
    return re.sub(r"_[^_]+_2019_\d+\.tif$", "", name)


def order(name):
    return hashlib.sha256(("nvip-city-cover-v1:" + name).encode()).digest()


def choose(split, excluded):
    response = requests.get(
        f"https://huggingface.co/api/datasets/{REPO}/tree/{REV}/{split}/Images/T2019",
        params={"limit": 1000},
        timeout=45,
    )
    response.raise_for_status()
    by_city = {}
    for item in response.json():
        name = Path(item["path"]).name
        if name.endswith(".tif") and city(name) not in excluded:
            by_city.setdefault(city(name), []).append(name)
    return [min(by_city[key], key=order) for key in sorted(by_city, key=order)]


def fetch(root, split, name):
    folder = root / split
    folder.mkdir(exist_ok=True)
    for year in ("2019", "2024"):
        for kind in ("Images", "Masks"):
            filename = ("m_" if kind == "Masks" else "") + name.replace(
                "_2019_", f"_{year}_"
            )
            path = folder / filename
            if path.is_file():
                continue
            url = f"https://huggingface.co/datasets/{REPO}/resolve/{REV}/{split}/{kind}/T{year}/{filename}"
            for attempt in range(3):
                try:
                    response = requests.get(url, timeout=35)
                    response.raise_for_status()
                    path.write_bytes(response.content)
                    break
                except requests.RequestException:
                    if attempt == 2:
                        raise


if __name__ == "__main__":
    root = Path(sys.argv[1])
    root.mkdir(exist_ok=True)
    prior = {
        city(n) for file in sys.argv[2:] for n in json.loads(Path(file).read_bytes())
    }
    holdout = choose("test", prior)[:30]
    training = choose("train", prior | {city(n) for n in holdout})[:48]
    cohorts = {"train": training, "validation": holdout[:10], "test": holdout[10:]}
    assert [len(v) for v in cohorts.values()] == [48, 10, 20]
    (root / "cohorts.json").write_text(json.dumps(cohorts, indent=2))
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: fetch(root, "train", n), training))
        list(pool.map(lambda n: fetch(root, "test", n), holdout))
    print("Fetched", len(training) + len(holdout), "distinct city pairs")
