"""Freeze additional geographically separated tiles from all pages of the pinned TERRA-CD archive."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json

import requests
from collect_city_cover_cases import REPO, REV, city, fetch


def rank(name):
    return hashlib.sha256(("error-audit-v3:" + name).encode()).digest()


def listing(split):
    url = f"https://huggingface.co/api/datasets/{REPO}/tree/{REV}/{split}/Images/T2019?limit=1000"
    groups = {}
    pages = 0
    while url:
        response = requests.get(url, timeout=40)
        response.raise_for_status()
        pages += 1
        for record in response.json():
            name = Path(record["path"]).name
            if name.endswith(".tif"):
                groups.setdefault(city(name), []).append(name)
        url = response.links.get("next", {}).get("url")
    return groups, pages


def run(base, output):
    output.mkdir(exist_ok=True)
    old = json.loads((base / "city-cover-78/cohorts.json").read_bytes())
    previous = {city(n) for group in old.values() for n in group}
    for group in (
        "external-terra-12",
        "external-terra-12-holdout2",
        "city-water-holdout",
        "urban-recall-holdout",
        "paired-vegetation-holdout",
    ):
        previous.update(
            city(n) for n in json.loads((base / group / "selection.json").read_bytes())
        )
    test, test_pages = listing("test")
    train, train_pages = listing("train")
    untouched = sorted(set(test) - previous, key=rank)
    assert len(untouched) >= 20
    final = [min(test[c], key=rank) for c in untouched[:20]]
    train_cities = sorted(set(train) - previous - set(untouched[:20]), key=rank)[:75]
    extra = [n for c in train_cities for n in sorted(train[c], key=rank)[:2]]
    split = dict(
        new_train=extra,
        test=final,
        source_revision=REV,
        listed_training_tiles=sum(map(len, train.values())),
        training_pages=train_pages,
        training_cities_available=len(train),
        test_pages=test_pages,
    )
    (output / "selection.json").write_text(json.dumps(split, indent=2))
    print(
        len(extra),
        "additional tiles",
        len(train_cities),
        "new training cities",
        len(final),
        "test cities",
        flush=True,
    )
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: fetch(output, "test", n), final))
        list(pool.map(lambda n: fetch(output, "train", n), extra))


def replay(output):
    """Reconstruct the recorded sample without relying on the current listing order."""
    evidence = Path(__file__).resolve().parents[1] / "AI/evaluations/2026-12-05"
    previous = json.loads((evidence / "urban-paired.json").read_bytes())
    base = json.loads((evidence / "targeted-error-tests.json").read_bytes())[
        "city_model"
    ]["cohorts"]
    added = json.loads((evidence / "change-error-cohorts.json").read_bytes())
    if added["source_revision"] != REV:
        raise ValueError("Unexpected dataset revision")
    groups = [
        (
            "city-cover-78",
            {"cohorts.json": base, "expanded-training.json": previous["training"]},
            {"train": previous["training"], "test": base["validation"]},
        ),
        (
            "paired-vegetation-holdout",
            {"selection.json": previous["test_cities"]},
            {"test": previous["test_cities"]},
        ),
        (
            "change-errors-v3",
            {"selection.json": added},
            {"train": added["new_train"], "test": added["test"]},
        ),
    ]
    for name, manifests, splits in groups:
        folder = output / name
        folder.mkdir(parents=True, exist_ok=True)
        for filename, value in manifests.items():
            path = folder / filename
            if path.exists() and json.loads(path.read_bytes()) != value:
                raise ValueError(f"Different selection in {path}")
            if not path.exists():
                path.write_text(json.dumps(value, indent=2))
        for split, names in splits.items():
            with ThreadPoolExecutor(8) as pool:
                list(pool.map(lambda n: fetch(folder, split, n), names))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("output", type=Path, nargs="?")
    p.add_argument(
        "--replay", action="store_true", help="Fetch the frozen cohort into base"
    )
    a = p.parse_args()
    if a.replay:
        replay(a.base)
    elif a.output:
        run(a.base, a.output)
    else:
        p.error("Provide a new selection output or --replay.")
