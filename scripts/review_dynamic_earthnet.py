#!/usr/bin/env python3
"""Make a local, source-labelled gallery from training pairs only."""
import html
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.dynamic_earthnet import CHANGE_BITS


def overlay(rgb, bits, gain, loss, colours):
    rgb = rgb.copy()
    for mask, colour in (((bits & gain != 0) & (bits != 255), colours[0]),
                         ((bits & loss != 0) & (bits != 255), colours[1])):
        rgb[mask] = (0.25 * rgb[mask] + 0.75 * np.asarray(colour)).astype(np.uint8)
    rgb[bits == 255] = (90, 90, 90)
    return rgb


def main():
    catalog = ROOT / "data/Imagery_Data/gold/catalogs"
    rows = [json.loads(line) for line in (catalog / "dynamic-earthnet-pairs-v1.jsonl").read_text().splitlines()]
    rows = [r for r in rows if r["split"] == "train" and r["status"] == "eligible_for_benchmark_experiment"]
    quality = json.loads((catalog / "dynamic-earthnet-quality-v1.json").read_text())
    selected = {}
    preview_ids = []
    for feature in CHANGE_BITS:
        distinct = set()
        for row in sorted(rows, key=lambda r: r["gain_loss_counts"][feature], reverse=True):
            if row["aoi"] in distinct: continue
            distinct.add(row["aoi"])
            selected[row["pair_id"]] = row
            if len(distinct) == 1:
                preview_ids.append(row["pair_id"])
            if len(distinct) == 2: break
    out = ROOT / "output/dynamic-earthnet-review"
    out.mkdir(parents=True, exist_ok=True)
    cards = []
    preview_rows = []
    for row in selected.values():
        with Image.open(resolve_data_path(ROOT, row["before_rgb_path"])) as im: before = np.asarray(im).copy()
        with Image.open(resolve_data_path(ROOT, row["after_rgb_path"])) as im: after = np.asarray(im).copy()
        with Image.open(resolve_data_path(ROOT, row["gain_loss_path"])) as im: bits = np.asarray(im).copy()
        vegetation = overlay(after, bits, 1, 2, [(25, 230, 105), (245, 70, 110)])
        water = overlay(after, bits, 4, 8, [(30, 190, 255), (255, 150, 30)])
        if row["pair_id"] in preview_ids:
            preview_rows.append((row, [before, after, vegetation, water]))
        figs = []
        for name, label, array in [("before", row["before_date"], before), ("after", row["after_date"], after),
                                    ("vegetation", "Vegetation: green gain / pink loss", vegetation),
                                    ("water", "Water: blue gain / orange loss", water)]:
            image = Image.fromarray(array)
            image.thumbnail((512, 512), Image.Resampling.LANCZOS)
            filename = row["pair_id"] + "-" + name + ".png"
            image.save(out / filename)
            figs.append(f'<figure><img src="{filename}" alt="{html.escape(label)} for area {row["aoi"]}" loading="lazy"><figcaption>{html.escape(label)}</figcaption></figure>')
        counts = row["gain_loss_counts"]
        stats = " · ".join(f'{name.replace("_", " ")}: {counts[name]:,} pixels ({100*counts[name]/row["valid_pixels"]:.2f}%)' for name in CHANGE_BITS)
        cards.append(f'<article><h2>Area {row["aoi"]}</h2><p class="meta">Same nominal month, one year apart · Training split</p><div class="images">{"".join(figs)}</div><p>{html.escape(stats)}</p></article>')
    page = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DynamicEarthNet dataset review</title><style>
