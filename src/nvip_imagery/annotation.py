"""NVIP F5 Image Annotation Schema, Validation, and Storage Serialization.

Coordinates are defined in original image pixel coordinates:
- Origin (0, 0) is at the top-left corner.
- Positive x extends rightward [0, image_width].
- Positive y extends downward [0, image_height].
"""

from datetime import datetime, timezone
import json
import math
import re
from typing import Any, Dict, List, Optional, Tuple

VALID_GEOMETRY_TYPES = {"rectangle", "polygon"}
VALID_CATEGORIES = {
    "water_body",
    "agriculture",
    "urban",
    "coastline",
    "cloud_or_haze",
    "diagnostic_patch",
    "sensor_artifact",
    "other",
}
UNSAFE_URI_PREFIXES = ("javascript:", "data:", "vbscript:")


def validate_annotation(
    ann: Dict[str, Any],
    image_width: int = 1200,
    image_height: int = 900,
) -> Tuple[bool, List[str]]:
    """Validate a single annotation dict against the F5 schema and coordinate limits.

    Returns (is_valid, error_messages).
    """
    errors: List[str] = []

    if not isinstance(ann, dict) or ann is None:
        return False, ["Annotation must be a non-null JSON object"]

    # Required string identifiers
    ann_id = ann.get("annotation_id")
    if not isinstance(ann_id, str) or not ann_id.strip():
        errors.append("Missing or invalid 'annotation_id'")

    target_scope = ann.get("target_scope", "image")
    if target_scope not in ("image", "pair"):
        errors.append(f"Invalid 'target_scope': {target_scope}; expected 'image' or 'pair'")

    image_id = ann.get("image_id")
    pair_id = ann.get("pair_id")

    if target_scope == "image":
        if not isinstance(image_id, str) or not image_id.strip():
            errors.append("Image-scoped annotation requires a non-empty 'image_id'")
    elif target_scope == "pair":
        if not isinstance(pair_id, str) or not pair_id.strip():
            errors.append("Pair-scoped annotation requires a non-empty 'pair_id'")

    label = ann.get("label")
    if not isinstance(label, str) or not label.strip():
        errors.append("Missing or empty 'label'")

    # Category validation
    category = ann.get("category", "other")
    if not isinstance(category, str) or category not in VALID_CATEGORIES:
        errors.append(f"Invalid 'category': {category}; expected one of {sorted(VALID_CATEGORIES)}")

    # Author and session
    author_id = ann.get("author_id")
    if not isinstance(author_id, str) or not author_id.strip():
        errors.append("Missing or invalid 'author_id'")

    # Version (strictly integer >= 1; exclude bool since bool is subclass of int)
    version = ann.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        errors.append("'version' must be an integer >= 1 (boolean not allowed)")

    # Timestamps (ISO 8601 with explicit timezone)
    dt_created: Optional[datetime] = None
    dt_updated: Optional[datetime] = None

    for field in ("created_at_utc", "updated_at_utc"):
        val = ann.get(field)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"'{field}' must be a non-empty ISO 8601 string")
        else:
            try:
                # Normalize 'Z' to '+00:00'
                normalized_str = val.replace("Z", "+00:00")
                dt = datetime.fromisoformat(normalized_str)
                if dt.tzinfo is None:
                    errors.append(f"'{field}' must include a timezone offset (e.g. 'Z' or '+00:00')")
                else:
                    if field == "created_at_utc":
                        dt_created = dt
                    else:
                        dt_updated = dt
            except (ValueError, TypeError):
                errors.append(f"'{field}' is not a valid ISO 8601 timestamp: {val}")

    if dt_created and dt_updated and dt_created > dt_updated:
        errors.append(f"Timestamp ordering error: created_at_utc ({dt_created}) cannot be after updated_at_utc ({dt_updated})")

    # Visibility (local prototype constraint)
    visibility = ann.get("visibility", "local")
    if visibility != "local":
        errors.append("Prototype annotations must have visibility='local'")

    # Evidence links (must be safe URLs or paths)
    links = ann.get("evidence_links", [])
    if not isinstance(links, list):
        errors.append("'evidence_links' must be a list of strings")
    else:
        for link in links:
            if not isinstance(link, str):
                errors.append(f"Evidence link must be a string, got {type(link).__name__}")
                break
            clean_link = link.strip().lower()
            if any(clean_link.startswith(p) for p in UNSAFE_URI_PREFIXES):
                errors.append(f"Unsafe evidence link scheme rejected: {link!r}")

    # Geometry validation
    geo_type = ann.get("geometry_type")
    coords = ann.get("coordinates")

    if not isinstance(geo_type, str) or geo_type not in VALID_GEOMETRY_TYPES:
        errors.append(f"Invalid 'geometry_type': {geo_type}; expected one of {sorted(VALID_GEOMETRY_TYPES)}")
    elif geo_type == "rectangle":
        if not (isinstance(coords, (list, tuple)) and len(coords) == 4):
            errors.append("Rectangle coordinates must be [x, y, width, height]")
        else:
            coord_errs = False
            for c_idx, val in enumerate(coords):
                if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
                    errors.append(f"Rectangle coordinate at index {c_idx} must be a finite number, got {val!r}")
                    coord_errs = True
                    break
            if not coord_errs:
                x, y, w, h = float(coords[0]), float(coords[1]), float(coords[2]), float(coords[3])
                if w <= 0 or h <= 0:
                    errors.append(f"Rectangle width and height must be positive, got width={w}, height={h}")
                if x < 0 or y < 0:
                    errors.append(f"Rectangle top-left must be >= 0, got ({x}, {y})")
                if x + w > image_width + 1e-4 or y + h > image_height + 1e-4:
                    errors.append(
                        f"Rectangle exceeds image boundaries ({image_width}x{image_height}): [x={x}, y={y}, w={w}, h={h}]"
                    )
    elif geo_type == "polygon":
        if not (isinstance(coords, (list, tuple)) and len(coords) >= 3):
            errors.append("Polygon must contain at least 3 vertices [[x, y], ...]")
        else:
            poly_errs = False
            parsed_pts = []
            for i, vertex in enumerate(coords):
                if not (isinstance(vertex, (list, tuple)) and len(vertex) == 2):
                    errors.append(f"Polygon vertex {i} must be [x, y]")
                    poly_errs = True
                    break
                if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in vertex):
                    errors.append(f"Polygon vertex {i} coordinates must be finite numbers")
                    poly_errs = True
                    break
                vx, vy = float(vertex[0]), float(vertex[1])
                if not (0 <= vx <= image_width and 0 <= vy <= image_height):
                    errors.append(
                        f"Polygon vertex {i} ({vx}, {vy}) is outside image boundaries ({image_width}x{image_height})"
                    )
                    poly_errs = True
                    break
                parsed_pts.append((vx, vy))

            if not poly_errs and len(parsed_pts) >= 3:
                # Non-degenerate geometry check: points cannot be all identical
                xs = [p[0] for p in parsed_pts]
                ys = [p[1] for p in parsed_pts]
                if (max(xs) - min(xs) < 1e-4) and (max(ys) - min(ys) < 1e-4):
                    errors.append("Polygon is degenerate: all vertices are identical")
                else:
                    # Shoelace formula for polygon area to detect zero-area / collinear vertices
                    n = len(parsed_pts)
                    area = 0.5 * abs(
                        sum(
                            parsed_pts[i][0] * parsed_pts[(i + 1) % n][1]
                            - parsed_pts[(i + 1) % n][0] * parsed_pts[i][1]
                            for i in range(n)
                        )
                    )
                    if area < 1e-4:
                        errors.append("Polygon is degenerate: area is zero or vertices are collinear")

    return len(errors) == 0, errors


