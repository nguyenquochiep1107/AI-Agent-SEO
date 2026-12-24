"""Shared safety gates for future write tests.

Every write path must call ``get_safety_config().assert_write_allowed`` before
issuing a POST, PUT, PATCH, or DELETE. The default is always DRY_RUN=true.
"""

from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlparse

from dotenv import load_dotenv


ALLOWED_RANK_MATH_FIELDS = {
    "rank_math_focus_keyword",
    "rank_math_title",
    "rank_math_description",
}
ALLOWED_PRODUCT_UPDATE_FIELDS = {"description", "short_description"}
PRODUCTION_DRAFT_SITE = "https://fuwa.com.vn"
PRODUCTION_AGENT1_POST_CODE_META_KEY = "_fuwa3e_agent1_post_code"
PRODUCTION_AGENT1_BINDING_FIELDS = {"meta"}
PRODUCTION_DRAFT_ALLOWED_FIELDS = {
    "title",
    "content",
    "slug",
    "status",
    "categories",
    "meta",
}
PRODUCTION_DRAFT_UPDATE_FIELDS = {
    "title",
    "content",
    "slug",
    "status",
    "categories",
}
PRODUCTION_RANK_MATH_ALLOWED_FIELDS = {"rank_math_focus_keyword"}
PRODUCTION_RANK_MATH_ROUTE = "/wp-json/fuwa3e-agent1/v1/seo-meta"
PRODUCTION_MEDIA_ALLOWED_OPERATIONS = {"upload", "attach", "content"}
PRODUCTION_SCHEDULE_ALLOWED_FIELDS = {"status", "date"}
PRODUCTION_PUBLISH_PAST_DUE_ALLOWED_FIELDS = {"status"}
PRODUCTION_BATCH_DRAFT_CREATE_FIELDS = PRODUCTION_DRAFT_ALLOWED_FIELDS
PRODUCTION_BATCH_DRAFT_UPDATE_FIELDS = PRODUCTION_DRAFT_UPDATE_FIELDS
PRODUCTION_BATCH_MEDIA_ALLOWED_OPERATIONS = PRODUCTION_MEDIA_ALLOWED_OPERATIONS
PRODUCTION_SCHEDULED_MEDIA_ALLOWED_OPERATIONS = PRODUCTION_MEDIA_ALLOWED_OPERATIONS
PRODUCTION_INTERNAL_LINK_REPAIR_ALLOWED_FIELDS = {"content"}
PRODUCTION_BATCH_RANK_MATH_ALLOWED_FIELDS = PRODUCTION_RANK_MATH_ALLOWED_FIELDS


class SafetyError(RuntimeError):
    """Raised when a write is not explicitly approved by the safety gates."""


