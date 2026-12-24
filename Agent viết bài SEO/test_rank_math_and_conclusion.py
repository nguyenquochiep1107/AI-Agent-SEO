"""Offline tests for conclusion QA and the reusable Rank Math Publisher path."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

from conclusion_quality import evaluate_conclusion, evaluate_draft_conclusion
from content_plan import ContentPlanError, focus_keyword_for_post, load_content_plan_post
from publisher_identity import PublisherIdentity, PublisherIdentityError, identity_from_verified_report
from rank_math_metadata_client import RankMathMetadataClient
from safety import PRODUCTION_RANK_MATH_ALLOWED_FIELDS, SafetyError, get_safety_config


PROJECT = Path(__file__).resolve().parent
BRIDGE = "https://fuwa.com.vn/wp-json/fuwa3e-agent1/v1/seo-meta"
DRAFT_SLUG = "eco-enzyme-fuwa3e-thanh-phan"
DRAFT_TITLE = "Eco Enzyme FUWA3E là gì? Hiểu đúng về vỏ dứa và thành phần làm sạch"


class FakeResponse:
    def __init__(self, status_code: int, payload: object) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> object:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(
        self,
        *,
        post_payload: object | None = None,
        post_status: int = 200,
        bridge_fails: bool = False,
        bridge_value: str = "eco enzyme fuwa3e",
        bridge_code: str | None = "POST-001",
        bridge_status: str = "draft",
    ) -> None:
        self.get_calls: list[str] = []
        self.post_calls: list[str] = []
        self.post_payload = post_payload
        self.post_status = post_status
        self.bridge_fails = bridge_fails
        self.bridge_value = bridge_value
        self.bridge_code = bridge_code
        self.bridge_status = bridge_status
        self.last_post_kwargs: dict[str, object] = {}

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        self.get_calls.append(url)
        if "/wp-json/wp/v2/users/me" in url:
            return FakeResponse(200, {"id": 10095, "capabilities": {"edit_posts": True}})
        if "/wp-json/wp/v2/posts/" in url:
            return FakeResponse(
                200,
                {
                    "id": 21115,
                    "status": "draft",
                    "type": "post",
                    "slug": DRAFT_SLUG,
                    "title": {"raw": DRAFT_TITLE},
                },
            )
        if self.bridge_fails:
            raise requests.ConnectionError("simulated bridge readback failure")
        return FakeResponse(
            200,
            {
                "post_id": 21115,
                "post_type": "post",
                "status": self.bridge_status,
                "post_code": self.bridge_code,
                "binding_state": "bound" if self.bridge_code else "not_bound",
                "meta": {
                    "rank_math_focus_keyword": {
                        "state": "set",
                        "value": self.bridge_value,
                    }
                },
            },
        )

    def post(self, url: str, **kwargs: object) -> FakeResponse:
        self.post_calls.append(url)
        self.last_post_kwargs = kwargs
        if "/wp-json/wp/v2/posts/" in url:
            body = kwargs.get("json", {})
            meta = body.get("meta", {}) if isinstance(body, dict) else {}
            if isinstance(meta, dict) and "_fuwa3e_agent1_post_code" in meta:
                self.bridge_code = str(meta["_fuwa3e_agent1_post_code"])
        payload = self.post_payload if self.post_payload is not None else {}
        return FakeResponse(self.post_status, payload)


def fake_client(session: FakeSession) -> RankMathMetadataClient:
    client = RankMathMetadataClient.__new__(RankMathMetadataClient)
    client.project_path = PROJECT
    client.wp_base_url = "https://fuwa.com.vn"
    client.wp_auth = ("test-user", "test-password")
    client.wc_base_url = "https://fuwa.com.vn"
    client.wc_auth = ("test-key", "test-secret")
    client.bridge_base_url = BRIDGE
    client.session = session
    return client


def approved_rank_math_environment() -> dict[str, str]:
    return {
        "DRY_RUN": "true",
        "WP_ENVIRONMENT": "production",
        "PRODUCTION_RANK_MATH_DRAFT_ONLY": "true",
        "PRODUCTION_RANK_MATH_CONFIRMATION": "POST-001",
        "PRODUCTION_RANK_MATH_ALLOWED_SITE": "https://fuwa.com.vn",
        "PRODUCTION_RANK_MATH_MAX_PER_RUN": "1",
    }


def approved_binding_environment() -> dict[str, str]:
    return {
        "DRY_RUN": "true",
        "WP_ENVIRONMENT": "production",
        "PRODUCTION_AGENT1_BINDING_ONLY": "true",
        "PRODUCTION_AGENT1_BINDING_CONFIRMATION": "POST-001",
        "PRODUCTION_AGENT1_BINDING_POST_ID": "21115",
        "PRODUCTION_AGENT1_BINDING_MAX_PER_RUN": "1",
    }


def draft_identity(post_code: str = "POST-001", post_id: int = 21115) -> PublisherIdentity:
    return PublisherIdentity(
        post_code=post_code,
        post_id=post_id,
        focus_keyword="eco enzyme fuwa3e",
        title=DRAFT_TITLE,
        slug=DRAFT_SLUG,
        status="draft",
        source="offline test handoff",
    )


class ContentPlanTests(unittest.TestCase):
    def test_focus_keyword_is_loaded_by_exact_post_code(self) -> None:
        self.assertEqual("eco enzyme fuwa3e", focus_keyword_for_post(PROJECT, "POST-001"))
        self.assertEqual("fuwa3e là gì", focus_keyword_for_post(PROJECT, "POST-002"))
        self.assertNotEqual(
            focus_keyword_for_post(PROJECT, "POST-001"),
            focus_keyword_for_post(PROJECT, "POST-002"),
        )

    def test_unknown_or_duplicate_code_is_not_silently_selected(self) -> None:
        with self.assertRaises(ContentPlanError):
            load_content_plan_post(PROJECT, "POST-999")


class ConclusionQualityTests(unittest.TestCase):
    context = (
        "Eco-Enzyme vỏ dứa dịch lên men thành phần làm sạch chất hoạt động bề mặt "
        "chất bảo quản công thức sản phẩm nhãn hướng dẫn sử dụng bề mặt nguồn "
        "chính thức bằng chứng lựa chọn đúng SKU nền tảng vai trò khác nhau người "
        "đọc cần đối chiếu cách dựa phù hợp hơn tránh suy diễn toàn bộ liệu nguyên thể vậy"
    )
    valid_conclusion = (
        "Eco-Enzyme từ vỏ dứa là nền tảng nguyên liệu trong công thức làm sạch. "
        "Dịch lên men, enzyme cụ thể, chất hoạt động bề mặt và chất bảo quản có vai trò khác nhau. "
        "Vì vậy, người đọc cần xem đúng SKU, đối chiếu thành phần, hướng dẫn sử dụng, bề mặt và nguồn chính thức. "
        "Cách đọc nhãn dựa trên bằng chứng giúp lựa chọn sản phẩm phù hợp hơn, tránh suy diễn từ một thành phần cho toàn bộ công thức."
    )

    def test_valid_conclusion_is_one_paragraph_70_to_110_words(self) -> None:
        result = evaluate_conclusion(self.valid_conclusion, article_context=self.context)
        self.assertEqual("PASS", result.status)
        self.assertEqual(1, result.paragraph_count)
        self.assertGreaterEqual(result.word_count, 70)
        self.assertLessEqual(result.word_count, 110)
        self.assertFalse(result.has_cta)

    def test_two_paragraph_conclusion_fails(self) -> None:
        result = evaluate_conclusion(
            self.valid_conclusion.split("Vì vậy", 1)[0] + "\n\nVì vậy" + self.valid_conclusion.split("Vì vậy", 1)[1],
            article_context=self.context,
        )
        self.assertFalse(result.passed)
        self.assertIn("CONCLUSION_MUST_BE_ONE_PARAGRAPH", result.issues)

    def test_word_range_cta_and_new_terms_fail(self) -> None:
        short = evaluate_conclusion("Đây là phần tóm tắt.", article_context=self.context)
        self.assertFalse(short.passed)
        self.assertIn("CONCLUSION_WORD_COUNT_OUT_OF_RANGE", short.issues)

        cta = evaluate_conclusion(self.valid_conclusion + " CTA: Liên hệ ngay.", article_context=self.context)
        self.assertFalse(cta.passed)
        self.assertTrue(cta.has_cta_marker)

        new_terms = evaluate_conclusion(
            self.valid_conclusion + " Sản phẩm có chứng nhận tuyệt đối.",
            article_context=self.context,
        )
        self.assertFalse(new_terms.passed)
        self.assertIn("CONCLUSION_CONTAINS_UNVERIFIED_NEW_TERMS", new_terms.issues)

    def test_document_cta_marker_cannot_receive_qa_pass(self) -> None:
        draft = "## Bản thảo nội dung\n\n" + self.context + "\n\n## Kết luận\n\n" + self.valid_conclusion + "\n\nCTA: liên hệ"
        result = evaluate_draft_conclusion(draft)
        self.assertFalse(result.passed)
        self.assertTrue(result.has_cta_marker)

    def test_conclusion_must_be_the_final_article_section(self) -> None:
        draft = (
            "## Bản thảo nội dung\n\n" + self.context + "\n\n## Kết luận\n\n"
            + self.valid_conclusion + "\n\n## Bước tiếp theo\n\nNội dung sau kết luận."
        )
        result = evaluate_draft_conclusion(draft)
        self.assertFalse(result.passed)
        self.assertIn("CONCLUSION_NOT_FINAL_SECTION", result.issues)

    def test_existing_post_001_conclusion_is_not_passed(self) -> None:
        draft = (PROJECT / "outputs/agent-1/POST-001/run-2026-11-05-v1.1/DRAFT.md").read_text(encoding="utf-8")
        result = evaluate_draft_conclusion(draft)
        self.assertFalse(result.passed)
        self.assertIn("CONCLUSION_CONTAINS_CTA_MARKER", result.issues)


class RankMathPublisherTests(unittest.TestCase):
    def test_bridge_endpoint_defaults_to_fixed_route_without_dotenv_setting(self) -> None:
        client = fake_client(FakeSession())
        client.bridge_base_url = ""
        self.assertEqual(BRIDGE + "/21117", client._bridge_endpoint(21117))

    def test_legacy_binding_is_scoped_to_exact_internal_meta_and_draft(self) -> None:
        session = FakeSession(bridge_code=None)
        client = fake_client(session)
        with patch.dict(os.environ, approved_binding_environment(), clear=True):
            result = client.bind_existing_agent1_post_code("POST-001", 21115, identity=draft_identity())
        self.assertEqual("AGENT1_POST_CODE_BOUND_VERIFIED", result["status"])
        self.assertEqual(1, len(session.post_calls))
        self.assertEqual(
            {"meta": {"_fuwa3e_agent1_post_code": "POST-001"}},
            session.last_post_kwargs["json"],
        )

    def test_legacy_binding_default_safety_blocks_write(self) -> None:
        session = FakeSession(bridge_code=None)
        client = fake_client(session)
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(SafetyError):
            client.bind_existing_agent1_post_code("POST-001", 21115, identity=draft_identity())
        self.assertEqual([], session.post_calls)

    def test_legacy_binding_refuses_post_already_bound_to_another_code(self) -> None:
        session = FakeSession(bridge_code="POST-002")
        client = fake_client(session)
        with patch.dict(os.environ, approved_binding_environment(), clear=True), self.assertRaises(SafetyError):
            client.bind_existing_agent1_post_code("POST-001", 21115, identity=draft_identity())
        self.assertEqual([], session.post_calls)

    def test_legacy_binding_timeout_gets_readback_without_retry(self) -> None:
        class TimeoutSession(FakeSession):
            def post(self, url: str, **kwargs: object) -> FakeResponse:
                self.post_calls.append(url)
                raise requests.Timeout("simulated binding timeout")

        session = TimeoutSession(bridge_code=None)
        client = fake_client(session)
        with patch.dict(os.environ, approved_binding_environment(), clear=True):
            result = client.bind_existing_agent1_post_code("POST-001", 21115, identity=draft_identity())
        self.assertEqual("AGENT1_POST_CODE_NOT_VERIFIED", result["status"])
        self.assertEqual(1, len(session.post_calls))
        self.assertIn(BRIDGE + "/21115", session.get_calls)

    def test_verified_handoff_binds_code_slug_title_and_post_id(self) -> None:
        identity = identity_from_verified_report(
            PROJECT,
            "POST-001",
            "outputs/agent-1/POST-001/run-2026-11-05-v1.1/DRAFT.md",
            "outputs/agent-1/POST-001/run-2026-11-06-wp-preview/WP_DRAFT_PREVIEW_REPORT.md",
            expected_post_id=21115,
        )
        self.assertEqual("POST-001", identity.post_code)
        self.assertEqual(21115, identity.post_id)
        self.assertEqual(DRAFT_SLUG, identity.slug)
        self.assertEqual("eco enzyme fuwa3e", identity.focus_keyword)

    def test_handoff_cannot_bind_a_different_post_id(self) -> None:
        with self.assertRaises(PublisherIdentityError):
            identity_from_verified_report(
                PROJECT,
                "POST-001",
                "outputs/agent-1/POST-001/run-2026-11-05-v1.1/DRAFT.md",
                "outputs/agent-1/POST-001/run-2026-11-06-wp-preview/WP_DRAFT_PREVIEW_REPORT.md",
                expected_post_id=21109,
            )

    def test_default_safety_blocks_before_any_rank_math_post(self) -> None:
        session = FakeSession()
        client = fake_client(session)
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(SafetyError):
            client.update_post_focus_keyword("POST-001", 21115, expected_slug=DRAFT_SLUG, expected_title=DRAFT_TITLE)
        self.assertEqual([], session.post_calls)

    def test_insufficient_edit_permission_is_blocked_before_update(self) -> None:
        session = FakeSession()
        session.get = lambda url, **kwargs: FakeResponse(200, {"id": 10095, "capabilities": {"edit_posts": False}}) if "/users/me" in url else FakeResponse(200, {"id": 21115, "status": "draft", "type": "post"})  # type: ignore[method-assign]
        client = fake_client(session)
        with patch.dict(os.environ, approved_rank_math_environment(), clear=True), self.assertRaises(SafetyError):
            client.update_post_focus_keyword("POST-001", 21115, expected_slug=DRAFT_SLUG, expected_title=DRAFT_TITLE)
        self.assertEqual([], session.post_calls)

    def test_published_post_is_blocked_before_update(self) -> None:
        session = FakeSession()
        session.get = lambda url, **kwargs: FakeResponse(200, {"id": 10095, "capabilities": {"edit_posts": True}}) if "/users/me" in url else FakeResponse(200, {"id": 21115, "status": "publish", "type": "post"})  # type: ignore[method-assign]
        client = fake_client(session)
        with patch.dict(os.environ, approved_rank_math_environment(), clear=True), self.assertRaises(SafetyError):
            client.update_post_focus_keyword("POST-001", 21115, expected_slug=DRAFT_SLUG, expected_title=DRAFT_TITLE)
        self.assertEqual([], session.post_calls)

    def test_success_requires_bridge_readback_match(self) -> None:
        session = FakeSession()
        client = fake_client(session)
        with patch.dict(os.environ, approved_rank_math_environment(), clear=True):
            result = client.update_post_focus_keyword("POST-001", 21115, expected_slug=DRAFT_SLUG, expected_title=DRAFT_TITLE)
        self.assertEqual("RANK_MATH_FOCUS_KEYWORD_VERIFIED", result["status"])
        self.assertEqual([BRIDGE + "/21115"], session.post_calls)
        self.assertEqual("POST-001", session.last_post_kwargs["json"]["post_code"])  # type: ignore[index]

    def test_api_error_is_not_success(self) -> None:
        session = FakeSession(post_status=500)
        client = fake_client(session)
        with patch.dict(os.environ, approved_rank_math_environment(), clear=True):
            result = client.update_post_focus_keyword("POST-001", 21115, expected_slug=DRAFT_SLUG, expected_title=DRAFT_TITLE)
        self.assertEqual("RANK_MATH_FOCUS_KEYWORD_NOT_VERIFIED", result["status"])
        self.assertEqual(1, len(session.post_calls))

    def test_readback_failure_is_not_success(self) -> None:
        session = FakeSession(bridge_fails=True)
        client = fake_client(session)
        with patch.dict(os.environ, approved_rank_math_environment(), clear=True), self.assertRaises(requests.ConnectionError):
            client.update_post_focus_keyword("POST-001", 21115, expected_slug=DRAFT_SLUG, expected_title=DRAFT_TITLE)
        self.assertEqual([], session.post_calls)

    def test_readback_value_mismatch_is_not_success(self) -> None:
        session = FakeSession(bridge_value="wrong keyword")
        client = fake_client(session)
        with patch.dict(os.environ, approved_rank_math_environment(), clear=True):
            result = client.update_post_focus_keyword("POST-001", 21115, expected_slug=DRAFT_SLUG, expected_title=DRAFT_TITLE)
        self.assertEqual("RANK_MATH_FOCUS_KEYWORD_NOT_VERIFIED", result["status"])

    def test_bridge_blocks_wrong_persisted_post_code_before_update(self) -> None:
        session = FakeSession(bridge_code="POST-002")
        client = fake_client(session)
        with patch.dict(os.environ, approved_rank_math_environment(), clear=True), self.assertRaisesRegex(SafetyError, "binding"):
            client.update_post_focus_keyword("POST-001", 21115, expected_slug=DRAFT_SLUG, expected_title=DRAFT_TITLE)
        self.assertEqual([], session.post_calls)

    def test_bridge_blocks_unbound_or_non_draft_post_before_update(self) -> None:
        for code, status in ((None, "draft"), ("POST-001", "publish")):
            with self.subTest(code=code, status=status):
                session = FakeSession(bridge_code=code, bridge_status=status)
                client = fake_client(session)
                with patch.dict(os.environ, approved_rank_math_environment(), clear=True), self.assertRaises(SafetyError):
                    client.update_post_focus_keyword("POST-001", 21115, expected_slug=DRAFT_SLUG, expected_title=DRAFT_TITLE)
                self.assertEqual([], session.post_calls)

    def test_unclear_update_does_get_readback_without_post_retry(self) -> None:
        class TimeoutSession(FakeSession):
            def post(self, url: str, **kwargs: object) -> FakeResponse:
                self.post_calls.append(url)
                raise requests.Timeout("simulated timeout")

        session = TimeoutSession()
        client = fake_client(session)
        with patch.dict(os.environ, approved_rank_math_environment(), clear=True):
            result = client.update_post_focus_keyword("POST-001", 21115, expected_slug=DRAFT_SLUG, expected_title=DRAFT_TITLE)
        self.assertEqual("RANK_MATH_FOCUS_KEYWORD_NOT_VERIFIED", result["status"])
        self.assertEqual(1, len(session.post_calls))
        self.assertIn(BRIDGE + "/21115", session.get_calls)

    def test_wrong_post_id_response_is_blocked(self) -> None:
        session = FakeSession()
        session.get = lambda url, **kwargs: FakeResponse(200, {"id": 10095, "capabilities": {"edit_posts": True}}) if "/users/me" in url else FakeResponse(200, {"id": 21109, "status": "draft", "type": "post"})  # type: ignore[method-assign]
        client = fake_client(session)
        with patch.dict(os.environ, approved_rank_math_environment(), clear=True), self.assertRaises(SafetyError):
            client.update_post_focus_keyword("POST-001", 21115, expected_slug=DRAFT_SLUG, expected_title=DRAFT_TITLE)
        self.assertEqual([], session.post_calls)

    def test_rank_math_gate_has_exact_field_and_route_scope(self) -> None:
        config = get_safety_config
        with patch.dict(os.environ, approved_rank_math_environment(), clear=True):
            config().assert_production_rank_math_draft_allowed(
                target=BRIDGE + "/21115",
                post_id=21115,
                post_code="POST-001",
                status="draft",
                fields=PRODUCTION_RANK_MATH_ALLOWED_FIELDS,
            )
            with self.assertRaises(SafetyError):
                config().assert_production_rank_math_draft_allowed(
                    target="https://fuwa.com.vn/wp-json/wp/v2/posts/21115",
                    post_id=21115,
                    post_code="POST-001",
                    status="draft",
                    fields=PRODUCTION_RANK_MATH_ALLOWED_FIELDS,
                )


if __name__ == "__main__":
    unittest.main()
