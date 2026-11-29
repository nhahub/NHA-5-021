#!/usr/bin/env python3
"""Build a local, read-only gallery of labelled pairs and initial predictions."""
import json
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.landsat_scd import CLASSES, PALETTE


def main():
    out = ROOT / "output/landsat-dataset-review"
    out.mkdir(parents=True, exist_ok=True)
    catalog = ROOT / "data/Imagery_Data/gold/catalogs"
    index = catalog / "landsat-scd-pairs-v2.jsonl"
    version_two = index.exists()
    if not version_two:
        index = catalog / "landsat-scd-pairs.jsonl"
    rows = [json.loads(line) for line in index.read_text().splitlines()]
    eligible = [r for r in rows if r["split"] == "validation" and r["valid_pixels"]]
    selected = {}
    for label in range(1, 10):
        for row in sorted(eligible, key=lambda r: r["class_counts_valid"][label], reverse=True)[:3]:
            selected[row["pair_id"]] = row
    def href(path):
        return os.path.relpath(path, out).replace("\\", "/")
    examples = []
    for pair_id, row in selected.items():
        with Image.open(resolve_data_path(ROOT, row["label_path"])) as image:
            labels = np.asarray(image)
        with Image.open(resolve_data_path(ROOT, row["valid_mask_path"])) as image:
            valid = np.asarray(image) > 0
        colored = PALETTE[labels].copy()
        colored[~valid] = [110, 110, 110]
        preview = out / f"{pair_id}_labels.png"
        Image.fromarray(colored).save(preview)
        pred = ROOT / "output/landsat-scd-baseline" / f"{pair_id}_prediction.png"
        spatial_pred = ROOT / "output/landsat-scd-spatial" / f"{pair_id}_prediction.png"
        examples.append({"id": pair_id, "before": href(resolve_data_path(ROOT, row["before_path"])),
                         "after": href(resolve_data_path(ROOT, row["after_path"])), "labels": href(preview),
                         "prediction": href(pred) if pred.exists() else None,
                         "spatial_prediction": href(spatial_pred) if spatial_pred.exists() else None,
                         "year_before": row["year_before"], "year_after": row["year_after"],
                         "summary": row["reference_summary"], "counts": row["class_counts_valid"]})
    quality = json.loads((catalog / ("landsat-scd-quality-v2.json" if version_two else "landsat-scd-quality.json")).read_text())
    metrics_path = ROOT / "output/landsat-scd-baseline/metrics.json"
    metrics = json.loads(metrics_path.read_text()) if metrics_path.exists() else None
    context_path = ROOT / "output/landsat-scd-context-control/metrics.json"
    context = json.loads(context_path.read_text()) if context_path.exists() else None
    spatial_path = ROOT / "output/landsat-scd-spatial/metrics.json"
    spatial = json.loads(spatial_path.read_text()) if spatial_path.exists() else None
    delta_path = ROOT / "data/Imagery_Data/gold/catalogs/nile-delta-landsat-pairs.json"
    delta = []
    if delta_path.exists():
        records = json.loads(delta_path.read_text())["records"]
        for area in sorted({r["area"] for r in records}):
            pair = sorted((r for r in records if r["area"] == area), key=lambda r: r["year"])
            delta.append({"area": area.replace("_", " "), "images": [
                {"date": r["acquisition_datetime"][:10],
                 "src": href(ROOT / "data/Imagery_Data/silver/processed/landsat-c2-delta" / f"{r['area']}_{r['year']}_rgb.png"),
                 "valid_percent": round(100 * r["valid_pixels"] / r["total_pixels"], 2)}
                for r in pair]})
    payload = json.dumps({"examples": examples, "delta": delta, "metrics": metrics,
                          "context": context, "spatial": spatial, "version_two": version_two, "classes": CLASSES,
                          "colors": PALETTE.tolist(), "quality": {
                              k: quality[k] for k in ("archive_pairs", "prepared_pairs", "split_pairs",
                                                      "augmented_pairs_excluded", "unique_decoded_observation_images")}}).replace("</", "<\\/")
    html = '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NVIP imagery dataset review</title><style>
