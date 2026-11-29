"""NVIP F4 Exploratory Photometric Difference Baseline.

Provides a reproducible, versioned computer-vision difference screening baseline
for validated image pairs (method: hg01-photometric-difference-baseline-v1).

IMPORTANT SCIENTIFIC GUARDRAIL:
Visual differences between single-date browse visualizations do NOT constitute
scientifically validated physical ground changes or a trained AI change model.
Variations include solar illumination angle, atmospheric moisture, sunglint over
water, sensor scan geometry, and seasonal vegetation phenology.
"""

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from PIL import Image

METHOD_DIFF = "hg01-photometric-difference-baseline-v1"
DIFF_PARAMETERS = {
    "absolute_difference_threshold": 64.0,  # 8-bit scale [0..255] (~90th percentile on sample pair)
    "minimum_region_area_pixels": 500,
    "maximum_regions": 8,
    "grid_step_pixels": 16,
}

DIFF_LIMITATIONS = [
    "Exploratory photometric comparison only; no physical surface change is certified.",
    "Uncalibrated RGB code values include illumination, atmospheric aerosol, and water sunglint.",
    "No ground-truth change labels or cloud/shadow masks were used for training or evaluation.",
    "Candidate regions are screening proposals to guide visual inspection, not AI predictions.",
]


def compute_difference_map(gray_a: np.ndarray, gray_b: np.ndarray) -> np.ndarray:
    """Compute per-pixel absolute difference between two 2D float arrays."""
    if not (isinstance(gray_a, np.ndarray) and isinstance(gray_b, np.ndarray)):
        raise TypeError(f"Inputs must be numpy ndarrays, got {type(gray_a).__name__} and {type(gray_b).__name__}")
    if gray_a.ndim != 2 or gray_b.ndim != 2:
        raise ValueError(f"Arrays must be 2D, got {gray_a.ndim}D and {gray_b.ndim}D")
    if gray_a.shape != gray_b.shape:
        raise ValueError(f"Arrays must have identical shapes, got {gray_a.shape} vs {gray_b.shape}")
    if not (np.all(np.isfinite(gray_a)) and np.all(np.isfinite(gray_b))):
        raise ValueError("Input arrays must contain only finite numbers (no NaN or Inf)")
    return np.abs(gray_a.astype(np.float64) - gray_b.astype(np.float64))


