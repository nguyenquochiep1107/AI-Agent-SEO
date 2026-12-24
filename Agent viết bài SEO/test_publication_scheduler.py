"""Offline tests for Content Plan finalization and its Production safety gates."""

from __future__ import annotations

import os
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import requests

from publication_scheduler import Agent1PublicationScheduler
from safety import (
    PRODUCTION_BATCH_DRAFT_CREATE_FIELDS,
    PRODUCTION_BATCH_RANK_MATH_ALLOWED_FIELDS,
    PRODUCTION_PUBLISH_PAST_DUE_ALLOWED_FIELDS,
    PRODUCTION_SCHEDULE_ALLOWED_FIELDS,
    SafetyConfig,
    SafetyError,
)


PROJECT = Path(__file__).resolve().parent
MANIFEST = "a" * 64


def approved_config(**overrides: object) -> SafetyConfig:
    values: dict[str, object] = {
        "dry_run": True,
        "environment": "production",
        "backup_confirmed": False,
        "write_confirmation": "",
        "production_schedule_only": True,
        "production_schedule_allowed_site": "https://fuwa.com.vn",
        "production_schedule_manifest_sha256": MANIFEST,
        "production_schedule_post_codes": "POST-002",
        "production_schedule_max_per_run": 1,
        "production_publish_past_due_only": True,
        "production_publish_past_due_allowed_site": "https://fuwa.com.vn",
        "production_publish_past_due_manifest_sha256": MANIFEST,
        "production_publish_past_due_post_codes": "POST-001",
        "production_publish_past_due_max_per_run": 1,
        "production_batch_draft_only": True,
        "production_batch_draft_allowed_site": "https://fuwa.com.vn",
        "production_batch_draft_manifest_sha256": MANIFEST,
        "production_batch_draft_post_codes": "POST-004,POST-005",
        "production_batch_draft_max_per_run": 2,
        "production_batch_media_only": True,
        "production_batch_media_allowed_site": "https://fuwa.com.vn",
        "production_batch_media_manifest_sha256": MANIFEST,
        "production_batch_media_post_codes": "POST-004,POST-005",
        "production_batch_media_max_requests": 6,
        "production_batch_rank_math_only": True,
        "production_batch_rank_math_allowed_site": "https://fuwa.com.vn",
        "production_batch_rank_math_manifest_sha256": MANIFEST,
        "production_batch_rank_math_post_codes": "POST-004,POST-005",
        "production_batch_rank_math_max_per_run": 2,
    }
    values.update(overrides)
    return SafetyConfig(**values)  # type: ignore[arg-type]


