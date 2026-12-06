"""Load only the requested location partition from the pinned paired catalog."""

from collections import Counter
from pathlib import Path
import sys, json
from hashlib import sha256
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.yolo_pairs import COVER, paired_grid

CATALOG = ROOT / "data/Imagery_Data/gold/catalogs/dynamic-earthnet-pairs-v1.jsonl"
SEED = 20261205


def partition(split):
    rows = [
        r
        for r in map(json.loads, CATALOG.read_text().splitlines())
        if r["status"] == "eligible_for_benchmark_experiment"
    ]
    by_location = {}
    for row in rows:
        assert by_location.setdefault(row["aoi"], row["split"]) == row["split"]
    assert Counter(by_location.values()) == dict(train=55, val=10, test=10)
    assert Counter(r["split"] for r in rows) == dict(
        train=660, val=120, test=120
    )
    return [r for r in rows if r["split"] == split]


def example(root, row, size=256):
    images = []
    for key in ("before_rgb_path", "after_rgb_path"):
        with Image.open(resolve_data_path(root, row[key])) as im:
            images.append(im.convert("RGB"))
    inputs, valid, _ = paired_grid(*images, size)
    path = resolve_data_path(root, row["transition_path"])
    if sha256(path.read_bytes()).hexdigest() != row["transition_sha256"]:
        raise ValueError(path.name)
    with Image.open(path) as im:
        code = np.asarray(im.resize((size, size), Image.Resampling.NEAREST))
    valid &= code != 255
    safe = np.where(valid, code, 0)
    return inputs.transpose(0, 2, 3, 1), valid, COVER[safe // 7], COVER[safe % 7]
