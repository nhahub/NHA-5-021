"""Render two co-registered RGB dates, YOLO change estimates and comparison overlays."""
import argparse
import base64
from html import escape
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import torch

from train_yolo_pair_change import ROOT, date_scores, new_model, load_rows
from nvip_imagery.change_prediction import draw_overlay
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.yolo_pairs import (COLORS, CONFIG_NAME, NAMES, bits_from_cover, digest,
                                     paired_grid, reference_pair)


def data_uri(image, fmt):
    buf = BytesIO()
    image.save(buf, format=fmt)
    return "data:image/" + fmt.lower() + ";base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def preview(before, after, overlay, summary):
    board = Image.new("RGB", (1040, 454), "#102028")
    draw = ImageDraw.Draw(board)
    heading = ImageFont.load_default(size=22)
    normal = ImageFont.load_default(size=15)
    draw.text((16, 10), "Estimated changes in vegetation and water", font=heading, fill="white")
    blend = overlay.copy()
    blend.putalpha(blend.getchannel("A").point(lambda a: round(a * .72)))
    painted = Image.alpha_composite(after.convert("RGBA"), blend).convert("RGB")
    for i, (im, title) in enumerate(((before, summary["before_label"]), (after, summary["after_label"]),
                                      (painted, "YOLO predicted change"))):
        x = 16 + 344*i
        draw.text((x, 47), title[:34], font=normal, fill="white")
        thumb = im.copy()
        thumb.thumbnail((320, 300))
        board.paste(thumb, (x + (320-thumb.width)//2, 72 + (300-thumb.height)//2))
    for i, (name, color) in enumerate(zip(NAMES, COLORS)):
        x = 16 + i*256
        draw.rectangle((x, 391, x+13, 404), fill=color)
        draw.text((x+20, 388), f"{name}  {summary['changes'][name]['percent']:.1f}%", font=normal, fill="white")
    draw.text((16, 422), "Percent of valid comparison grid. DynamicEarthNet benchmark model. Overlapping changes can share pixels.",
              font=ImageFont.load_default(size=13), fill="#d6e3e7")
    return board


def render_html(before, after, predicted, reference, summary):
    front = data_uri(before, "JPEG")
    back = data_uri(after, "JPEG")
    pred = data_uri(predicted, "PNG")
    ref = data_uri(reference, "PNG") if reference is not None else None
    labels = [escape(summary[k]) for k in ("before_label", "after_label")]
    cards = "".join(f'<li><i style="background:{color}"></i>{name}<strong>{summary["changes"][name]["percent"]:.2f}%</strong></li>'
                    for name, color in zip(NAMES, COLORS))
    net = " ".join(summary["description"])
    subtitle = escape(summary["source"])
    credit = ('<p><small>Imagery and reference labels from <a href="https://mediatum.ub.tum.de/1650201">DynamicEarthNet</a> '
              '(Toker et al.), compressed by <a href="https://github.com/ElliotVincent/SitsSCD">SitsSCD</a> '
              '(Vincent et al.). Resized imagery and overlays under '
              '<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>.</small></p>'
              if summary["pair_id"] else "")
    ref_button = '<option value="reference">Dataset reference</option>' if ref else ""
    benchmark = escape(summary.get("benchmark_note", ""))
    reference_text = ""
    if "reference_net_pp" in summary:
        estimates = summary["reference_net_pp"]
        reference_text = (f'<p>For this pair, the dataset labels give a net vegetation change of '
                          f'{estimates["Vegetation"]:+.2f} and a net water change of {estimates["Water"]:+.2f} '
                          'percentage points. Select Dataset reference above to compare locations.</p>')
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Land-cover change comparison</title><style>
*{{box-sizing:border-box}} body{{background:#f3f3ed;color:#12251f;font:16px/1.5 system-ui;margin:auto;max-width:1420px;padding:2vw}}
h1{{font-size:clamp(1.8rem,4vw,3.4rem);margin:.2em 0}} .grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}}
figure{{margin:0}} figcaption{{font-weight:650;margin:7px 0}} img{{display:block;width:100%;height:auto}} .scene{{position:relative}}
.layer{{position:absolute;inset:0;image-rendering:pixelated}} .controls,ul{{display:flex;align-items:center;gap:1.4em;flex-wrap:wrap}}
.controls{{padding:1em 0}} label{{display:flex;align-items:center;gap:.5em}} select{{padding:.45em}} ul{{padding:0;list-style:none}}
li{{display:flex;align-items:center;gap:.5em}} i{{width:1em;height:1em;border:1px solid #345}} small{{color:#42594f}}
@media(max-width:650px){{.grid{{grid-template-columns:repeat(2,1fr)}}figure:last-child{{grid-column:span 2}}}}</style>
<main><h1>Vegetation and water change</h1><p>{subtitle}</p><div class="grid"><figure><figcaption>{labels[0]}</figcaption>
<img src="{front}" alt="Earlier RGB observation"></figure><figure><figcaption>{labels[1]}</figcaption>
<img src="{back}" alt="Later RGB observation"></figure><figure><figcaption id="caption">YOLO predicted change</figcaption><div class="scene">
<img src="{back}" alt="Later observation beneath the selected change overlay"><img id="layer" class="layer" style="opacity:.72" src="{pred}" alt="">
</div></figure></div><div class="controls"><label>Overlay <select id="source"><option value="pred">YOLO prediction</option>{ref_button}</select></label>
<label>Overlay opacity <input id="alpha" type="range" min="0" max="100" value="72"></label></div>
<h2>Model estimate</h2><p>{escape(net)}</p><ul>{cards}</ul>{reference_text}<p>{benchmark}</p><p><small>Shares of {summary["valid_pixels"]:,} valid pixels on the {summary["size"]} × {summary["size"]} model grid.
Striped areas have two changes. Gray marks excluded areas. The benchmark has no cloud mask. Predictions require aligned RGB images and can mistake seasonal or atmospheric differences for land-cover change.</small></p>{credit}</main>
<script>const layers={{pred:{json.dumps(pred)},reference:{json.dumps(ref)}}};
document.querySelector('#source').onchange=e=>{{document.querySelector('#layer').src=layers[e.target.value];document.querySelector('#caption').textContent=e.target.selectedOptions[0].textContent}};
document.querySelector('#alpha').oninput=e=>document.querySelector('#layer').style.opacity=e.target.value/100;</script></html>"""


def load_pair_model(checkpoint):
    torch.set_num_threads(4)
    state = torch.load(checkpoint, map_location="cpu", weights_only=True)
    if state["architecture"] != CONFIG_NAME:
        raise ValueError("Incompatible paired YOLO checkpoint")
    model = new_model().eval()
    model.load_state_dict(state["model"])
    return model, state["size"]


def compare(args, loaded_model=None):
    model, size = loaded_model or load_pair_model(args.checkpoint)
    if args.pair:
        if args.before or args.after: raise ValueError("Use a catalog pair or two image files")
        row = next((r for r in load_rows() if r["pair_id"] == args.pair), None)
        if row is None: raise ValueError("Unknown benchmark pair")
        paths = [resolve_data_path(ROOT, row[key]) for key in ("before_rgb_path", "after_rgb_path")]
        date_labels = [row["before_date"], row["after_date"]]
        source = f"DynamicEarthNet / SitsSCD · {row['aoi']} · {row['split']} split · nominal dates"
    else:
        if not args.before or not args.after: raise ValueError("Supply both earlier and later RGB files")
        row = None
        paths = [args.before, args.after]
        date_labels = [p.stem for p in paths]
        source = "User-supplied RGB pair · alignment and acquisition metadata supplied by the user"
    with Image.open(paths[0]) as a, Image.open(paths[1]) as b:
        inputs, valid, box = paired_grid(a, b, size)
        before, after = a.copy(), b.copy()
    reference = None
    if row:
        _, labels = reference_pair(ROOT, row, size)
        valid &= labels[0] != 255
        reference = bits_from_cover(*labels)
    n = int(valid.sum())
    if not n: raise ValueError("No jointly valid image pixels")
    with torch.inference_mode():
        x = torch.from_numpy(inputs)[None].float() / 255
        scores, _ = date_scores(model, x)
        a, b = scores.argmax(2)[0].numpy()
    bits = bits_from_cover(a, b)
    changes = {}
    for i, name in enumerate(NAMES):
        count = int((((bits & (1 << i)) > 0) & valid).sum())
        changes[name] = {"pixels": count, "percent": 100*count/n}
    description = []
    for kind in ("Vegetation", "Water"):
        net = changes[kind+" gain"]["percent"] - changes[kind+" loss"]["percent"]
        if abs(net) <= 0.25: description.append(f"{kind} cover is predicted to be approximately stable ({net:+.2f} percentage points).")
        else: description.append(f"{kind} cover is predicted to {'increase' if net>0 else 'decrease'} by {abs(net):.2f} percentage points.")
    summary = dict(source=source, pair_id=args.pair, before_label="Before · "+date_labels[0],
                   after_label="After · "+date_labels[1], checkpoint_sha256=digest(args.checkpoint),
                   before_sha256=digest(paths[0]), after_sha256=digest(paths[1]), size=size,
                   source_dimensions=list(before.size), valid_pixels=n, changes=changes, description=description)
    if reference is not None:
        summary["reference_net_pp"] = {}
        for kind, gain, loss in (("Vegetation", 1, 2), ("Water", 4, 8)):
            gained = int((((reference & gain) != 0) & valid).sum())
            lost = int((((reference & loss) != 0) & valid).sum())
            summary["reference_net_pp"][kind] = 100*(gained-lost)/n
    audit_path = args.checkpoint.parent / "description-audit.json"
    if audit_path.is_file():
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        if audit["checkpoint_sha256"] == summary["checkpoint_sha256"]:
            vegetation, water = (audit["classes"][k] for k in ("vegetation", "water"))
            summary["benchmark_note"] = (f'On {vegetation["total"]} held-out pairs, this model correctly described net '
                f'vegetation direction {vegetation["correct"]} times and water direction {water["correct"]} times. '
                'Use the overlay for exploratory review.')
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    def display_layer(bitmap):
        return draw_overlay(bitmap, valid).crop(box).resize(after.size, Image.Resampling.NEAREST)
    pred_layer = display_layer(bits)
    ref_layer = display_layer(reference) if reference is not None else None
    bits[~valid] = 255
    Image.fromarray(bits).save(out / "predicted-bits.png")
    pred_layer.save(out / "overlay.png")
    (out / "summary.json").write_text(json.dumps(summary, indent=2)+"\n", encoding="utf-8")
    preview(before, after, pred_layer, summary).save(out / "comparison.png")
    (out / "comparison.html").write_text(render_html(before, after, pred_layer, ref_layer, summary), encoding="utf-8")
    print(f"{out / 'comparison.html'}\n" + " ".join(description))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--pair", help="DynamicEarthNet catalog pair ID")
    parser.add_argument("--before", type=Path)
    parser.add_argument("--after", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    compare(parser.parse_args())