class ScheduleSafetyTests(unittest.TestCase):
    def test_schedule_allows_only_exact_future_payload_for_manifest_code(self) -> None:
        approved_config().assert_production_schedule_allowed(
            target="https://fuwa.com.vn/wp-json/wp/v2/posts/22000",
            post_id=22000,
            post_code="POST-002",
            scheduled_at=datetime(2026, 11, 10, 9, 0),
            now=datetime(2026, 11, 9, 8, 0),
            fields=PRODUCTION_SCHEDULE_ALLOWED_FIELDS,
            manifest_sha256=MANIFEST,
        )

    def test_schedule_blocks_wrong_manifest_code_payload_or_past_datetime(self) -> None:
        cases = (
            {"post_code": "POST-003"},
            {"fields": {"status"}},
            {"manifest_sha256": "b" * 64},
            {"scheduled_at": datetime(2026, 11, 9, 8, 0)},
            {"target": "https://fuwa.com.vn/wp-json/wp/v2/posts/22001"},
        )
        for changes in cases:
            with self.subTest(changes=changes), self.assertRaises(SafetyError):
                values = {
                    "target": "https://fuwa.com.vn/wp-json/wp/v2/posts/22000",
                    "post_id": 22000,
                    "post_code": "POST-002",
                    "scheduled_at": datetime(2026, 11, 10, 9, 0),
                    "now": datetime(2026, 11, 9, 8, 0),
                    "fields": PRODUCTION_SCHEDULE_ALLOWED_FIELDS,
                    "manifest_sha256": MANIFEST,
                }
                values.update(changes)
                approved_config().assert_production_schedule_allowed(**values)

    def test_past_due_publish_requires_exact_due_code_and_status_only(self) -> None:
        approved_config().assert_production_publish_past_due_allowed(
            target="https://fuwa.com.vn/wp-json/wp/v2/posts/22000",
            post_id=22000,
            post_code="POST-001",
            planned_date=datetime(2026, 11, 7).date(),
            today=datetime(2026, 11, 9).date(),
            fields=PRODUCTION_PUBLISH_PAST_DUE_ALLOWED_FIELDS,
            manifest_sha256=MANIFEST,
        )
        with self.assertRaises(SafetyError):
            approved_config().assert_production_publish_past_due_allowed(
                target="https://fuwa.com.vn/wp-json/wp/v2/posts/22000",
                post_id=22000,
                post_code="POST-001",
                planned_date=datetime(2026, 11, 9).date(),
                today=datetime(2026, 11, 9).date(),
                fields=PRODUCTION_PUBLISH_PAST_DUE_ALLOWED_FIELDS,
                manifest_sha256=MANIFEST,
            )

    def test_batch_draft_create_is_manifest_bound_and_draft_only(self) -> None:
        approved_config().assert_production_batch_draft_allowed(
            target="https://fuwa.com.vn/wp-json/wp/v2/posts",
            post_id=None,
            post_code="POST-004",
            status="draft",
            fields=PRODUCTION_BATCH_DRAFT_CREATE_FIELDS,
            meta={"_fuwa3e_agent1_post_code": "POST-004"},
            manifest_sha256=MANIFEST,
        )
        with self.assertRaises(SafetyError):
            approved_config().assert_production_batch_draft_allowed(
                target="https://fuwa.com.vn/wp-json/wp/v2/posts",
                post_id=None,
                post_code="POST-004",
                status="publish",
                fields=PRODUCTION_BATCH_DRAFT_CREATE_FIELDS,
                meta={"_fuwa3e_agent1_post_code": "POST-004"},
                manifest_sha256=MANIFEST,
            )

    def test_batch_media_allows_only_approved_draft_operations_under_limit(self) -> None:
        config = approved_config()
        config.assert_production_batch_media_allowed(
            target="https://fuwa.com.vn/wp-json/wp/v2/media",
            post_id=22004,
            post_code="POST-004",
            status="draft",
            operation="upload",
            manifest_sha256=MANIFEST,
            request_count=0,
        )
        for change in ({"operation": "delete"}, {"status": "publish"}, {"request_count": 6}, {"post_code": "POST-006"}):
            with self.subTest(change=change), self.assertRaises(SafetyError):
                values = {
                    "target": "https://fuwa.com.vn/wp-json/wp/v2/media",
                    "post_id": 22004,
                    "post_code": "POST-004",
                    "status": "draft",
                    "operation": "upload",
                    "manifest_sha256": MANIFEST,
                    "request_count": 0,
                }
                values.update(change)
                config.assert_production_batch_media_allowed(**values)

    def test_batch_rank_math_is_limited_to_the_private_bridge_and_focus_field(self) -> None:
        config = approved_config()
        config.assert_production_batch_rank_math_allowed(
            target="https://fuwa.com.vn/wp-json/fuwa3e-agent1/v1/seo-meta/22004",
            post_id=22004,
            post_code="POST-004",
            status="draft",
            fields=PRODUCTION_BATCH_RANK_MATH_ALLOWED_FIELDS,
            manifest_sha256=MANIFEST,
            request_count=0,
        )
        with self.assertRaises(SafetyError):
            config.assert_production_batch_rank_math_allowed(
                target="https://fuwa.com.vn/wp-json/wp/v2/posts/22004",
                post_id=22004,
                post_code="POST-004",
                status="draft",
                fields=PRODUCTION_BATCH_RANK_MATH_ALLOWED_FIELDS,
                manifest_sha256=MANIFEST,
                request_count=0,
            )