def env_flag(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _get_env_int(name: str, default: int = 0) -> int:
    try:
        return int(os.getenv(name, str(default)).strip() or str(default))
    except ValueError:
        return default


@dataclass(frozen=True)
class SafetyConfig:
    dry_run: bool
    environment: str
    backup_confirmed: bool
    write_confirmation: str
    production_draft_only: bool = False
    production_draft_confirmation: str = ""
    production_draft_allowed_site: str = ""
    production_draft_max_per_run: int = 0
    production_draft_update_only: bool = False
    production_draft_update_confirmation: str = ""
    production_draft_update_allowed_site: str = ""
    production_draft_update_max_per_run: int = 0
    production_rank_math_draft_only: bool = False
    production_rank_math_confirmation: str = ""
    production_rank_math_allowed_site: str = ""
    production_rank_math_max_per_run: int = 0
    production_agent1_binding_only: bool = False
    production_agent1_binding_confirmation: str = ""
    production_agent1_binding_post_id: int = 0
    production_agent1_binding_max_per_run: int = 0
    production_media_draft_only: bool = False
    production_media_confirmation: str = ""
    production_media_allowed_site: str = ""
    production_media_max_per_run: int = 0
    production_schedule_only: bool = False
    production_schedule_allowed_site: str = ""
    production_schedule_manifest_sha256: str = ""
    production_schedule_post_codes: str = ""
    production_schedule_max_per_run: int = 0
    production_publish_past_due_only: bool = False
    production_publish_past_due_allowed_site: str = ""
    production_publish_past_due_manifest_sha256: str = ""
    production_publish_past_due_post_codes: str = ""
    production_publish_past_due_max_per_run: int = 0
    production_batch_draft_only: bool = False
    production_batch_draft_allowed_site: str = ""
    production_batch_draft_manifest_sha256: str = ""
    production_batch_draft_post_codes: str = ""
    production_batch_draft_max_per_run: int = 0
    production_batch_media_only: bool = False
    production_batch_media_allowed_site: str = ""
    production_batch_media_manifest_sha256: str = ""
    production_batch_media_post_codes: str = ""
    production_batch_media_max_requests: int = 0
    production_scheduled_media_only: bool = False
    production_scheduled_media_allowed_site: str = ""
    production_scheduled_media_manifest_sha256: str = ""
    production_scheduled_media_post_codes: str = ""
    production_scheduled_media_max_requests: int = 0
    production_internal_link_repair_only: bool = False
    production_internal_link_repair_allowed_site: str = ""
    production_internal_link_repair_manifest_sha256: str = ""
    production_internal_link_repair_post_codes: str = ""
    production_internal_link_repair_max_requests: int = 0
    production_batch_rank_math_only: bool = False
    production_batch_rank_math_allowed_site: str = ""
    production_batch_rank_math_manifest_sha256: str = ""
    production_batch_rank_math_post_codes: str = ""
    production_batch_rank_math_max_per_run: int = 0

    def assert_write_allowed(self, *, target: str, fields: set[str], allowed_fields: set[str]) -> None:
        if self.dry_run:
            raise SafetyError("DRY_RUN=true blocks all write requests")
        if self.environment != "staging":
            raise SafetyError("write tests require WP_ENVIRONMENT=staging")
        if not self.backup_confirmed:
            raise SafetyError("write tests require BACKUP_CONFIRMED=true")
        if self.write_confirmation != "YES":
            raise SafetyError("write tests require WRITE_CONFIRMATION=YES")
        if not fields:
            raise SafetyError(f"no writable fields were selected for {target}")
        unknown = fields - allowed_fields
        if unknown:
            raise SafetyError(f"fields are outside the allowlist: {sorted(unknown)}")

    def assert_production_draft_allowed(
        self,
        *,
        target: str,
        post_id: str,
        status: str,
        fields: set[str],
        meta: Mapping[str, Any] | None = None,
        request_count: int = 0,
    ) -> None:
        """Allow exactly one explicitly approved, draft-only Production POST.

        This is deliberately separate from ``assert_write_allowed``. The normal
        write gate remains unchanged and continues to reject every Production
        write. This narrow exception still requires DRY_RUN=true, exact site,
        exact approval code, exact payload fields, and a zero POST count.
        """
        if not self.production_draft_only:
            raise SafetyError("PRODUCTION_DRAFT_ONLY=true is required")
        if not self.dry_run:
            raise SafetyError("production draft requires DRY_RUN=true")
        if self.environment != "production":
            raise SafetyError("production draft requires WP_ENVIRONMENT=production")
        if self.production_draft_allowed_site.rstrip("/") != PRODUCTION_DRAFT_SITE:
            raise SafetyError("production draft allowlist must be exactly https://fuwa.com.vn")
        target_url = urlparse(target)
        allowed_url = urlparse(PRODUCTION_DRAFT_SITE)
        if target_url.scheme != "https" or target_url.netloc.lower() != allowed_url.netloc.lower():
            raise SafetyError("production draft target must use HTTPS on fuwa.com.vn")
        if target_url.path.rstrip("/") != "/wp-json/wp/v2/posts" or target_url.query or target_url.fragment:
            raise SafetyError("production draft target must be exactly the WordPress Posts collection endpoint")
        if not re.fullmatch(r"POST-[0-9]{3,}", post_id):
            raise SafetyError("production draft approval requires a valid Agent 1 post code")
        if self.production_draft_confirmation != post_id:
            raise SafetyError("production draft confirmation must match the exact post code")
        if status != "draft":
            raise SafetyError("production draft payload must use status=draft")
        if fields != PRODUCTION_DRAFT_ALLOWED_FIELDS:
            raise SafetyError(
                "production draft payload fields must be exactly: "
                f"{sorted(PRODUCTION_DRAFT_ALLOWED_FIELDS)}"
            )
        expected_meta = {PRODUCTION_AGENT1_POST_CODE_META_KEY: post_id}
        if not isinstance(meta, Mapping) or dict(meta) != expected_meta:
            raise SafetyError("production Draft must bind only its exact Agent 1 post code")
        if self.production_draft_max_per_run != 1:
            raise SafetyError("production draft limit must be exactly one POST per run")
        if request_count != 0:
            raise SafetyError("production draft POST has already been attempted in this run")

    def assert_production_draft_update_allowed(
        self,
        *,
        target: str,
        post_id: int | None,
        post_code: str,
        status: str,
        fields: set[str],
        request_count: int = 0,
    ) -> None:
        """Allow one explicitly approved update to one verified Draft Post."""
        if not self.production_draft_update_only:
            raise SafetyError("PRODUCTION_DRAFT_UPDATE_ONLY=true is required")
        if not self.dry_run:
            raise SafetyError("production Draft update requires DRY_RUN=true")
        if self.environment != "production":
            raise SafetyError("production Draft update requires WP_ENVIRONMENT=production")
        if self.production_draft_update_allowed_site.rstrip("/") != PRODUCTION_DRAFT_SITE:
            raise SafetyError("production Draft update allowlist must be exactly https://fuwa.com.vn")
        target_url = urlparse(target)
        allowed_url = urlparse(PRODUCTION_DRAFT_SITE)
        if target_url.scheme != "https" or target_url.netloc.lower() != allowed_url.netloc.lower():
            raise SafetyError("production Draft update target must use HTTPS on fuwa.com.vn")
        expected_path = f"/wp-json/wp/v2/posts/{int(post_id)}"
        if target_url.path.rstrip("/") != expected_path:
            raise SafetyError("Draft update target is outside the Post endpoint")
        if int(post_id) <= 0 or not re.fullmatch(r"POST-[0-9]{3,}", post_code):
            raise SafetyError("Draft update requires a valid Post ID and Agent 1 post code")
        if self.production_draft_update_confirmation != post_code:
            raise SafetyError("Draft update confirmation must match the exact post code")
        if status != "draft":
            raise SafetyError("Draft update is limited to an existing Draft Post")
        if not fields or not fields.issubset(PRODUCTION_DRAFT_UPDATE_FIELDS):
            raise SafetyError("Draft update contains fields outside the safe allowlist")
        if "status" in fields and status != "draft":
            raise SafetyError("Draft update cannot change status away from draft")
        if self.production_draft_update_max_per_run != 1:
            raise SafetyError("production Draft update limit must be exactly one request per run")
        if request_count != 0:
            raise SafetyError("production Draft update has already been attempted in this run")

    def assert_production_rank_math_draft_allowed(
        self,
        *,
        target: str,
        post_id: int,
        post_code: str,
        status: str,
        fields: set[str],
        request_count: int = 0,
    ) -> None:
        """Allow one explicitly approved Rank Math focus-keyword update only.

        This gate is disabled by default and is independent from both the
        generic staging write gate and the one-time Post creation gate. It is
        intentionally limited to the private FUWA3E bridge route, one verified
        Draft Post, and one allowlisted metadata field.
        """
        self.assert_production_rank_math_draft_opt_in(post_code=post_code)
        target_url = urlparse(target)
        allowed_url = urlparse(PRODUCTION_DRAFT_SITE)
        if target_url.scheme != "https" or target_url.netloc.lower() != allowed_url.netloc.lower():
            raise SafetyError("production Rank Math target must use HTTPS on fuwa.com.vn")
        expected_path = f"{PRODUCTION_RANK_MATH_ROUTE}/{int(post_id)}"
        if target_url.path.rstrip("/") != expected_path:
            raise SafetyError("Rank Math target is outside the private seo-meta route")
        if int(post_id) <= 0:
            raise SafetyError("Rank Math Post ID must be a positive integer")
        if status != "draft":
            raise SafetyError("Rank Math update is limited to Draft Posts")
        if fields != PRODUCTION_RANK_MATH_ALLOWED_FIELDS:
            raise SafetyError("Rank Math update is limited to rank_math_focus_keyword")
        if self.production_rank_math_max_per_run != 1:
            raise SafetyError("production Rank Math limit must be exactly one request per run")
        if request_count != 0:
            raise SafetyError("Rank Math update has already been attempted in this run")

    def assert_production_rank_math_draft_opt_in(self, *, post_code: str) -> None:
        """Validate a one-run Rank Math opt-in before a Draft write starts.

        This preflight deliberately has no Post ID or endpoint argument. It is
        used by the shared Publisher to fail before Draft creation when a
        verified Focus Keyword is required in the same run. The later write
        gate still validates the exact bridge route and Post ID.
        """
        if not self.production_rank_math_draft_only:
            raise SafetyError("PRODUCTION_RANK_MATH_DRAFT_ONLY=true is required")
        if not self.dry_run:
            raise SafetyError("production Rank Math update requires DRY_RUN=true")
        if self.environment != "production":
            raise SafetyError("production Rank Math update requires WP_ENVIRONMENT=production")
        if self.production_rank_math_allowed_site.rstrip("/") != PRODUCTION_DRAFT_SITE:
            raise SafetyError("production Rank Math allowlist must be exactly https://fuwa.com.vn")
        if not re.fullmatch(r"POST-[0-9]{3,}", post_code):
            raise SafetyError("Rank Math update requires a valid Agent 1 post code")
        if self.production_rank_math_confirmation != post_code:
            raise SafetyError("Rank Math confirmation must match the exact post code")
        if self.production_rank_math_max_per_run != 1:
            raise SafetyError("production Rank Math limit must be exactly one request per run")

    def assert_production_agent1_binding_allowed(
        self,
        *,
        target: str,
        post_id: int,
        post_code: str,
        status: str,
        fields: set[str],
        meta: Mapping[str, Any],
        request_count: int = 0,
    ) -> None:
        """Allow one exact Agent 1 identity binding on one verified Draft."""
        if not self.production_agent1_binding_only:
            raise SafetyError("PRODUCTION_AGENT1_BINDING_ONLY=true is required")
        if not self.dry_run:
            raise SafetyError("Agent 1 binding requires DRY_RUN=true")
        if self.environment != "production":
            raise SafetyError("Agent 1 binding requires WP_ENVIRONMENT=production")
        target_url = urlparse(target)
        allowed_url = urlparse(PRODUCTION_DRAFT_SITE)
        if target_url.scheme != "https" or target_url.netloc.lower() != allowed_url.netloc.lower():
            raise SafetyError("Agent 1 binding target must use HTTPS on fuwa.com.vn")
        if target_url.path.rstrip("/") != f"/wp-json/wp/v2/posts/{int(post_id)}" or target_url.query or target_url.fragment:
            raise SafetyError("Agent 1 binding target must be the exact WordPress Post endpoint")
        if int(post_id) <= 0 or self.production_agent1_binding_post_id != int(post_id):
            raise SafetyError("Agent 1 binding Post ID must match the one-time confirmation")
        if not re.fullmatch(r"POST-[0-9]{3,}", post_code):
            raise SafetyError("Agent 1 binding requires a valid Content Plan code")
        if self.production_agent1_binding_confirmation != post_code:
            raise SafetyError("Agent 1 binding confirmation must match the exact post code")
        if status != "draft":
            raise SafetyError("Agent 1 binding is limited to an existing Draft")
        if fields != PRODUCTION_AGENT1_BINDING_FIELDS:
            raise SafetyError("Agent 1 binding may update only the registered meta field")
        if dict(meta) != {PRODUCTION_AGENT1_POST_CODE_META_KEY: post_code}:
            raise SafetyError("Agent 1 binding metadata must contain only the confirmed post code")
        if self.production_agent1_binding_max_per_run != 1:
            raise SafetyError("Agent 1 binding limit must be exactly one POST per run")
        if request_count != 0:
            raise SafetyError("Agent 1 binding POST has already been attempted in this run")

    def assert_production_media_draft_allowed(
        self,
        *,
        target: str,
        post_id: int,
        post_code: str,
        status: str,
        operation: str,
        request_count: int = 0,
    ) -> None:
        """Allow one explicitly approved Media upload/attachment operation."""
        if not self.production_media_draft_only:
            raise SafetyError("PRODUCTION_MEDIA_DRAFT_ONLY=true is required")
        if not self.dry_run:
            raise SafetyError("production Media operation requires DRY_RUN=true")
        if self.environment != "production":
            raise SafetyError("production Media operation requires WP_ENVIRONMENT=production")
        if self.production_media_allowed_site.rstrip("/") != PRODUCTION_DRAFT_SITE:
            raise SafetyError("production Media allowlist must be exactly https://fuwa.com.vn")
        target_url = urlparse(target)
        allowed_url = urlparse(PRODUCTION_DRAFT_SITE)
        if target_url.scheme != "https" or target_url.netloc.lower() != allowed_url.netloc.lower():
            raise SafetyError("production Media target must use HTTPS on fuwa.com.vn")
        allowed_paths = {"/wp-json/wp/v2/media", f"/wp-json/wp/v2/posts/{int(post_id)}"}
        if target_url.path.rstrip("/") not in allowed_paths:
            raise SafetyError("Media target is outside the approved Media/Post endpoints")
        if int(post_id) <= 0 or not re.fullmatch(r"POST-[0-9]{3,}", post_code):
            raise SafetyError("Media operation requires a valid Post ID and Agent 1 post code")
        if self.production_media_confirmation != post_code:
            raise SafetyError("Media confirmation must match the exact post code")
        if status != "draft":
            raise SafetyError("Media operation is limited to a Draft Post")
        if operation not in PRODUCTION_MEDIA_ALLOWED_OPERATIONS:
            raise SafetyError("Media operation is outside the approved allowlist")
        if self.production_media_max_per_run <= 0 or request_count >= self.production_media_max_per_run:
            raise SafetyError("production Media request limit was reached")

    @staticmethod
    def _approved_batch_codes(value: str, *, label: str) -> set[str]:
        codes = {part.strip() for part in value.split(",") if part.strip()}
        if not codes or any(not re.fullmatch(r"POST-[0-9]{3,}", code) for code in codes):
            raise SafetyError(f"{label} must contain one or more valid Agent 1 post codes")
        return codes

    @staticmethod
    def _assert_exact_post_target(target: str, post_id: int, *, operation: str) -> None:
        target_url = urlparse(target)
        allowed_url = urlparse(PRODUCTION_DRAFT_SITE)
        if target_url.scheme != "https" or target_url.netloc.lower() != allowed_url.netloc.lower():
            raise SafetyError(f"production {operation} target must use HTTPS on fuwa.com.vn")
        if target_url.path.rstrip("/") != f"/wp-json/wp/v2/posts/{int(post_id)}" or target_url.query or target_url.fragment:
            raise SafetyError(f"production {operation} target must be the exact WordPress Post endpoint")

    def _assert_batch_scope(
        self,
        *,
        enabled: bool,
        allowed_site: str,
        configured_manifest_sha256: str,
        configured_post_codes: str,
        configured_max_per_run: int,
        manifest_sha256: str,
        post_code: str,
        post_id: int,
        target: str,
        request_count: int,
        operation: str,
    ) -> None:
        if not enabled:
            raise SafetyError(f"PRODUCTION_{operation.upper()}_ONLY=true is required")
        if not self.dry_run:
            raise SafetyError(f"production {operation} requires DRY_RUN=true")
        if self.environment != "production":
            raise SafetyError(f"production {operation} requires WP_ENVIRONMENT=production")
        if allowed_site.rstrip("/") != PRODUCTION_DRAFT_SITE:
            raise SafetyError(f"production {operation} allowlist must be exactly https://fuwa.com.vn")
        if not re.fullmatch(r"[0-9a-f]{64}", configured_manifest_sha256):
            raise SafetyError(f"production {operation} requires a valid manifest SHA-256 opt-in")
        if configured_manifest_sha256 != manifest_sha256:
            raise SafetyError(f"production {operation} manifest does not match the current Content Plan batch")
        codes = self._approved_batch_codes(configured_post_codes, label=f"PRODUCTION_{operation.upper()}_POST_CODES")
        if post_code not in codes:
            raise SafetyError(f"production {operation} post code is outside the approved batch")
        if configured_max_per_run != len(codes):
            raise SafetyError(f"production {operation} maximum must exactly match approved Post-code count")
        if request_count < 0 or request_count >= configured_max_per_run:
            raise SafetyError(f"production {operation} request limit was reached")
        if post_id is None:
            target_url = urlparse(target)
            allowed_url = urlparse(PRODUCTION_DRAFT_SITE)
            if target_url.scheme != "https" or target_url.netloc.lower() != allowed_url.netloc.lower():
                raise SafetyError(f"production {operation} target must use HTTPS on fuwa.com.vn")
            if target_url.path.rstrip("/") != "/wp-json/wp/v2/posts" or target_url.query or target_url.fragment:
                raise SafetyError(f"production {operation} target must be the WordPress Posts collection endpoint")
        else:
            if int(post_id) <= 0:
                raise SafetyError(f"production {operation} requires a positive WordPress Post ID")
            self._assert_exact_post_target(target, int(post_id), operation=operation)

    def assert_production_batch_draft_allowed(
        self,
        *,
        target: str,
        post_id: int | None,
        post_code: str,
        status: str,
        fields: set[str],
        meta: Mapping[str, Any] | None,
        manifest_sha256: str,
        request_count: int = 0,
    ) -> None:
        """Allow a manifest-bound create/update that remains strictly Draft."""
        self._assert_batch_scope(
            enabled=self.production_batch_draft_only,
            allowed_site=self.production_batch_draft_allowed_site,
            configured_manifest_sha256=self.production_batch_draft_manifest_sha256,
            configured_post_codes=self.production_batch_draft_post_codes,
            configured_max_per_run=self.production_batch_draft_max_per_run,
            manifest_sha256=manifest_sha256,
            post_code=post_code,
            post_id=post_id,
            target=target,
            request_count=request_count,
            operation="batch_draft",
        )
        if status != "draft":
            raise SafetyError("batch Draft payload must use status=draft")
        if post_id is None:
            expected_meta = {PRODUCTION_AGENT1_POST_CODE_META_KEY: post_code}
            if fields != PRODUCTION_BATCH_DRAFT_CREATE_FIELDS or dict(meta or {}) != expected_meta:
                raise SafetyError("batch Draft creation payload is outside the exact allowlist")
        elif fields != PRODUCTION_BATCH_DRAFT_UPDATE_FIELDS or meta is not None:
            raise SafetyError("batch Draft update payload is outside the exact allowlist")

    def assert_production_batch_media_allowed(
        self,
        *,
        target: str,
        post_id: int,
        post_code: str,
        status: str,
        operation: str,
        manifest_sha256: str,
        request_count: int = 0,
    ) -> None:
        """Allow a manifest-bound Media request for an already verified Draft.

        A batch image normally needs up to three writes (upload, inline
        content, featured attachment), so its bounded request limit is kept
        separate from the number of approved Posts.  The caller must still
        supply one of the exact approved codes on every write.
        """
        self._assert_batch_scope(
            enabled=self.production_batch_media_only,
            allowed_site=self.production_batch_media_allowed_site,
            configured_manifest_sha256=self.production_batch_media_manifest_sha256,
            configured_post_codes=self.production_batch_media_post_codes,
            configured_max_per_run=len(self._approved_batch_codes(
                self.production_batch_media_post_codes,
                label="PRODUCTION_BATCH_MEDIA_POST_CODES",
            )),
            manifest_sha256=manifest_sha256,
            post_code=post_code,
            post_id=post_id,
            target=f"{PRODUCTION_DRAFT_SITE}/wp-json/wp/v2/posts/{int(post_id)}",
            request_count=0,
            operation="batch_media",
        )
        codes = self._approved_batch_codes(
            self.production_batch_media_post_codes,
            label="PRODUCTION_BATCH_MEDIA_POST_CODES",
        )
        if status != "draft":
            raise SafetyError("batch Media is limited to Draft Posts")
        if operation not in PRODUCTION_BATCH_MEDIA_ALLOWED_OPERATIONS:
            raise SafetyError("batch Media operation is outside the safe allowlist")
        if self.production_batch_media_max_requests <= 0:
            raise SafetyError("batch Media requires a positive request limit")
        if self.production_batch_media_max_requests > len(codes) * 3:
            raise SafetyError("batch Media request limit cannot exceed three writes per approved Post")
        if request_count < 0 or request_count >= self.production_batch_media_max_requests:
            raise SafetyError("batch Media request limit was reached")
        target_url = urlparse(target)
        if target_url.path.rstrip("/") not in {"/wp-json/wp/v2/media", f"/wp-json/wp/v2/posts/{int(post_id)}"}:
            raise SafetyError("batch Media target is outside the approved Media/Post endpoints")

    def assert_production_batch_rank_math_allowed(
        self,
        *,
        target: str,
        post_id: int,
        post_code: str,
        status: str,
        fields: set[str],
        manifest_sha256: str,
        request_count: int = 0,
    ) -> None:
        """Allow one manifest-bound Focus Keyword update per approved Draft."""
        self._assert_batch_scope(
            enabled=self.production_batch_rank_math_only,
            allowed_site=self.production_batch_rank_math_allowed_site,
            configured_manifest_sha256=self.production_batch_rank_math_manifest_sha256,
            configured_post_codes=self.production_batch_rank_math_post_codes,
            configured_max_per_run=self.production_batch_rank_math_max_per_run,
            manifest_sha256=manifest_sha256,
            post_code=post_code,
            post_id=post_id,
            target=f"{PRODUCTION_DRAFT_SITE}/wp-json/wp/v2/posts/{int(post_id)}",
            request_count=request_count,
            operation="batch_rank_math",
        )
        target_url = urlparse(target)
        allowed_url = urlparse(PRODUCTION_DRAFT_SITE)
        if target_url.scheme != "https" or target_url.netloc.lower() != allowed_url.netloc.lower():
            raise SafetyError("batch Rank Math target must use HTTPS on fuwa.com.vn")
        if target_url.path.rstrip("/") != f"{PRODUCTION_RANK_MATH_ROUTE}/{int(post_id)}":
            raise SafetyError("batch Rank Math target is outside the private seo-meta route")
        if status != "draft":
            raise SafetyError("batch Rank Math is limited to Draft Posts")
        if fields != PRODUCTION_BATCH_RANK_MATH_ALLOWED_FIELDS:
            raise SafetyError("batch Rank Math may update only rank_math_focus_keyword")

    def assert_production_scheduled_media_allowed(
        self,
        *,
        target: str,
        post_id: int,
        post_code: str,
        status: str,
        operation: str,
        manifest_sha256: str,
        request_count: int = 0,
    ) -> None:
        """Allow only Media enrichment of an already verified Scheduled Post.

        This is intentionally separate from both Draft Media and Schedule
        gates. It cannot alter status/date/title/slug/category or any metadata.
        """
        codes = self._approved_batch_codes(
            self.production_scheduled_media_post_codes,
            label="PRODUCTION_SCHEDULED_MEDIA_POST_CODES",
        )
        self._assert_batch_scope(
            enabled=self.production_scheduled_media_only,
            allowed_site=self.production_scheduled_media_allowed_site,
            configured_manifest_sha256=self.production_scheduled_media_manifest_sha256,
            configured_post_codes=self.production_scheduled_media_post_codes,
            configured_max_per_run=len(codes),
            manifest_sha256=manifest_sha256,
            post_code=post_code,
            post_id=post_id,
            target=f"{PRODUCTION_DRAFT_SITE}/wp-json/wp/v2/posts/{int(post_id)}",
            request_count=0,
            operation="scheduled_media",
        )
        if status != "future":
            raise SafetyError("scheduled Media is limited to an existing future Post")
        if operation not in PRODUCTION_SCHEDULED_MEDIA_ALLOWED_OPERATIONS:
            raise SafetyError("scheduled Media operation is outside the safe allowlist")
        if self.production_scheduled_media_max_requests <= 0:
            raise SafetyError("scheduled Media requires a positive request limit")
        if self.production_scheduled_media_max_requests > len(codes) * 6:
            raise SafetyError("scheduled Media request limit cannot exceed six writes per approved Post")
        if request_count < 0 or request_count >= self.production_scheduled_media_max_requests:
            raise SafetyError("scheduled Media request limit was reached")
        target_url = urlparse(target)
        if target_url.path.rstrip("/") not in {
            "/wp-json/wp/v2/media",
            f"/wp-json/wp/v2/posts/{int(post_id)}",
        }:
            raise SafetyError("scheduled Media target is outside the approved Media/Post endpoints")

    def assert_production_internal_link_repair_allowed(
        self,
        *,
        target: str,
        post_id: int,
        post_code: str,
        status: str,
        fields: set[str],
        manifest_sha256: str,
        request_count: int = 0,
    ) -> None:
        """Allow content-only internal-link repair for verified Agent 1 Posts."""
        codes = self._approved_batch_codes(
            self.production_internal_link_repair_post_codes,
            label="PRODUCTION_INTERNAL_LINK_REPAIR_POST_CODES",
        )
        self._assert_batch_scope(
            enabled=self.production_internal_link_repair_only,
            allowed_site=self.production_internal_link_repair_allowed_site,
            configured_manifest_sha256=self.production_internal_link_repair_manifest_sha256,
            configured_post_codes=self.production_internal_link_repair_post_codes,
            configured_max_per_run=len(codes),
            manifest_sha256=manifest_sha256,
            post_code=post_code,
            post_id=post_id,
            target=f"{PRODUCTION_DRAFT_SITE}/wp-json/wp/v2/posts/{int(post_id)}",
            request_count=0,
            operation="internal_link_repair",
        )
        if status not in {"draft", "future", "publish"}:
            raise SafetyError("internal-link repair requires an existing Agent 1 Post")
        if fields != PRODUCTION_INTERNAL_LINK_REPAIR_ALLOWED_FIELDS:
            raise SafetyError("internal-link repair may update only content")
        if self.production_internal_link_repair_max_requests != len(codes):
            raise SafetyError("internal-link repair limit must equal the approved Post-code count")
        if request_count < 0 or request_count >= self.production_internal_link_repair_max_requests:
            raise SafetyError("internal-link repair request limit was reached")
        self._assert_exact_post_target(target, int(post_id), operation="internal_link_repair")

    def assert_production_schedule_allowed(
        self,
        *,
        target: str,
        post_id: int,
        post_code: str,
        scheduled_at: datetime,
        now: datetime,
        fields: set[str],
        manifest_sha256: str,
        request_count: int = 0,
    ) -> None:
        """Allow a verified Draft to move once to a future Content Plan slot."""
        self._assert_batch_scope(
            enabled=self.production_schedule_only,
            allowed_site=self.production_schedule_allowed_site,
            configured_manifest_sha256=self.production_schedule_manifest_sha256,
            configured_post_codes=self.production_schedule_post_codes,
            configured_max_per_run=self.production_schedule_max_per_run,
            manifest_sha256=manifest_sha256,
            post_code=post_code,
            post_id=post_id,
            target=target,
            request_count=request_count,
            operation="schedule",
        )
        if fields != PRODUCTION_SCHEDULE_ALLOWED_FIELDS:
            raise SafetyError("production schedule payload may contain only status and date")
        if not isinstance(scheduled_at, datetime) or not isinstance(now, datetime):
            raise SafetyError("production schedule requires explicit local datetimes")
        if scheduled_at <= now:
            raise SafetyError("production schedule date must be in the future")

    def assert_production_publish_past_due_allowed(
        self,
        *,
        target: str,
        post_id: int,
        post_code: str,
        planned_date: date,
        today: date,
        fields: set[str],
        manifest_sha256: str,
        request_count: int = 0,
    ) -> None:
        """Allow a verified Agent 1 Draft to publish only after its plan date."""
        self._assert_batch_scope(
            enabled=self.production_publish_past_due_only,
            allowed_site=self.production_publish_past_due_allowed_site,
            configured_manifest_sha256=self.production_publish_past_due_manifest_sha256,
            configured_post_codes=self.production_publish_past_due_post_codes,
            configured_max_per_run=self.production_publish_past_due_max_per_run,
            manifest_sha256=manifest_sha256,
            post_code=post_code,
            post_id=post_id,
            target=target,
            request_count=request_count,
            operation="publish_past_due",
        )
        if fields != PRODUCTION_PUBLISH_PAST_DUE_ALLOWED_FIELDS:
            raise SafetyError("past-due Publish payload may contain only status")
        if not isinstance(planned_date, date) or not isinstance(today, date) or planned_date >= today:
            raise SafetyError("past-due Publish requires a Content Plan date before today")


def get_safety_config() -> SafetyConfig:
    production_draft_max_per_run = _get_env_int("PRODUCTION_DRAFT_MAX_PER_RUN", 0)
    return SafetyConfig(
        dry_run=env_flag("DRY_RUN", True),
        environment=os.getenv("WP_ENVIRONMENT", "production").strip().lower(),
        backup_confirmed=env_flag("BACKUP_CONFIRMED", False),
        write_confirmation=os.getenv("WRITE_CONFIRMATION", "").strip(),
        production_draft_only=env_flag("PRODUCTION_DRAFT_ONLY", False),
        production_draft_confirmation=os.getenv("PRODUCTION_DRAFT_CONFIRMATION", "").strip(),
        production_draft_allowed_site=os.getenv("PRODUCTION_DRAFT_ALLOWED_SITE", "").strip(),
        production_draft_max_per_run=production_draft_max_per_run,
        production_draft_update_only=env_flag("PRODUCTION_DRAFT_UPDATE_ONLY", False),
        production_draft_update_confirmation=os.getenv("PRODUCTION_DRAFT_UPDATE_CONFIRMATION", "").strip(),
        production_draft_update_allowed_site=os.getenv("PRODUCTION_DRAFT_UPDATE_ALLOWED_SITE", "").strip(),
        production_draft_update_max_per_run=_get_env_int("PRODUCTION_DRAFT_UPDATE_MAX_PER_RUN", 0),
        production_rank_math_draft_only=env_flag("PRODUCTION_RANK_MATH_DRAFT_ONLY", False),
        production_rank_math_confirmation=os.getenv("PRODUCTION_RANK_MATH_CONFIRMATION", "").strip(),
        production_rank_math_allowed_site=os.getenv("PRODUCTION_RANK_MATH_ALLOWED_SITE", "").strip(),
        production_rank_math_max_per_run=_get_env_int("PRODUCTION_RANK_MATH_MAX_PER_RUN", 0),
        production_agent1_binding_only=env_flag("PRODUCTION_AGENT1_BINDING_ONLY", False),
        production_agent1_binding_confirmation=os.getenv("PRODUCTION_AGENT1_BINDING_CONFIRMATION", "").strip(),
        production_agent1_binding_post_id=_get_env_int("PRODUCTION_AGENT1_BINDING_POST_ID", 0),
        production_agent1_binding_max_per_run=_get_env_int("PRODUCTION_AGENT1_BINDING_MAX_PER_RUN", 0),
        production_media_draft_only=env_flag("PRODUCTION_MEDIA_DRAFT_ONLY", False),
        production_media_confirmation=os.getenv("PRODUCTION_MEDIA_CONFIRMATION", "").strip(),
        production_media_allowed_site=os.getenv("PRODUCTION_MEDIA_ALLOWED_SITE", "").strip(),
        production_media_max_per_run=_get_env_int("PRODUCTION_MEDIA_MAX_PER_RUN", 0),
        production_schedule_only=env_flag("PRODUCTION_SCHEDULE_ONLY", False),
        production_schedule_allowed_site=os.getenv("PRODUCTION_SCHEDULE_ALLOWED_SITE", "").strip(),
        production_schedule_manifest_sha256=os.getenv("PRODUCTION_SCHEDULE_MANIFEST_SHA256", "").strip().lower(),
        production_schedule_post_codes=os.getenv("PRODUCTION_SCHEDULE_POST_CODES", "").strip(),
        production_schedule_max_per_run=_get_env_int("PRODUCTION_SCHEDULE_MAX_PER_RUN", 0),
        production_publish_past_due_only=env_flag("PRODUCTION_PUBLISH_PAST_DUE_ONLY", False),
        production_publish_past_due_allowed_site=os.getenv("PRODUCTION_PUBLISH_PAST_DUE_ALLOWED_SITE", "").strip(),
        production_publish_past_due_manifest_sha256=os.getenv("PRODUCTION_PUBLISH_PAST_DUE_MANIFEST_SHA256", "").strip().lower(),
        production_publish_past_due_post_codes=os.getenv("PRODUCTION_PUBLISH_PAST_DUE_POST_CODES", "").strip(),
        production_publish_past_due_max_per_run=_get_env_int("PRODUCTION_PUBLISH_PAST_DUE_MAX_PER_RUN", 0),
        production_batch_draft_only=env_flag("PRODUCTION_BATCH_DRAFT_ONLY", False),
        production_batch_draft_allowed_site=os.getenv("PRODUCTION_BATCH_DRAFT_ALLOWED_SITE", "").strip(),
        production_batch_draft_manifest_sha256=os.getenv("PRODUCTION_BATCH_DRAFT_MANIFEST_SHA256", "").strip().lower(),
        production_batch_draft_post_codes=os.getenv("PRODUCTION_BATCH_DRAFT_POST_CODES", "").strip(),
        production_batch_draft_max_per_run=_get_env_int("PRODUCTION_BATCH_DRAFT_MAX_PER_RUN", 0),
        production_batch_media_only=env_flag("PRODUCTION_BATCH_MEDIA_ONLY", False),
        production_batch_media_allowed_site=os.getenv("PRODUCTION_BATCH_MEDIA_ALLOWED_SITE", "").strip(),
        production_batch_media_manifest_sha256=os.getenv("PRODUCTION_BATCH_MEDIA_MANIFEST_SHA256", "").strip().lower(),
        production_batch_media_post_codes=os.getenv("PRODUCTION_BATCH_MEDIA_POST_CODES", "").strip(),
        production_batch_media_max_requests=_get_env_int("PRODUCTION_BATCH_MEDIA_MAX_REQUESTS", 0),
        production_scheduled_media_only=env_flag("PRODUCTION_SCHEDULED_MEDIA_ONLY", False),
        production_scheduled_media_allowed_site=os.getenv("PRODUCTION_SCHEDULED_MEDIA_ALLOWED_SITE", "").strip(),
        production_scheduled_media_manifest_sha256=os.getenv("PRODUCTION_SCHEDULED_MEDIA_MANIFEST_SHA256", "").strip().lower(),
        production_scheduled_media_post_codes=os.getenv("PRODUCTION_SCHEDULED_MEDIA_POST_CODES", "").strip(),
        production_scheduled_media_max_requests=_get_env_int("PRODUCTION_SCHEDULED_MEDIA_MAX_REQUESTS", 0),
        production_internal_link_repair_only=env_flag("PRODUCTION_INTERNAL_LINK_REPAIR_ONLY", False),
        production_internal_link_repair_allowed_site=os.getenv("PRODUCTION_INTERNAL_LINK_REPAIR_ALLOWED_SITE", "").strip(),
        production_internal_link_repair_manifest_sha256=os.getenv("PRODUCTION_INTERNAL_LINK_REPAIR_MANIFEST_SHA256", "").strip().lower(),
        production_internal_link_repair_post_codes=os.getenv("PRODUCTION_INTERNAL_LINK_REPAIR_POST_CODES", "").strip(),
        production_internal_link_repair_max_requests=_get_env_int("PRODUCTION_INTERNAL_LINK_REPAIR_MAX_REQUESTS", 0),
        production_batch_rank_math_only=env_flag("PRODUCTION_BATCH_RANK_MATH_ONLY", False),
        production_batch_rank_math_allowed_site=os.getenv("PRODUCTION_BATCH_RANK_MATH_ALLOWED_SITE", "").strip(),
        production_batch_rank_math_manifest_sha256=os.getenv("PRODUCTION_BATCH_RANK_MATH_MANIFEST_SHA256", "").strip().lower(),
        production_batch_rank_math_post_codes=os.getenv("PRODUCTION_BATCH_RANK_MATH_POST_CODES", "").strip(),
        production_batch_rank_math_max_per_run=_get_env_int("PRODUCTION_BATCH_RANK_MATH_MAX_PER_RUN", 0),
    )


def assert_staging_target(url: str, staging_base_url: str) -> None:
    """Block writes unless the URL is under the explicitly configured staging base."""
    target = urlparse(url)
    staging = urlparse(staging_base_url.rstrip("/"))
    if target.scheme != "https" or staging.scheme != "https":
        raise SafetyError("write targets must use HTTPS")
    if target.netloc.lower() != staging.netloc.lower():
        raise SafetyError("write target host does not match the configured staging host")
    staging_path = staging.path.rstrip("/") or "/"
    target_path = target.path.rstrip("/") or "/"
    if staging_path == "/":
        allowed_path = True
    else:
        allowed_path = target_path == staging_path or target_path.startswith(staging_path + "/")
    if not allowed_path:
        raise SafetyError("write target path is outside the configured staging path")


def load_project_env(project_path: str | Path) -> Path:
    dotenv_path = Path(project_path) / ".env"
    if not dotenv_path.is_file():
        raise SafetyError(f"missing .env at {dotenv_path}")
    # A one-execution environment opt-in must take precedence over the project
    # defaults. This does not modify .env and prevents a persistent file value
    # from silently replacing an explicit approval supplied for this process.
    load_dotenv(dotenv_path=dotenv_path, override=False)
    return dotenv_path


def normalize_meta_value(field: str, value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    normalized = unicodedata.normalize("NFC", value).strip()
    if any(ord(char) < 32 and char not in "\r\n\t" for char in normalized):
        raise ValueError(f"{field} contains control characters")
    if field == "rank_math_focus_keyword":
        parts = [re.sub(r"\s+", " ", part).strip() for part in re.split(r"[,;\r\n|]+", normalized)]
        parts = [part for part in parts if part]
        if not parts:
            raise ValueError("rank_math_focus_keyword cannot be empty")
        normalized = ", ".join(dict.fromkeys(parts))
        max_length = 1000
    elif field == "rank_math_title":
        normalized = re.sub(r"\s+", " ", normalized)
        max_length = 255
    elif field == "rank_math_description":
        normalized = re.sub(r"[ \t]+", " ", normalized)
        max_length = 320
    else:
        raise ValueError(f"unsupported Rank Math field: {field}")
    if not normalized:
        raise ValueError(f"{field} cannot be empty")
    if len(normalized) > max_length:
        raise ValueError(f"{field} exceeds the {max_length}-character limit")
    return normalized


def validate_rank_math_updates(updates: Mapping[str, Any]) -> dict[str, str]:
    if not isinstance(updates, Mapping) or not updates:
        raise ValueError("updates must be a non-empty mapping")
    unknown = set(updates) - ALLOWED_RANK_MATH_FIELDS
    if unknown:
        raise ValueError(f"unknown Rank Math fields: {sorted(unknown)}")
    return {field: normalize_meta_value(field, updates[field]) for field in updates}
