import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from openpyxl import load_workbook

from core.approval_manager import ApprovalError, ApprovalManager
from core.database import connect, initialize
from core.draft_package import DraftConflict, DraftPackage, DraftStore
from core.models import canonical_hash
from core.workbook_sync import WorkbookSync


class Phase5ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.connection = connect()
        initialize(self.connection)
        self.connection.execute("INSERT INTO brand_entities(entity_id,brand,official_url,language,created_at) VALUES ('e1','Fuwa3e','https://fuwa.com.vn','vi','now')")
        self.connection.execute("INSERT INTO accounts(account_id,platform,account_ref,owner) VALUES ('a1','x','brand','owner')")
        self.connection.execute("INSERT INTO placements(placement_id,account_id,platform,placement_type) VALUES ('p1','a1','x','PROFILE')")
        self.connection.execute("INSERT INTO targets(target_id,input_url,link_policy,status) VALUES ('t1','https://fuwa.com.vn/guide','OPTIONAL','VERIFIED')")
        self.connection.execute("INSERT INTO campaigns(campaign_id,entity_id,objective,timezone) VALUES ('c1','e1','entity','Asia/Bangkok')")
        self.connection.execute("INSERT INTO angles(angle_id,target_id,audience,purpose,format) VALUES ('g1','t1','audience','purpose','format')")
        self.connection.execute("INSERT INTO post_plans(instance_id,campaign_id,platform,account_id,placement_id,angle_id,target_id,link_mode,revision,state,due_at) VALUES ('i1','c1','x','a1','p1','g1','t1','OPTIONAL',1,'HUMAN_REVIEW','2026-12-20T10:00:00Z')")

    def tearDown(self):
        self.connection.close()

    @staticmethod
    def package(instance_id="i1", revision=1, text="Nội dung hữu ích cho người đọc mỗi ngày."):
        payload = {
            "platform": "x",
            "title": "",
            "text": text,
            "structured_payload": {"text": text},
            "target_url": None,
            "link_mode": "NO_LINK",
            "link_count": 0,
            "tags": (),
            "claims_used": (),
            "disclosure": "Nội dung thông tin.",
        }
        payload_hash = canonical_hash(payload)
        return DraftPackage(
            package_id=f"draft_{instance_id}_{revision}",
            instance_id=instance_id,
            revision=revision,
            platform="x",
            account_id="a1",
            placement_id="p1",
            owner="owner",
            payload=payload,
            payload_hash=payload_hash,
            content_hash=canonical_hash({"text": text}),
            qa_status="PASS",
            qa_report={"status": "PASS", "content_hash": canonical_hash({"text": text})},
        )

    def test_local_package_json_markdown_and_exact_hash(self):
        package = self.package()
        with tempfile.TemporaryDirectory() as temp:
            json_path, markdown_path = package.write_local_outputs(temp)
            loaded = DraftPackage.from_dict(json.loads(json_path.read_text(encoding="utf-8")))
            self.assertEqual(loaded.package_hash, package.package_hash)
            preview = markdown_path.read_text(encoding="utf-8")
            self.assertIn(package.payload_hash, preview)
            self.assertIn(package.payload["text"], preview)
            self.assertIn("LOCAL_DRAFT", preview)

    def test_approve_is_exact_revision_and_dry_run_never_sends(self):
        package = self.package()
        manager = ApprovalManager()
        result = manager.approve(self.connection, package, "reviewer", "local-review", "2099-01-01T00:00:00Z")
        self.assertEqual(result.status, "APPROVED")
        dry_run = manager.dry_run_publish(self.connection, package)
        self.assertEqual(dry_run.status, "READY_LOCAL_ONLY")
        self.assertEqual(dry_run.remote_write_status, "NOT_SENT")
        changed = self.package(text="Nội dung đã bị sửa sau phê duyệt.")
        self.assertEqual(manager.check(self.connection, changed.instance_id, changed.revision, changed.payload_hash).reason, "APPROVAL_REVISION_OR_HASH_MISMATCH")
        with self.assertRaises(ApprovalError):
            manager.approve(self.connection, package, "owner", "local-review", "2099-01-01T00:00:00Z")

    def test_expired_and_revoked_approval_denied(self):
        manager = ApprovalManager()
        with self.assertRaises(ApprovalError):
            manager.approve(self.connection, self.package(), "reviewer", "local-review", "2000-01-01T00:00:00Z")
        result = manager.approve(self.connection, self.package(), "reviewer", "local-review", "2099-01-01T00:00:00Z")
        revoked = manager.revoke(self.connection, result.approval_id, "reviewer")
        self.assertEqual(revoked.status, "REVOKED")
        self.assertEqual(manager.check(self.connection, "i1", 1, self.package().payload_hash).reason, "APPROVAL_REVOKED")

    def test_bulk_approval_requires_exact_nonempty_list(self):
        manager = ApprovalManager()
        with self.assertRaises(ApprovalError):
            manager.bulk_approve(self.connection, [], "reviewer", "bulk", "2099-01-01T00:00:00Z")

    def test_workbook_export_import_conflict_and_confirmation(self):
        package = self.package()
        DraftStore().save(self.connection, package)
        sync = WorkbookSync()
        with tempfile.TemporaryDirectory() as temp:
            workbook_path = Path(temp) / "review.xlsx"
            exported = sync.export(self.connection, workbook_path)
            self.assertEqual(exported.status, "SYNCED")
            self.assertEqual(sync.import_workbook(self.connection, workbook_path).status, "DENIED")
            workbook = load_workbook(workbook_path)
            workbook["DRAFTS"]["H2"] = "Reviewer note"
            workbook.save(workbook_path)
            workbook.close()
            imported = sync.import_workbook(self.connection, workbook_path, confirm_import=True)
            self.assertEqual(imported.status, "SYNCED")
            self.assertEqual(self.connection.execute("SELECT review_notes FROM draft_packages WHERE package_id=?", (package.package_id,)).fetchone()[0], "Reviewer note")
            self.assertEqual(sync.import_workbook(self.connection, workbook_path, confirm_import=True).status, "CONFLICT")

    def test_locked_export_returns_failure_without_remote_action(self):
        package = self.package()
        DraftStore().save(self.connection, package)
        def locked_replace(_source, _destination):
            raise PermissionError("locked")
        with tempfile.TemporaryDirectory() as temp:
            result = WorkbookSync(replace_func=locked_replace).export(self.connection, Path(temp) / "locked.xlsx")
            self.assertEqual(result.status, "FAILED")
            self.assertIn("WRITEBACK_FAILED", result.reason)

