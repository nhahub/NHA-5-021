"""Replay the research-only water screen on two aligned DynamicEarthNet RGB/NIR observations."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.city_cover import forest_scores
from nvip_imagery.spectral_features import spectral_features


def infer(model_path, evidence, first_rgb, first_ir, last_rgb, last_ir):
    settings = evidence["RGB_NIR"]["water"]
    actual = sha256(model_path.read_bytes()).hexdigest()
    if actual != evidence["portable_model_sha256"]:
        raise ValueError("The model does not match the supplied evaluation.")
    with np.load(model_path, allow_pickle=False) as loaded:
        forest = dict(loaded)
    before, after = [
        spectral_features(rgb, ir)
        for rgb, ir in ((first_rgb, first_ir), (last_rgb, last_ir))
    ]
    a, b = [
        forest_scores(f.reshape(-1, 12), forest)[:, 2].reshape(f.shape[:2])
        for f in (before, after)
    ]
    ok = (before[:, :, :3].max(axis=2) > 0) & (after[:, :, :3].max(axis=2) > 0)
    flags = np.zeros(ok.shape, dtype=np.uint8)
    flags[(a <= settings["low"]) & (b >= settings["high"])] = 4
    flags[(b <= settings["low"]) & (a >= settings["high"])] = 8
    flags[~ok] = 255
    return flags


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in (
        "model",
        "evaluation",
        "before_rgb",
        "before_nir",
        "after_rgb",
        "after_nir",
        "mask_png",
    ):
        parser.add_argument(key, type=Path)
    a = parser.parse_args()
    flags = infer(
        a.model,
        json.loads(a.evaluation.read_bytes()),
        a.before_rgb,
        a.before_nir,
        a.after_rgb,
        a.after_nir,
    )
    Image.fromarray(flags).save(a.mask_png, format="PNG")
    print(
        json.dumps(
            {
                "status": "experimental",
                "comparable": int((flags != 255).sum()),
                "gain": int((flags == 4).sum()),
                "loss": int((flags == 8).sum()),
            }
        )
    )