class FinalizationPlanTests(unittest.TestCase):
    def test_all_content_plan_items_and_dates_are_loaded_in_order(self) -> None:
        scheduler = Agent1PublicationScheduler(PROJECT, now=lambda: datetime(2026, 11, 9, 8, 0))
        posts = scheduler.ordered_plan()
        self.assertEqual(11, len(posts))
        self.assertEqual("POST-001", posts[0].post_code)
        self.assertEqual(datetime(2026, 11, 30).date(), posts[-1].publish_date)
        self.assertNotEqual(scheduler.manifest_sha256(posts), Agent1PublicationScheduler(PROJECT, schedule_time="10:00").manifest_sha256(posts))

    def test_past_due_and_future_items_choose_different_operations(self) -> None:
        scheduler = Agent1PublicationScheduler(PROJECT, now=lambda: datetime(2026, 11, 9, 8, 0))
        posts = {post.post_code: post for post in scheduler.ordered_plan(["POST-001", "POST-002"])}
        self.assertEqual("PUBLISH_PAST_DUE", scheduler.finalization_plan(posts["POST-001"]).action)
        schedule = scheduler.finalization_plan(posts["POST-002"])
        self.assertEqual("SCHEDULE", schedule.action)
        self.assertEqual(datetime(2026, 11, 10, 9, 0), schedule.scheduled_at)


class _Response:
    def __init__(self, status_code: int, payload: object) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> object:
        return self._payload


class _TimeoutSession:
    def __init__(self) -> None:
        self.calls = 0

    def request(self, *args: object, **kwargs: object) -> _Response:
        self.calls += 1
        raise requests.Timeout("simulated unclear finalization")


class NoRetryFinalizationTests(unittest.TestCase):
    def test_unclear_schedule_post_uses_get_verification_without_retry(self) -> None:
        scheduler = Agent1PublicationScheduler(PROJECT, now=lambda: datetime(2026, 11, 9, 8, 0))
        # This test exercises ambiguous schedule reconciliation only.  Use a
        # current Writer package that satisfies the mandatory four-H2 image
        # contract rather than a legacy POST-002 artifact created before it.
        item = scheduler.publisher.prepare("POST-004")
        posts = scheduler.ordered_plan(["POST-002"])
        manifest = scheduler.manifest_sha256(posts)
        session = _TimeoutSession()
        scheduler.preflight = lambda **kwargs: {  # type: ignore[method-assign]
            "ready": True,
            "manifest_sha256": manifest,
            "post_codes": ["POST-002"],
            "items": [],
        }
        scheduler._draft_for_plan = lambda *args, **kwargs: (item, {}, 22000, {}, 681)  # type: ignore[method-assign]
        scheduler._verify_finalized = lambda *args, **kwargs: {  # type: ignore[method-assign]
            "post": {"id": 22000, "status": "future", "slug": item.identity.slug},
        }
        env = {
            "WP_BASE_URL": "https://fuwa.com.vn",
            "DRY_RUN": "true",
            "WP_ENVIRONMENT": "production",
            "PRODUCTION_SCHEDULE_ONLY": "true",
            "PRODUCTION_SCHEDULE_ALLOWED_SITE": "https://fuwa.com.vn",
            "PRODUCTION_SCHEDULE_MANIFEST_SHA256": manifest,
            "PRODUCTION_SCHEDULE_POST_CODES": "POST-002",
            "PRODUCTION_SCHEDULE_MAX_PER_RUN": "1",
        }
        with patch.dict(os.environ, env, clear=True):
            result = scheduler.finalize(session=session, post_codes=["POST-002"])  # type: ignore[arg-type]
        self.assertEqual("BATCH_FINALIZED", result["status"])
        self.assertTrue(result["results"][0]["ambiguous_post_reconciled"])
        self.assertEqual(1, session.calls)


if __name__ == "__main__":
    unittest.main()
