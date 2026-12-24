import argparse
from datetime import date
import json
from pathlib import Path
import tempfile
import threading
import unittest

from core.angle_planner import AnglePlanner, AngleRequest
from core.audit_logger import AuditLogger
from core.campaign_planner import CampaignPlanRequest, CampaignPlanner, PlanChoice
from core.database import connect, initialize
from core.duplicate_checker import DuplicateChecker
from core.idempotency import make_idempotency_key, make_instance_id
from core.models import AuditEvent, WorkflowState
from core.quota_manager import QuotaExceeded, QuotaManager
from core.state_machine import IllegalTransition, transition
from core.target_registry import RegisteredTarget, TargetRegistry, TargetRegistryError
from core.target_verifier import HttpResponse, TargetVerifier
from scripts.social_backlink import build_parser


class FakeTransport:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def get(self, url, timeout_seconds):
        self.calls.append((url, timeout_seconds))
        response = self.responses[url]
        if isinstance(response, Exception):
            raise response
        return response


class Phase2CoreTests(unittest.TestCase):
    def test_planner_is_deterministic_and_uses_display_timezone(self):
        request = CampaignPlanRequest(
            campaign_id="c1",
            choices=(
                PlanChoice("pinterest", "a1", "place1", "angle1", "target1"),
                PlanChoice("x", "a2", "place2", "angle2", None),
            ),
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 10),
        )
        first = CampaignPlanner().plan(request)
        second = CampaignPlanner().plan(request)
        self.assertEqual(first, second)
        self.assertEqual(first[0].due_at_utc, "2026-12-10T02:00:00+00:00")
        self.assertEqual(first[0].skill_id, "S03")
        self.assertTrue(first[0].guard_refs)
        self.assertTrue(first[0].input_hash)
        with self.assertRaises(ValueError):
            CampaignPlanner().plan(CampaignPlanRequest("c1", (PlanChoice("pinterest", "a1", "", "angle1", "target1"),), date(2026, 12, 10), date(2026, 12, 10)))
        self.assertEqual(first[0].instance_id, make_instance_id({
            "campaign_id": "c1", "platform": "pinterest", "account_id": "a1",
            "placement_id": "place1", "angle_id": "angle1", "target_id": "target1",
        }))

    def test_quota_reservation_is_atomic_and_idempotent(self):
        connection = connect()
        try:
            initialize(connection)
            manager = QuotaManager()
            manager.ensure_quota(connection, "q1", "campaign", "day", 1)
            connection.execute("INSERT INTO brand_entities(entity_id,brand,official_url,language,created_at) VALUES ('e1','Fuwa3e','https://fuwa.com.vn','vi','now')")
            connection.execute("INSERT INTO accounts(account_id,platform,account_ref,owner) VALUES ('a1','x','handle','owner')")
            connection.execute("INSERT INTO placements(placement_id,account_id,platform,placement_type) VALUES ('p1','a1','x','PROFILE')")
            connection.execute("INSERT INTO targets(target_id,input_url,link_policy,status) VALUES ('t1','https://fuwa.com.vn/','OPTIONAL','UNVERIFIED')")
            connection.execute("INSERT INTO campaigns(campaign_id,entity_id,objective,timezone) VALUES ('c1','e1','objective','Asia/Bangkok')")
            connection.execute("INSERT INTO angles(angle_id,target_id,audience,purpose,format) VALUES ('g1','t1','audience','purpose','format')")
            connection.execute("INSERT INTO post_plans(instance_id,campaign_id,platform,account_id,placement_id,angle_id,target_id,link_mode) VALUES ('i1','c1','x','a1','p1','g1','t1','OPTIONAL')")
            first = manager.reserve(connection, "q1", "i1", "r1")
            same = manager.reserve(connection, "q1", "i1", "r2")
            self.assertEqual(first, same)
            with self.assertRaises(QuotaExceeded):
                manager.reserve(connection, "q1", "i2", "r2")
        finally:
            connection.close()

    def test_two_workers_can_only_claim_one_reservation(self):
        with tempfile.TemporaryDirectory() as temp:
            db_path = Path(temp) / "race.sqlite3"
            setup = connect(db_path)
            initialize(setup)
            manager = QuotaManager()
            manager.ensure_quota(setup, "q1", "campaign", "day", 1)
            setup.execute("INSERT INTO brand_entities(entity_id,brand,official_url,language,created_at) VALUES ('e1','Fuwa3e','https://fuwa.com.vn','vi','now')")
            setup.execute("INSERT INTO accounts(account_id,platform,account_ref,owner) VALUES ('a1','x','handle','owner')")
            setup.execute("INSERT INTO placements(placement_id,account_id,platform,placement_type) VALUES ('p1','a1','x','PROFILE')")
            setup.execute("INSERT INTO targets(target_id,input_url,link_policy,status) VALUES ('t1','https://fuwa.com.vn/','OPTIONAL','UNVERIFIED')")
            setup.execute("INSERT INTO campaigns(campaign_id,entity_id,objective,timezone) VALUES ('c1','e1','objective','Asia/Bangkok')")
            setup.execute("INSERT INTO angles(angle_id,target_id,audience,purpose,format) VALUES ('g1','t1','audience','purpose','format')")
            setup.execute("INSERT INTO post_plans(instance_id,campaign_id,platform,account_id,placement_id,angle_id,target_id,link_mode) VALUES ('i1','c1','x','a1','p1','g1','t1','OPTIONAL')")
            setup.close()
            barrier = threading.Barrier(2)
            results = []

            def worker(reservation_id):
                connection = connect(db_path)
                try:
                    barrier.wait()
                    results.append(QuotaManager().reserve(connection, "q1", "i1", reservation_id).reservation_id)
                finally:
                    connection.close()

            threads = [threading.Thread(target=worker, args=(f"r{i}",)) for i in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual(len(results), 2)
            self.assertEqual(results[0], results[1])

    def test_target_registry_and_verifier_keep_noindex_separate_from_broken(self):
        registry = TargetRegistry()
        target = registry.register(RegisteredTarget("t1", "https://fuwa.com.vn/guide?b=2#fragment", "guide", "OPTIONAL"))
        self.assertEqual(target.normalized_url, "https://fuwa.com.vn/guide?b=2")
        with self.assertRaises(TargetRegistryError):
            registry.register(RegisteredTarget("t2", "https://example.com/", "bad", "OPTIONAL"))

        start = "https://fuwa.com.vn/start"
        final = "https://fuwa.com.vn/final"
        transport = FakeTransport({
            start: HttpResponse(302, start, {"Location": "/final"}),
            final: HttpResponse(200, final, {"X-Robots-Tag": "noindex"}, "<link rel='canonical' href='/final'>ok"),
        })
        result = TargetVerifier(transport=transport, dns_resolver=lambda host: ["93.184.216.34"]).verify(start)
        self.assertEqual(result.status, "VERIFIED_NOINDEX")
        self.assertTrue(result.noindex)
        self.assertEqual(result.http_status, 200)
        self.assertEqual(result.skill_id, "S04")
        self.assertTrue(result.guard_refs)
        self.assertTrue(result.input_hash)
        self.assertEqual(len(transport.calls), 2)

    def test_target_verifier_blocks_private_dns(self):
        result = TargetVerifier(dns_resolver=lambda host: ["127.0.0.1"]).verify("https://fuwa.com.vn/")
        self.assertEqual(result.status, "SSRF_BLOCKED")

    def test_target_verifier_classifies_http_error_soft_404_and_timeout(self):
        base = "https://fuwa.com.vn"
        transport = FakeTransport({
            f"{base}/error": HttpResponse(503, f"{base}/error", {}, ""),
            f"{base}/soft": HttpResponse(200, f"{base}/soft", {}, "<title>Page not found</title>"),
            f"{base}/timeout": TimeoutError("timed out"),
        })
        verifier = TargetVerifier(transport=transport, dns_resolver=lambda host: ["93.184.216.34"])
        self.assertEqual(verifier.verify(f"{base}/error").status, "SERVER_ERROR")
        self.assertEqual(verifier.verify(f"{base}/soft").status, "SOFT_404")
        self.assertEqual(verifier.verify(f"{base}/timeout").status, "TIMEOUT")

    def test_angle_and_duplicate_guards(self):
        angle = AnglePlanner().plan(AngleRequest("t1", "pinterest", "place1", "hộ gia đình", "vệ sinh", "checklist", "e1"))
        self.assertTrue(angle.angle_id.startswith("angle_"))
        self.assertIn("bỏ liên kết", angle.utility_statement)
        self.assertEqual(angle.skill_id, "S05")
        self.assertTrue(angle.input_hash)
        checker = DuplicateChecker(near_threshold=0.75, ignored_tokens=("fuwa3e",))
        payload = {"text": "Checklist vệ sinh bếp an toàn", "url": "https://fuwa.com.vn"}
        exact = checker.check(payload, [("old", payload)])
        self.assertEqual(exact.status, "EXACT")
        self.assertEqual(exact.skill_id, "S14")
        different_url_only = checker.check({"text": "Fuwa3e", "url": "https://fuwa.com.vn"}, [("old", {"text": "Fuwa3e", "url": "https://example.com"})])
        self.assertEqual(different_url_only.status, "DISTINCT")
        near = checker.check({"text": "Checklist vệ sinh bếp an toàn mỗi ngày"}, [("old", {"text": "Checklist vệ sinh bếp an toàn hàng ngày"})])
        self.assertEqual(near.status, "NEAR_REVIEW")

    def test_state_machine_rejects_illegal_transition(self):
        self.assertEqual(transition(WorkflowState.INPUT, WorkflowState.TARGET_VERIFIED), WorkflowState.TARGET_VERIFIED)
        with self.assertRaises(IllegalTransition):
            transition(WorkflowState.INPUT, WorkflowState.PUBLISHED_VERIFIED)

    def test_audit_redacts_secret_like_metadata(self):
        connection = connect()
        try:
            initialize(connection)
            AuditLogger().log(connection, AuditEvent("e1", "c1", "TEST", None, None, "fixture", redacted_metadata={"access_token": "secret", "safe": "ok"}))
            stored = connection.execute("SELECT redacted_metadata_json FROM audit_events WHERE event_id='e1'").fetchone()[0]
            self.assertNotIn("secret", stored)
            self.assertEqual(json.loads(stored)["access_token"], "[REDACTED]")
        finally:
            connection.close()

    def test_cli_has_only_offline_commands_and_no_publish_route(self):
        parser = build_parser()
        subparser = next(action for action in parser._actions if isinstance(action, argparse._SubParsersAction))
        self.assertNotIn("publish", subparser.choices)
        self.assertEqual(set(subparser.choices), {"plan", "verify-targets", "show-status", "audit", "draft", "review", "approve", "revoke", "sync", "dry-run-publish"})

    def test_idempotency_key_changes_with_revision(self):
        self.assertNotEqual(make_idempotency_key("i1", 1, "h"), make_idempotency_key("i1", 2, "h"))
