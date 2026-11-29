"""NVIP Consumer Adapter for Multi-Owner Interfaces (F5 <-> Shahd Workspace).

Implements real bidirectional conversion between NVIP Imagery Annotations
and Shahd's Workspace Item consumer schema (pipeline.md Section 5.2).
"""

from datetime import datetime, timezone
from typing import Any, Dict, Optional


def to_workspace_item(
    annotation: Dict[str, Any],
    imported_at_utc: Optional[str] = None,
) -> Dict[str, Any]:
    """Convert an NVIP annotation into Shahd's Workspace Item schema.

    Preserves image ID, author, geometry, category, notes, and evidence links.
    """
    if not isinstance(annotation, dict):
        raise TypeError(f"Expected annotation dict, got {type(annotation).__name__}")
    if "annotation_id" not in annotation:
        raise ValueError("Annotation missing required 'annotation_id'")

    now_iso = imported_at_utc or datetime.now(timezone.utc).isoformat()
    return {
        "item_id": annotation["annotation_id"],
        "item_type": "imagery_annotation",
        "source_domain": "imagery",
        "source_asset_id": annotation.get("image_id"),
        "title": annotation.get("label", "Untitled Annotation"),
        "owner_id": annotation.get("author_id", "guest"),
        "version": annotation.get("version", 1),
        "content_payload": {
            "geometry_type": annotation.get("geometry_type"),
            "coordinates": annotation.get("coordinates"),
            "category": annotation.get("category", "other"),
            "note": annotation.get("note", ""),
            "target_scope": annotation.get("target_scope", "image"),
            "pair_id": annotation.get("pair_id"),
            "visibility": annotation.get("visibility", "local"),
        },
        "evidence_links": list(annotation.get("evidence_links", [])),
        "imported_at_utc": now_iso,
    }


def from_workspace_item(item: Dict[str, Any]) -> Dict[str, Any]:
    """Reconstruct an NVIP annotation from Shahd's Workspace Item schema."""
    if not isinstance(item, dict):
        raise TypeError(f"Expected workspace item dict, got {type(item).__name__}")
    if item.get("item_type") != "imagery_annotation":
        raise ValueError(f"Unsupported workspace item_type: '{item.get('item_type')}'")

    payload = item.get("content_payload", {})
    return {
        "annotation_id": item["item_id"],
        "image_id": item.get("source_asset_id"),
        "pair_id": payload.get("pair_id"),
        "target_scope": payload.get("target_scope", "image"),
        "geometry_type": payload.get("geometry_type"),
        "coordinates": payload.get("coordinates"),
        "label": item.get("title", ""),
        "category": payload.get("category", "other"),
        "note": payload.get("note", ""),
        "author_id": item.get("owner_id", "guest"),
        "created_at_utc": item.get("imported_at_utc", datetime.now(timezone.utc).isoformat()),
        "updated_at_utc": item.get("imported_at_utc", datetime.now(timezone.utc).isoformat()),
        "version": item.get("version", 1),
        "evidence_links": list(item.get("evidence_links", [])),
        "visibility": payload.get("visibility", "local"),
    }