def extract_candidate_regions(
    diff_map: np.ndarray,
    threshold: float = DIFF_PARAMETERS["absolute_difference_threshold"],
    min_area: int = DIFF_PARAMETERS["minimum_region_area_pixels"],
    max_regions: int = DIFF_PARAMETERS["maximum_regions"],
    grid_step: int = DIFF_PARAMETERS["grid_step_pixels"],
) -> List[Dict[str, Any]]:
    """Identify bounding boxes of localized high-variance regions via grid-block clustering.

    Pure NumPy implementation without external CV libraries.
    Properly clusters edge blocks to ensure border pixels are not omitted.
    """
    height, width = diff_map.shape
    binary_mask = diff_map >= threshold

    # Sample grid blocks to cluster active change zones, including partial edge blocks
    rows = (height + grid_step - 1) // grid_step
    cols = (width + grid_step - 1) // grid_step

    # Downsample mask by max-pooling grid blocks
    block_max = np.zeros((rows, cols), dtype=bool)
    block_means = np.zeros((rows, cols), dtype=np.float64)

    for r in range(rows):
        r_start = r * grid_step
        r_end = min((r + 1) * grid_step, height)
        for c in range(cols):
            c_start = c * grid_step
            c_end = min((c + 1) * grid_step, width)
            sub = binary_mask[r_start:r_end, c_start:c_end]
            if np.any(sub):
                block_max[r, c] = True
                block_means[r, c] = float(np.mean(diff_map[r_start:r_end, c_start:c_end]))

    # Label connected components on block grid using simple flood-fill
    visited = np.zeros_like(block_max, dtype=bool)
    components = []

    for r in range(rows):
        for c in range(cols):
            if block_max[r, c] and not visited[r, c]:
                # BFS to collect connected blocks
                queue = [(r, c)]
                visited[r, c] = True
                cluster_blocks = []

                while queue:
                    cr, cc = queue.pop(0)
                    cluster_blocks.append((cr, cc))
                    for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < rows and 0 <= nc < cols:
                            if block_max[nr, nc] and not visited[nr, nc]:
                                visited[nr, nc] = True
                                queue.append((nr, nc))

                if cluster_blocks:
                    min_r = min(b[0] for b in cluster_blocks)
                    max_r = max(b[0] for b in cluster_blocks)
                    min_c = min(b[1] for b in cluster_blocks)
                    max_c = max(b[1] for b in cluster_blocks)

                    # Pixel bounds clamped to image boundary
                    bx = min_c * grid_step
                    by = min_r * grid_step
                    bw = min((max_c + 1) * grid_step, width) - bx
                    bh = min((max_r + 1) * grid_step, height) - by

                    # Pixel area of active pixels inside the bounding box
                    active_pixels = int(np.sum(binary_mask[by : by + bh, bx : bx + bw]))
                    if active_pixels >= min_area:
                        sub_diff = diff_map[by : by + bh, bx : bx + bw]
                        components.append({
                            "rectangle_xywh": [int(bx), int(by), int(bw), int(bh)],
                            "active_pixel_count": active_pixels,
                            "box_area_pixels": int(bw * bh),
                            "mean_absolute_difference": float(np.mean(sub_diff)),
                            "peak_absolute_difference": float(np.max(sub_diff)),
                        })

    # Sort descending by active pixel count and take top max_regions
    components.sort(key=lambda x: x["active_pixel_count"], reverse=True)
    selected = components[:max_regions]

    # Assign candidate identification
    for idx, reg in enumerate(selected):
        reg["candidate_id"] = f"diff-cand-{idx + 1}"
        reg["tentative_category"] = "unclassified_difference"
        reg["screening_note"] = (
            "High photometric difference screening candidate. Physical cause unverified "
            "(requires calibrated surface reflectance and ground truth)."
        )

    return selected


def evaluate_pair_difference(
    gray_a: np.ndarray,
    gray_b: np.ndarray,
    parameters: Dict[str, Any] = DIFF_PARAMETERS,
    valid_mask: Optional[np.ndarray] = None,
) -> Optional[Dict[str, Any]]:
    """Run exploratory difference evaluation between two registered grayscale arrays."""
    diff = compute_difference_map(gray_a, gray_b)
    threshold = parameters.get("absolute_difference_threshold", DIFF_PARAMETERS["absolute_difference_threshold"])
    min_area = parameters.get("minimum_region_area_pixels", DIFF_PARAMETERS["minimum_region_area_pixels"])
    max_regions = parameters.get("maximum_regions", DIFF_PARAMETERS["maximum_regions"])
    grid_step = parameters.get("grid_step_pixels", DIFF_PARAMETERS.get("grid_step_pixels", 16))

    if valid_mask is not None:
        if valid_mask.shape != diff.shape:
            raise ValueError(f"valid_mask shape {valid_mask.shape} does not match diff shape {diff.shape}")
        if not np.any(valid_mask):
            return None
        eval_diff = diff[valid_mask]
        total_pixels = int(np.sum(valid_mask))
        exceeding_pixels = int(np.sum((diff >= threshold) & valid_mask))
        diff_for_regions = np.where(valid_mask, diff, 0.0)
    else:
        eval_diff = diff
        total_pixels = int(diff.size)
        exceeding_pixels = int(np.sum(diff >= threshold))
        diff_for_regions = diff

    candidates = extract_candidate_regions(
        diff_for_regions,
        threshold=threshold,
        min_area=min_area,
        max_regions=max_regions,
        grid_step=grid_step,
    )

    return {
        "method": METHOD_DIFF,
        "parameters": dict(parameters),
        "metrics": {
            "mean_absolute_difference": float(np.mean(eval_diff)),
            "stddev_absolute_difference": float(np.std(eval_diff)),
            "max_absolute_difference": float(np.max(eval_diff)),
            "fraction_exceeding_threshold": float(exceeding_pixels / total_pixels) if total_pixels > 0 else 0.0,
            "pixels_exceeding_threshold": exceeding_pixels,
            "total_pixels": total_pixels,
        },
        "candidate_regions": candidates,
        "candidate_region_count": len(candidates),
        "limitations": DIFF_LIMITATIONS,
        "scientific_validity": "exploratory_screening_only",
    }


