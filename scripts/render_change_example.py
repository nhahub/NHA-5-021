"""Render two catalog dates, the shipped model's website overlay and the matching reference overlay."""
import argparse
import base64
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont
import torch

from train_yolo_pair_change import ROOT, load_rows
from nvip_imagery.change_prediction import ChangeModelCatalog, draw_overlay
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.yolo_pairs import COLORS, NAMES, bits_from_cover, reference_pair


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pair", default="den-4666_2369_13-04-2018-2019")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    row = next(r for r in load_rows() if r["pair_id"] == args.pair)
    torch.set_num_threads(4)
    with Image.open(resolve_data_path(ROOT, row["before_rgb_path"])) as a, Image.open(resolve_data_path(ROOT, row["after_rgb_path"])) as b:
        result = ChangeModelCatalog().predict(a, b)
        earlier, later = a.copy(), b.copy()
    overlay = Image.open(BytesIO(base64.b64decode(result["overlay_png"].split(",",1)[1])))
    _, labels = reference_pair(ROOT, row, result["grid_size"])
    valid = labels[0] != 255
    bits = bits_from_cover(*labels)
    target = draw_overlay(bits, valid).resize(later.size, Image.Resampling.NEAREST)
    def composite(layer):
        layer = layer.copy()
        layer.putalpha(layer.getchannel("A").point(lambda a: round(a * .72)))
        return Image.alpha_composite(later.convert("RGBA"), layer).convert("RGB")
    scene = Image.new("RGB", (1200, 454), "#f5f5eb")
    draw = ImageDraw.Draw(scene)
    heading, label, small = [ImageFont.load_default(size=s) for s in (27,18,15)]
    ink = "#132d27"
    draw.text((18,8), "Vegetation and water change", fill=ink, font=heading)
    draw.text((18,43), f"DynamicEarthNet validation location {row['aoi']}   |   annual RGB pair", fill=ink, font=small)
    panels = [(row["before_date"],earlier), (row["after_date"],later),
              ("Model estimate",composite(overlay)), ("Dataset reference",composite(target))]
    for i, (caption, image) in enumerate(panels):
        x = 18 + 296*i
        draw.text((x,74), caption, fill=ink, font=label)
        scene.paste(image.resize((278,278), Image.Resampling.LANCZOS), (x,100))
    for i, (name, color) in enumerate(zip(NAMES, COLORS)):
        x = 18 + 296*i
        draw.rectangle((x,396,x+15,411), fill=ImageColor.getrgb(color))
        draw.text((x+22,393),name,fill=ink,font=label)
    draw.text((18,427), "Overlay opacity 72%   |   Imagery and labels: DynamicEarthNet / SitsSCD, CC BY-SA 4.0",fill=ink,font=small)
    scene.save(args.out)
    print(result["description"])
    for k, gain, loss in (("vegetation",1,2),("water",4,8)):
        net = 100 * (np.count_nonzero((bits[valid] & gain) != 0) - np.count_nonzero((bits[valid] & loss) != 0)) / valid.sum()
        print(k, "reference net pp", net)


if __name__ == "__main__":
    main()
