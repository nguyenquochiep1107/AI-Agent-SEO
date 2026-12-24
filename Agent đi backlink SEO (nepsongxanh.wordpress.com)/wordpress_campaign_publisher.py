"""Generic, guarded WordPress.com Publisher for Agent 2 campaign instances.

The existing ``wordpress_publisher.py`` remains the compatibility publisher
for the verified POST-001 run.  This module adds the multi-instance contract
needed by a monthly campaign without changing Agent 1 or OAuth.  All writes
are explicit, idempotency-checked, and followed by authenticated GET
readback.  It never prints credentials.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import wordpress_publisher as legacy


class CampaignPublisherError(legacy.PublisherError):
    """Safe campaign-publisher error without credential material."""


@dataclass(frozen=True)
class ArticlePackage:
    instance_id: str
    campaign_id: str
    post_code: str
    title: str
    body_html: str
    target_url: str
    anchor: str
    rel: str
    slug: str
    media_urls: tuple[str, ...]
    category_id: int
    category_name: str
    featured_media_id: int
    internal_link_url: str
    qa_status: str
    target_status: str
    schedule_at: str | None = None

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "ArticlePackage":
        media_urls = payload.get("media_urls")
        if not isinstance(media_urls, list):
            raise CampaignPublisherError("article package media_urls must be a list")
        body_html = payload.get("body_html")
        if not body_html and payload.get("body_file"):
            try:
                body_html = Path(str(payload["body_file"])).read_text(encoding="utf-8")
            except (OSError, UnicodeError) as exc:
                raise CampaignPublisherError("article package body_file could not be read") from exc
        try:
            return cls(
                instance_id=str(payload["instance_id"]).strip(),
                campaign_id=str(payload["campaign_id"]).strip(),
                post_code=str(payload["post_code"]).strip().upper(),
                title=str(payload["title"]).strip(),
                body_html=str(body_html or ""),
                target_url=str(payload["target_url"]).strip(),
                anchor=str(payload["anchor"]).strip(),
                rel=str(payload["rel"]).strip(),
                slug=str(payload["slug"]).strip(),
                media_urls=tuple(str(item).strip() for item in media_urls),
                category_id=int(payload["category_id"]),
                category_name=str(payload["category_name"]).strip(),
                featured_media_id=int(payload["featured_media_id"]),
                internal_link_url=str(payload["internal_link_url"]).strip(),
                qa_status=str(payload["qa_status"]).strip().upper(),
                target_status=str(payload["target_status"]).strip().casefold(),
                schedule_at=(str(payload["schedule_at"]).strip() if payload.get("schedule_at") else None),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise CampaignPublisherError("article package is missing a required field") from exc


def _require_package(package: ArticlePackage, *, confirmation: str, operation: str) -> None:
    if not package.instance_id or not package.campaign_id or not package.post_code:
        raise CampaignPublisherError("campaign instance identity is required")
    if confirmation != package.instance_id:
        raise CampaignPublisherError("confirmation must exactly equal the campaign instance ID")
    if package.qa_status != "PASS":
        raise CampaignPublisherError("WordPress write requires QA status PASS")
    target_is_public = package.target_status == "publish"
    target_is_verified_future = package.target_status == "future" and operation in {"draft", "schedule"}
    if not (target_is_public or target_is_verified_future):
        raise CampaignPublisherError(
            "target Agent 1 post is not eligible for this operation; future targets are allowed only for schedule"
        )
    if not package.title or not package.body_html.strip() or not package.slug:
        raise CampaignPublisherError("article package title, body, and slug are required")
    if not package.target_url.startswith("https://fuwa.com.vn/"):
        raise CampaignPublisherError("target URL is outside the verified Agent 1 site")
    if not package.internal_link_url.startswith(legacy.SITE_URL + "/"):
        raise CampaignPublisherError("internal link must be on the verified WordPress.com site")
    if package.rel not in {"nofollow", "sponsored", "ugc"}:
        raise CampaignPublisherError("article package requires an explicit safe link rel")
    if len(package.media_urls) != 4 or any(not url.startswith("https://") for url in package.media_urls):
        raise CampaignPublisherError("article package requires exactly four HTTPS media URLs")
    if package.target_url not in package.body_html:
        raise CampaignPublisherError("article body is missing the target URL")
    if package.anchor not in package.body_html:
        raise CampaignPublisherError("article body is missing the approved anchor")
    if package.internal_link_url not in package.body_html:
        raise CampaignPublisherError("article body is missing the approved internal link")
    if "status=publish" in package.body_html.casefold() or 'status="publish"' in package.body_html.casefold():
        raise CampaignPublisherError("article body contains a forbidden publish status marker")
    if operation not in {"draft", "schedule", "publish"}:
        raise CampaignPublisherError("unsupported campaign publisher operation")


def _readback(package: ArticlePackage, *, post_id: int, expected_status: str) -> dict[str, Any]:
    return legacy.readback_post(
        post_id=post_id,
        title=package.title,
        target_url=package.target_url,
        anchor=package.anchor,
        rel=package.rel,
        expected_media_urls=list(package.media_urls),
        expected_status=expected_status,
        expected_category_id=package.category_id,
        expected_category_name=package.category_name,
        expected_featured_media_id=package.featured_media_id,
        required_internal_url=package.internal_link_url,
    )


def _existing_match(package: ArticlePackage, access_token: str) -> list[dict[str, Any]]:
    candidates = legacy._corresponding_posts(
        access_token=access_token,
        title=package.title,
        target_url=package.target_url,
        anchor=package.anchor,
    )
    # Many independent campaign posts are intentionally allowed to link to
    # the same Agent 1 URL and anchor.  The old POST-001 compatibility helper
    # treats that pair as a duplicate; the campaign contract must instead use
    # exact title/slug identity for idempotency.
    expected_title = legacy._normalise_text(package.title)
    expected_slug = package.slug.casefold()
    return [
        item
        for item in candidates
        if legacy._normalise_text(item.get("title")) == expected_title
        or str(item.get("slug", "")).casefold() == expected_slug
    ]


def create_campaign_draft(package: ArticlePackage, *, confirmation: str) -> dict[str, Any]:
    """Create or reuse exactly one status=draft campaign post."""

    _require_package(package, confirmation=confirmation, operation="draft")
    _, access_token = legacy._load_publisher_context()
    matches = _existing_match(package, access_token)
    if matches:
        existing = matches[0]
        existing_id = int(existing.get("ID", 0))
        if str(existing.get("status", "")) == "draft":
            result = _readback(package, post_id=existing_id, expected_status="draft")
            result.update({"operation": "DRAFT_REUSED", "instance_id": package.instance_id, "preexisting": True})
            return result
        raise CampaignPublisherError(f"corresponding WordPress.com post already exists with ID {existing_id}; no duplicate created")

    payload = {
        "title": package.title,
        "content": package.body_html,
        "status": legacy.ALLOWED_WRITE_STATUS,
        "slug": package.slug,
        "type": "post",
        "publicize": "false",
        "categories": str(package.category_id),
        "featured_image": str(package.featured_media_id),
    }
    try:
        response, http_status = legacy._post_form(legacy.CREATE_ENDPOINT, payload, access_token)
        if not isinstance(response, dict) or not response.get("ID"):
            raise CampaignPublisherError("draft create response did not contain a Post ID")
    except CampaignPublisherError as exc:
        reconciliation = _existing_match(package, access_token)
        raise CampaignPublisherError(f"{exc}; reconciliation_matches={len(reconciliation)}; no retry was sent") from exc

    result = _readback(package, post_id=int(response["ID"]), expected_status="draft")
    result.update(
        {
            "operation": "DRAFT_CREATED",
            "instance_id": package.instance_id,
            "preexisting": False,
            "create_http_status": http_status,
            "publish_allowed": False,
            "token_or_secret_recorded": False,
        }
    )
    return result


def _preflight_draft(package: ArticlePackage, post_id: int, access_token: str) -> None:
    legacy._assert_existing_draft(post_id=post_id, access_token=access_token)
    _readback(package, post_id=post_id, expected_status="draft")


def _parse_aware(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise CampaignPublisherError("schedule time must include a timezone")
    return parsed


def _verify_schedule_readback(result: dict[str, Any], expected: datetime) -> None:
    actual_raw = result.get("date")
    if not actual_raw:
        raise CampaignPublisherError("schedule readback did not contain the WordPress date")
    try:
        actual = _parse_aware(str(actual_raw))
    except (ValueError, TypeError) as exc:
        raise CampaignPublisherError("schedule readback returned an invalid WordPress date") from exc
    if actual.astimezone(timezone.utc) != expected.astimezone(timezone.utc):
        raise CampaignPublisherError("schedule readback date does not match the approved schedule")


def schedule_campaign_post(package: ArticlePackage, *, post_id: int, confirmation: str) -> dict[str, Any]:
    """Transition one verified Draft to future and verify its schedule."""

    _require_package(package, confirmation=confirmation, operation="schedule")
    if not package.schedule_at:
        raise CampaignPublisherError("schedule operation requires schedule_at")
    scheduled = _parse_aware(package.schedule_at)
    if scheduled <= datetime.now(tz=scheduled.tzinfo):
        raise CampaignPublisherError("schedule time must be in the future")
    _, access_token = legacy._load_publisher_context()
    _preflight_draft(package, post_id, access_token)
    payload = {"status": legacy.ALLOWED_SCHEDULE_STATUS, "date": package.schedule_at, "publicize": "false"}
    try:
        response, http_status = legacy._post_form(f"{legacy.POSTS_ENDPOINT}{int(post_id)}", payload, access_token)
        if not isinstance(response, dict) or int(response.get("ID", 0)) != int(post_id):
            raise CampaignPublisherError("schedule response did not confirm the expected Post ID")
    except CampaignPublisherError as exc:
        raise CampaignPublisherError(f"{exc}; GET reconciliation required; no retry was sent") from exc
    result = _readback(package, post_id=post_id, expected_status=legacy.ALLOWED_SCHEDULE_STATUS)
    _verify_schedule_readback(result, scheduled)
    result.update(
        {
            "operation": "SCHEDULED_VERIFIED",
            "instance_id": package.instance_id,
            "schedule_http_status": http_status,
            "scheduled_for": result.get("date") or package.schedule_at,
            "publish_allowed": True,
            "token_or_secret_recorded": False,
        }
    )
    return result


def create_campaign_scheduled_post(package: ArticlePackage, *, confirmation: str) -> dict[str, Any]:
    """Create a verified Draft, then transition it to ``future``.

    WordPress.com owns the future Publish clock after the second POST and
    readback succeed.  The intermediate Draft readback is mandatory: the
    campaign runner must never create a new post directly as ``future``.
    """

    _require_package(package, confirmation=confirmation, operation="schedule")
    if not package.schedule_at:
        raise CampaignPublisherError("schedule operation requires schedule_at")
    scheduled = _parse_aware(package.schedule_at)
    if scheduled <= datetime.now(tz=scheduled.tzinfo):
        raise CampaignPublisherError("schedule time must be in the future")
    _, access_token = legacy._load_publisher_context()
    matches = _existing_match(package, access_token)
    if matches:
        existing = matches[0]
        existing_id = int(existing.get("ID", 0))
        existing_status = str(existing.get("status", ""))
        if existing_status == legacy.ALLOWED_SCHEDULE_STATUS:
            result = _readback(package, post_id=existing_id, expected_status=legacy.ALLOWED_SCHEDULE_STATUS)
            _verify_schedule_readback(result, scheduled)
            result.update({
                "operation": "SCHEDULED_REUSED",
                "instance_id": package.instance_id,
                "preexisting": True,
                "publish_allowed": True,
                "token_or_secret_recorded": False,
            })
            return result
        raise CampaignPublisherError(
            f"corresponding WordPress.com post already exists with ID {existing_id} status={existing_status}; no duplicate created"
        )

    draft = create_campaign_draft(package, confirmation=confirmation)
    return schedule_campaign_post(
        package,
        post_id=int(draft["post_id"]),
        confirmation=confirmation,
    )


def publish_campaign_post(package: ArticlePackage, *, post_id: int, confirmation: str) -> dict[str, Any]:
    """Publish one verified Draft only when the campaign explicitly calls it."""

    _require_package(package, confirmation=confirmation, operation="publish")
    _, access_token = legacy._load_publisher_context()
    _preflight_draft(package, post_id, access_token)
    payload = {"status": legacy.ALLOWED_PUBLISH_STATUS, "publicize": "false"}
    try:
        response, http_status = legacy._post_form(f"{legacy.POSTS_ENDPOINT}{int(post_id)}", payload, access_token)
        if not isinstance(response, dict) or int(response.get("ID", 0)) != int(post_id):
            raise CampaignPublisherError("publish response did not confirm the expected Post ID")
    except CampaignPublisherError as exc:
        raise CampaignPublisherError(f"{exc}; GET reconciliation required; no retry was sent") from exc
    result = _readback(package, post_id=post_id, expected_status=legacy.ALLOWED_PUBLISH_STATUS)
    result.update(
        {
            "operation": "PUBLISHED_VERIFIED",
            "instance_id": package.instance_id,
            "publish_http_status": http_status,
            "publish_allowed": True,
            "token_or_secret_recorded": False,
        }
    )
    return result


def upload_campaign_media(
    *,
    post_id: int,
    file_path: Path,
    title: str,
    alt: str,
    caption: str,
    confirmation: str,
) -> dict[str, Any]:
    """Upload one approved image to an existing campaign Draft."""

    if confirmation != str(post_id):
        raise CampaignPublisherError("media confirmation must equal the verified WordPress.com Post ID")
    if not title.strip() or not alt.strip() or not caption.strip():
        raise CampaignPublisherError("media title, ALT, and caption are required")
    _, access_token = legacy._load_publisher_context()
    legacy._assert_existing_draft(post_id=post_id, access_token=access_token)
    response, http_status = legacy._post_multipart(
        legacy.MEDIA_ENDPOINT,
        file_path=file_path,
        fields={
            "attrs[0][title]": title,
            "attrs[0][alt]": alt,
            "attrs[0][caption]": caption,
            "attrs[0][parent_id]": str(post_id),
        },
        access_token=access_token,
    )
    items = response.get("media") if isinstance(response, dict) else None
    if not isinstance(items, list) or not items or not isinstance(items[0], dict):
        raise CampaignPublisherError("media upload returned no media object")
    item = items[0]
    media_url = item.get("URL") or item.get("source_url") or item.get("url")
    if not media_url or not item.get("ID"):
        raise CampaignPublisherError("media upload response did not contain a media ID and URL")
    return {
        "operation": "MEDIA_UPLOADED",
        "post_id": int(post_id),
        "media_id": item.get("ID"),
        "media_url": media_url,
        "http_status": http_status,
        "publish_allowed": False,
        "token_or_secret_recorded": False,
    }


def update_campaign_draft(
    package: ArticlePackage,
    *,
    post_id: int,
    body_html: str,
    media_urls: list[str],
    featured_media_id: int,
    confirmation: str,
) -> dict[str, Any]:
    """Replace a verified campaign Draft body/media references and read it back."""

    _require_package(package, confirmation=confirmation, operation="draft")
    if len(media_urls) != 4 or any(not str(url).startswith("https://") for url in media_urls):
        raise CampaignPublisherError("Draft repair requires exactly four HTTPS media URLs")
    if not body_html.strip() or package.target_url not in body_html or package.internal_link_url not in body_html:
        raise CampaignPublisherError("Draft repair body is missing approved links")
    _, access_token = legacy._load_publisher_context()
    _preflight_draft(package, post_id, access_token)
    payload = {
        "title": package.title,
        "content": body_html,
        "status": legacy.ALLOWED_WRITE_STATUS,
        "slug": package.slug,
        "categories": str(package.category_id),
        "featured_image": str(int(featured_media_id)),
        "publicize": "false",
    }
    response, http_status = legacy._post_form(f"{legacy.POSTS_ENDPOINT}{int(post_id)}", payload, access_token)
    if not isinstance(response, dict) or int(response.get("ID", 0)) != int(post_id):
        raise CampaignPublisherError("Draft repair response did not confirm the expected Post ID")
    repaired_package = ArticlePackage(
        instance_id=package.instance_id,
        campaign_id=package.campaign_id,
        post_code=package.post_code,
        title=package.title,
        body_html=body_html,
        target_url=package.target_url,
        anchor=package.anchor,
        rel=package.rel,
        slug=package.slug,
        media_urls=tuple(media_urls),
        category_id=package.category_id,
        category_name=package.category_name,
        featured_media_id=int(featured_media_id),
        internal_link_url=package.internal_link_url,
        qa_status=package.qa_status,
        target_status=package.target_status,
        schedule_at=package.schedule_at,
    )
    result = _readback(repaired_package, post_id=post_id, expected_status=legacy.ALLOWED_WRITE_STATUS)
    result.update({
        "operation": "DRAFT_MEDIA_REPAIRED",
        "instance_id": package.instance_id,
        "update_http_status": http_status,
        "publish_allowed": False,
        "token_or_secret_recorded": False,
    })
    return result
