"""WordPress.com Agent 2 Publisher.

This module is deliberately limited to allowlisted operations for POST-001:
creating/updating one WordPress.com Post, uploading approved media, assigning
its category and Featured Image, and optionally scheduling or publishing that
same verified Post. Every write is followed by a GET readback. It imports the
existing OAuth module only to reuse its DPAPI-protected token/configuration and
never prints a token or client secret.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import uuid
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import wordpress_oauth as oauth


SITE_ID = 259284117
SITE_URL = "https://nepsongxanh.wordpress.com"
API_ROOT = "https://public-api.wordpress.com/rest/v1.1"
CREATE_ENDPOINT = f"{API_ROOT}/sites/{SITE_ID}/posts/new"
POSTS_ENDPOINT = f"{API_ROOT}/sites/{SITE_ID}/posts/"
MEDIA_ENDPOINT = f"{API_ROOT}/sites/{SITE_ID}/media/new"
REQUEST_TIMEOUT_SECONDS = 30
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
ALLOWED_WRITE_STATUS = "draft"
ALLOWED_SCHEDULE_STATUS = "future"
ALLOWED_PUBLISH_STATUS = "publish"
ALLOWLISTED_POST_CODE = "POST-001"
ALLOWLISTED_WP_POST_ID = 2394
ALLOWLISTED_CATEGORY_ID = 21754687
ALLOWLISTED_CATEGORY_NAME = "Eco Enzyme"
ALLOWLISTED_FEATURED_MEDIA_ID = 2395
ALLOWLISTED_INTERNAL_URL = (
    "https://nepsongxanh.wordpress.com/2026/09/24/"
    "khi-nao-nen-uu-tien-giai-phap-lam-sach-tu-sinh-hoc/"
)


class PublisherError(RuntimeError):
    """Safe, user-facing publisher error without credential material."""


def _safe_json(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _safe_json(v) for k, v in value.items() if k not in {"access_token", "refresh_token", "client_secret", "token"}}
    if isinstance(value, list):
        return [_safe_json(v) for v in value]
    return value


def _safe_error_payload(raw: bytes) -> dict[str, Any]:
    try:
        value = json.loads(raw.decode("utf-8", errors="replace"))
    except (ValueError, UnicodeDecodeError):
        return {}
    return _safe_json(value) if isinstance(value, dict) else {}


def _load_publisher_context() -> tuple[dict[str, Any], str]:
    config = oauth._load_config()
    token = oauth._load_token()
    if int(config.get("site_id", 0)) != SITE_ID:
        raise PublisherError("Publisher site ID does not match the configured FUWA3E site")
    if str(config.get("site_url", "")).rstrip("/") != SITE_URL:
        raise PublisherError("Publisher site URL does not match the configured FUWA3E site")
    access_token = str(token.get("access_token", "")).strip()
    if not access_token:
        raise PublisherError("Protected WordPress.com access token is missing")
    return config, access_token


def _get_json(endpoint: str, access_token: str) -> tuple[Any, int]:
    request = Request(
        endpoint,
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {access_token}",
            "User-Agent": "FUWA3E-Agent2-WordPress-Publisher/1.0",
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return json.loads(response.read(MAX_RESPONSE_BYTES).decode("utf-8")), int(response.status)
    except HTTPError as exc:
        body = exc.read(MAX_RESPONSE_BYTES)
        details = _safe_error_payload(body)
        code = details.get("error") or details.get("code") or "unknown"
        raise PublisherError(f"GET {endpoint} returned HTTP {exc.code} ({code})") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise PublisherError(f"GET {endpoint} failed") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise PublisherError(f"GET {endpoint} returned invalid JSON") from exc


def _post_form(endpoint: str, payload: dict[str, str], access_token: str) -> tuple[Any, int]:
    request = Request(
        endpoint,
        data=urlencode(payload).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "FUWA3E-Agent2-WordPress-Publisher/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return json.loads(response.read(MAX_RESPONSE_BYTES).decode("utf-8")), int(response.status)
    except HTTPError as exc:
        body = exc.read(MAX_RESPONSE_BYTES)
        details = _safe_error_payload(body)
        code = details.get("error") or details.get("code") or "unknown"
        raise PublisherError(f"POST {endpoint} returned HTTP {exc.code} ({code})") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise PublisherError(f"POST {endpoint} failed or timed out; reconciliation is required") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise PublisherError(f"POST {endpoint} returned invalid JSON; reconciliation is required") from exc


def _post_multipart(
    endpoint: str,
    *,
    file_path: Path,
    fields: dict[str, str],
    access_token: str,
) -> tuple[Any, int]:
    """Upload one approved local image without exposing credentials or bytes in logs."""
    mime_type = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
    }.get(file_path.suffix.casefold())
    if mime_type is None:
        raise PublisherError("Only JPEG, PNG, or GIF media uploads are allowed by this Publisher")
    if not file_path.is_file():
        raise PublisherError(f"Media file does not exist: {file_path}")
    boundary = f"----FUWA3EAgent2{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.extend(
            [
                f"--{boundary}\r\n".encode("ascii"),
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"),
                str(value).encode("utf-8"),
                b"\r\n",
            ]
        )
    chunks.extend(
        [
            f"--{boundary}\r\n".encode("ascii"),
            f'Content-Disposition: form-data; name="media[]"; filename="{file_path.name}"\r\n'.encode("utf-8"),
            f"Content-Type: {mime_type}\r\n\r\n".encode("ascii"),
            file_path.read_bytes(),
            b"\r\n",
            f"--{boundary}--\r\n".encode("ascii"),
        ]
    )
    request = Request(
        endpoint,
        data=b"".join(chunks),
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {access_token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "User-Agent": "FUWA3E-Agent2-WordPress-Publisher/1.1",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return json.loads(response.read(MAX_RESPONSE_BYTES).decode("utf-8")), int(response.status)
    except HTTPError as exc:
        details = _safe_error_payload(exc.read(MAX_RESPONSE_BYTES))
        code = details.get("error") or details.get("code") or "unknown"
        raise PublisherError(f"POST {endpoint} returned HTTP {exc.code} ({code})") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise PublisherError(f"POST {endpoint} failed or timed out; reconciliation is required") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise PublisherError(f"POST {endpoint} returned invalid JSON; reconciliation is required") from exc


def _post_items(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("posts"), list):
        return []
    return [item for item in payload["posts"] if isinstance(item, dict)]


def _normalise_text(value: Any) -> str:
    return re.sub(r"\s+", " ", html.unescape(str(value or ""))).strip().casefold()


def _search_posts(*, access_token: str, query: str) -> list[dict[str, Any]]:
    params = urlencode(
        {
            "status": "any",
            "context": "edit",
            "number": 100,
            "search": query[:250],
            "fields": "ID,site_ID,title,status,URL,slug,content,modified",
        }
    )
    payload, _ = _get_json(f"{POSTS_ENDPOINT}?{params}", access_token)
    return _post_items(payload)


def _corresponding_posts(*, access_token: str, title: str, target_url: str, anchor: str) -> list[dict[str, Any]]:
    candidates: dict[str, dict[str, Any]] = {}
    for query in (title, target_url):
        for item in _search_posts(access_token=access_token, query=query):
            post_id = str(item.get("ID", ""))
            if post_id:
                candidates[post_id] = item
    matching: list[dict[str, Any]] = []
    normalized_title = _normalise_text(title)
    for item in candidates.values():
        item_title = _normalise_text(item.get("title"))
        content = str(item.get("content") or "")
        if item_title == normalized_title or (target_url in content and anchor in html.unescape(content)):
            matching.append(item)
    return matching


class _AnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[dict[str, str]] = []
        self._current: dict[str, str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        self._current = {key.lower(): value or "" for key, value in attrs}
        self._current["text"] = ""

    def handle_data(self, data: str) -> None:
        if self._current is not None:
            self._current["text"] += data

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._current is not None:
            self.links.append(self._current)
            self._current = None


class _ImageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.images: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "img":
            self.images.append({key.lower(): value or "" for key, value in attrs})


def _category_records(payload: Any) -> list[dict[str, Any]]:
    categories = payload.get("categories") if isinstance(payload, dict) else None
    if isinstance(categories, dict):
        records = []
        for key, value in categories.items():
            if isinstance(value, dict):
                record = dict(value)
                record.setdefault("slug", key)
                records.append(record)
            else:
                records.append({"slug": key, "name": value})
        return records
    if isinstance(categories, list):
        return [item for item in categories if isinstance(item, dict)]
    return []


def _featured_media_ids(payload: Any) -> set[int]:
    ids: set[int] = set()
    if not isinstance(payload, dict):
        return ids
    featured = payload.get("featured_image")
    if isinstance(featured, int) or (isinstance(featured, str) and featured.isdigit()):
        ids.add(int(featured))
    for key in ("post_thumbnail", "featured_image"):
        value = payload.get(key)
        if isinstance(value, dict):
            for id_key in ("ID", "id", "media_id"):
                candidate = value.get(id_key)
                if isinstance(candidate, int) or (isinstance(candidate, str) and candidate.isdigit()):
                    ids.add(int(candidate))
    return ids


def _featured_media_urls(payload: Any) -> set[str]:
    urls: set[str] = set()
    if not isinstance(payload, dict):
        return urls
    for key in ("featured_image", "post_thumbnail"):
        value = payload.get(key)
        if isinstance(value, str) and value.startswith(("http://", "https://")):
            urls.add(value)
        elif isinstance(value, dict):
            for url_key in ("URL", "url", "source_url"):
                candidate = value.get(url_key)
                if isinstance(candidate, str) and candidate.startswith(("http://", "https://")):
                    urls.add(candidate)
    return urls


def _validate_readback(
    *,
    payload: Any,
    expected_title: str,
    expected_site_id: int,
    target_url: str,
    anchor: str,
    rel: str,
    expected_media_urls: list[str] | None = None,
    expected_status: str = ALLOWED_WRITE_STATUS,
    expected_category_id: int | None = None,
    expected_category_name: str | None = None,
    expected_featured_media_id: int | None = None,
    expected_featured_media_url: str | None = None,
    required_internal_url: str | None = None,
) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise PublisherError("Draft readback returned an unexpected JSON object")
    if int(payload.get("site_ID", 0)) != expected_site_id:
        raise PublisherError("Draft readback belongs to a different WordPress.com site")
    actual_status = str(payload.get("status", ""))
    if actual_status != expected_status:
        raise PublisherError(f"Post readback is not status={expected_status}")
    if _normalise_text(payload.get("title")) != _normalise_text(expected_title):
        raise PublisherError("Draft readback title does not match the approved payload")
    content = str(payload.get("content") or "")
    parser = _AnchorParser()
    parser.feed(content)
    target_links = [link for link in parser.links if link.get("href") == target_url]
    if len(target_links) != 1:
        raise PublisherError("Draft readback does not contain exactly one target URL link")
    target_link = target_links[0]
    if target_link.get("text", "").strip() != anchor:
        raise PublisherError("Draft readback anchor text does not match the approved anchor")
    rel_values = set(target_link.get("rel", "").split())
    if rel not in rel_values:
        raise PublisherError("Draft readback rel attribute does not match the approved rel")
    internal_links = [link for link in parser.links if link.get("href") == required_internal_url] if required_internal_url else []
    if required_internal_url and not internal_links:
        raise PublisherError("Post readback is missing the approved internal link")
    category_records = _category_records(payload)
    if expected_category_id is not None:
        category_ids = {int(item.get("ID")) for item in category_records if str(item.get("ID", "")).isdigit()}
        if expected_category_id not in category_ids:
            raise PublisherError("Post readback category does not match the approved category ID")
    if expected_category_name is not None:
        category_names = {_normalise_text(item.get("name")) for item in category_records}
        if _normalise_text(expected_category_name) not in category_names:
            raise PublisherError("Post readback category name does not match the approved category")
    featured_ids = _featured_media_ids(payload)
    featured_urls = _featured_media_urls(payload)
    if expected_featured_media_id is not None and expected_featured_media_id not in featured_ids:
        raise PublisherError("Post readback does not confirm the approved Featured Image media ID")
    if expected_featured_media_url is not None and expected_featured_media_url not in featured_urls:
        raise PublisherError("Post readback does not confirm the approved Featured Image URL")
    media_result: dict[str, Any] = {"media_readback": False, "media_count": 0}
    if expected_media_urls is not None:
        image_parser = _ImageParser()
        image_parser.feed(content)
        actual_urls = [item.get("src", "") for item in image_parser.images]
        missing = [url for url in expected_media_urls if url not in actual_urls]
        if len(actual_urls) != len(expected_media_urls) or missing:
            raise PublisherError("Draft readback media does not match the approved four-image manifest")
        media_result = {
            "media_readback": True,
            "media_count": len(actual_urls),
            "media_urls_verified": True,
        }
    return {
        "post_id": payload.get("ID"),
        "site_id": payload.get("site_ID"),
        "status": payload.get("status"),
        "title": html.unescape(str(payload.get("title", ""))),
        "url": payload.get("URL"),
        "slug": payload.get("slug"),
        "target_url": target_url,
        "anchor": anchor,
        "rel": rel,
        "target_link_count": len(target_links),
        "internal_link_count": len(internal_links),
        "category_ids": sorted({int(item.get("ID")) for item in category_records if str(item.get("ID", "")).isdigit()}),
        "category_names": sorted({str(item.get("name", "")) for item in category_records if item.get("name")}),
        "featured_media_ids": sorted(featured_ids),
        "featured_media_urls": sorted(featured_urls),
        "date": payload.get("date"),
        "modified": payload.get("modified"),
        "content_readback": True,
        **media_result,
    }


def readback_post(
    *,
    post_id: int,
    title: str,
    target_url: str,
    anchor: str,
    rel: str,
    expected_media_urls: list[str] | None = None,
    expected_status: str = ALLOWED_WRITE_STATUS,
    expected_category_id: int | None = None,
    expected_category_name: str | None = None,
    expected_featured_media_id: int | None = None,
    expected_featured_media_url: str | None = None,
    required_internal_url: str | None = None,
) -> dict[str, Any]:
    _, access_token = _load_publisher_context()
    params = urlencode(
        {
            "context": "edit",
            "fields": "ID,site_ID,title,status,URL,slug,content,modified,date,categories,featured_image,post_thumbnail,attachments",
        }
    )
    payload, http_status = _get_json(f"{POSTS_ENDPOINT}{int(post_id)}?{params}", access_token)
    result = _validate_readback(
        payload=payload,
        expected_title=title,
        expected_site_id=SITE_ID,
        target_url=target_url,
        anchor=anchor,
        rel=rel,
        expected_media_urls=expected_media_urls,
        expected_status=expected_status,
        expected_category_id=expected_category_id,
        expected_category_name=expected_category_name,
        expected_featured_media_id=expected_featured_media_id,
        expected_featured_media_url=expected_featured_media_url,
        required_internal_url=required_internal_url,
    )
    result["http_status"] = http_status
    return result


def _assert_existing_draft(*, post_id: int, access_token: str) -> dict[str, Any]:
    params = urlencode({"context": "edit", "fields": "ID,site_ID,title,status,URL,slug"})
    payload, _ = _get_json(f"{POSTS_ENDPOINT}{int(post_id)}?{params}", access_token)
    if not isinstance(payload, dict):
        raise PublisherError("Existing Draft readback returned an unexpected JSON object")
    if int(payload.get("site_ID", 0)) != SITE_ID:
        raise PublisherError("Existing Draft belongs to a different WordPress.com site")
    if str(payload.get("status", "")) != ALLOWED_WRITE_STATUS:
        raise PublisherError("Existing WordPress.com post is not a Draft; no update was sent")
    return payload


def _assert_existing_status(*, post_id: int, access_token: str, expected_status: str) -> dict[str, Any]:
    params = urlencode({"context": "edit", "fields": "ID,site_ID,title,status,URL,slug"})
    payload, _ = _get_json(f"{POSTS_ENDPOINT}{int(post_id)}?{params}", access_token)
    if not isinstance(payload, dict):
        raise PublisherError("Existing WordPress.com post readback returned an unexpected JSON object")
    if int(payload.get("site_ID", 0)) != SITE_ID:
        raise PublisherError("Existing WordPress.com post belongs to a different site")
    if str(payload.get("status", "")) != expected_status:
        raise PublisherError(f"Existing WordPress.com post is not status={expected_status}; no write was sent")
    return payload


def upload_one_media(
    *,
    post_id_in_plan: str,
    post_id: int,
    file_path: Path,
    title: str,
    alt: str,
    caption: str,
    confirmation: str,
) -> dict[str, Any]:
    if post_id_in_plan != "POST-001" or confirmation != "POST-001" or int(post_id) != 2394:
        raise PublisherError("Media update is allowlisted only for POST-001 Draft 2394")
    if not title.strip() or not alt.strip() or not caption.strip():
        raise PublisherError("Media title, ALT, and caption are required")
    _, access_token = _load_publisher_context()
    _assert_existing_draft(post_id=post_id, access_token=access_token)
    fields = {
        "attrs[0][title]": title,
        "attrs[0][alt]": alt,
        "attrs[0][caption]": caption,
        "attrs[0][parent_id]": str(post_id),
    }
    response, http_status = _post_multipart(
        MEDIA_ENDPOINT,
        file_path=file_path,
        fields=fields,
        access_token=access_token,
    )
    media_items = response.get("media") if isinstance(response, dict) else None
    if not isinstance(media_items, list) or not media_items or not isinstance(media_items[0], dict):
        errors = response.get("errors") if isinstance(response, dict) else None
        raise PublisherError(f"Media upload returned no media object; errors={_safe_json(errors or [])}")
    item = media_items[0]
    media_url = item.get("URL") or item.get("source_url") or item.get("url")
    if not media_url:
        raise PublisherError("Media upload response did not contain a media URL")
    return {
        "operation": "MEDIA_UPLOADED",
        "post_id": int(post_id),
        "media_id": item.get("ID"),
        "media_url": media_url,
        "title": title,
        "alt": alt,
        "caption": caption,
        "http_status": http_status,
        "token_or_secret_recorded": False,
        "publish_allowed": False,
    }


def update_existing_draft(
    *,
    post_id_in_plan: str,
    post_id: int,
    title: str,
    body_html: str,
    target_url: str,
    anchor: str,
    rel: str,
    media_urls: list[str],
    category_id: int,
    featured_media_id: int,
    internal_link_url: str,
    confirmation: str,
) -> dict[str, Any]:
    if post_id_in_plan != ALLOWLISTED_POST_CODE or confirmation != ALLOWLISTED_POST_CODE or int(post_id) != ALLOWLISTED_WP_POST_ID:
        raise PublisherError("Draft update is allowlisted only for POST-001 Draft 2394")
    if not title.strip() or not body_html.strip() or len(media_urls) != 4:
        raise PublisherError("Draft update requires title, body, and exactly four media URLs")
    if int(category_id) != ALLOWLISTED_CATEGORY_ID:
        raise PublisherError("Draft update requires the verified Eco Enzyme category")
    if int(featured_media_id) != ALLOWLISTED_FEATURED_MEDIA_ID:
        raise PublisherError("Draft update requires the approved H2.1 Featured Image media ID")
    if internal_link_url != ALLOWLISTED_INTERNAL_URL:
        raise PublisherError("Draft update requires the approved same-site internal link")
    if rel not in {"nofollow", "sponsored", "ugc"}:
        raise PublisherError("Draft link rel must be an explicit safe value")
    if "status=publish" in body_html.casefold() or "status=\"publish\"" in body_html.casefold():
        raise PublisherError("Draft body contains a forbidden publish status marker")
    if internal_link_url not in body_html:
        raise PublisherError("Draft body is missing the approved internal link")
    _, access_token = _load_publisher_context()
    _assert_existing_draft(post_id=post_id, access_token=access_token)
    payload = {
        "title": title,
        "content": body_html,
        "status": ALLOWED_WRITE_STATUS,
        "categories": str(category_id),
        "featured_image": str(featured_media_id),
    }
    try:
        response, http_status = _post_form(f"{POSTS_ENDPOINT}{int(post_id)}", payload, access_token)
        if not isinstance(response, dict) or int(response.get("ID", 0)) != int(post_id):
            raise PublisherError("Draft update response did not confirm the expected Post ID")
    except PublisherError as exc:
        try:
            reconciliation = readback_post(
                post_id=post_id,
                title=title,
                target_url=target_url,
                anchor=anchor,
                rel=rel,
                expected_media_urls=media_urls,
                expected_category_id=category_id,
                expected_category_name=ALLOWLISTED_CATEGORY_NAME,
                expected_featured_media_id=featured_media_id,
                required_internal_url=internal_link_url,
            )
        except PublisherError:
            reconciliation = None
        raise PublisherError(
            f"{exc}; reconciliation={'verified' if reconciliation else 'not_verified'}; no retry was sent"
        ) from exc
    result = readback_post(
        post_id=post_id,
        title=title,
        target_url=target_url,
        anchor=anchor,
        rel=rel,
        expected_media_urls=media_urls,
        expected_category_id=category_id,
        expected_category_name=ALLOWLISTED_CATEGORY_NAME,
        expected_featured_media_id=featured_media_id,
        required_internal_url=internal_link_url,
    )
    result.update(
        {
            "operation": "DRAFT_UPDATED",
            "update_http_status": http_status,
            "publish_allowed": False,
            "token_or_secret_recorded": False,
        }
    )
    return result


def _validate_allowlisted_operation(
    *,
    post_id_in_plan: str,
    post_id: int,
    title: str,
    target_url: str,
    anchor: str,
    rel: str,
    media_urls: list[str],
    category_id: int,
    featured_media_id: int,
    internal_link_url: str,
    confirmation: str,
) -> None:
    if post_id_in_plan != ALLOWLISTED_POST_CODE or confirmation != ALLOWLISTED_POST_CODE or int(post_id) != ALLOWLISTED_WP_POST_ID:
        raise PublisherError("This operation is allowlisted only for POST-001 Draft 2394")
    if not title.strip() or not target_url.strip() or not anchor.strip() or len(media_urls) != 4:
        raise PublisherError("Publish/Schedule requires title, target URL, anchor, and exactly four media URLs")
    if rel not in {"nofollow", "sponsored", "ugc"}:
        raise PublisherError("Publish/Schedule requires an explicit safe link rel")
    if int(category_id) != ALLOWLISTED_CATEGORY_ID:
        raise PublisherError("Publish/Schedule requires the verified Eco Enzyme category")
    if int(featured_media_id) != ALLOWLISTED_FEATURED_MEDIA_ID:
        raise PublisherError("Publish/Schedule requires the approved H2.1 Featured Image media ID")
    if internal_link_url != ALLOWLISTED_INTERNAL_URL:
        raise PublisherError("Publish/Schedule requires the approved same-site internal link")


def _preflight_allowlisted_post(
    *,
    post_id: int,
    title: str,
    target_url: str,
    anchor: str,
    rel: str,
    media_urls: list[str],
    category_id: int,
    featured_media_id: int,
    internal_link_url: str,
) -> dict[str, Any]:
    _, access_token = _load_publisher_context()
    _assert_existing_draft(post_id=post_id, access_token=access_token)
    return readback_post(
        post_id=post_id,
        title=title,
        target_url=target_url,
        anchor=anchor,
        rel=rel,
        expected_media_urls=media_urls,
        expected_category_id=category_id,
        expected_category_name=ALLOWLISTED_CATEGORY_NAME,
        expected_featured_media_id=featured_media_id,
        required_internal_url=internal_link_url,
    )


def _reconcile_status(
    *,
    post_id: int,
    title: str,
    target_url: str,
    anchor: str,
    rel: str,
    media_urls: list[str],
    category_id: int,
    featured_media_id: int,
    internal_link_url: str,
    expected_status: str,
) -> dict[str, Any] | None:
    try:
        return readback_post(
            post_id=post_id,
            title=title,
            target_url=target_url,
            anchor=anchor,
            rel=rel,
            expected_media_urls=media_urls,
            expected_status=expected_status,
            expected_category_id=category_id,
            expected_category_name=ALLOWLISTED_CATEGORY_NAME,
            expected_featured_media_id=featured_media_id,
            required_internal_url=internal_link_url,
        )
    except PublisherError:
        return None


def publish_existing_post(
    *,
    post_id_in_plan: str,
    post_id: int,
    title: str,
    target_url: str,
    anchor: str,
    rel: str,
    media_urls: list[str],
    category_id: int,
    featured_media_id: int,
    internal_link_url: str,
    qa_status: str,
    confirmation: str,
) -> dict[str, Any]:
    """Publish exactly the allowlisted, QA-passed POST-001 Draft once."""
    _validate_allowlisted_operation(
        post_id_in_plan=post_id_in_plan,
        post_id=post_id,
        title=title,
        target_url=target_url,
        anchor=anchor,
        rel=rel,
        media_urls=media_urls,
        category_id=category_id,
        featured_media_id=featured_media_id,
        internal_link_url=internal_link_url,
        confirmation=confirmation,
    )
    if qa_status.strip().upper() != "PASS":
        raise PublisherError("Publish requires QA status PASS")
    preflight_result = _preflight_allowlisted_post(
        post_id=post_id,
        title=title,
        target_url=target_url,
        anchor=anchor,
        rel=rel,
        media_urls=media_urls,
        category_id=category_id,
        featured_media_id=featured_media_id,
        internal_link_url=internal_link_url,
    )
    _, access_token = _load_publisher_context()
    payload = {"status": ALLOWED_PUBLISH_STATUS, "publicize": "false"}
    try:
        response, http_status = _post_form(f"{POSTS_ENDPOINT}{int(post_id)}", payload, access_token)
        if not isinstance(response, dict) or int(response.get("ID", 0)) != int(post_id):
            raise PublisherError("Publish response did not confirm the expected Post ID")
    except PublisherError as exc:
        reconciled = _reconcile_status(
            post_id=post_id,
            title=title,
            target_url=target_url,
            anchor=anchor,
            rel=rel,
            media_urls=media_urls,
            category_id=category_id,
            featured_media_id=featured_media_id,
            internal_link_url=internal_link_url,
            expected_status=ALLOWED_PUBLISH_STATUS,
        )
        if reconciled:
            reconciled.update(
                {
                    "operation": "PUBLISHED_VERIFIED",
                    "publish_http_status": None,
                    "reconciled_after_error": True,
                    "preflight": preflight_result,
                    "token_or_secret_recorded": False,
                }
            )
            return reconciled
        raise PublisherError(f"{exc}; reconciliation=not_verified; no retry was sent") from exc

    result = readback_post(
        post_id=post_id,
        title=title,
        target_url=target_url,
        anchor=anchor,
        rel=rel,
        expected_media_urls=media_urls,
        expected_status=ALLOWED_PUBLISH_STATUS,
        expected_category_id=category_id,
        expected_category_name=ALLOWLISTED_CATEGORY_NAME,
        expected_featured_media_id=featured_media_id,
        required_internal_url=internal_link_url,
    )
    result.update(
        {
            "operation": "PUBLISHED_VERIFIED",
            "publish_http_status": http_status,
            "preflight": preflight_result,
            "token_or_secret_recorded": False,
        }
    )
    return result


def schedule_existing_post(
    *,
    post_id_in_plan: str,
    post_id: int,
    title: str,
    target_url: str,
    anchor: str,
    rel: str,
    media_urls: list[str],
    category_id: int,
    featured_media_id: int,
    internal_link_url: str,
    publish_at: str,
    qa_status: str,
    confirmation: str,
) -> dict[str, Any]:
    """Schedule exactly the allowlisted, QA-passed Draft for a future time."""
    _validate_allowlisted_operation(
        post_id_in_plan=post_id_in_plan,
        post_id=post_id,
        title=title,
        target_url=target_url,
        anchor=anchor,
        rel=rel,
        media_urls=media_urls,
        category_id=category_id,
        featured_media_id=featured_media_id,
        internal_link_url=internal_link_url,
        confirmation=confirmation,
    )
    if qa_status.strip().upper() != "PASS":
        raise PublisherError("Schedule requires QA status PASS")
    try:
        parsed_date = datetime.fromisoformat(publish_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise PublisherError("publish-at must be an ISO-8601 date/time with timezone") from exc
    if parsed_date.tzinfo is None:
        raise PublisherError("publish-at must include a timezone")
    if parsed_date <= datetime.now(timezone.utc):
        raise PublisherError("publish-at must be in the future; use the explicit Publish operation for an immediate release")
    preflight_result = _preflight_allowlisted_post(
        post_id=post_id,
        title=title,
        target_url=target_url,
        anchor=anchor,
        rel=rel,
        media_urls=media_urls,
        category_id=category_id,
        featured_media_id=featured_media_id,
        internal_link_url=internal_link_url,
    )
    _, access_token = _load_publisher_context()
    payload = {"status": ALLOWED_SCHEDULE_STATUS, "date": publish_at, "publicize": "false"}
    try:
        response, http_status = _post_form(f"{POSTS_ENDPOINT}{int(post_id)}", payload, access_token)
        if not isinstance(response, dict) or int(response.get("ID", 0)) != int(post_id):
            raise PublisherError("Schedule response did not confirm the expected Post ID")
    except PublisherError as exc:
        reconciled = _reconcile_status(
            post_id=post_id,
            title=title,
            target_url=target_url,
            anchor=anchor,
            rel=rel,
            media_urls=media_urls,
            category_id=category_id,
            featured_media_id=featured_media_id,
            internal_link_url=internal_link_url,
            expected_status=ALLOWED_SCHEDULE_STATUS,
        )
        if reconciled:
            reconciled.update(
                {
                    "operation": "SCHEDULED_VERIFIED",
                    "schedule_http_status": None,
                    "scheduled_for": publish_at,
                    "reconciled_after_error": True,
                    "preflight": preflight_result,
                    "token_or_secret_recorded": False,
                }
            )
            return reconciled
        raise PublisherError(f"{exc}; reconciliation=not_verified; no retry was sent") from exc

    result = readback_post(
        post_id=post_id,
        title=title,
        target_url=target_url,
        anchor=anchor,
        rel=rel,
        expected_media_urls=media_urls,
        expected_status=ALLOWED_SCHEDULE_STATUS,
        expected_category_id=category_id,
        expected_category_name=ALLOWLISTED_CATEGORY_NAME,
        expected_featured_media_id=featured_media_id,
        required_internal_url=internal_link_url,
    )
    result.update(
        {
            "operation": "SCHEDULED_VERIFIED",
            "schedule_http_status": http_status,
            "scheduled_for": publish_at,
            "preflight": preflight_result,
            "token_or_secret_recorded": False,
        }
    )
    return result


def preflight(*, title: str, target_url: str, anchor: str) -> dict[str, Any]:
    _, access_token = _load_publisher_context()
    matches = _corresponding_posts(access_token=access_token, title=title, target_url=target_url, anchor=anchor)
    return {
        "site_id": SITE_ID,
        "site_url": SITE_URL,
        "title": title,
        "target_url": target_url,
        "matching_posts": [
            {
                "post_id": item.get("ID"),
                "status": item.get("status"),
                "title": html.unescape(str(item.get("title", ""))),
                "url": item.get("URL"),
                "slug": item.get("slug"),
            }
            for item in matches
        ],
        "can_create_one_draft": not matches,
        "publish_allowed": False,
        "token_or_secret_recorded": False,
    }


def create_one_draft(
    *,
    post_id_in_plan: str,
    title: str,
    body_html: str,
    target_url: str,
    anchor: str,
    rel: str,
    slug: str,
    media_urls: list[str],
    category_id: int,
    featured_media_id: int,
    internal_link_url: str,
    confirmation: str,
) -> dict[str, Any]:
    if post_id_in_plan != "POST-001" or confirmation != "POST-001":
        raise PublisherError("This Publisher Preview operation is allowlisted only for POST-001")
    if not title.strip() or not body_html.strip() or len(media_urls) != 4:
        raise PublisherError("Draft title, body, and exactly four media URLs are required")
    if rel not in {"nofollow", "sponsored", "ugc"}:
        raise PublisherError("Draft link rel must be an explicit safe value")
    if "status=publish" in body_html.casefold():
        raise PublisherError("Draft body contains a forbidden publish status marker")
    if int(category_id) != ALLOWLISTED_CATEGORY_ID:
        raise PublisherError("Draft create requires the verified Eco Enzyme category")
    if int(featured_media_id) != ALLOWLISTED_FEATURED_MEDIA_ID:
        raise PublisherError("Draft create requires the approved H2.1 Featured Image media ID")
    if internal_link_url != ALLOWLISTED_INTERNAL_URL or internal_link_url not in body_html:
        raise PublisherError("Draft create requires the approved same-site internal link")
    _, access_token = _load_publisher_context()
    matches = _corresponding_posts(access_token=access_token, title=title, target_url=target_url, anchor=anchor)
    if matches:
        existing = matches[0]
        existing_id = int(existing.get("ID", 0))
        if str(existing.get("status", "")) == "draft":
            return {
                "operation": "REUSE_EXISTING_DRAFT",
                "preexisting": True,
                "readback": readback_post(
                    post_id=existing_id,
                    title=title,
                    target_url=target_url,
                    anchor=anchor,
                    rel=rel,
                    expected_media_urls=media_urls,
                    expected_category_id=category_id,
                    expected_category_name=ALLOWLISTED_CATEGORY_NAME,
                    expected_featured_media_id=featured_media_id,
                    required_internal_url=internal_link_url,
                ),
                "publish_allowed": False,
            }
        raise PublisherError(f"A corresponding WordPress.com post already exists with ID {existing_id}; no duplicate created")

    payload = {
        "title": title,
        "content": body_html,
        "status": ALLOWED_WRITE_STATUS,
        "slug": slug,
        "type": "post",
        "publicize": "false",
        "categories": str(category_id),
        "featured_image": str(featured_media_id),
    }
    try:
        response, http_status = _post_form(CREATE_ENDPOINT, payload, access_token)
        if not isinstance(response, dict) or not response.get("ID"):
            raise PublisherError("Draft create response did not contain a Post ID")
    except PublisherError as exc:
        # Any uncertain result is reconciled with GET before this operation can
        # be attempted again. No automatic retry is allowed.
        reconciled = _corresponding_posts(access_token=access_token, title=title, target_url=target_url, anchor=anchor)
        raise PublisherError(f"{exc}; reconciliation_matches={len(reconciled)}; no retry was sent") from exc

    result = readback_post(
        post_id=int(response["ID"]),
        title=title,
        target_url=target_url,
        anchor=anchor,
        rel=rel,
        expected_media_urls=media_urls,
        expected_category_id=category_id,
        expected_category_name=ALLOWLISTED_CATEGORY_NAME,
        expected_featured_media_id=featured_media_id,
        required_internal_url=internal_link_url,
    )
    result["operation"] = "DRAFT_CREATED"
    result["preexisting"] = False
    result["create_http_status"] = http_status
    result["publish_allowed"] = False
    result["token_or_secret_recorded"] = False
    return result


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="FUWA3E Agent 2 WordPress.com controlled Publisher")
    sub = parser.add_subparsers(dest="command", required=True)
    pre = sub.add_parser("preflight", help="read-only duplicate preflight")
    pre.add_argument("--title", required=True)
    pre.add_argument("--target-url", required=True)
    pre.add_argument("--anchor", required=True)
    create = sub.add_parser("create-draft", help="create exactly one status=draft Post")
    create.add_argument("--post-id", required=True, help="allowlisted Agent 2 code, currently POST-001")
    create.add_argument("--title", required=True)
    create.add_argument("--body-file", required=True, type=Path)
    create.add_argument("--target-url", required=True)
    create.add_argument("--anchor", required=True)
    create.add_argument("--rel", required=True, choices=["nofollow", "sponsored", "ugc"])
    create.add_argument("--slug", required=True)
    create.add_argument("--media-urls-json", required=True, type=Path)
    create.add_argument("--category-id", required=True, type=int)
    create.add_argument("--featured-media-id", required=True, type=int)
    create.add_argument("--internal-link-url", required=True)
    create.add_argument("--confirm-one-draft", required=True, help="must exactly equal POST-001")
    media = sub.add_parser("upload-media", help="upload one approved image to the existing POST-001 Draft")
    media.add_argument("--post-id", required=True, help="allowlisted Agent 2 code, currently POST-001")
    media.add_argument("--wp-post-id", required=True, type=int)
    media.add_argument("--file", required=True, type=Path)
    media.add_argument("--title", required=True)
    media.add_argument("--alt", required=True)
    media.add_argument("--caption", required=True)
    media.add_argument("--confirm-post", required=True, help="must exactly equal POST-001")
    update = sub.add_parser("update-draft", help="update the existing POST-001 Draft, status remains draft")
    update.add_argument("--post-id", required=True, help="allowlisted Agent 2 code, currently POST-001")
    update.add_argument("--wp-post-id", required=True, type=int)
    update.add_argument("--title", required=True)
    update.add_argument("--body-file", required=True, type=Path)
    update.add_argument("--target-url", required=True)
    update.add_argument("--anchor", required=True)
    update.add_argument("--rel", required=True, choices=["nofollow", "sponsored", "ugc"])
    update.add_argument("--media-urls-json", required=True, type=Path)
    update.add_argument("--category-id", required=True, type=int)
    update.add_argument("--featured-media-id", required=True, type=int)
    update.add_argument("--internal-link-url", required=True)
    update.add_argument("--confirm-post", required=True, help="must exactly equal POST-001")
    for command, help_text, confirmation_name in (
        ("publish", "publish one verified POST-001 Draft", "confirm-publish"),
        ("schedule", "schedule one verified POST-001 Draft", "confirm-schedule"),
    ):
        action = sub.add_parser(command, help=help_text)
        action.add_argument("--post-id", required=True, help="allowlisted Agent 2 code, currently POST-001")
        action.add_argument("--wp-post-id", required=True, type=int)
        action.add_argument("--title", required=True)
        action.add_argument("--target-url", required=True)
        action.add_argument("--anchor", required=True)
        action.add_argument("--rel", required=True, choices=["nofollow", "sponsored", "ugc"])
        action.add_argument("--media-urls-json", required=True, type=Path)
        action.add_argument("--category-id", required=True, type=int)
        action.add_argument("--featured-media-id", required=True, type=int)
        action.add_argument("--internal-link-url", required=True)
        action.add_argument("--qa-status", required=True, choices=["PASS"])
        action.add_argument(f"--{confirmation_name}", required=True, help="must exactly equal POST-001")
        if command == "schedule":
            action.add_argument("--publish-at", required=True, help="ISO-8601 date/time with timezone")
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    args = _parser().parse_args(argv)
    try:
        if args.command == "preflight":
            result = preflight(title=args.title, target_url=args.target_url, anchor=args.anchor)
        elif args.command == "create-draft":
            media_urls_payload = json.loads(args.media_urls_json.read_text(encoding="utf-8"))
            if isinstance(media_urls_payload, dict):
                media_urls = [str(item) for item in media_urls_payload.get("media_urls", [])]
            elif isinstance(media_urls_payload, list):
                media_urls = [str(item) for item in media_urls_payload]
            else:
                raise PublisherError("media-urls-json must contain a JSON list or {media_urls: [...]} object")
            result = create_one_draft(
                post_id_in_plan=args.post_id,
                title=args.title,
                body_html=args.body_file.read_text(encoding="utf-8"),
                target_url=args.target_url,
                anchor=args.anchor,
                rel=args.rel,
                slug=args.slug,
                media_urls=media_urls,
                category_id=args.category_id,
                featured_media_id=args.featured_media_id,
                internal_link_url=args.internal_link_url,
                confirmation=args.confirm_one_draft,
            )
        elif args.command == "upload-media":
            result = upload_one_media(
                post_id_in_plan=args.post_id,
                post_id=args.wp_post_id,
                file_path=args.file,
                title=args.title,
                alt=args.alt,
                caption=args.caption,
                confirmation=args.confirm_post,
            )
        elif args.command == "update-draft":
            media_urls_payload = json.loads(args.media_urls_json.read_text(encoding="utf-8"))
            if isinstance(media_urls_payload, dict):
                media_urls = [str(item) for item in media_urls_payload.get("media_urls", [])]
            elif isinstance(media_urls_payload, list):
                media_urls = [str(item) for item in media_urls_payload]
            else:
                raise PublisherError("media-urls-json must contain a JSON list or {media_urls: [...]} object")
            result = update_existing_draft(
                post_id_in_plan=args.post_id,
                post_id=args.wp_post_id,
                title=args.title,
                body_html=args.body_file.read_text(encoding="utf-8"),
                target_url=args.target_url,
                anchor=args.anchor,
                rel=args.rel,
                media_urls=media_urls,
                category_id=args.category_id,
                featured_media_id=args.featured_media_id,
                internal_link_url=args.internal_link_url,
                confirmation=args.confirm_post,
            )
        elif args.command in {"publish", "schedule"}:
            media_urls_payload = json.loads(args.media_urls_json.read_text(encoding="utf-8"))
            if isinstance(media_urls_payload, dict):
                media_urls = [str(item) for item in media_urls_payload.get("media_urls", [])]
            elif isinstance(media_urls_payload, list):
                media_urls = [str(item) for item in media_urls_payload]
            else:
                raise PublisherError("media-urls-json must contain a JSON list or {media_urls: [...]} object")
            common = {
                "post_id_in_plan": args.post_id,
                "post_id": args.wp_post_id,
                "title": args.title,
                "target_url": args.target_url,
                "anchor": args.anchor,
                "rel": args.rel,
                "media_urls": media_urls,
                "category_id": args.category_id,
                "featured_media_id": args.featured_media_id,
                "internal_link_url": args.internal_link_url,
                "qa_status": args.qa_status,
            }
            if args.command == "publish":
                result = publish_existing_post(**common, confirmation=args.confirm_publish)
            else:
                result = schedule_existing_post(**common, publish_at=args.publish_at, confirmation=args.confirm_schedule)
        print(json.dumps(_safe_json(result), ensure_ascii=False, indent=2))
        return 0
    except (PublisherError, OSError, UnicodeError) as exc:
        print(json.dumps({"error": str(exc), "publish_allowed": False, "token_or_secret_recorded": False}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
