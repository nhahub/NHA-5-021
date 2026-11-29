# HG-02 — Calibrated Surface Reflectance Source Investigation for Scientific Change Detection (F4)

**Status: UNDER REVIEW — Calibrated Science Source Proposal for Scientific Change Detection**  
**Owner / branch:** Hassan Gebril / `hassan-gebril`; Feature F4 (Change Detection), F3 (Comparison), F5 (Annotations)  
**Investigation date:** 21 October 2026. Local analysis and technical specification; no external publication.  
**Related documents:** [HG-01 GIBS Nile Delta Source Investigation](imagery-source.md), [Pair Validation Report](pair-validation.md), [pipeline.md](../../pipeline.md).

---

## 1. Source and Authority

While NASA GIBS browse imagery (`MODIS_Terra_CorrectedReflectance_TrueColor`) successfully enables F3 interactive visualization and F5 spatial annotation prototyping, GIBS RGB browse products are explicitly uncalibrated, 8-bit non-physical representations with variable solar-sensor geometry and no pixel-level cloud/shadow mask. They cannot support scientifically defensible change detection (F4).

To transition from exploratory photometric screening to genuine physical change detection, we investigate official NASA/USGS Level-2 Surface Reflectance products.

### Authoritative Sources Evaluated

1. **Harmonized Landsat Sentinel-2 (HLS) Version 2.0 (HLSL30 and HLSS30)**
   - **Provider:** NASA Land Processes Distributed Active Archive Center (LP DAAC) / Earth Science Data and Information System (ESDIS).
   - **Authoritative URLs:**
     - LP DAAC Overview: `https://lpdaac.usgs.gov/products/hlsl30v002/` and `https://lpdaac.usgs.gov/products/hlss30v002/`
     - NASA Earthdata Cloud STAC API: `https://cmr.earthdata.nasa.gov/stac/LPCLOUD`
   - **Access Terms:** Open and free under the NASA Earth Science Open Data Policy. Requires NASA Earthdata Login credentials (free account) via bearer token or netrc.
   - **Temporal and Spatial Resolution:** 2–3 day revisit cadence globally; 30 m spatial resolution on the Military Grid Reference System (MGRS) UTM grid.

2. **USGS Landsat Collection 2 Level-2 Surface Reflectance (L2SP)**
   - **Provider:** USGS Earth Resources Observation and Science (EROS) Center.
   - **Authoritative URLs:** `https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-reflectance`
   - **Access Terms:** Free and open access under the USGS Landsat Data Policy via USGS M2M API / Machine-to-Machine.

---

## 2. Granule Structure and Product Specifications

### Native Granule Naming Conventions

For the Nile Delta study area (centered around Cairo, Kafr El-Sheikh, and Lake Burullus, overlapping MGRS tile `36RUU` and Landsat WRS-2 Path 177, Row 39):

| Product | Representative Granule ID | Processing Level | Projection / CRS | Spatial Resolution |
|---|---|---|---|---|
| **HLS Landsat-8/9 (HLSL30)** | `HLS.L30.T36RUU.2024153T083412.v2.0` | Level-2 BOA (Bottom of Atmosphere) | UTM Zone 36N (EPSG:32636) | 30 m |
| **HLS Sentinel-2 (HLSS30)** | `HLS.S30.T36RUU.2024167T083601.v2.0` | Level-2 BOA (Bottom of Atmosphere) | UTM Zone 36N (EPSG:32636) | 30 m |
| **Landsat 9 Collection 2 L2** | `LC09_L2SP_177039_20240601_20240603_02_T1` | Level-2 Surface Reflectance | UTM Zone 36N (EPSG:32636) | 30 m |

### Radiometric Calibration & Physical Scaling Formulas

Unlike GIBS 8-bit unscaled RGB code values ($0 \dots 255$), calibrated Level-2 Surface Reflectance provides physical, dimensionless surface reflectance. However, Landsat Collection 2 and HLS employ distinct integer storage conventions and scaling coefficients:

#### 1. Harmonized Landsat Sentinel-2 (HLS v2.0 — HLSL30 & HLSS30)
- **Data Type:** 16-bit signed integer (`int16`).
- **Scaling Formula:**
  $$\rho_{\lambda} = \text{DN} \times 0.0001$$
