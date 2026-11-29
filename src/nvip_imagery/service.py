"""NVIP Imagery Service & REST API Dispatcher (F3, F4, F5).

Implements the contract endpoints defined in pipeline.md Section 5.3:
- GET  /api/v1/images
- POST /api/v1/images/compare
- GET  /api/v1/annotations
- POST /api/v1/annotations
- PUT  /api/v1/annotations/{annotation_id}
- DELETE /api/v1/annotations/{annotation_id}

Provides zero-dependency callable API routing and payload serialization.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from nvip_imagery.annotation import validate_annotation
from nvip_imagery.persistence import (
    AnnotationNotFoundError,
    DurableAnnotationStore,
    PermissionDeniedError,
    ROLE_PERMISSIONS,
    USER_ROLES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


DEFAULT_DB_PATH = REPO_ROOT / "data" / "Imagery_Data" / "local" / "annotations.db"


class ImageryService:
    """Service controller handling imagery queries, comparison diagnostics, and annotations."""

    def __init__(
        self,
        manifest_path: Optional[Path] = None,
        report_path: Optional[Path] = None,
        store: Optional[DurableAnnotationStore] = None,
        db_path: Optional[str] = None,
    ):
        self.manifest_path = manifest_path or (REPO_ROOT / "docs" / "research" / "hassan-gebril" / "imagery-manifest.json")
        self.report_path = report_path or (REPO_ROOT / "docs" / "research" / "hassan-gebril" / "pair-validation.json")
        if store is not None:
            self.store = store
        elif db_path is not None:
            self.store = DurableAnnotationStore(db_path)
        else:
            DEFAULT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
            self.store = DurableAnnotationStore(str(DEFAULT_DB_PATH))
        self._load_data()

    def _load_data(self) -> None:
        self.manifest: Dict[str, Any] = {"records": []}
        if self.manifest_path.exists():
            with open(self.manifest_path, "r", encoding="utf-8") as f:
                self.manifest = json.load(f)

        self.report: Dict[str, Any] = {"pairs": []}
        if self.report_path.exists():
            with open(self.report_path, "r", encoding="utf-8") as f:
                self.report = json.load(f)

    def handle_request(
        self,
        method: str,
        path: str,
        query_string: str = "",
        body_json: Optional[str] = None,
        actor_id: str = "guest",
    ) -> Tuple[int, Dict[str, Any]]:
        """Dispatch HTTP request to appropriate handler.

        Returns (status_code, response_dict).
        """
        method = method.upper()
        clean_path = path.rstrip("/")
        params = parse_qs(query_string)

        payload: Optional[Dict[str, Any]] = None
        if body_json and body_json.strip():
            try:
                payload = json.loads(body_json)
            except json.JSONDecodeError as exc:
                return 400, {"error": "Invalid JSON body", "detail": str(exc)}

        # Route matching
        if method == "GET" and clean_path == "/api/v1/auth/session":
            role = USER_ROLES.get(actor_id, "viewer")
            perms = sorted(list(ROLE_PERMISSIONS.get(role, set())))
            return 200, {
                "actor_id": actor_id,
                "role": role,
                "permissions": perms,
                "authenticated": actor_id != "guest",
            }

        if method == "GET" and clean_path == "/api/v1/images":
            return self._handle_get_images(params)

        if method == "POST" and clean_path == "/api/v1/images/compare":
            return self._handle_post_compare(payload)

        if method == "GET" and clean_path == "/api/v1/annotations":
            return self._handle_get_annotations(params, actor_id=actor_id)

        if method == "POST" and clean_path == "/api/v1/annotations":
            return self._handle_post_annotation(payload, actor_id=actor_id)

        if method == "POST" and clean_path == "/api/v1/annotations/batch":
            return self._handle_post_batch(payload, actor_id=actor_id)

        if clean_path.startswith("/api/v1/annotations/"):
            parts = clean_path.split("/")
            if len(parts) == 6 and parts[5] == "history":
                ann_id = parts[4]
                if method == "GET":
                    return self._handle_get_history(ann_id, actor_id=actor_id)
                return 405, {"error": "Only GET allowed on annotation history"}
            elif len(parts) == 6 and parts[5] == "comments":
                ann_id = parts[4]
                if method == "GET":
                    return self._handle_get_comments(ann_id, actor_id=actor_id)
                elif method == "POST":
                    return self._handle_post_comment(ann_id, payload, actor_id=actor_id)
                return 405, {"error": "Only GET and POST allowed on annotation comments"}
            elif len(parts) == 5:
                ann_id = parts[4]
                if method == "GET":
                    return self._handle_get_single_annotation(ann_id, actor_id=actor_id)
                elif method == "PUT":
                    return self._handle_put_annotation(ann_id, payload, actor_id=actor_id)
                elif method == "DELETE":
                    return self._handle_delete_annotation(ann_id, params, actor_id=actor_id)
                else:
                    return 405, {"error": f"Method {method} not allowed on annotation item"}

        return 404, {"error": f"Endpoint not found: {method} {clean_path}"}

    def _handle_get_images(self, params: Dict[str, List[str]]) -> Tuple[int, Dict[str, Any]]:
        records = self.manifest.get("records", [])
        location = params.get("location", [None])[0]
        start_date = params.get("start", [None])[0]
        end_date = params.get("end", [None])[0]
        mission = params.get("mission", [None])[0]
        search = params.get("search", [None])[0] or params.get("q", [None])[0]

        filtered = []
        for r in records:
            if mission and r.get("mission", "").lower() != mission.lower():
                continue
            if location:
                loc_clean = location.strip().lower()
                target = r.get("target_id", "").lower()
                filename = r.get("local_filename", "").lower()
                asset = r.get("asset_id", "").lower()
                if (loc_clean not in target) and (loc_clean not in filename) and (loc_clean not in asset):
                    continue
            vis_date = r.get("visualization_date")
            if vis_date:
                if start_date and vis_date < start_date:
                    continue
                if end_date and vis_date > end_date:
                    continue
            if search:
                s_clean = search.strip().lower()
                asset = r.get("asset_id", "").lower()
                miss = r.get("mission", "").lower()
                targ = r.get("target_id", "").lower()
                src_id = r.get("source_id", "").lower()
                date_str = str(vis_date or "").lower()
                if (
                    s_clean not in asset
                    and s_clean not in miss
                    and s_clean not in targ
                    and s_clean not in src_id
                    and s_clean not in date_str
                ):
                    continue
            filtered.append(r)

        return 200, {
            "domain": "imagery",
            "source_ids": ["gibs:MODIS_Terra_CorrectedReflectance_TrueColor"],
            "dataset_version": self.manifest.get("dataset_version", "unknown"),
            "computed_at": datetime.now(timezone.utc).isoformat(),
            "processing_version": "v1.0.0",
            "limitations": [
                "NASA GIBS browse visualizations only; observation time is unmeasured (null).",
                "Uncalibrated RGB code values; not certified for physical surface reflectance.",
            ],
            "count": len(filtered),
            "images": filtered,
        }

    def _handle_post_compare(self, payload: Optional[Dict[str, Any]]) -> Tuple[int, Dict[str, Any]]:
        if not payload or not isinstance(payload, dict):
            return 400, {"error": "Missing JSON request body"}

        image_a_id = payload.get("image_a_id")
        image_b_id = payload.get("image_b_id")

        if not image_a_id or not image_b_id:
            return 400, {"error": "Request requires both 'image_a_id' and 'image_b_id'"}

        # Search matching pair in validation report
        pairs = self.report.get("pairs", [])
        matched_pair = None
        for p in pairs:
            if (p.get("image_a_id") == image_a_id and p.get("image_b_id") == image_b_id) or (
                p.get("image_a_id") == image_b_id and p.get("image_b_id") == image_a_id
            ):
                matched_pair = p
                break

        if not matched_pair:
            return 404, {
                "error": "Comparison pair not found in verified registry",
                "image_a_id": image_a_id,
                "image_b_id": image_b_id,
            }

        return 200, {
            "image_a_id": matched_pair["image_a_id"],
            "image_b_id": matched_pair["image_b_id"],
            "dates": matched_pair.get("dates", []),
            "requested_grid_compatible": matched_pair.get("requested_grid_compatible", False),
            "status": matched_pair.get("status", "unknown"),
            "science_accepted": matched_pair.get("science_accepted", False),
            "global_diagnostic": matched_pair.get("global_diagnostic", {}),
            "exploratory_difference_baseline": matched_pair.get("exploratory_difference_baseline"),
            "computed_at": self.report.get("computed_at_utc"),
            "processing_version": self.report.get("method"),
            "limitations": [
                "Integer shift estimate from phase correlation; subpixel and rotation unverified.",
                "Exploratory photometric difference only; no physical ground change certified.",
            ],
        }

    def _handle_get_annotations(
        self, params: Dict[str, List[str]], actor_id: str
    ) -> Tuple[int, Dict[str, Any]]:
        try:
            image_id = params.get("image_id", [None])[0]
            pair_id = params.get("pair_id", [None])[0]
            items = self.store.list(image_id=image_id, pair_id=pair_id, actor_id=actor_id)
            return 200, {
                "domain": "imagery_annotations",
                "count": len(items),
                "annotations": items,
            }
        except PermissionDeniedError as exc:
            return 403, {"error": "Permission denied", "detail": str(exc)}

    def _handle_get_single_annotation(self, ann_id: str, actor_id: str) -> Tuple[int, Dict[str, Any]]:
        try:
            item = self.store.get(ann_id, actor_id=actor_id)
            if not item:
                return 404, {"error": f"Annotation '{ann_id}' not found"}
            return 200, item
        except PermissionDeniedError as exc:
            return 403, {"error": "Permission denied", "detail": str(exc)}

    def _handle_post_annotation(
        self, payload: Optional[Dict[str, Any]], actor_id: str
    ) -> Tuple[int, Dict[str, Any]]:
        # Check permission first
        try:
            self.store.check_permission(actor_id, "create")
        except PermissionDeniedError as exc:
            return 403, {"error": "Permission denied", "detail": str(exc)}

        if not payload or not isinstance(payload, dict):
            return 400, {"error": "Missing JSON annotation payload"}

        # Validate image/pair scope registration
        target_scope = payload.get("target_scope", "image")
        registered_images = {r.get("asset_id") for r in self.manifest.get("records", [])}
        registered_pairs = set()
        for p in self.report.get("pairs", []):
            dates = p.get("dates", [])
            if len(dates) == 2:
                registered_pairs.add(f"{dates[0]}_{dates[1]}")
            if p.get("pair_id"):
                registered_pairs.add(p.get("pair_id"))
            registered_pairs.add((p.get("image_a_id"), p.get("image_b_id")))
            registered_pairs.add((p.get("image_b_id"), p.get("image_a_id")))

        if target_scope == "image":
            img_id = payload.get("image_id")
            if not img_id or img_id not in registered_images:
                return 400, {"error": f"Image ID '{img_id}' is not registered in service manifest"}
        elif target_scope == "pair":
            p_id = payload.get("pair_id")
            if not p_id or p_id not in registered_pairs:
                return 400, {"error": f"Pair ID '{p_id}' is not registered in service report"}

        # Bind author identity to authenticated session actor
        author_id = payload.get("author_id")
        if (
            author_id
            and author_id != actor_id
            and actor_id not in ("prototype-seed", "admin")
            and payload.get("provenance") != "seed_example"
            and author_id != "prototype-seed"
        ):
            return 400, {"error": f"Author ID '{author_id}' does not match authenticated actor '{actor_id}'"}
        if not author_id:
            payload["author_id"] = actor_id

        try:
            created = self.store.create(payload, actor_id=actor_id)
            return 201, created
        except PermissionDeniedError as exc:
            return 403, {"error": "Permission denied", "detail": str(exc)}
        except ValueError as exc:
            return 422, {"error": "Validation error", "detail": str(exc)}

    def _handle_put_annotation(
        self, ann_id: str, payload: Optional[Dict[str, Any]], actor_id: str
    ) -> Tuple[int, Dict[str, Any]]:
        # Check permission first
        try:
            self.store.check_permission(actor_id, "update")
        except PermissionDeniedError as exc:
            return 403, {"error": "Permission denied", "detail": str(exc)}

        if not payload or not isinstance(payload, dict):
            return 400, {"error": "Missing JSON update payload"}

        # Validate image/pair scope registration if updating targets
        registered_images = {r.get("asset_id") for r in self.manifest.get("records", [])}
        registered_pairs = set()
        for p in self.report.get("pairs", []):
            dates = p.get("dates", [])
            if len(dates) == 2:
                registered_pairs.add(f"{dates[0]}_{dates[1]}")
            if p.get("pair_id"):
                registered_pairs.add(p.get("pair_id"))
            registered_pairs.add((p.get("image_a_id"), p.get("image_b_id")))
            registered_pairs.add((p.get("image_b_id"), p.get("image_a_id")))

        if "image_id" in payload:
            img_id = payload.get("image_id")
            if not img_id or img_id not in registered_images:
                return 400, {"error": f"Image ID '{img_id}' is not registered in service manifest"}

        if "pair_id" in payload:
            p_id = payload.get("pair_id")
            if p_id and p_id not in registered_pairs:
                return 400, {"error": f"Pair ID '{p_id}' is not registered in service report"}

        if "author_id" in payload:
            author_id = payload.get("author_id")
            if (
                author_id
                and author_id != actor_id
                and actor_id not in ("prototype-seed", "admin")
                and payload.get("provenance") != "seed_example"
                and author_id != "prototype-seed"
            ):
                return 400, {"error": f"Author ID '{author_id}' does not match authenticated actor '{actor_id}'"}

        try:
            expected_ver = payload.get("version")
            updated = self.store.update(ann_id, payload, actor_id=actor_id, expected_version=expected_ver)
            return 200, updated
        except AnnotationNotFoundError:
            return 404, {"error": f"Annotation '{ann_id}' not found"}
        except PermissionDeniedError as exc:
            return 403, {"error": "Permission denied", "detail": str(exc)}
        except ValueError as exc:
            return 409 if "Stale version update" in str(exc) else 422, {
                "error": "Conflict or validation error",
                "detail": str(exc),
            }

    def _handle_delete_annotation(
        self, ann_id: str, params: Dict[str, List[str]], actor_id: str
    ) -> Tuple[int, Dict[str, Any]]:
        hard_delete = params.get("hard", ["false"])[0].lower() in ("true", "1")
        try:
            self.store.delete(ann_id, actor_id=actor_id, hard_delete=hard_delete)
            return 200, {"status": "deleted", "annotation_id": ann_id, "hard_delete": hard_delete}
        except AnnotationNotFoundError:
            return 404, {"error": f"Annotation '{ann_id}' not found"}
        except PermissionDeniedError as exc:
            return 403, {"error": "Permission denied", "detail": str(exc)}

    def _handle_get_history(self, ann_id: str, actor_id: str) -> Tuple[int, Dict[str, Any]]:
        try:
            history = self.store.get_history(ann_id, actor_id=actor_id)
            return 200, {"annotation_id": ann_id, "count": len(history), "history": history}
        except AnnotationNotFoundError:
            return 404, {"error": f"Annotation '{ann_id}' not found"}
        except PermissionDeniedError as exc:
            return 403, {"error": "Permission denied", "detail": str(exc)}

    def _handle_get_comments(self, ann_id: str, actor_id: str) -> Tuple[int, Dict[str, Any]]:
        try:
            comments = self.store.get_comments(ann_id, actor_id=actor_id)
            return 200, {"annotation_id": ann_id, "count": len(comments), "comments": comments}
        except AnnotationNotFoundError:
            return 404, {"error": f"Annotation '{ann_id}' not found"}
        except PermissionDeniedError as exc:
            return 403, {"error": "Permission denied", "detail": str(exc)}

    def _handle_post_comment(
        self, ann_id: str, payload: Optional[Dict[str, Any]], actor_id: str
    ) -> Tuple[int, Dict[str, Any]]:
        if not payload or not isinstance(payload, dict):
            return 400, {"error": "Missing JSON comment payload"}
        comment_text = payload.get("comment_text") or payload.get("text")
        if not comment_text:
            return 400, {"error": "Field 'comment_text' is required"}
        try:
            comment = self.store.add_comment(ann_id, comment_text, actor_id=actor_id)
            return 201, comment
        except AnnotationNotFoundError:
            return 404, {"error": f"Annotation '{ann_id}' not found"}
        except PermissionDeniedError as exc:
            return 403, {"error": "Permission denied", "detail": str(exc)}
        except ValueError as exc:
            return 422, {"error": "Validation error", "detail": str(exc)}

    def _handle_post_batch(
        self, payload: Optional[Dict[str, Any]], actor_id: str
    ) -> Tuple[int, Dict[str, Any]]:
        try:
            self.store.check_permission(actor_id, "import")
        except PermissionDeniedError as exc:
            return 403, {"error": "Permission denied", "detail": str(exc)}

        if not payload or not isinstance(payload, dict):
            return 400, {"error": "Missing JSON batch payload"}

        items = payload.get("annotations")
        if not isinstance(items, list):
            return 400, {"error": "Batch payload must contain an 'annotations' array"}

        # Validate image/pair registry for each item
        registered_images = {r.get("asset_id") for r in self.manifest.get("records", [])}
        registered_pairs = set()
        for p in self.report.get("pairs", []):
            dates = p.get("dates", [])
            if len(dates) == 2:
                registered_pairs.add(f"{dates[0]}_{dates[1]}")
            if p.get("pair_id"):
                registered_pairs.add(p.get("pair_id"))
            registered_pairs.add((p.get("image_a_id"), p.get("image_b_id")))
            registered_pairs.add((p.get("image_b_id"), p.get("image_a_id")))

        for item in items:
            if not isinstance(item, dict):
                return 400, {"error": "All batch items must be JSON objects"}
            scope = item.get("target_scope", "image")
            if scope == "image":
                img_id = item.get("image_id")
                if not img_id or img_id not in registered_images:
                    return 400, {"error": f"Image ID '{img_id}' is not registered in service manifest"}
            elif scope == "pair":
                p_id = item.get("pair_id")
                if not p_id or p_id not in registered_pairs:
                    return 400, {"error": f"Pair ID '{p_id}' is not registered in service report"}

            auth = item.get("author_id")
            if (
                auth
                and auth != actor_id
                and actor_id not in ("prototype-seed", "admin")
                and item.get("provenance") != "seed_example"
                and auth != "prototype-seed"
            ):
                return 400, {"error": f"Author ID '{auth}' does not match authenticated actor '{actor_id}'"}

        try:
            result = self.store.import_batch(items, actor_id=actor_id)
            return 200, result
        except PermissionDeniedError as exc:
            return 403, {"error": "Permission denied", "detail": str(exc)}
        except ValueError as exc:
            return 409 if "Duplicate" in str(exc) else 422, {"error": "Batch error", "detail": str(exc)}


if __name__ == "__main__":
    from scripts.serve_hassan_imagery import main as serve_main
    serve_main()
