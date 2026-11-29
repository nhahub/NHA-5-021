"""Contract tests for NVIP Imagery Service and Multi-Owner Interfaces.

Verifies:
1. REST API endpoints match pipeline.md Section 5.3 specification.
2. Image records conform to Fares Hesham's Source Asset Record contract (pipeline.md Section 5.1).
3. Annotation items conform to Shahd's Workspace Item consumer schema (pipeline.md Section 5.2).
"""

import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
import sys
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nvip_imagery.adapter import from_workspace_item, to_workspace_item
from nvip_imagery.persistence import DurableAnnotationStore
from nvip_imagery.service import ImageryService

REQUIRED_SECTION_5_1_FIELDS = [
    "asset_id",
    "source_id",
    "source_record_id",
    "domain",
    "mission",
    "instrument",
    "observation_time_utc",
    "target_id",
    "spatial_footprint",
    "source_url",
    "content_format",
    "processing_level",
    "retrieved_at_utc",
    "raw_sha256",
    "source_metadata_json",
    "dataset_version",
]


class ServiceEndpointContractTests(unittest.TestCase):
    def setUp(self):
        self.store = DurableAnnotationStore(":memory:")
        self.service = ImageryService(store=self.store)

        self.sample_ann = {
            "annotation_id": "ann-contract-test-01",
            "image_id": "gibs:MODIS_Terra_CorrectedReflectance_TrueColor:nile-delta:2024-06-01",
            "pair_id": "2024-06-01_2024-06-15",
            "target_scope": "image",
            "geometry_type": "rectangle",
            "coordinates": [580, 520, 140, 110],
            "label": "Contract Cairo Landmark",
            "category": "urban",
            "note": "Valid contract test annotation.",
            "author_id": "analyst-hassan",
            "created_at_utc": "2026-10-21T21:00:00Z",
            "updated_at_utc": "2026-10-21T21:00:00Z",
            "version": 1,
            "evidence_links": ["https://example.com/evidence"],
            "visibility": "local",
        }

    def tearDown(self):
        self.store.close()

    def test_get_images_discovery_contract(self):
        status, data = self.service.handle_request("GET", "/api/v1/images", query_string="mission=Terra")
        self.assertEqual(status, 200)
        self.assertEqual(data["domain"], "imagery")
        self.assertIn("images", data)
        self.assertGreater(data["count"], 0)
        self.assertIn("limitations", data)

    def test_post_images_compare_contract(self):
        body = json.dumps({
            "image_a_id": "gibs:MODIS_Terra_CorrectedReflectance_TrueColor:nile-delta:2024-06-01",
            "image_b_id": "gibs:MODIS_Terra_CorrectedReflectance_TrueColor:nile-delta:2024-06-15",
            "comparison_mode": "difference",
        })
        status, data = self.service.handle_request("POST", "/api/v1/images/compare", body_json=body)
        self.assertEqual(status, 200)
        self.assertTrue(data["requested_grid_compatible"])
        self.assertIn("global_diagnostic", data)
        self.assertIn("exploratory_difference_baseline", data)
        self.assertIn("limitations", data)

    def test_compare_missing_body_returns_400(self):
        status, data = self.service.handle_request("POST", "/api/v1/images/compare", body_json=None)
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    def test_annotation_crud_lifecycle_and_rbac(self):
        # 1. Guest creation rejected (403)
        status, data = self.service.handle_request(
            "POST", "/api/v1/annotations", body_json=json.dumps(self.sample_ann), actor_id="guest"
        )
        self.assertEqual(status, 403)

        # 2. Analyst creation allowed (201 Created)
        status, created = self.service.handle_request(
            "POST", "/api/v1/annotations", body_json=json.dumps(self.sample_ann), actor_id="analyst-hassan"
        )
        self.assertEqual(status, 201)
        self.assertEqual(created["annotation_id"], "ann-contract-test-01")

        # 3. Read single item (200 OK)
        status, fetched = self.service.handle_request(
            "GET", "/api/v1/annotations/ann-contract-test-01", actor_id="guest"
        )
        self.assertEqual(status, 200)
        self.assertEqual(fetched["label"], "Contract Cairo Landmark")

        # 4. Update item by reviewer (200 OK)
        update_body = json.dumps({"note": "Reviewer noted seasonal river level."})
        status, updated = self.service.handle_request(
            "PUT", "/api/v1/annotations/ann-contract-test-01", body_json=update_body, actor_id="reviewer-shahd"
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["version"], 2)

        # 5. Reviewer cannot hard-delete (403 Forbidden)
        status, _ = self.service.handle_request(
            "DELETE", "/api/v1/annotations/ann-contract-test-01", query_string="hard=true", actor_id="reviewer-shahd"
        )
        self.assertEqual(status, 403)

        # 6. Analyst can hard-delete (200 OK)
        status, del_res = self.service.handle_request(
            "DELETE", "/api/v1/annotations/ann-contract-test-01", query_string="hard=true", actor_id="analyst-hassan"
        )
        self.assertEqual(status, 200)
        self.assertTrue(del_res["hard_delete"])

        # 7. Check 404 after deletion
        status, _ = self.service.handle_request(
            "GET", "/api/v1/annotations/ann-contract-test-01", actor_id="guest"
        )
        self.assertEqual(status, 404)