- **Valid Range:** $0.0000 \dots 1.0000$ (representing 0% to 100% reflectance).
- **No-data Fill Value:** $-9999$.
- **Atmospheric Correction:** Land Surface Reflectance Code (LaSRC) 6S radiative transfer for Landsat; Sen2Cor / LaSRC for Sentinel-2. Nadir BRDF-Adjusted Reflectance (NBAR) normalization is applied.
- **Reference:** [NASA LP DAAC HLS v2.0 User Guide](https://lpdaac.usgs.gov/documents/1698/HLS_User_Guide_V2.pdf).

#### 2. Landsat Collection 2 Level-2 Surface Reflectance (L2SP)
- **Data Type:** 16-bit unsigned integer (`uint16`).
- **Scaling Formula:**
  $$\rho_{\lambda} = \text{DN} \times 0.0000275 - 0.2$$
- **Valid Range:** $0.0000 \dots 1.0000$ (corresponding to raw DN values $7,273 \dots 43,636$).
- **No-data Fill Value:** $0$.
- **Reference:** [USGS How do I use a scale factor for Landsat Level-2 Science Products?](https://www.usgs.gov/faqs/how-do-i-use-a-scale-factor-landsat-level-2-science-products).

---

## 3. Spectral Bands and Quality Mask Architecture

### Calibrated Spectral Bands for Surface Monitoring

| Band Name | Wavelength ($\mu\text{m}$) | Primary Surface Application in Delta Environment |
|---|---|---|
| **Band 2 (Blue)** | 0.45 – 0.51 | Water body turbidity, coastal aerosol discrimination |
| **Band 3 (Green)** | 0.53 – 0.59 | Vegetation vigor, green reflectance peak |
| **Band 4 (Red)** | 0.64 – 0.67 | Chlorophyll absorption, NDVI red channel |
| **Band 5 (NIR)** | 0.85 – 0.88 | Biomass, leaf cellular structure, water body boundary contrast |
| **Band 6 (SWIR-1)**| 1.57 – 1.65 | Soil moisture, crop residue, water/land boundary definition |
| **Band 7 (SWIR-2)**| 2.11 – 2.29 | Geological features, burn scars, clay moisture |

### Quality Assessment Bitmasks: HLS Fmask vs. Landsat QA_PIXEL

Because HLS and Landsat Collection 2 utilize different bit encodings and mask architectures, they require separate decoding logic:

#### HLS v2.0 Fmask Bit Architecture (8-bit uint8)

| Bit Position | Value | Condition / Interpretation in NVIP Pipeline |
|---|---|---|
| **Bit 0** | 1 | High-confidence Cirrus |
| **Bit 1** | 1 | Cloud present (exclude pixel from change evaluation) |
| **Bit 2** | 1 | Adjacent to Cloud or Shadow (guard buffer; exclude pixel) |
| **Bit 3** | 1 | Cloud Shadow (exclude pixel; shadows mimic water/darkening) |
| **Bit 4** | 1 | Snow / Ice |
| **Bit 5** | 1 | Surface Water |
| **Bits 6–7** | 00–11 | Aerosol Quality (00: Climatology, 01: Low, 10: Moderate, 11: High opacity) |

*Clear pixel mask rule for HLS:* Mutually valid pixels must satisfy `(Fmask & 0x0F) == 0` (no cirrus, cloud, cloud-adjacent buffer, or cloud shadow) and `(Fmask >> 6) < 3` (no high aerosol opacity).

#### Landsat Collection 2 QA_PIXEL Bit Architecture (16-bit uint16)

| Bit Position | Value | Condition / Interpretation in NVIP Pipeline |
|---|---|---|
| **Bit 0** | 1 | Fill / missing pixel |
| **Bit 1** | 1 | Dilated Cloud buffer (exclude pixel) |
| **Bit 2** | 1 | High-confidence Cirrus (exclude pixel) |
| **Bit 3** | 1 | Cloud present (exclude pixel) |
| **Bit 4** | 1 | Cloud Shadow present (exclude pixel) |
| **Bit 5** | 1 | Snow |
| **Bit 6** | 1 | Clear (clear ground or water, no cloud or cloud shadow) |
| **Bit 7** | 1 | Water |
| **Bits 8–9** | 00–11 | Cloud Confidence (00: None, 01: Low, 10: Medium, 11: High) |
| **Bits 10–11**| 00–11 | Cloud Shadow Confidence (00: None, 01: Low, 10: Medium, 11: High) |
| **Bits 12–13**| 00–11 | Snow / Ice Confidence (00: None, 01: Low, 10: Medium, 11: High) |
| **Bits 14–15**| 00–11 | Cirrus Confidence (00: None, 01: Low, 10: Medium, 11: High) |

*Clear pixel mask rule for Landsat:* Mutually valid pixels must satisfy `(QA_PIXEL & 0x1F) == 0` (no fill, dilated cloud, cirrus, cloud, or shadow) and `(QA_PIXEL & 0x40) != 0` (Bit 6 Clear is asserted).

*Reference:* [USGS Landsat Collection 2 Quality Assessment Bands](https://www.usgs.gov/landsat-missions/landsat-collection-2-quality-assessment-bands).

---

## 4. Scientific Criteria: Distinguishing True Physical Change from Visual Browse Variation

The prototype exploratory difference baseline (`hg01-photometric-difference-baseline-v1`) computes raw code-value differences $|\Delta RGB|$. When evaluated against scientific standards, our analysis reveals five essential criteria required to separate real land/water change from false positives:

```mermaid
flowchart TD
    RAW[Raw Image Pair] --> AC[1. Atmospheric Radiative Transfer / BOA Correction]
    AC --> BRDF[2. Bidirectional Reflectance Distribution Function Normalization]
    BRDF --> QA[3. Fmask Cloud and Shadow Exclusion]
    QA --> SPEC[4. Multi-Spectral Index Computation: NDVI, NDWI, MNDWI]
    SPEC --> STAT[5. Statistical Significance Thresholding: Z-score > 3.0]
    STAT --> SCI[Certified Physical Surface Change Candidate]
    STAT -.-> FALSE[False Positive Filtered Out: Sunglint, Aerosol, Solar Zenith]
```

### 1. Atmospheric Normalization (BOA vs. TOA)
- **Problem in Browse:** Variation in atmospheric column water vapor and dust aerosol over the Nile Delta between June 1 and July 1 causes diffuse offsets of $\pm 20 \dots 40$ code values across the entire scene.
- **Scientific Requirement:** Bottom-of-Atmosphere (BOA) surface reflectance corrected using contemporaneous atmospheric profiles (e.g., MODIS/VIIRS atmospheric products via LaSRC).

### 2. Illumination and Sun-Sensor Geometry (BRDF Normalization)
- **Problem in Browse:** MODIS wide-swath scanning ($\pm 55^\circ$ view zenith) introduces strong bidirectional reflectance distribution function (BRDF) variation. Sunglint over the Mediterranean and Lake Burullus causes apparent brightness shifts exceeding $\Delta > 150$, falsely indicating change in open water.
- **Scientific Requirement:** HLS applies a standardized Nadir BRDF-Adjusted Reflectance (NBAR) normalization to a fixed sun angle (mean local solar zenith) and nadir view, eliminating view-angle sunglint artifacts.

### 3. Pixel-Level Cloud and Shadow Masking
- **Problem in Browse:** The July 1 MODIS image contains sub-pixel cirrus and edge cloud formations. Photometric difference flags cloud boundaries as "change regions" with high mean delta ($\Delta \approx 45$).
- **Scientific Requirement:** Product-specific quality mask decoding: pixels flagged as cloud, cirrus, cloud-adjacent buffer, or cloud shadow in `QA_PIXEL` (Landsat) or `Fmask` (HLS) are masked out *prior* to comparison. Change is evaluated only on mutually cloud-free and unshadowed pixels according to each product's bitmask specification (not a blanket $QA = 0$).

### 4. Normalized Difference Spectral Indices (NDVI / NDWI)
- **Problem in Browse:** Single-band or RGB code-value difference cannot distinguish between soil moisture changes, crop phenology, and soil drying.
- **Scientific Requirement:** Compute normalized spectral indices that cancel illumination drift:
  - **Normalized Difference Vegetation Index (NDVI):**
    $$\text{NDVI} = \frac{\rho_{\text{NIR}} - \rho_{\text{Red}}}{\rho_{\text{NIR}} + \rho_{\text{Red}}}$$
    True agricultural change (e.g. crop harvesting) is defined by $|\Delta\text{NDVI}| > 0.25$ on validated agricultural pixels.
  - **Modified Normalized Difference Water Index (MNDWI):**
    $$\text{MNDWI} = \frac{\rho_{\text{Green}} - \rho_{\text{SWIR-1}}}{\rho_{\text{Green}} + \rho_{\text{SWIR-1}}}$$
    Distinguishes actual shoreline erosion or wetland flooding from surface sunglint.

### 5. Phenological and Seasonal Context
- **Problem in Browse:** Comparing June 1 to June 15 reflects normal summer crop maturation (wheat harvest and cotton/rice planting in the Nile Delta), not permanent land-use conversion.
- **Scientific Requirement:** Change detection algorithms must cross-reference crop calendars. Transient phenological cycles must be classified as *seasonal vegetation dynamics* rather than *land degradation or urban expansion*.

---

## 5. Proposed Integration Architecture for NVIP (F4 Evolution)

1. **Phase A (Current Completed MVP):** Retain GIBS browse imagery for fast, zero-credential interactive F3 comparison and F5 manual annotation. Disclaim difference baseline as exploratory screening (`exploratory_screening_only`).
2. **Phase B (Calibrated Extension):** Ingest Cloud-Optimized GeoTIFFs (COG) from NASA HLS v2.0 (`T36RUU`) via STAC catalog queries. Store bands Red, Green, Blue, NIR, SWIR-1, and Fmask in Bronze/Silver storage.
3. **Phase C (Science ML Model):** Train change detection models (e.g. Siamese UNet or Change Vector Analysis) exclusively on calibrated BOA reflectance bands with Fmask filtering, evaluating against ground-truth labels.

---

## 6. Document Decision & Next Steps

- **Proposed Status:** APPROVED as Technical Specification for Scientific F4 Evolution.
- **Immediate Action:** Keep exploratory difference baseline labeled with strict guardrails in UI and documentation. In corporate and review documentation, clearly cite this document as the scientific bridge between prototype browse imagery and production remote sensing analysis.
