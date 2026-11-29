# Additional imagery datasets — 19 November 2026

## Decision and collection status

Recommend DynamicEarthNet for the next main experiment because it adds diverse
locations, vegetation classes, water and an infrared channel. SECOND is a useful
additional human-labelled change benchmark. TERRA-CD is a conditional supplement:
its public sample has important format and evaluation limitations.

This investigation verified source documentation, download metadata and archive
directories. Only **three TERRA-CD training pairs**, with their supplied labels,
were downloaded: 21 files, 2,563,926 bytes. None of these new datasets has been
fully collected, cleaned, accepted for training or used to fit a model here.
Nothing was published. The existing Landsat experiments remain separate.

**Subsequent collection:** the [DynamicEarthNet preparation report](dynamic-earthnet-preparation-2026-11-19.md)
supersedes the download status above for that candidate. Its complete compressed
release is now local, with monthly preparation, audits and an initial measured
baseline. The other candidate statuses in this historical investigation are
unchanged.

The [candidate catalogue](../../../data/Imagery_Data/gold/catalogs/imagery-candidates-2026-11-19.json)
records sources, observed sizes, access status and sample evidence. Original
sample bytes are preserved locally under `data/Imagery_Data/bronze/raw/terra-cd-sample/`
and ignored by Git. Samples are exploratory, not an independent accuracy test.

## Candidate comparison

| Candidate | Useful supervision | Coverage and size | Decision |
|---|---|---|---|
| DynamicEarthNet | Monthly land-cover labels; derive vegetation/water gains and losses between labelled dates | 75 locations; verified compressed release 7.09 GB | First choice for broader coverage |
| SECOND | Expert-labelled before/after land-cover changes, including trees, low vegetation and water | Publisher reports 4,662 pairs in Chinese cities; archive 3.79 GB | Complementary human-labelled benchmark |
| TERRA-CD | Land-cover maps and vegetation/semantic change masks, mostly generated automatically | Verified 5,221 pairs; hosted files total 4.46 GB | Supplement after label review and new splits |
| Sen1Floods11 | Human-labelled water segmentation with radar and multispectral imagery | 446 hand-labelled tiles; full bucket approximately 14 GB per author | Possible water-specific auxiliary task |

Sizes use decimal GB. The archive sizes above are observed metadata, not local
download totals. Compression, band content and label quality matter more than
file count alone.

## DynamicEarthNet