class MultiOwnerSchemaContractTests(unittest.TestCase):
    def setUp(self):
        self.store = DurableAnnotationStore(":memory:")
        self.service = ImageryService(store=self.store)

    def tearDown(self):
        self.store.close()

    def test_fares_hesham_source_asset_contract_compliance(self):
        """Verify all image records comply with Section 5.1 shared contract."""
        status, data = self.service.handle_request("GET", "/api/v1/images")
        self.assertEqual(status, 200)
        records = data.get("images", [])
        self.assertGreaterEqual(len(records), 3, "Expected at least 3 verified image records")

        for r in records:
            for field in REQUIRED_SECTION_5_1_FIELDS:
                self.assertIn(
                    field,
                    r,
                    f"Record '{r.get('asset_id')}' missing required Section 5.1 field '{field}'",
                )
            self.assertEqual(r["domain"], "imagery")
            self.assertEqual(r["mission"], "Terra")
            self.assertEqual(r["instrument"], "MODIS")
            # Null semantics: unmeasured observation time is explicitly None
            self.assertIsNone(
                r["observation_time_utc"],
                "Observation time must be null for daily visualizations (no midnight fabrication)",
            )
            # Check spatial footprint has CRS
            footprint = r.get("spatial_footprint")
            self.assertIsInstance(footprint, dict)
            self.assertEqual(footprint.get("crs"), "EPSG:4326")

    def test_shahd_workspace_consumer_schema_wrapping(self):
        """Verify an imagery annotation seamlessly converts into a workspace item."""
        sample_ann = {
            "annotation_id": "ann-ws-wrap-01",
            "image_id": "gibs:MODIS_Terra_CorrectedReflectance_TrueColor:nile-delta:2024-06-01",
            "pair_id": "2024-06-01_2024-06-15",
            "target_scope": "image",
            "geometry_type": "polygon",
            "coordinates": [[420, 160], [560, 165], [590, 205]],
            "label": "Burullus Lagoon Margin",
            "category": "water_body",
            "note": "Exported to student workspace for analysis.",
            "author_id": "analyst-hassan",
            "created_at_utc": "2026-10-21T21:00:00Z",
            "updated_at_utc": "2026-10-21T21:00:00Z",
            "version": 1,
            "evidence_links": ["output/hassan-imagery/review/pair-validation.json"],
            "visibility": "local",
        }

        # Create annotation
        status, ann = self.service.handle_request(
            "POST", "/api/v1/annotations", body_json=json.dumps(sample_ann), actor_id="analyst-hassan"
        )
        self.assertEqual(status, 201)

        # Wrap into Shahd's Workspace item contract using reusable adapter:
        workspace_item = to_workspace_item(ann, imported_at_utc="2026-10-21T22:00:00Z")
        self.assertEqual(workspace_item["item_id"], "ann-ws-wrap-01")
        self.assertEqual(workspace_item["source_domain"], "imagery")
        self.assertEqual(workspace_item["source_asset_id"], "gibs:MODIS_Terra_CorrectedReflectance_TrueColor:nile-delta:2024-06-01")
        self.assertEqual(workspace_item["content_payload"]["geometry_type"], "polygon")
        self.assertEqual(len(workspace_item["content_payload"]["coordinates"]), 3)

        # Reconstruct back to NVIP annotation using reusable adapter:
        restored = from_workspace_item(workspace_item)
        self.assertEqual(restored["annotation_id"], "ann-ws-wrap-01")
        self.assertEqual(restored["geometry_type"], "polygon")
        self.assertEqual(restored["coordinates"], [[420, 160], [560, 165], [590, 205]])

    def test_auth_session_and_rbac_endpoints(self):
        # 1. Check guest session
        status, sess = self.service.handle_request("GET", "/api/v1/auth/session", actor_id="guest")
        self.assertEqual(status, 200)
        self.assertEqual(sess["role"], "viewer")
        self.assertFalse(sess["authenticated"])

        # 2. Check analyst-hassan session
        status, sess = self.service.handle_request("GET", "/api/v1/auth/session", actor_id="analyst-hassan")
        self.assertEqual(status, 200)
        self.assertEqual(sess["role"], "owner")
        self.assertTrue(sess["authenticated"])
        self.assertIn("create", sess["permissions"])
        self.assertIn("delete", sess["permissions"])
        self.assertIn("comment", sess["permissions"])

    def test_annotation_comments_and_history_endpoints(self):
        # Create an annotation
        sample = {
            "annotation_id": "ann-comm-test-01",
            "image_id": "gibs:MODIS_Terra_CorrectedReflectance_TrueColor:nile-delta:2024-06-01",
            "pair_id": "2024-06-01_2024-06-15",
            "target_scope": "image",
            "geometry_type": "rectangle",
            "coordinates": [100, 100, 50, 50],
            "label": "Comment Test Area",
            "category": "agriculture",
            "author_id": "analyst-hassan",
        }
        self.service.handle_request("POST", "/api/v1/annotations", body_json=json.dumps(sample), actor_id="analyst-hassan")

        # 1. Guest comment rejected (403)
        status, _ = self.service.handle_request(
            "POST",
            "/api/v1/annotations/ann-comm-test-01/comments",
            body_json=json.dumps({"comment_text": "Guest feedback"}),
            actor_id="guest",
        )
        self.assertEqual(status, 403)

        # 2. Reviewer comment accepted (201)
        status, comm = self.service.handle_request(
            "POST",
            "/api/v1/annotations/ann-comm-test-01/comments",
            body_json=json.dumps({"comment_text": "Reviewed agricultural boundary; looks consistent."}),
            actor_id="reviewer-shahd",
        )
        self.assertEqual(status, 201)
        self.assertEqual(comm["actor_id"], "reviewer-shahd")

        # 3. Read comments list
        status, comm_list = self.service.handle_request(
            "GET",
            "/api/v1/annotations/ann-comm-test-01/comments",
            actor_id="guest",
        )
        self.assertEqual(status, 200)
        self.assertEqual(comm_list["count"], 1)

        # 4. Read history endpoint
        status, hist = self.service.handle_request(
            "GET",
            "/api/v1/annotations/ann-comm-test-01/history",
            actor_id="guest",
        )
        self.assertEqual(status, 200)
        self.assertGreaterEqual(hist["count"], 1)
        self.assertEqual(hist["history"][0]["action"], "create")

    def test_batch_import_endpoint(self):
        batch = {
            "annotations": [
                {
                    "annotation_id": "ann-batch-01",
                    "image_id": "gibs:MODIS_Terra_CorrectedReflectance_TrueColor:nile-delta:2024-06-01",
                    "pair_id": "2024-06-01_2024-06-15",
                    "target_scope": "image",
                    "geometry_type": "rectangle",
                    "coordinates": [200, 200, 60, 60],
                    "label": "Batch Item 1",
                    "category": "agriculture",
                    "author_id": "analyst-hassan",
                },
                {
                    "annotation_id": "ann-batch-02",
                    "image_id": "gibs:MODIS_Terra_CorrectedReflectance_TrueColor:nile-delta:2024-06-15",
                    "pair_id": "2024-06-01_2024-06-15",
                    "target_scope": "image",
                    "geometry_type": "rectangle",
                    "coordinates": [300, 300, 40, 40],
                    "label": "Batch Item 2",
                    "category": "water_body",
                    "author_id": "analyst-hassan",
                },
            ]
        }
        # 1. Guest batch import rejected (403)
        status, _ = self.service.handle_request("POST", "/api/v1/annotations/batch", body_json=json.dumps(batch), actor_id="guest")
        self.assertEqual(status, 403)

        # 2. Analyst batch import accepted (200)
        status, res = self.service.handle_request("POST", "/api/v1/annotations/batch", body_json=json.dumps(batch), actor_id="analyst-hassan")
        self.assertEqual(status, 200)
        self.assertEqual(res["imported_count"], 2)

        # 3. Batch with unknown image rejected atomically (400)
        bad_batch = {
            "annotations": [
                {
                    "annotation_id": "ann-batch-bad-01",
                    "image_id": "unknown-nonexistent-image",
                    "geometry_type": "rectangle",
                    "coordinates": [10, 10, 10, 10],
                    "label": "Bad image item",
                    "category": "other",
                }
            ]
        }
        status, _ = self.service.handle_request("POST", "/api/v1/annotations/batch", body_json=json.dumps(bad_batch), actor_id="analyst-hassan")
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