body{font:16px system-ui,sans-serif;line-height:1.5;margin:24px auto;padding:0 18px;max-width:1280px;background:#f4f6f8;color:#1e293b}
h1,h2{line-height:1.2}select{font:inherit;max-width:100%;padding:8px}button{font:inherit;padding:8px 16px}
.images{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:16px;margin-top:20px}
figure{margin:0}img{width:100%;height:auto;image-rendering:auto}figcaption{font-weight:600;padding:8px 0}
table{border-collapse:collapse;margin:18px 0;width:100%;max-width:760px}td,th{text-align:left;padding:7px 10px;border-bottom:1px solid #cbd5e1}
.note{background:#fff;padding:14px;border-left:4px solid #496580}.swatch{display:inline-block;width:18px;height:18px;margin-right:8px;vertical-align:middle;border:1px solid #64748b}
</style><body><h1>Land-cover change dataset review</h1>
<p id="counts"></p><p class="note">Landsat-SCD covers a study region in China. The examples below use supplied reference labels. Predictions, when present, are an exploratory model's output. Grey pixels are excluded by an exact black/white padding heuristic. Test examples are not shown.</p>
<p class="note" id="model-status" hidden></p>
<p class="note" id="split-status" hidden></p>
<section id="experiments" hidden><h2>Measured model experiments</h2>
<p>The forest rows use the same sampled validation pixels after a 32-pixel border exclusion. The neural model uses every valid validation pixel after that exclusion; it is selected on validation and is not an independent test score.</p>
<table><thead><tr><th>Experiment</th><th>Change precision</th><th>Change recall</th><th>Mean class IoU</th></tr></thead><tbody id="experiment-rows"></tbody></table>
<p>No model has established accuracy on the Nile Delta. IoU measures overlap with reference masks; it is not pixel accuracy.</p></section>
<label for="pair">Choose a validation pair </label><select id="pair"></select>
<div class="images"><figure><figcaption id="before-caption"></figcaption><img id="before" alt="Earlier Landsat image"></figure>
<figure><figcaption id="after-caption"></figcaption><img id="after" alt="Later Landsat image"></figure>
<figure><figcaption>Reference change labels</figcaption><img id="labels" alt="Publisher's transition labels"></figure>
<figure id="prediction-figure" hidden><figcaption>Original pixel model</figcaption><img id="prediction" alt="Original predicted transition labels"></figure>
<figure id="spatial-prediction-figure" hidden><figcaption>Spatial neural model (border excluded)</figcaption><img id="spatial-prediction" alt="Spatial model's predicted transition labels"></figure></div>
<h2>Reference changes in the valid image area</h2><p id="summary"></p>
<table><thead><tr><th>Transition</th><th>Pixels</th><th>Share of valid area</th></tr></thead><tbody id="legend"></tbody></table>
<p>“Farmland” is the dataset class. It does not cover all vegetation. Water refers to surface area, not volume. Unchanged pixels have no land-cover identity in these labels, so total water or vegetation cover cannot be calculated from them.</p>
<p>Source: <a href="https://doi.org/10.6084/m9.figshare.19946135.v1">Yuan et al., Landsat-SCD, version 1</a>, CC BY 4.0. Cite <a href="https://doi.org/10.1080/17538947.2022.2111470">the associated 2022 paper</a>. Exact acquisition days and georeferencing are absent from these PNGs.</p>
<section id="delta-section"><h2>Nile Delta: 2018 and 2026</h2>
<p class="note">Actual Landsat-8 observations from a separate collection. Each square spans 15.36 km at 30 m per pixel. These are display previews of calibrated source bands. No change labels or validated model predictions are available for these areas.</p>
<label for="delta-area">Choose an area </label><select id="delta-area"></select>
<div class="images"><figure><figcaption id="delta-before-caption"></figcaption><img id="delta-before" alt="2018 Nile Delta Landsat observation"></figure>
<figure><figcaption id="delta-after-caption"></figcaption><img id="delta-after" alt="2026 Nile Delta Landsat observation"></figure></div></section>
<script>const data=PAYLOAD;
const byId=id=>document.getElementById(id);
byId('counts').textContent=`${data.quality.archive_pairs.toLocaleString()} supplied pairs; ${data.quality.prepared_pairs.toLocaleString()} prepared original pairs reusing ${data.quality.unique_decoded_observation_images} distinct observation patches; ${data.quality.augmented_pairs_excluded.toLocaleString()} augmented copies excluded from the pair index.`;
if(data.metrics){byId('model-status').hidden=false;byId('model-status').textContent=`Historical first model: ${(100*data.metrics.binary_change_precision).toFixed(1)}% change precision and ${(100*data.metrics.macro_iou).toFixed(1)}% mean class overlap. Its training tiles overlapped the reserved test tiles, so it must not be scored on that test set.`;}
if(data.version_two){byId('split-status').hidden=false;const s=data.quality.split_pairs;byId('split-status').textContent=`Corrected split: ${s.train} training pairs, ${s.validation} validation pairs, ${s.test} reserved test pairs and ${s.excluded_overlap_buffer} pairs excluded because of overlap. No confirmed cross-split overlap remains under the implemented check. Geographic independence is not proved.`;}
function experiment(name,m){byId('experiments').hidden=false;const tr=document.createElement('tr');for(const value of [name,...['binary_change_precision','binary_change_recall','macro_iou'].map(k=>m[k]==null?'Unavailable':(100*m[k]).toFixed(1)+'%')]){const td=document.createElement('td');td.textContent=value;tr.append(td)}byId('experiment-rows').append(tr)}
if(data.context){experiment('Uniform pixel forest',data.context.models.uniform_pixel);experiment('Neighbourhood forest',data.context.models.uniform_context)}
if(data.spatial){experiment('Small U-Net — matching sampled pixels',data.spatial.matched_sampled_validation);experiment('Small U-Net — full validation',data.spatial);}
data.examples.forEach((r,i)=>{const o=document.createElement('option');o.value=i;o.textContent=r.id;byId('pair').append(o)});
function render(){const r=data.examples[Number(byId('pair').value)];
for(const k of ['before','after','labels'])byId(k).src=r[k];
byId('before-caption').textContent='Earlier image — '+r.year_before;byId('after-caption').textContent='Later image — '+r.year_after;
byId('prediction-figure').hidden=!r.prediction;if(r.prediction)byId('prediction').src=r.prediction;
byId('spatial-prediction-figure').hidden=!r.spatial_prediction;if(r.spatial_prediction)byId('spatial-prediction').src=r.spatial_prediction;
const w=r.summary.water,f=r.summary.farmland;
byId('summary').textContent=`Water gain: ${w.gain_pixels.toLocaleString()} pixels; water loss: ${w.loss_pixels.toLocaleString()} pixels. Farmland gain: ${f.gain_pixels.toLocaleString()} pixels; farmland loss: ${f.loss_pixels.toLocaleString()} pixels.`;
byId('legend').replaceChildren();data.classes.forEach((name,i)=>{const tr=document.createElement('tr');const td=document.createElement('td');const sw=document.createElement('span');sw.className='swatch';sw.style.backgroundColor=`rgb(${data.colors[i].join(',')})`;td.append(sw,document.createTextNode(name.replaceAll('_',' ')));tr.append(td);for(const s of [r.counts[i].toLocaleString(),(100*r.counts[i]/r.summary.valid_pixels).toFixed(2)+'%']){const cell=document.createElement('td');cell.textContent=s;tr.append(cell)}byId('legend').append(tr)})}
byId('pair').addEventListener('change',render);render();
byId('delta-section').hidden=data.delta.length===0;
data.delta.forEach((r,i)=>{const o=document.createElement('option');o.value=i;o.textContent=r.area;byId('delta-area').append(o)});
function renderDelta(){const r=data.delta[Number(byId('delta-area').value)];if(!r)return;['before','after'].forEach((side,i)=>{byId('delta-'+side).src=r.images[i].src;byId('delta-'+side+'-caption').textContent=r.images[i].date+' — '+r.images[i].valid_percent+'% passes the stated quality filter'})}
byId('delta-area').addEventListener('change',renderDelta);renderDelta();</script></body></html>'''.replace("PAYLOAD", payload)
    (out / "index.html").write_text(html, encoding="utf-8")
    print(out / "index.html")


if __name__ == "__main__":
    main()