def save_difference_artifacts(
    diff_result: Dict[str, Any],
    diff_map: np.ndarray,
    valid_mask: Optional[np.ndarray],
    output_dir: Path,
    pair_id: str,
) -> Dict[str, Any]:
    """Save persistent score maps, exclusion masks, and analysis metadata.

    Guarantees stable analysis identity, input hashes, and effective parameters.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    clean_pair_id = pair_id.replace("/", "_").replace(":", "_")
    analysis_id = f"diff-{clean_pair_id}-v1"

    # 1. Save 8-bit difference score map PNG
    score_map_u8 = np.clip(diff_map, 0, 255).astype(np.uint8)
    score_img = Image.fromarray(score_map_u8, mode="L")
    score_filename = f"score_map_{clean_pair_id}.png"
    score_path = output_dir / score_filename
    score_img.save(score_path, format="PNG")
    score_sha256 = hashlib.sha256(score_path.read_bytes()).hexdigest()

    # 2. Save valid/exclusion mask PNG
    mask_u8 = (valid_mask.astype(np.uint8) * 255) if valid_mask is not None else np.full(diff_map.shape, 255, dtype=np.uint8)
    mask_img = Image.fromarray(mask_u8, mode="L")
    mask_filename = f"valid_mask_{clean_pair_id}.png"
    mask_path = output_dir / mask_filename
    mask_img.save(mask_path, format="PNG")
    mask_sha256 = hashlib.sha256(mask_path.read_bytes()).hexdigest()

    # 3. Save analysis metadata JSON
    analysis_record = {
        "analysis_id": analysis_id,
        "pair_id": pair_id,
        "method": METHOD_DIFF,
        "method_version": "v1.0.0",
        "parameters": diff_result.get("parameters", {}),
        "metrics": diff_result.get("metrics", {}),
        "candidate_regions": diff_result.get("candidate_regions", []),
        "candidate_region_count": diff_result.get("candidate_region_count", 0),
        "score_map": {
            "filename": score_filename,
            "relative_path": f"analysis/{score_filename}",
            "sha256": score_sha256,
            "encoding": "uint8_grayscale",
            "range": [0, 255],
        },
        "exclusion_mask": {
            "filename": mask_filename,
            "relative_path": f"analysis/{mask_filename}",
            "sha256": mask_sha256,
            "encoding": "binary_mask_255_valid_0_excluded",
        },
        "limitations": diff_result.get("limitations", DIFF_LIMITATIONS),
        "scientific_validity": "exploratory_screening_only",
    }
    analysis_json_filename = f"analysis_{clean_pair_id}.json"
    analysis_json_path = output_dir / analysis_json_filename
    analysis_json_path.write_text(json.dumps(analysis_record, indent=2) + "\n", encoding="utf-8")
    analysis_sha256 = hashlib.sha256(analysis_json_path.read_bytes()).hexdigest()

    return {
        "analysis_id": analysis_id,
        "score_map_path": f"analysis/{score_filename}",
        "score_map_sha256": score_sha256,
        "valid_mask_path": f"analysis/{mask_filename}",
        "valid_mask_sha256": mask_sha256,
        "analysis_record_path": f"analysis/{analysis_json_filename}",
        "analysis_sha256": analysis_sha256,
    }