*{box-sizing:border-box}body{margin:0;background:#101b24;color:#edf5f7;font:16px/1.6 system-ui,sans-serif}main{max-width:1200px;margin:auto;padding:36px 24px}h1{font-size:36px;line-height:1.2}h2{font-size:23px;margin:0}a{color:#8bd6ff}header{margin-bottom:30px}.tag{color:#84dbb3;text-transform:uppercase;letter-spacing:.1em;font-size:13px}.summary{display:flex;gap:14px;flex-wrap:wrap}.summary div{background:#20313e;padding:16px 24px;border-radius:12px}.summary strong{display:block;font-size:26px}.note{border-left:4px solid #e6c77c;padding:14px 20px;background:#27313a}article{background:#192a36;padding:24px;border-radius:16px;margin:22px 0}.meta{color:#abc0ce}.images{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}figure{margin:0}img{width:100%;display:block;border-radius:7px}figcaption{font-size:13px;margin-top:6px;color:#c6d8e3}footer{color:#a8bac7;margin-top:32px}@media(max-width:900px){.images{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:500px){main{padding:22px 12px}.images{grid-template-columns:1fr}h1{font-size:28px}}</style><main><header><p class="tag">NVIP · Imagery data review</p><h1>One place. Two dates.<br>Changes with reference labels.</h1><p>DynamicEarthNet provides colour and infrared imagery with monthly land-cover labels. These examples come from the training locations.</p>
'''
    page += f'<div class="summary"><div><strong>{quality["monthly_observations"]:,}</strong>labelled monthly observations</div><div><strong>{quality["annual_pairs"]:,}</strong>same-month annual pairs</div><div><strong>75</strong>source locations</div></div></header>'
    page += '<p class="note"><strong>Reference overlays, not model predictions.</strong> Vegetation combines agriculture and forest/other vegetation; wetlands stay separate. One pixel can show both water loss and vegetation gain. Frame dates are nominal because source images can include gap-filled observations. Colours indicate supplied label transitions, not independently confirmed physical change.</p>'
    page += "".join(cards)
    page += '<footer>Sources: <a href="https://mediatum.ub.tum.de/1650201">DynamicEarthNet / Toker et al.</a> · <a href="https://github.com/ElliotVincent/SitsSCD">SitsSCD compressed release / Vincent et al.</a> · Data licence: CC BY-SA 4.0. These derived previews retain that attribution. Image counts, source hashes, pairing rules and quality limits are recorded in the project catalogues.</footer></main></html>'
    (out / "index.html").write_text(page, encoding="utf-8")
    (out / "examples.json").write_text(json.dumps(list(selected.values()), indent=2) + "\n")
    # Small, attributed review evidence; the large originals remain in ignored raw/.
    sheet = Image.new("RGB", (1088, 120 + len(preview_rows) * 302 + 100), "#101b24")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=17)
    heading = ImageFont.load_default(size=25)
    draw.text((24, 18), "DynamicEarthNet: reference changes, not model predictions", fill="white", font=heading)
    draw.text((24, 57), "Selected training examples. Vegetation = agriculture + forest/other vegetation.", fill="#c6d8e3", font=font)
    for col, label in enumerate(("Earlier / 2018", "Later / 2019", "Vegetation gain / loss", "Water gain / loss")):
        draw.text((24 + col * 266, 92), label, fill="#84dbb3", font=font)
    for index, (row, arrays) in enumerate(preview_rows):
        top = 120 + index * 302
        draw.text((24, top), f"Area {row['aoi']} - {row['before_date']} to {row['after_date']}", fill="white", font=font)
        for col, array in enumerate(arrays):
            im = Image.fromarray(array).resize((256, 256), Image.Resampling.LANCZOS)
            sheet.paste(im, (24 + col * 266, top + 27))
    top = 120 + len(preview_rows) * 302
    draw.text((24, top), "Vegetation: green gain, pink loss. Water: blue gain, orange loss. Grey: excluded pixels.", fill="#c6d8e3", font=font)
    draw.text((24, top + 28), "Data: Toker et al. / DynamicEarthNet; compressed release: Vincent et al. / SitsSCD.", fill="#c6d8e3", font=font)
    draw.text((24, top + 56), "Derived review image: CC BY-SA 4.0. Source labels need scientific review; dates are nominal.", fill="#c6d8e3", font=font)
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("Source", "https://mediatum.ub.tum.de/1650201 ; https://github.com/ElliotVincent/SitsSCD")
    metadata.add_text("License", "CC BY-SA 4.0")
    metadata.add_text("Description", "Derived reference-label overlays; selected training pairs, not a random accuracy sample or model predictions.")
    evidence = ROOT / "docs/research/hassan-gebril/results/dynamic-earthnet-reference-examples.png"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(evidence, pnginfo=metadata)
    print(json.dumps({"gallery": str(out / "index.html"), "training_examples": len(selected)}))


if __name__ == "__main__":
    main()