def serialize_annotations(annotations: List[Dict[str, Any]]) -> str:
    """Serialize a list of annotations to formatted JSON with metadata envelope."""
    return json.dumps(
        {
            "schema_version": 1,
            "domain": "imagery_annotations",
            "storage_mode": "local_prototype",
            "exported_at_utc": datetime.now(timezone.utc).isoformat(),
            "count": len(annotations),
            "annotations": annotations,
        },
        indent=2,
        ensure_ascii=False,
    )


def deserialize_annotations(
    json_text: str,
    image_width: int = 1200,
    image_height: int = 900,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Parse and strictly validate an exported annotations JSON payload.

    Returns (valid_annotations, errors).
    Never raises an uncaught exception on malformed or null inputs.
    """
    if not isinstance(json_text, str) or not json_text.strip():
        return [], ["Input must be a non-empty JSON string"]

    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        return [], [f"JSON syntax error: {exc}"]

    if isinstance(data, dict):
        s_ver = data.get("schema_version")
        if s_ver is not None and (isinstance(s_ver, bool) or not isinstance(s_ver, int) or s_ver != 1):
            return [], [f"Unsupported schema_version: {s_ver}; expected 1"]
        raw_list = data.get("annotations")
        if raw_list is None or not isinstance(raw_list, list):
            return [], ["'annotations' field must be a list of annotation objects"]
    elif isinstance(data, list):
        raw_list = data
    else:
        return [], ["Root JSON must be a list or object with an 'annotations' field"]

    valid: List[Dict[str, Any]] = []
    errors: List[str] = []
    seen_ids = set()

    for idx, item in enumerate(raw_list):
        if not isinstance(item, dict) or item is None:
            errors.append(f"Annotation #{idx}: item must be a JSON object, got {type(item).__name__}")
            continue

        ann_id = item.get("annotation_id")
        if ann_id is not None and ann_id in seen_ids:
            errors.append(f"Annotation #{idx}: duplicate annotation_id '{ann_id}' in batch")
            continue
        if ann_id is not None:
            seen_ids.add(ann_id)

        ok, item_errors = validate_annotation(item, image_width=image_width, image_height=image_height)
        if ok:
            valid.append(item)
        else:
            display_id = ann_id if ann_id else f"item_{idx}"
            errors.append(f"Annotation #{idx} ({display_id}): " + "; ".join(item_errors))

    # Enforce atomic batch import: if any item fails or duplicate IDs exist, reject the batch
    if errors:
        return [], errors

    return valid, []


def create_sample_annotations(
    primary_image_id: str = "gibs:MODIS_Terra_CorrectedReflectance_TrueColor:nile-delta:2024-06-01",
    pair_id: str = "2024-06-01_2024-06-15",
) -> List[Dict[str, Any]]:
    """Create curated reference annotations on the Nile Delta image to seed the prototype.

    All samples are explicitly marked as prototype reference seeds, not personal observations.
    """
    timestamp = "2026-10-21T21:00:00Z"
    return [
        {
            "annotation_id": "sample-ref-cairo-delta-apex",
            "image_id": primary_image_id,
            "pair_id": pair_id,
            "target_scope": "image",
            "geometry_type": "rectangle",
            "coordinates": [580, 520, 140, 110],
            "label": "[Reference Sample] Cairo & Delta Apex",
            "category": "urban",
            "note": "Prototype reference landmark: convergence of Rosetta and Damietta branches. Not an official scientific observation.",
            "author_id": "prototype-seed",
            "provenance": "seed_example",
            "created_at_utc": timestamp,
            "updated_at_utc": timestamp,
            "version": 1,
            "evidence_links": [
                "pair-validation.json",
            ],
            "visibility": "local",
        },
        {
            "annotation_id": "sample-ref-lake-burullus",
            "image_id": primary_image_id,
            "pair_id": pair_id,
            "target_scope": "image",
            "geometry_type": "polygon",
            "coordinates": [
                [420, 160],
                [560, 165],
                [590, 205],
                [550, 230],
                [430, 215],
                [400, 185],
            ],
            "label": "[Reference Sample] Lake Burullus Lagoon",
            "category": "water_body",
            "note": "Prototype reference landmark: coastal lagoon on Mediterranean margin. Unverified demonstration geometry.",
            "author_id": "prototype-seed",
            "provenance": "seed_example",
            "created_at_utc": timestamp,
            "updated_at_utc": timestamp,
            "version": 1,
            "evidence_links": [
                "pair-validation.json",
            ],
            "visibility": "local",
        },
        {
            "annotation_id": "sample-ref-lake-manzala",
            "image_id": primary_image_id,
            "pair_id": pair_id,
            "target_scope": "image",
            "geometry_type": "rectangle",
            "coordinates": [750, 210, 190, 130],
            "label": "[Reference Sample] Lake Manzala (Eastern Margin)",
            "category": "water_body",
            "note": "Prototype reference landmark: eastern coastal lake adjacent to registration patch 3. Unverified demonstration geometry.",
            "author_id": "prototype-seed",
            "provenance": "seed_example",
            "created_at_utc": timestamp,
            "updated_at_utc": timestamp,
            "version": 1,
            "evidence_links": [
                "pair-validation.json",
            ],
            "visibility": "local",
        },
        {
            "annotation_id": "sample-ref-patch-1",
            "image_id": primary_image_id,
            "pair_id": pair_id,
            "target_scope": "image",
            "geometry_type": "rectangle",
            "coordinates": [128, 192, 256, 256],
            "label": "[Diagnostic Sample] Registration Patch 1",
            "category": "diagnostic_patch",
            "note": "Fixed 256x256 registration diagnostic sample. June 1/15 edge NCC = 0.8506 (strongly supported).",
            "author_id": "prototype-seed",
            "provenance": "seed_example",
            "created_at_utc": timestamp,
            "updated_at_utc": timestamp,
            "version": 1,
            "evidence_links": [
                "pair-validation.json",
            ],
            "visibility": "local",
        },
    ]
