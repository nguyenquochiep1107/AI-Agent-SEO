import unittest
from unittest.mock import patch

from core.models import CapabilityStatus
from core.platform_evidence import EvidenceMatrix
from core.policy_snapshot import PolicySnapshotBuilder
from core.rate_limiter import ReadBudget
from core.read_only_http import HttpResponse, MockReadOnlyTransport, ReadOnlyHttpClient, ReadOnlyViolation
from core.token_manager import RefreshMetadata, TokenManager, TokenRef
from platforms.read_only import build_read_only_registry


class Phase4ReadOnlyTests(unittest.TestCase):
    def test_registry_covers_six_and_exposes_no_write_method(self):
        registry = build_read_only_registry()
        self.assertEqual(set(registry), {"pinterest", "linkedin", "threads", "x", "tumblr", "band"})
        for adapter in registry.values():
            self.assertFalse(hasattr(adapter, "publish"))
            self.assertEqual(adapter.capabilities().capability("publish").status, CapabilityStatus.UNSUPPORTED)

    def test_non_get_is_rejected_and_host_is_bounded(self):
        transport = MockReadOnlyTransport({"https://api.pinterest.com/me": HttpResponse(200, body=b"{}")})
        client = ReadOnlyHttpClient({"api.pinterest.com"}, transport)
        with self.assertRaises(ReadOnlyViolation):
            client.request("POST", "https://api.pinterest.com/me")
        with self.assertRaises(ReadOnlyViolation):
            client.request("GET", "https://evil.example/me")
        result, payload = client.get_json("https://api.pinterest.com/me")
        self.assertEqual(result.status, CapabilityStatus.SUPPORTED)
        self.assertEqual(payload, {})
        self.assertEqual(transport.requests[0][0], "GET")

    def test_mock_errors_cover_auth_permission_rate_limit_server_and_retry(self):
        transport = MockReadOnlyTransport({
            "https://api.x.com/401": HttpResponse(401),
            "https://api.x.com/403": HttpResponse(403),
            "https://api.x.com/429": HttpResponse(429, headers={"Retry-After": "2"}),
            "https://api.x.com/500": [HttpResponse(500), HttpResponse(200, body=b"{}")],
        })
        client = ReadOnlyHttpClient({"api.x.com"}, transport, max_retries=1)
        self.assertEqual(client.request("GET", "https://api.x.com/401").error_kind, "AUTH")
        self.assertEqual(client.request("GET", "https://api.x.com/403").error_kind, "PERMISSION")
        self.assertEqual(client.request("GET", "https://api.x.com/429").error_kind, "RATE_LIMIT")
        retried = client.request("GET", "https://api.x.com/500")
        self.assertEqual(retried.status, CapabilityStatus.SUPPORTED)
        self.assertEqual(retried.attempts, 2)

    def test_token_manager_expiration_refresh_revoke_and_redaction(self):
        manager = TokenManager()
        manager.register(TokenRef("t1", "x", "a1", ("read",), env_var="FIXTURE_TOKEN", expires_at="2000-01-01T00:00:00Z"))
        expired, handle = manager.resolve("t1", {"FIXTURE_TOKEN": "fixture-value"})
        self.assertEqual(expired.reason, "TOKEN_EXPIRED")
        self.assertIsNone(handle)
        refreshed = manager.refresh("t1", lambda _: RefreshMetadata("2099-01-01T00:00:00Z", ("read", "profile")))
        self.assertEqual(refreshed.reason, "TOKEN_METADATA_REFRESHED")
        resolved, handle = manager.resolve("t1", {"FIXTURE_TOKEN": "fixture-value"})
        self.assertEqual(resolved.status, CapabilityStatus.SUPPORTED)
        self.assertIn("FIXTURE_TOKEN", resolved.redacted_ref)
        self.assertNotIn("fixture-value", repr(resolved))
        self.assertIsNotNone(handle)
        revoked = manager.revoke("t1")
        self.assertEqual(revoked.reason, "TOKEN_REVOKED")

    def test_policy_missing_or_stale_needs_review(self):
        builder = PolicySnapshotBuilder()
        missing = builder.build("pinterest", "board-1", (), "2026-12-10T00:00:00Z", None, ())
        self.assertEqual(missing.verdict, "NEEDS_REVIEW")
        stale = builder.build("pinterest", "board-1", ("https://developers.pinterest.com/docs/",), "2026-12-10T00:00:00Z", "2020-01-01T00:00:00Z", ("read owned pin",))
        self.assertEqual(stale.verdict, "NEEDS_REVIEW")

    def test_linkedin_member_identity_cannot_claim_organization_page(self):
        policy = PolicySnapshotBuilder().build(
            "linkedin", "org-1", ("https://learn.microsoft.com/linkedin/",), "2026-12-10T00:00:00Z", "2099-01-01T00:00:00Z", ("read identity",)
        )
        evidence = build_read_only_registry()["linkedin"].probe(
            {"platform": "linkedin", "account_id": "member-1", "account_ref": "member", "identity_type": "member"},
            {"platform": "linkedin", "placement_id": "org-1", "placement_type": "organization_page"},
            policy,
        )
        self.assertIn("LINKEDIN_MEMBER_NOT_ORGANIZATION_IDENTITY", evidence.reason_codes)
        self.assertEqual(evidence.status, CapabilityStatus.NEEDS_REVIEW)

    def test_authorized_mock_get_produces_evidence_and_private_band_is_not_public(self):
        policy = PolicySnapshotBuilder().build(
            "pinterest", "board-1", ("https://developers.pinterest.com/docs/",), "2026-12-10T00:00:00Z", "2099-01-01T00:00:00Z", ("read owned pin",), ("policy-doc-1",)
        )
        transport = MockReadOnlyTransport({
            f"https://api.pinterest.com/{action}": HttpResponse(200, body=b"{}")
            for action in ("account", "board", "section", "owned_pin", "scope", "sandbox_or_production")
        })
        http = ReadOnlyHttpClient({"api.pinterest.com"}, transport)
        manager = TokenManager()
        manager.register(TokenRef("t1", "pinterest", "a1", ("read",), env_var="FIXTURE_TOKEN", expires_at="2099-01-01T00:00:00Z"))
        adapter = build_read_only_registry(http_client=http, token_manager=manager, remote_reads_enabled=True)["pinterest"]
        with patch.dict("os.environ", {"FIXTURE_TOKEN": "fixture-value"}):
            evidence = adapter.probe(
                {"platform": "pinterest", "account_id": "a1", "account_ref": "brand", "scopes": ("read",)},
                {"platform": "pinterest", "placement_id": "board-1", "placement_type": "board", "visibility": "PUBLIC"},
                policy,
                {action: f"https://api.pinterest.com/{action}" for action in ("account", "board", "section", "owned_pin", "scope", "sandbox_or_production")},
                "t1",
                "2026-12-10T00:00:00Z",
            )
        self.assertEqual(evidence.status, CapabilityStatus.SUPPORTED)
        self.assertEqual(evidence.readback_status, "VERIFIED")
        self.assertEqual(transport.requests[0][2]["Authorization"], "[REDACTED]")
        matrix = EvidenceMatrix()
        matrix.record(evidence)
        self.assertEqual(matrix.pilot_candidates(), ("pinterest",))

        band = build_read_only_registry()["band"]
        private = band.probe(
            {"platform": "band", "account_id": "a2", "account_ref": "brand"},
            {"platform": "band", "placement_id": "group-1", "placement_type": "group", "visibility": "PRIVATE"},
            None,
        )
        self.assertEqual(private.status, CapabilityStatus.NEEDS_REVIEW)
        self.assertIn("BAND_PRIVATE_NOT_PUBLIC_BACKLINK", private.reason_codes)
        self.assertEqual(private.public_visibility, "PRIVATE_COMMUNITY_ONLY")

    def test_read_budget_is_bounded_and_retry_after_is_recorded(self):
        budget = ReadBudget(1)
        self.assertTrue(budget.acquire().allowed)
        self.assertFalse(budget.acquire().allowed)
        decision = budget.observe_retry_after("2")
        self.assertEqual(decision.retry_after_seconds, 2.0)

