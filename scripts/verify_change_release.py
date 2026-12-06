"""Replay the serving overlay, source split boundaries and perturbations against a frozen evaluation."""

import argparse
import base64
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from collect_city_cover_cases import city
from nvip_imagery.change_prediction import _PALETTE
from nvip_imagery.city_cover import analyze_urban_pair


def overlay(result):
    image = Image.open(
        BytesIO(base64.b64decode(result["overlay_png"].split(",", 1)[1]))
    )
    rgba = np.asarray(image)
    masks = [
        (rgba[:, :, 3] == 255) & (rgba[:, :, :3] == color).all(-1)
        for color in _PALETTE[:2]
    ]
    assert [int(m.sum()) for m in masks] == [
        result["gain_pixels"],
        result["loss_pixels"],
    ]
    return masks


def verify(base, extra, previous, evidence):
    old = json.loads((base / "expanded-training.json").read_bytes())
    cohort = json.loads((extra / "selection.json").read_bytes())
    val = json.loads((base / "cohorts.json").read_bytes())["validation"]
    diagnosis = json.loads((previous / "selection.json").read_bytes())
    splits = {
        "train": [(base / "train", n) for n in old]
        + [(extra / "train", n) for n in cohort["new_train"]],
        "validation": [(base / "test", n) for n in val],
        "diagnosis": [(previous / "test", n) for n in diagnosis],
        "fresh": [(extra / "test", n) for n in cohort["test"]],
    }
    names, hashes, coverage, available = {}, {}, {}, {}
    for split, pairs in splits.items():
        totals = Counter()
        for folder, name in pairs:
            if names.setdefault(city(name), split) != split:
                raise ValueError("City crosses partitions: " + name)
            labels = []
            for filename in (name, name.replace("_2019_", "_2024_")):
                digest = sha256((folder / filename).read_bytes()).hexdigest()
                if hashes.setdefault(digest, split) != split:
                    raise ValueError("RGB image crosses partitions: " + name)
                with Image.open(folder / ("m_" + filename)) as im:
                    labels.append(np.asarray(im))
            totals["cells"] += labels[0].size
            for key, mask in (
                ("water", lambda x: x == 0),
                ("vegetation", lambda x: x >= 2),
            ):
                changes = mask(labels[0]) != mask(labels[1])
                totals[key + "_changes"] += int(changes.sum())
                totals[key + "_positive_pairs"] += int(changes.any())
        available[split] = dict(
            pairs=len(pairs), cities=len({city(n) for _, n in pairs}), **totals
        )
    scored = json.loads((evidence / "unseen-change-cities.json").read_bytes())
    for folder, name in splits["fresh"]:
        frames = []
        labels = []
        for filename in (name, name.replace("_2019_", "_2024_")):
            with Image.open(folder / filename) as im:
                frames.append(im.convert("RGB"))
            with Image.open(folder / ("m_" + filename)) as im:
                labels.append(np.asarray(im) >= 2)
        result = analyze_urban_pair(*frames)
        assert result["model_sha256"] == scored["model_hashes"][scored["winner"]]
        gain, loss = overlay(result)
        a, b = labels
        tp = int((gain & ~a & b).sum() + (loss & a & ~b).sum())
        fp = int(gain.sum() + loss.sum() - tp)
        fn = int((a != b).sum() - tp)
        expected = scored["cities"][name][scored["winner"]]
        assert [tp, fp, fn] == [expected[k] for k in ("tp", "fp", "fn")], name
        coverage[name] = result["valid_pixels"]
    withheld = {}
    probes = Counter()
    denominator = 0
    for folder, name in splits["diagnosis"]:
        with Image.open(folder / name) as im:
            original = im.convert("RGB")
        rgb = np.array(original)
        for key, frame in (
            ("identity", rgb),
            ("dim_20pct", rgb * 0.8),
            ("channel_cast", rgb * np.array([1.08, 0.92, 1.0])),
            ("shift_2px", np.roll(rgb, 2, axis=1)),
        ):
            result = analyze_urban_pair(
                original, Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8))
            )
            withheld.setdefault(key, Counter())[result["assessment"]] += 1
            inc, dec = overlay(result)
            probes[key] += int((inc | dec)[8:-8, 8:-8].sum())
        denominator += (rgb.shape[0] - 16) * (rgb.shape[1] - 16)
    output = dict(
        source_splits=available,
        controlled_assessments=withheld,
        matched_serving_pixels=coverage,
        controlled_unchanged={
            k: dict(false_flags=v, cells=denominator) for k, v in probes.items()
        },
    )
    (evidence / "vegetation-release-replay.json").write_text(
        json.dumps(output, indent=2) + "\n"
    )
    print(output["source_splits"], output["controlled_unchanged"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "extra", "previous", "evidence"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    verify(a.base, a.extra, a.previous, a.evidence)
