# HG-01 — Initial pair and quality validation

**Owner:** Hassan Gebril, F3–F5. **Date:** 21 October 2026.
**Decision:** retain 1 June / 15 June 2024 as the initial visual prototype pair.
All outputs remain local. H1/H2 scientific acceptance and consumer review remain pending.

## Reproduce and inspect

After the [source download](imagery-source.md), run:

```text
python -m pip install -r requirements/requirements-imagery.txt
python scripts/validate_hassan_pairs.py
python -m unittest discover -s tests -v
python scripts/validate_docs.py
```

The validator reads the cached `data/Imagery_Data/bronze/raw/hg-01/manifest.json` and verifies
every original's SHA-256, byte size, PNG format and dimensions. It makes no
network requests, modifies no image bytes and applies no registration transform.
It writes `output/hassan-imagery/review/index.html` and `pair-validation.json`.
Open the HTML locally for all three original images, interactive comparison modes
(synchronized side-by-side zoom/pan, swipe curtain, opacity overlay, exploratory difference),
and F5 image-coordinate annotations.
The [retained diagnostic JSON](pair-validation.json) includes parent asset IDs,
original checksums, input-manifest checksum, validator checksum, environment,
method version, parameters and every patch result.

## Metadata gates

The prototype supports identical requested EPSG:4326 grids only. Different or
missing target, mission, instrument, layer, CRS, axis order, bounds, image size
or inconsistent grid spacing rejects the pair. It also rejects missing/invalid
visualization dates, equal dates, duplicate asset identities or original hashes,
and different known processing levels. Reprojection/resampling is not implicit.

All three real pairs share the requested grid and have different daily labels.
Their requested rectangles overlap completely. Exact capture times, underlying
granule IDs, processing level and product version remain unknown, so passing the
grid gate never sets `science_accepted` to true. Processing compatibility is
explicitly unverified. This is an owner proposal, not a frozen shared contract.

## Method and provisional thresholds

Version: `hg01-gradient-phase-correlation-integer-v1`.
Compute the unweighted mean of decoded RGB code values, then gradient magnitude.
Subtract the mean, apply a separable Hann window and calculate normalized
cross-power phase correlation using NumPy FFTs. The peak estimates integer
translation of the second image relative to the first. Report shifts as
`[dy, dx]`: positive y is downward; positive x is rightward, in output pixels.
Compute normalized edge correlation (NCC) on overlapping pixels, before and
after the proposed shift. No images are shifted or saved as transformed assets.

Evaluate the whole image and six fixed 256 × 256 patches. Patch top-left
coordinates `(x,y)` are `(128,192)`, `(472,192)`, `(816,192)`, `(128,496)`,
`(472,496)` and `(816,496)`. These are coverage samples, not a validated land or
cloud mask. They were fixed before comparing scores and were not selected to
maximize agreement.

A patch is **supported for this diagnostic** only when edge NCC ≥ 0.6,
peak-to-sidelobe ratio ≥ 8, absolute translation ≤ 16 pixels per axis and both
edge standard deviations ≥ 0.5. The sidelobe statistic excludes a square of
radius five pixels around the peak, accounting for FFT wraparound. These are
prototype screening thresholds, not calibrated quality or accuracy standards.
Any patch containing nonopaque or exact-black pixels is excluded. Black pixels
can also create artificial global peaks, so affected global estimates are flagged.
Exact black is a conservative visual heuristic; its cause is not inferred.

## Measured results

| First / second daily label | Global shift [dy, dx] | Global edge NCC | Supported patches | Interpretation |
|---|---|---:|---:|---|
| 2024-06-01 / 2024-06-15 | [0, 0] | 0.6494 | 4 / 6 | Best initial visual candidate; eastern patches remain weak |
| 2024-06-01 / 2024-07-01 | [0, 0] | 0.3660 | 3 / 6 | Weaker detail match; global estimate flagged for black pixels |
| 2024-06-15 / 2024-07-01 | [0, 0] | 0.4187 | 2 / 6 | Weaker detail match; global estimate flagged for black pixels |

For the June pair, all six estimated integer shifts are zero. In the patch order
above, edge NCC is **0.8506, 0.6565, 0.3794, 0.8410, 0.7677, 0.5428**. Supported
patches have zero shift spread, but no independent ground-control error is known.
The two eastern patches fail the NCC threshold and remain available for review.

No image has nonopaque pixels. July has **0.09944% exact opaque-black pixels**,
which must not be reported as cloud fraction or the full area of its visible dark
edge. The two June images have none. Earlier visual inspection also identified
cloud, brightness/glint differences, softer detail and striping. No automated
cloud, haze or striping classifier was run.

## Limits and next use

Zero integer shift means no whole-pixel displacement was detected at this
sampling scale. It does not measure subpixel accuracy, rotation, scale, local
distortion or absolute geolocation. Edge similarity is not a change score, and
high correlation cannot certify scientifically compatible processing.

Use the June pair to prepare source-aware browsing and image-coordinate
annotations. Keep the daily label distinct from capture time, show registration
limits, and retain July as a quality-warning example. Do not interpret RGB
differences as surface change. F4 needs suitable calibrated observations,
quality masks and reviewed reference evidence before scientific evaluation.

The alternate WMTS metadata confirms the service layer and `250m` tile set, not
the missing science provenance. NASA documents [tile assembly and best-available
version selection](https://nasa-gibs.github.io/gibs-api-docs/access-advanced-topics/).
The WMS output grid remains 1/300 degree per pixel; metres per pixel vary spatially.

## Verification

**75 local unit tests passed**, with no skips. New fixtures test F4 photometric difference
baseline metrics and candidate region clustering; F5 annotation schema validation,
coordinate boundaries, polygon vertices, and JSON export/import round-trips;
UI builder template hydration and accessible ARIA attributes; registration translation
recovery under known shifts, gain, and offset; flat/unrelated texture rejection; and
path traversal/tampering detection. Browser verification using headless Edge and Chrome
confirmed clean DOM evaluation, responsive layout, and zero JavaScript console errors.
These synthetic tests verify implementation, not scientific accuracy on NASA imagery.
The actual three-image diagnostic and an offline cached download rerun also passed.
Repository documentation checks passed.

No commits, pushes, pull requests, messages to reviewers or deployments were made.
