"""NVIP F5 Durable Persistence Adapter and Local Permission Control Model.

Provides SQLite-backed transactional storage for image annotations, revision
history tracking, and local role-based access control (RBAC).

Local Reference Roles:
- 'analyst-hassan' (Role: OWNER / ADMIN): Full read, create, update, and delete access.
- 'reviewer-shahd' (Role: REVIEWER / EDITOR): Read, create, update/comment, and soft-delete access.
- 'guest'          (Role: VIEWER / READONLY): Read-only access; write operations rejected.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional, Tuple
import uuid

from nvip_imagery.annotation import validate_annotation

ROLE_PERMISSIONS = {
    "owner": {"read", "create", "update", "delete", "soft_delete", "export", "import", "comment"},
    "editor": {"read", "create", "update", "soft_delete", "export", "comment"},
    "viewer": {"read", "export"},
}

USER_ROLES = {
    "analyst-hassan": "owner",
    "reviewer-shahd": "editor",
    "guest": "viewer",
}


class PermissionDeniedError(PermissionError):
    """Raised when an action is not authorized for the specified user."""
    pass


class AnnotationNotFoundError(KeyError):
    """Raised when an annotation ID does not exist."""
    pass


class DurableAnnotationStore:
    """Transactional SQLite-backed storage for F5 annotations with audit history."""

    def __init__(self, db_path: Optional[str] = None):
        """Initialize the store. db_path=None creates an in-memory database."""
        self.db_path = db_path or ":memory:"
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def close(self) -> None:
        """Close database connection."""
        if self._conn:
            self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def _init_db(self) -> None:
        with self._conn:
            self._conn.execute("PRAGMA foreign_keys = ON;")
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS annotations (
                    annotation_id TEXT PRIMARY KEY,
                    image_id TEXT NOT NULL,
                    pair_id TEXT,
                    target_scope TEXT NOT NULL DEFAULT 'image',
                    geometry_type TEXT NOT NULL,
                    coordinates_json TEXT NOT NULL,
                    label TEXT NOT NULL,
                    category TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    author_id TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1,
                    evidence_links_json TEXT NOT NULL DEFAULT '[]',
                    visibility TEXT NOT NULL DEFAULT 'local',
                    is_deleted INTEGER NOT NULL DEFAULT 0
                );
            """)
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS annotation_history (
                    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    annotation_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    timestamp_utc TEXT NOT NULL,
                    snapshot_json TEXT NOT NULL
                );
            """)
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS annotation_comments (
                    comment_id TEXT PRIMARY KEY,
                    annotation_id TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    comment_text TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    FOREIGN KEY(annotation_id) REFERENCES annotations(annotation_id) ON DELETE CASCADE
                );
            """)

    def check_permission(self, user_id: str, action: str, image_id: Optional[str] = None) -> None:
        """Verify that user_id has permission to perform action on an optional image."""
        role = USER_ROLES.get(user_id, "viewer")
        allowed_actions = ROLE_PERMISSIONS.get(role, set())
        if action not in allowed_actions:
            raise PermissionDeniedError(
                f"User '{user_id}' with role '{role}' is not authorized to perform '{action}'."
            )

    def create(self, ann: Dict[str, Any], actor_id: str = "analyst-hassan") -> Dict[str, Any]:
        """Validate and insert a new annotation with audit history."""
        self.check_permission(actor_id, "create")

        # Set default timestamps and version if not present
        now_iso = datetime.now(timezone.utc).isoformat()
        item = dict(ann)
        item.setdefault("version", 1)
        item.setdefault("created_at_utc", now_iso)
        item.setdefault("updated_at_utc", now_iso)
        item.setdefault("author_id", actor_id)
        item.setdefault("target_scope", "image" if item.get("image_id") != "pair" else "pair")
        item.setdefault("visibility", "local")

        ok, errors = validate_annotation(item)
        if not ok:
            raise ValueError(f"Annotation validation failed: {'; '.join(errors)}")

        ann_id = item["annotation_id"]
        coords_json = json.dumps(item["coordinates"])
        evidence_json = json.dumps(item.get("evidence_links", []))

        with self._conn:
            cursor = self._conn.cursor()
            cursor.execute("SELECT annotation_id FROM annotations WHERE annotation_id = ?", (ann_id,))
            if cursor.fetchone():
                raise ValueError(f"Annotation with ID '{ann_id}' already exists.")

            cursor.execute(
                """
                INSERT INTO annotations (
                    annotation_id, image_id, pair_id, target_scope, geometry_type,
                    coordinates_json, label, category, note, author_id,
                    created_at_utc, updated_at_utc, version, evidence_links_json,
                    visibility, is_deleted
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    ann_id,
                    item["image_id"],
                    item.get("pair_id"),
                    item.get("target_scope", "image"),
                    item["geometry_type"],
                    coords_json,
                    item["label"],
                    item.get("category", "other"),
                    item.get("note", ""),
                    item["author_id"],
                    item["created_at_utc"],
                    item["updated_at_utc"],
                    item["version"],
                    evidence_json,
                    item.get("visibility", "local"),
                ),
            )
            # Record audit history
            cursor.execute(
                """
                INSERT INTO annotation_history (annotation_id, version, action, actor_id, timestamp_utc, snapshot_json)
                VALUES (?, ?, 'create', ?, ?, ?)
                """,
                (ann_id, item["version"], actor_id, now_iso, json.dumps(item)),
            )

        return item

    def get(self, annotation_id: str, actor_id: str = "guest") -> Optional[Dict[str, Any]]:
        """Retrieve an annotation by ID."""
        self.check_permission(actor_id, "read")
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM annotations WHERE annotation_id = ?", (annotation_id,))
        row = cursor.fetchone()
        if not row or row["is_deleted"]:
            return None
        return self._row_to_dict(row)

    def list(
        self,
        image_id: Optional[str] = None,
        pair_id: Optional[str] = None,
        include_deleted: bool = False,
        actor_id: str = "guest",
    ) -> List[Dict[str, Any]]:
        """List annotations matching optional filters."""
        self.check_permission(actor_id, "read")
        query = "SELECT * FROM annotations WHERE 1=1"
        params: List[Any] = []

        if not include_deleted:
            query += " AND is_deleted = 0"
        if image_id:
            query += " AND (image_id = ? OR target_scope = 'pair')"
            params.append(image_id)
        if pair_id:
            query += " AND pair_id = ?"
            params.append(pair_id)

        query += " ORDER BY created_at_utc ASC"

        cursor = self._conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [self._row_to_dict(r) for r in rows]

    def update(
        self,
        annotation_id: str,
        update_fields: Dict[str, Any],
        actor_id: str = "analyst-hassan",
        expected_version: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Update an existing annotation, incrementing version and writing audit history."""
        self.check_permission(actor_id, "update")
        existing = self.get(annotation_id, actor_id=actor_id)
        if not existing:
            raise AnnotationNotFoundError(f"Annotation '{annotation_id}' not found.")

        # Optimistic concurrency check
        if expected_version is not None and existing["version"] != expected_version:
            raise ValueError(
                f"Stale version update: existing record is version {existing['version']}, expected {expected_version}"
            )
        if "version" in update_fields:
            client_ver = update_fields["version"]
            if client_ver != existing["version"]:
                raise ValueError(
                    f"Stale version update: existing record is version {existing['version']}, got {client_ver}"
                )

        updated = dict(existing)
        for k, v in update_fields.items():
            if k not in ("annotation_id", "created_at_utc", "author_id", "version"):
                updated[k] = v

        now_iso = datetime.now(timezone.utc).isoformat()
        updated["version"] = existing["version"] + 1
        updated["updated_at_utc"] = now_iso

        ok, errors = validate_annotation(updated)
        if not ok:
            raise ValueError(f"Updated annotation validation failed: {'; '.join(errors)}")

        coords_json = json.dumps(updated["coordinates"])
        evidence_json = json.dumps(updated.get("evidence_links", []))

        with self._conn:
            cursor = self._conn.cursor()
            cursor.execute(
                """
                UPDATE annotations SET
                    image_id = ?, pair_id = ?, target_scope = ?, geometry_type = ?,
                    coordinates_json = ?, label = ?, category = ?, note = ?,
                    updated_at_utc = ?, version = ?, evidence_links_json = ?, visibility = ?
                WHERE annotation_id = ? AND version = ? AND is_deleted = 0
                """,
                (
                    updated["image_id"],
                    updated.get("pair_id"),
                    updated.get("target_scope", "image"),
                    updated["geometry_type"],
                    coords_json,
                    updated["label"],
                    updated.get("category", "other"),
                    updated.get("note", ""),
                    updated["updated_at_utc"],
                    updated["version"],
                    evidence_json,
                    updated.get("visibility", "local"),
                    annotation_id,
                    existing["version"],
                ),
            )
            if cursor.rowcount == 0:
                raise ValueError(
                    f"Stale version update: existing record version {existing['version']} was concurrently modified"
                )
            # Audit history
            cursor.execute(
                """
                INSERT INTO annotation_history (annotation_id, version, action, actor_id, timestamp_utc, snapshot_json)
                VALUES (?, ?, 'update', ?, ?, ?)
                """,
                (annotation_id, updated["version"], actor_id, now_iso, json.dumps(updated)),
            )

        return updated

    def delete(
        self,
        annotation_id: str,
        actor_id: str = "analyst-hassan",
        hard_delete: bool = False,
    ) -> bool:
        """Soft-delete (or hard-delete if requested by owner) an annotation."""
        action = "delete" if hard_delete else "soft_delete"
        self.check_permission(actor_id, action)

        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM annotations WHERE annotation_id = ?", (annotation_id,))
        row = cursor.fetchone()
        if not row:
            raise AnnotationNotFoundError(f"Annotation '{annotation_id}' not found.")
        if not hard_delete and row["is_deleted"]:
            raise AnnotationNotFoundError(f"Annotation '{annotation_id}' not found.")
        existing = self._row_to_dict(row)

        now_iso = datetime.now(timezone.utc).isoformat()
        with self._conn:
            cursor = self._conn.cursor()
            if hard_delete:
                cursor.execute("DELETE FROM annotations WHERE annotation_id = ?", (annotation_id,))
                if cursor.rowcount == 0:
                    raise AnnotationNotFoundError(f"Annotation '{annotation_id}' already removed.")
                cursor.execute(
                    """
                    INSERT INTO annotation_history (annotation_id, version, action, actor_id, timestamp_utc, snapshot_json)
                    VALUES (?, ?, 'hard_delete', ?, ?, '{}')
                    """,
                    (annotation_id, existing["version"], actor_id, now_iso),
                )
            else:
                cursor.execute(
                    "UPDATE annotations SET is_deleted = 1, updated_at_utc = ? WHERE annotation_id = ? AND is_deleted = 0",
                    (now_iso, annotation_id),
                )
                if cursor.rowcount == 0:
                    raise AnnotationNotFoundError(f"Annotation '{annotation_id}' already deleted.")
                cursor.execute(
                    """
                    INSERT INTO annotation_history (annotation_id, version, action, actor_id, timestamp_utc, snapshot_json)
                    VALUES (?, ?, 'soft_delete', ?, ?, ?)
                    """,
                    (annotation_id, existing["version"], actor_id, now_iso, json.dumps(existing)),
                )

        return True

    def get_history(self, annotation_id: str, actor_id: str = "guest") -> List[Dict[str, Any]]:
        """Retrieve complete audit history entries for an annotation."""
        self.check_permission(actor_id, "read")
        cursor = self._conn.cursor()
        cursor.execute(
            "SELECT * FROM annotation_history WHERE annotation_id = ? ORDER BY version ASC, history_id ASC",
            (annotation_id,),
        )
        rows = cursor.fetchall()
        return [
            {
                "history_id": r["history_id"],
                "annotation_id": r["annotation_id"],
                "version": r["version"],
                "action": r["action"],
                "actor_id": r["actor_id"],
                "timestamp_utc": r["timestamp_utc"],
                "snapshot": json.loads(r["snapshot_json"]),
            }
            for r in rows
        ]

    def add_comment(
        self,
        annotation_id: str,
        comment_text: str,
        actor_id: str = "analyst-hassan",
    ) -> Dict[str, Any]:
        """Add a review comment to an existing annotation."""
        self.check_permission(actor_id, "comment")
        existing = self.get(annotation_id, actor_id=actor_id)
        if not existing:
            raise AnnotationNotFoundError(f"Annotation '{annotation_id}' not found.")
        if not comment_text or not str(comment_text).strip():
            raise ValueError("Comment text cannot be empty.")

        comment_id = f"c_{uuid.uuid4().hex[:8]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._conn:
            cursor = self._conn.cursor()
            cursor.execute(
                """
                INSERT INTO annotation_comments (comment_id, annotation_id, actor_id, comment_text, created_at_utc)
                VALUES (?, ?, ?, ?, ?)
                """,
                (comment_id, annotation_id, actor_id, str(comment_text).strip(), now_iso),
            )
        return {
            "comment_id": comment_id,
            "annotation_id": annotation_id,
            "actor_id": actor_id,
            "comment_text": str(comment_text).strip(),
            "created_at_utc": now_iso,
        }

    def get_comments(self, annotation_id: str, actor_id: str = "guest") -> List[Dict[str, Any]]:
        """List comments associated with an annotation."""
        self.check_permission(actor_id, "read")
        existing = self.get(annotation_id, actor_id=actor_id)
        if not existing:
            raise AnnotationNotFoundError(f"Annotation '{annotation_id}' not found.")
        cursor = self._conn.cursor()
        cursor.execute(
            "SELECT * FROM annotation_comments WHERE annotation_id = ? ORDER BY created_at_utc ASC",
            (annotation_id,),
        )
        rows = cursor.fetchall()
        return [
            {
                "comment_id": r["comment_id"],
                "annotation_id": r["annotation_id"],
                "actor_id": r["actor_id"],
                "comment_text": r["comment_text"],
                "created_at_utc": r["created_at_utc"],
            }
            for r in rows
        ]

    def import_batch(
        self,
        annotations: List[Dict[str, Any]],
        actor_id: str = "analyst-hassan",
    ) -> Dict[str, Any]:
        """Atomically import a batch of annotations within a single database transaction.

        Validates the full batch before writing any records. If any item fails validation,
        the entire transaction is aborted and prior state is preserved.
        """
        self.check_permission(actor_id, "import")
        if not isinstance(annotations, list):
            raise ValueError("Batch import payload must be a list of annotations.")

        now_iso = datetime.now(timezone.utc).isoformat()
        validated_items = []
        seen_ids = set()

        for idx, ann in enumerate(annotations):
            if not isinstance(ann, dict):
                raise ValueError(f"Item #{idx + 1} must be a JSON object.")
            ann_id = ann.get("annotation_id")
            if not ann_id:
                raise ValueError(f"Item #{idx + 1} is missing 'annotation_id'.")
            if ann_id in seen_ids:
                raise ValueError(f"Duplicate annotation_id '{ann_id}' within import batch.")
            seen_ids.add(ann_id)

            item = dict(ann)
            item.setdefault("version", 1)
            item.setdefault("created_at_utc", now_iso)
            item.setdefault("updated_at_utc", now_iso)
            item.setdefault("target_scope", "image" if item.get("image_id") != "pair" else "pair")
            item.setdefault("visibility", "local")

            ok, errors = validate_annotation(item)
            if not ok:
                raise ValueError(f"Item '{ann_id}' validation failed: {'; '.join(errors)}")
            validated_items.append(item)

        # Atomic commit
        with self._conn:
            cursor = self._conn.cursor()
            for item in validated_items:
                ann_id = item["annotation_id"]
                coords_json = json.dumps(item["coordinates"])
                evidence_json = json.dumps(item.get("evidence_links", []))
                # Check if exists
                cursor.execute("SELECT version, is_deleted FROM annotations WHERE annotation_id = ?", (ann_id,))
                existing_row = cursor.fetchone()
                if existing_row:
                    new_ver = existing_row["version"] + 1
                    cursor.execute(
                        """
                        UPDATE annotations SET
                            image_id = ?, pair_id = ?, target_scope = ?, geometry_type = ?,
                            coordinates_json = ?, label = ?, category = ?, note = ?,
                            updated_at_utc = ?, version = ?, evidence_links_json = ?,
                            visibility = ?, is_deleted = 0
                        WHERE annotation_id = ?
                        """,
                        (
                            item["image_id"],
                            item.get("pair_id"),
                            item.get("target_scope", "image"),
                            item["geometry_type"],
                            coords_json,
                            item["label"],
                            item.get("category", "other"),
                            item.get("note", ""),
                            now_iso,
                            new_ver,
                            evidence_json,
                            item.get("visibility", "local"),
                            ann_id,
                        ),
                    )
                    cursor.execute(
                        """
                        INSERT INTO annotation_history (annotation_id, version, action, actor_id, timestamp_utc, snapshot_json)
                        VALUES (?, ?, 'import_update', ?, ?, ?)
                        """,
                        (ann_id, new_ver, actor_id, now_iso, json.dumps(item)),
                    )
                else:
                    cursor.execute(
                        """
                        INSERT INTO annotations (
                            annotation_id, image_id, pair_id, target_scope, geometry_type,
                            coordinates_json, label, category, note, author_id,
                            created_at_utc, updated_at_utc, version, evidence_links_json,
                            visibility, is_deleted
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                        """,
                        (
                            ann_id,
                            item["image_id"],
                            item.get("pair_id"),
                            item.get("target_scope", "image"),
                            item["geometry_type"],
                            coords_json,
                            item["label"],
                            item.get("category", "other"),
                            item.get("note", ""),
                            item.get("author_id", actor_id),
                            item["created_at_utc"],
                            item["updated_at_utc"],
                            item["version"],
                            evidence_json,
                            item.get("visibility", "local"),
                        ),
                    )
                    cursor.execute(
                        """
                        INSERT INTO annotation_history (annotation_id, version, action, actor_id, timestamp_utc, snapshot_json)
                        VALUES (?, ?, 'import_create', ?, ?, ?)
                        """,
                        (ann_id, item["version"], actor_id, now_iso, json.dumps(item)),
                    )

        return {
            "status": "success",
            "imported_count": len(validated_items),
            "annotations": [self.get(item["annotation_id"], actor_id=actor_id) for item in validated_items],
        }

    def _row_to_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "annotation_id": row["annotation_id"],
            "image_id": row["image_id"],
            "pair_id": row["pair_id"],
            "target_scope": row["target_scope"],
            "geometry_type": row["geometry_type"],
            "coordinates": json.loads(row["coordinates_json"]),
            "label": row["label"],
            "category": row["category"],
            "note": row["note"],
            "author_id": row["author_id"],
            "created_at_utc": row["created_at_utc"],
            "updated_at_utc": row["updated_at_utc"],
            "version": row["version"],
            "evidence_links": json.loads(row["evidence_links_json"]),
            "visibility": row["visibility"],
        }
