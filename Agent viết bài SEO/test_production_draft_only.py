"""Offline tests for the narrowly scoped Production Draft exception."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

from publisher_preview_draft import (
    DEFAULT_DRAFT,
    POST_ID,
    api_call,
    exact_title_matches,
    markdown_to_wordpress,
    parse_draft_source,
    redact_secrets,
)
from safety import (
    PRODUCTION_AGENT1_POST_CODE_META_KEY,
    PRODUCTION_DRAFT_ALLOWED_FIELDS,
    SafetyConfig,
    SafetyError,
    get_safety_config,
    load_project_env,
)


def approved_config(**overrides: object) -> SafetyConfig:
    values: dict[str, object] = {
        "dry_run": True,
        "environment": "production",
        "backup_confirmed": False,
        "write_confirmation": "",
        "production_draft_only": True,
        "production_draft_confirmation": POST_ID,
        "production_draft_allowed_site": "https://fuwa.com.vn",
        "production_draft_max_per_run": 1,
    }
    values.update(overrides)
    return SafetyConfig(**values)  # type: ignore[arg-type]


class ProductionDraftSafetyTests(unittest.TestCase):
    def test_default_configuration_denies_production_draft(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            config = get_safety_config()
        self.assertTrue(config.dry_run)
        self.assertFalse(config.production_draft_only)
        with self.assertRaises(SafetyError):
            config.assert_production_draft_allowed(
                target="https://fuwa.com.vn/wp-json/wp/v2/posts",
                post_id=POST_ID,
                status="draft",
                fields=PRODUCTION_DRAFT_ALLOWED_FIELDS,
                meta={PRODUCTION_AGENT1_POST_CODE_META_KEY: POST_ID},
            )

    def test_generic_write_gate_remains_blocked(self) -> None:
        with self.assertRaisesRegex(SafetyError, "DRY_RUN=true"):
            approved_config().assert_write_allowed(
                target="https://fuwa.com.vn/wp-json/wp/v2/posts",
                fields={"title"},
                allowed_fields={"title"},
            )

    def test_approved_exact_draft_is_allowed_by_special_gate(self) -> None:
        approved_config().assert_production_draft_allowed(
            target="https://fuwa.com.vn/wp-json/wp/v2/posts",
            post_id=POST_ID,
            status="draft",
            fields=PRODUCTION_DRAFT_ALLOWED_FIELDS,
            meta={PRODUCTION_AGENT1_POST_CODE_META_KEY: POST_ID},
        )

    def test_wrong_site_is_blocked(self) -> None:
        with self.assertRaises(SafetyError):
            approved_config().assert_production_draft_allowed(
                target="https://example.com/wp-json/wp/v2/posts",
                post_id=POST_ID,
                status="draft",
                fields=PRODUCTION_DRAFT_ALLOWED_FIELDS,
                meta={PRODUCTION_AGENT1_POST_CODE_META_KEY: POST_ID},
            )

    def test_wrong_wordpress_endpoint_is_blocked(self) -> None:
        with self.assertRaises(SafetyError):
            approved_config().assert_production_draft_allowed(
                target="https://fuwa.com.vn/wp-json/wp/v2/categories",
                post_id=POST_ID,
                status="draft",
                fields=PRODUCTION_DRAFT_ALLOWED_FIELDS,
                meta={PRODUCTION_AGENT1_POST_CODE_META_KEY: POST_ID},
            )

    def test_process_environment_overrides_dotenv_defaults(self) -> None:
        with patch.dict(os.environ, {"PRODUCTION_DRAFT_ONLY": "true", "PRODUCTION_DRAFT_CONFIRMATION": POST_ID}, clear=True):
            load_project_env(Path(__file__).resolve().parent)
            self.assertTrue(get_safety_config().production_draft_only)
            self.assertEqual(POST_ID, get_safety_config().production_draft_confirmation)

    def test_wrong_article_id_is_blocked(self) -> None:
        with self.assertRaises(SafetyError):
            approved_config().assert_production_draft_allowed(
                target="https://fuwa.com.vn/wp-json/wp/v2/posts",
                post_id="POST-002",
                status="draft",
                fields=PRODUCTION_DRAFT_ALLOWED_FIELDS,
            )

    def test_non_draft_payload_is_blocked(self) -> None:
        with self.assertRaises(SafetyError):
            approved_config().assert_production_draft_allowed(
                target="https://fuwa.com.vn/wp-json/wp/v2/posts",
                post_id=POST_ID,
                status="publish",
                fields=PRODUCTION_DRAFT_ALLOWED_FIELDS,
                meta={PRODUCTION_AGENT1_POST_CODE_META_KEY: POST_ID},
            )

    def test_forbidden_fields_are_blocked(self) -> None:
        with self.assertRaises(SafetyError):
            approved_config().assert_production_draft_allowed(
                target="https://fuwa.com.vn/wp-json/wp/v2/posts",
                post_id=POST_ID,
                status="draft",
                fields=PRODUCTION_DRAFT_ALLOWED_FIELDS | {"excerpt"},
                meta={PRODUCTION_AGENT1_POST_CODE_META_KEY: POST_ID},
            )

    def test_post_code_binding_must_match_the_approved_code(self) -> None:
        with self.assertRaisesRegex(SafetyError, "bind only"):
            approved_config().assert_production_draft_allowed(
                target="https://fuwa.com.vn/wp-json/wp/v2/posts",
                post_id=POST_ID,
                status="draft",
                fields=PRODUCTION_DRAFT_ALLOWED_FIELDS,
                meta={PRODUCTION_AGENT1_POST_CODE_META_KEY: "POST-002"},
            )

    def test_second_post_in_same_run_is_blocked(self) -> None:
        with self.assertRaises(SafetyError):
            approved_config().assert_production_draft_allowed(
                target="https://fuwa.com.vn/wp-json/wp/v2/posts",
                post_id=POST_ID,
                status="draft",
                fields=PRODUCTION_DRAFT_ALLOWED_FIELDS,
                meta={PRODUCTION_AGENT1_POST_CODE_META_KEY: POST_ID},
                request_count=1,
            )

    def test_confirmation_and_opt_in_are_required(self) -> None:
        for changes in (
            {"production_draft_only": False},
            {"production_draft_confirmation": "POST-002"},
            {"production_draft_allowed_site": "https://fuwa.example"},
            {"production_draft_max_per_run": 2},
        ):
            with self.subTest(changes=changes), self.assertRaises(SafetyError):
                approved_config(**changes).assert_production_draft_allowed(
                    target="https://fuwa.com.vn/wp-json/wp/v2/posts",
                    post_id=POST_ID,
                    status="draft",
                    fields=PRODUCTION_DRAFT_ALLOWED_FIELDS,
                    meta={PRODUCTION_AGENT1_POST_CODE_META_KEY: POST_ID},
                )


class PublisherPreviewBehaviorTests(unittest.TestCase):
    def test_source_metadata_is_not_in_wordpress_body(self) -> None:
        title, body, slug = parse_draft_source(Path(DEFAULT_DRAFT))
        content = markdown_to_wordpress(body)
        self.assertEqual(slug, "eco-enzyme-fuwa3e-thanh-phan")
        self.assertIn("Eco Enzyme FUWA3E là gì?", title)
        self.assertIn("<h2", content)
        self.assertIn("<h3", content)
        self.assertIn("<table>", content)
        self.assertIn("<ul>", content)
        self.assertIn("<a href=", content)
        self.assertNotIn("SEO Title", content)
        self.assertNotIn("Trạng thái kiểm thử", content)

    def test_exact_title_match_is_a_duplicate_candidate(self) -> None:
        posts = [
            {"id": 123, "title": {"rendered": "Other title"}},
            {"id": 124, "title": {"rendered": "Target title"}},
        ]
        self.assertEqual([124], [item["id"] for item in exact_title_matches(posts, "Target title")])

    def test_ambiguous_request_is_not_retried(self) -> None:
        class TimeoutSession:
            def __init__(self) -> None:
                self.calls = 0

            def request(self, *args: object, **kwargs: object) -> object:
                self.calls += 1
                raise requests.Timeout("simulated timeout")

        session = TimeoutSession()
        with self.assertRaises(Exception):
            api_call(session, "POST", "https://fuwa.com.vn/wp-json/wp/v2/posts")  # type: ignore[arg-type]
        self.assertEqual(session.calls, 1)

    def test_error_redaction_does_not_expose_credentials(self) -> None:
        message = redact_secrets("user=seo password=secret", "seo", "secret")
        self.assertNotIn("seo", message)
        self.assertNotIn("secret", message)
        self.assertIn("[REDACTED]", message)


if __name__ == "__main__":
    unittest.main()
