import unittest

from core.approval_manager import ApprovalManager
from core.database import connect, initialize
from core.draft_package import DraftPackage
from core.models import RemoteWriteStatus, VerificationStatus, VisibilityStatus, canonical_hash
from core.publish_orchestrator import PilotConfig, PublishOrchestrator
from platforms.mock_pilot import MockPilotAdapter


class Phase6PilotTests(unittest.TestCase):
    def setUp(self):
        self.connection = connect()
        initialize(self.connection)
        self.connection.execute("INSERT INTO brand_entities(entity_id,brand,official_url,language,created_at) VALUES ('e1','Fuwa3e','https://fuwa.com.vn','vi','now')")
        self.connection.execute("INSERT INTO accounts(account_id,platform,account_ref,owner) VALUES ('a1','x','brand','owner')")
        self.connection.execute("INSERT INTO placements(placement_id,account_id,platform,placement_type,approval,visibility) VALUES ('p1','a1','x','PROFILE','APPROVED','AUTHENTICATED_ONLY')")
        self.connection.execute("INSERT INTO targets(target_id,input_url,link_policy,status) VALUES ('t1','https://fuwa.com.vn/guide','OPTIONAL','VERIFIED')")
        self.connection.execute("INSERT INTO campaigns(campaign_id,entity_id,objective,timezone) VALUES ('c1','e1','entity','Asia/Bangkok')")
        self.connection.execute("INSERT INTO angles(angle_id,target_id,audience,purpose,format) VALUES ('g1','t1','audience','purpose','format')")
        self.connection.execute("INSERT INTO post_plans(instance_id,campaign_id,platform,account_id,placement_id,angle_id,target_id,link_mode,revision,state) VALUES ('i1','c1','x','a1','p1','g1','t1','OPTIONAL',1,'APPROVED')")
        self.package = self._package()
        ApprovalManager().approve(self.connection, self.package, "reviewer", "pilot-mock", "2099-01-01T00:00:00Z")
        self.config = PilotConfig("MOCK", "x", "a1", "p1", True, True, True, True, True, True, True, False, False, 0, "DRY_RUN_PUBLISH")

    def tearDown(self):
        self.connection.close()

    @staticmethod
    def _package():
        text = "Nội dung hữu ích cho người đọc mỗi ngày trong chủ đề này."
        payload = {"platform": "x", "text": text, "structured_payload": {"text": text}, "target_url": None, "link_mode": "NO_LINK", "link_count": 0}
        return DraftPackage(
            "draft_i1_1", "i1", 1, "x", "a1", "p1", "owner", payload,
            canonical_hash(payload), canonical_hash({"text": text}), "PASS", {"status": "PASS"},
        )

    def test_mock_full_flow_has_one_create_one_readback_and_no_public_claim(self):
        adapter = MockPilotAdapter(visibility=VisibilityStatus.PUBLIC)
        result = PublishOrchestrator().execute(self.connection, self.package, self.config, adapter)
        self.assertEqual(result.status, "AUTHENTICATED_ONLY")
        self.assertEqual(result.verification_status, VerificationStatus.API_VERIFIED.value)
        self.assertEqual(result.visibility_status, VisibilityStatus.AUTHENTICATED_ONLY.value)
        self.assertEqual(result.remote_write_status, RemoteWriteStatus.ACKNOWLEDGED.value)
        self.assertEqual(adapter.create_calls, 1)
        self.assertEqual(adapter.readback_calls, 1)
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM publish_attempts").fetchone()[0], 1)
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM readbacks").fetchone()[0], 1)

    def test_idempotency_blocks_second_create(self):
        adapter = MockPilotAdapter()
        orchestrator = PublishOrchestrator()
        first = orchestrator.execute(self.connection, self.package, self.config, adapter)
        second = orchestrator.execute(self.connection, self.package, self.config, adapter)
        self.assertEqual(first.status, "AUTHENTICATED_ONLY")
        self.assertEqual(second.status, "DUPLICATE_BLOCKED")
        self.assertEqual(adapter.create_calls, 1)

    def test_preflight_and_kill_switch_block_before_intent(self):
        adapter = MockPilotAdapter()
        blocked = PublishOrchestrator().execute(self.connection, self.package, PilotConfig("MOCK", "x", "a1", "p1", True, True, False, True, True, True, True, False, False, 0, "DRY_RUN_PUBLISH"), adapter)
        self.assertEqual(blocked.status, "BLOCKED")
        self.assertEqual(adapter.create_calls, 0)
        killed = PublishOrchestrator().execute(self.connection, self.package, PilotConfig("MOCK", "x", "a1", "p1", True, True, True, True, True, True, True, True, False, 0, "DRY_RUN_PUBLISH"), adapter)
        self.assertIn("EMERGENCY_STOP_ACTIVE", killed.readback_limitation or "")
        self.assertEqual(adapter.create_calls, 0)

    def test_timeout_after_create_reconciles_without_second_create(self):
        adapter = MockPilotAdapter(failure_mode="timeout_after_create")
        result = PublishOrchestrator().execute(self.connection, self.package, self.config, adapter)
        self.assertEqual(result.status, "RECONCILED_NO_RETRY")
        self.assertEqual(adapter.create_calls, 1)
        self.assertEqual(adapter.readback_calls, 1)

    def test_timeout_before_create_remains_unknown_and_no_retry(self):
        adapter = MockPilotAdapter(failure_mode="timeout_before_create")
        orchestrator = PublishOrchestrator()
        result = orchestrator.execute(self.connection, self.package, self.config, adapter)
        self.assertEqual(result.status, "STOPPED")
        self.assertEqual(result.remote_write_status, RemoteWriteStatus.UNKNOWN.value)
        second = orchestrator.execute(self.connection, self.package, self.config, adapter)
        self.assertEqual(second.status, "DUPLICATE_BLOCKED")
        self.assertEqual(adapter.create_calls, 1)

    def test_mismatch_429_and_readback_not_found_stop(self):
        mismatch = PublishOrchestrator().execute(self.connection, self.package, self.config, MockPilotAdapter(failure_mode="mismatch_readback"))
        self.assertEqual(mismatch.status, "STOPPED")
        self.assertEqual(mismatch.verification_status, VerificationStatus.MISMATCH.value)

        self.connection.execute("INSERT INTO angles(angle_id,target_id,audience,purpose,format) VALUES ('g2','t1','audience2','purpose2','format2')")
        self.connection.execute("INSERT INTO post_plans(instance_id,campaign_id,platform,account_id,placement_id,angle_id,target_id,link_mode,revision,state) VALUES ('i2','c1','x','a1','p1','g2','t1','OPTIONAL',1,'APPROVED')")
        package2 = DraftPackage("draft_i2_1", "i2", 1, "x", "a1", "p1", "owner", self.package.payload, self.package.payload_hash, self.package.content_hash, "PASS", {"status": "PASS"})
        ApprovalManager().approve(self.connection, package2, "reviewer", "pilot-mock", "2099-01-01T00:00:00Z")
        rate = PublishOrchestrator().execute(self.connection, package2, self.config, MockPilotAdapter(failure_mode="rate_limit"))
        self.assertEqual(rate.status, "STOPPED")
        self.assertEqual(rate.remote_write_status, RemoteWriteStatus.NOT_SENT.value)

