"""Unit tests for NVIP F5 Durable Annotation Persistence and Access Control."""

import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
import sys
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nvip_imagery.persistence import (
    AnnotationNotFoundError,
    DurableAnnotationStore,
    PermissionDeniedError,
)


class PersistenceStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = DurableAnnotationStore(":memory:")
        self.sample_ann = {
            "annotation_id": "ann-test-perm-001",
            "image_id": "gibs:MODIS_Terra_CorrectedReflectance_TrueColor:nile-delta:2024-06-01",
            "pair_id": "2024-06-01_2024-06-15",
            "target_scope": "image",
            "geometry_type": "rectangle",
            "coordinates": [100, 100, 200, 200],
            "label": "Test Agricultural Plot",
            "category": "agriculture",
            "note": "Initial baseline note.",
            "author_id": "analyst-hassan",
            "created_at_utc": "2026-10-21T21:00:00Z",
            "updated_at_utc": "2026-10-21T21:00:00Z",
            "version": 1,
            "evidence_links": ["https://example.com/ref"],
            "visibility": "local",
        }

    def tearDown(self):
        self.store.close()

    def test_create_and_get_annotation(self):
        created = self.store.create(self.sample_ann, actor_id="analyst-hassan")
        self.assertEqual(created["annotation_id"], "ann-test-perm-001")
        self.assertEqual(created["version"], 1)

        fetched = self.store.get("ann-test-perm-001", actor_id="guest")
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched["label"], "Test Agricultural Plot")
        self.assertEqual(fetched["coordinates"], [100, 100, 200, 200])

    def test_duplicate_create_fails(self):
        self.store.create(self.sample_ann, actor_id="analyst-hassan")
        with self.assertRaises(ValueError):
            self.store.create(self.sample_ann, actor_id="analyst-hassan")

    def test_update_increments_version_and_records_history(self):
        self.store.create(self.sample_ann, actor_id="analyst-hassan")
        updated = self.store.update(
            "ann-test-perm-001",
            {"label": "Updated Crop Land", "note": "Adjusted vegetation note."},
            actor_id="reviewer-shahd",
        )
        self.assertEqual(updated["version"], 2)
        self.assertEqual(updated["label"], "Updated Crop Land")

        history = self.store.get_history("ann-test-perm-001", actor_id="guest")
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["action"], "create")
        self.assertEqual(history[0]["actor_id"], "analyst-hassan")
        self.assertEqual(history[1]["action"], "update")
        self.assertEqual(history[1]["actor_id"], "reviewer-shahd")
        self.assertEqual(history[1]["version"], 2)

    def test_soft_delete_and_list_filtering(self):
        self.store.create(self.sample_ann, actor_id="analyst-hassan")
        self.assertEqual(len(self.store.list(actor_id="guest")), 1)

        self.store.delete("ann-test-perm-001", actor_id="reviewer-shahd", hard_delete=False)
        self.assertIsNone(self.store.get("ann-test-perm-001", actor_id="guest"))
        self.assertEqual(len(self.store.list(actor_id="guest")), 0)
        self.assertEqual(len(self.store.list(include_deleted=True, actor_id="guest")), 1)

    def test_hard_delete_removes_record(self):
        self.store.create(self.sample_ann, actor_id="analyst-hassan")
        self.store.delete("ann-test-perm-001", actor_id="analyst-hassan", hard_delete=True)
        self.assertEqual(len(self.store.list(include_deleted=True, actor_id="guest")), 0)

    def test_guest_cannot_write_or_delete(self):
        with self.assertRaises(PermissionDeniedError):
            self.store.create(self.sample_ann, actor_id="guest")

        self.store.create(self.sample_ann, actor_id="analyst-hassan")

        with self.assertRaises(PermissionDeniedError):
            self.store.update("ann-test-perm-001", {"label": "Guest edit"}, actor_id="guest")

        with self.assertRaises(PermissionDeniedError):
            self.store.delete("ann-test-perm-001", actor_id="guest")

    def test_reviewer_cannot_hard_delete(self):
        self.store.create(self.sample_ann, actor_id="analyst-hassan")
        with self.assertRaises(PermissionDeniedError):
            self.store.delete("ann-test-perm-001", actor_id="reviewer-shahd", hard_delete=True)

    def test_invalid_annotation_on_create_raises_value_error(self):
        bad_ann = dict(self.sample_ann)
        bad_ann["coordinates"] = [-10, 0, 50, 50]  # negative coordinate
        with self.assertRaises(ValueError):
            self.store.create(bad_ann, actor_id="analyst-hassan")

    def test_file_backed_database_persistence(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = str(Path(tmpdir) / "annotations.sqlite3")
            with DurableAnnotationStore(db_file) as store1:
                store1.create(self.sample_ann, actor_id="analyst-hassan")

            with DurableAnnotationStore(db_file) as store2:
                fetched = store2.get("ann-test-perm-001", actor_id="guest")
                self.assertIsNotNone(fetched)
                self.assertEqual(fetched["label"], "Test Agricultural Plot")

    def test_full_database_restart_lifecycle_with_version_conflict_and_soft_delete(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = str(Path(tmpdir) / "lifecycle.sqlite3")

            # 1. Create on store1
            with DurableAnnotationStore(db_file) as store1:
                created = store1.create(self.sample_ann, actor_id="analyst-hassan")
                self.assertEqual(created["version"], 1)

                # Optimistic concurrency: mismatching version rejected
                with self.assertRaises(ValueError):
                    store1.update("ann-test-perm-001", {"label": "Stale Attempt", "version": 2}, actor_id="analyst-hassan")

                # Successful update with correct expected version
                updated = store1.update(
                    "ann-test-perm-001",
                    {"label": "Updated In Lifecycle", "version": 1},
                    actor_id="analyst-hassan",
                )
                self.assertEqual(updated["version"], 2)

            # 2. Re-open store2 from same disk file after close: verify persistence
            with DurableAnnotationStore(db_file) as store2:
                fetched = store2.get("ann-test-perm-001", actor_id="guest")
                self.assertIsNotNone(fetched)
                self.assertEqual(fetched["label"], "Updated In Lifecycle")
                self.assertEqual(fetched["version"], 2)

                # Soft delete
                store2.delete("ann-test-perm-001", actor_id="analyst-hassan", hard_delete=False)
                self.assertIsNone(store2.get("ann-test-perm-001", actor_id="guest"))

            # 3. Re-open store3 from same disk file after soft delete: verify soft-deleted state
            with DurableAnnotationStore(db_file) as store3:
                self.assertIsNone(store3.get("ann-test-perm-001", actor_id="guest"))
                del_list = store3.list(include_deleted=True, actor_id="guest")
                self.assertEqual(len(del_list), 1)
                self.assertEqual(del_list[0]["annotation_id"], "ann-test-perm-001")

                # Hard delete
                store3.delete("ann-test-perm-001", actor_id="analyst-hassan", hard_delete=True)

            # 4. Re-open store4: verify total removal after hard delete
            with DurableAnnotationStore(db_file) as store4:
                self.assertEqual(len(store4.list(include_deleted=True, actor_id="guest")), 0)

    def test_comments_lifecycle_and_permissions(self):
        self.store.create(self.sample_ann, actor_id="analyst-hassan")

        # 1. Guest cannot comment
        with self.assertRaises(PermissionDeniedError):
            self.store.add_comment("ann-test-perm-001", "Guest comment", actor_id="guest")

        # 2. Reviewer can comment
        c1 = self.store.add_comment("ann-test-perm-001", "First reviewer comment.", actor_id="reviewer-shahd")
        self.assertEqual(c1["annotation_id"], "ann-test-perm-001")
        self.assertEqual(c1["actor_id"], "reviewer-shahd")

        # 3. Owner can comment
        c2 = self.store.add_comment("ann-test-perm-001", "Owner response.", actor_id="analyst-hassan")
        self.assertEqual(c2["actor_id"], "analyst-hassan")

        # 4. Read comments list
        comments = self.store.get_comments("ann-test-perm-001", actor_id="guest")
        self.assertEqual(len(comments), 2)
        self.assertEqual(comments[0]["comment_text"], "First reviewer comment.")
        self.assertEqual(comments[1]["comment_text"], "Owner response.")

        # 5. Commenting on nonexistent annotation raises AnnotationNotFoundError
        with self.assertRaises(AnnotationNotFoundError):
            self.store.add_comment("nonexistent-id", "Some text", actor_id="analyst-hassan")

        # 6. Empty comment text raises ValueError
        with self.assertRaises(ValueError):
            self.store.add_comment("ann-test-perm-001", "   ", actor_id="analyst-hassan")

    def test_batch_import_atomicity_and_rollback(self):
        # 1. Successful batch import of 2 annotations
        batch_valid = [
            dict(self.sample_ann, annotation_id="ann-batch-test-1", label="Batch 1"),
            dict(self.sample_ann, annotation_id="ann-batch-test-2", label="Batch 2"),
        ]
        res = self.store.import_batch(batch_valid, actor_id="analyst-hassan")
        self.assertEqual(res["imported_count"], 2)
        self.assertIsNotNone(self.store.get("ann-batch-test-1", actor_id="guest"))
        self.assertIsNotNone(self.store.get("ann-batch-test-2", actor_id="guest"))

        # Imported updates must return the committed version, so the next client edit succeeds.
        updated = self.store.import_batch([batch_valid[0]], actor_id="analyst-hassan")
        self.assertEqual(updated["annotations"][0]["version"], 2)
        self.assertEqual(updated["annotations"][0], self.store.get("ann-batch-test-1", actor_id="guest"))

        # 2. Batch with an invalid coordinate in second item rolls back completely
        batch_with_invalid = [
            dict(self.sample_ann, annotation_id="ann-batch-test-3", label="Batch 3"),
            dict(self.sample_ann, annotation_id="ann-batch-test-4", coordinates=[-50, 0, 10, 10]),
        ]
        with self.assertRaises(ValueError):
            self.store.import_batch(batch_with_invalid, actor_id="analyst-hassan")

        # Assert ann-batch-test-3 was NOT inserted due to rollback
        self.assertIsNone(self.store.get("ann-batch-test-3", actor_id="guest"))

        # 3. Duplicate IDs within batch rolls back
        batch_dup = [
            dict(self.sample_ann, annotation_id="ann-batch-dup", label="Dup 1"),
            dict(self.sample_ann, annotation_id="ann-batch-dup", label="Dup 2"),
        ]
        with self.assertRaises(ValueError):
            self.store.import_batch(batch_dup, actor_id="analyst-hassan")


if __name__ == "__main__":
    unittest.main()
