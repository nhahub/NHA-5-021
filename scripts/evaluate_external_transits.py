"""Replay a frozen MAST FITS cohort against this checkout's actual image classifier."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from astropy.io import fits

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from AI.inference import Classifier
from AI.transit import screen_plot, transit_image, visual_features


def evaluate(selection, products):
    model = Classifier("visual")
    results = []
    for record in json.loads(selection.read_text()):
        row = dict(record)
        results.append(row)
        path = products / row["file"]
        if not path.is_file():
            row["excluded"] = "FITS product unavailable"
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if "sha256" in row and row["sha256"] != digest:
            raise ValueError(f"Product hash mismatch for {path.name}")
        row["sha256"] = digest
        tess = "tic" in row
        with fits.open(path) as hdus:
            target = hdus[0].header["TICID" if tess else "KEPLERID"]
            if target != row["tic" if tess else "kic"]:
                raise ValueError(f"Star ID mismatch for {path.name}")
            signal = hdus[1].data
            try:
                image = transit_image(signal["TIME"], signal["PDCSAP_FLUX"],
                                      signal["QUALITY" if tess else "SAP_QUALITY"],
                                      np.ones(len(signal)), row["period"], row["epoch"], row["duration"])
                row["screen"] = screen_plot(model, image)["classification"]
                row["margin"] = model.score(visual_features(image))
                gray = image.point(lambda x: 90 + 165 * x / 255)
                row["gray_margin"] = model.score(visual_features(gray))
            except ValueError as exc:
                row["excluded"] = str(exc)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("selection", "products", "report"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    args.report.write_text(json.dumps(evaluate(args.selection, args.products), indent=2), encoding="utf8")