The [original paper](https://arxiv.org/html/2203.12560v1) describes 75 locations
across six continents, 2018–2019 daily Planet Fusion imagery, four bands
(RGB plus near-infrared), 3 m pixels and monthly human-maintained labels. Classes
include agriculture, forest/other vegetation, wetlands, soil, water, impervious
surfaces and snow/ice. There are 54,750 daily images but **1,800 monthly label
maps**, not 54,750 independently labelled pairs. Gap filling means a daily frame
can contain observations from another date. Keep the 55/10/10 location split.

The [original data host](https://mediatum.ub.tum.de/1650201) lists 524 GB in 44
files and CC BY-SA 4.0. Its [2024 supplemental release](https://mediatum.ub.tum.de/1738088)
provides validation/test labels, listed separately as 627 MB in two files.

The [SitsSCD authors' processed release](https://github.com/ElliotVincent/SitsSCD)
is much more practical locally. A bounded inspection of its ZIP directory found
109,576 files: 75 label arrays, one split file and 109,500 JPEG files representing
54,750 RGB/infrared pairs. Images are distributed across 55 train, 10 validation
and 10 test folders. The archive is 7,085,823,166 bytes; listed expanded content
is 9,025,118,034 bytes, requiring about 16.11 GB if both are retained.

The [loader](https://github.com/ElliotVincent/SitsSCD/blob/main/data/data.py)
uses separate RGB and infrared JPEGs. This is a compressed learning release,
not calibrated reflectance suitable for physical NDVI calculations. Use exact
labelled monthly dates and the location-disjoint evaluation option. The default
loader also supports evaluation crops from training locations; that setting
would not answer our unseen-location question. Archive member contents have
not yet been decoded or checksum-verified locally.

## SECOND

The [publisher](https://captain-whu.github.io/SCD/) reports 4,662 image pairs,
512 × 512 pixels, from cities including Hangzhou, Chengdu and Shanghai. Experts
annotated six classes: non-vegetated ground, tree, low vegetation, water,
building and playground. White marks unchanged regions; it does not establish
their underlying land-cover class. This supports transition learning, while
total before/after vegetation area needs additional land-cover information.

The official archive is 3,785,055,247 bytes. Its inspected outer directory
contains `SECOND_train_set.rar` and `SECOND_total_test.zip`, plus a macOS
metadata file. The nested image/label counts have not been verified, so 4,662
must not be presented as the count of publicly available training-label pairs.
The source page does not specify a clear dataset redistribution licence;
record this as unresolved before any publication. Its geographic concentration
and RGB imagery also leave a gap relative to a worldwide multispectral system.

## TERRA-CD: actual sample findings

The [authors' repository](https://github.com/omkarsoak/TERRA-CD) points to the
[public files](https://huggingface.co/datasets/omkarsoak/TERRA-CD). A complete
inventory pinned to revision `594292967d250b2e8e7fa577f2ec4b730e40819f`
contains 36,549 files totalling 4,463,897,487 bytes. All 5,221 named pairs have
both images, both land-cover maps and three supplied change-mask files.
The public dataset card declares CC BY 4.0.

The [paper](https://arxiv.org/html/2605.14651v1) describes 2019/2024 Sentinel-2
imagery from 232 cities in the USA and Europe. Land-cover labels use automated
spectral thresholds and SVM classification, with sample checking; they are not
fully independent manual ground truth. Water, built area, sparse vegetation and
dense vegetation support vegetation and water transitions. The source uses
morphological filtering, so supplied change masks need not exactly equal a raw
comparison of the two land-cover maps. Water transitions are rare, making this
an insufficient standalone fix for our weak water results.

Observed local findings, independent of the description:

- All six sampled images are **three-band uint8 TIFFs, 256 × 256**, with no CRS,
  identity transforms and no band descriptions. They do not provide infrared or
  native calibrated surface reflectance. This finding is limited to the sample.
- The sampled land-cover maps are one-band uint16; change maps are uint8. Equal
  array sizes and identity transforms do not prove geographic registration.
- The existing 3,653/784/784 split shares named city groups: 164 train/validation,
  168 train/test and 117 validation/test. All 232 named groups occur in training.
  These are filename-group counts, not independently verified geographic bounds.
- Some location prefixes warrant checking, such as `Alabama_Cincinnati`. Source
  names must remain intact; actual locations should come from verified metadata.
- The 21 sample files retain SHA-256 hashes and pinned source URLs in the
  catalogue. They have not been relabelled or accepted as clean training data.

## Other reviewed options

[Sen1Floods11](https://github.com/cloudtostreet/Sen1Floods11) can support a
separate water-segmentation task. Its [documentation](https://github.com/cloudtostreet/Sen1Floods11/blob/master/docs/README.md)
distinguishes 446 hand-labelled tiles from 4,385 weakly labelled ones. The supplied
optical data are 13-band Sentinel-2 Level-1C, not Level-2 surface reflectance.
It does not itself supply the complete two-date vegetation/water change task.
Full access and dataset-specific terms were not verified in this investigation.

[HRSCD](https://rcdaudt.github.io/hrscd/) offers 291 RGB pairs and land-cover
maps derived from Urban Atlas. It remains a backup: its coarse map-derived
labels need review and the author's BY-NC-SA statement conflicts with the
licence displayed in the DataPort metadata checked during this investigation.
[Hi-UCD](https://rsidea.whu.edu.cn/Hi-UCD_dataset.htm) was not selected because
its published terms prohibit secondary development, including annotation.

## Next experiment

1. Collect and verify the compact DynamicEarthNet release under its own raw
   folder. Preserve source bytes and hashes; keep its data licence with it.
2. Inspect labelled monthly dates, image/label dimensions, invalid pixels,
   class coverage and repeated/overlapping locations before building an index.
3. Keep all dates and crops of each location together in train, validation or
   test. Use same-season comparisons when asking about persistent annual change.
4. Define vegetation and water gain/loss from the two label maps. Keep crops,
   forests, wetlands and vegetation density distinct where the source permits;
   do not silently equate their meanings across datasets.
5. Train a bounded baseline, report per-transition precision, recall and IoU,
   and evaluate on held-out locations. Keep our Delta reference review separate.
6. Generate descriptions from measured predicted areas and uncertainty. Pixel
   changes cannot establish water volume or the cause of a change. No worldwide
   accuracy claim follows merely from adding more locations.

This proposal extends an Earth-observation feature. These datasets are not
exoplanet observations and are not claimed to be supplied by the NASA exoplanet
challenge mentioned earlier.
