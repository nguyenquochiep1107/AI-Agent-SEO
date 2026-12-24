"""Reusable, guarded Media Library upload and Draft attachment flow."""

from __future__ import annotations

import html
import mimetypes
import os
import re
from pathlib import Path
from typing import Any

import requests

from image_pipeline import ImageAsset, MediaPlan
from safety import SafetyError, assert_staging_target, get_safety_config


class MediaPublisherError(RuntimeError):
    """Raised when a Media operation cannot be verified safely."""


class MediaPublisher:
    def __init__(
        self,
        session: requests.Session,
        base_url: str,
        *,
        batch_manifest_sha256: str | None = None,
        batch_request_state: dict[str, int] | None = None,
        expected_post_status: str = "draft",
    ) -> None:
        self.session = session
        self.base_url = base_url.rstrip("/")
        self.request_count = 0
        self.batch_manifest_sha256 = batch_manifest_sha256
        self.batch_request_state = batch_request_state
        self.expected_post_status = expected_post_status

    def _request(self, method: str, url: str, *, params: dict[str, Any] | None = None, json: dict[str, Any] | None = None, files: Any = None, data: dict[str, Any] | None = None) -> requests.Response:
        try:
            return self.session.request(
                method,
                url,
                params=params,
                json=json,
                files=files,
                data=data,
                timeout=(10, 30),
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise MediaPublisherError("Media HTTPS request failed; no retry was attempted") from exc

    def _guard_write(self, target: str, *, post_code: str, post_id: int, operation: str) -> None:
        config = get_safety_config()
        if self.batch_manifest_sha256 is not None:
            if self.batch_request_state is None:
                raise MediaPublisherError("batch Media state is required for a manifest-bound request")
            request_count = int(self.batch_request_state.get("count", 0))
            if config.production_scheduled_media_only:
                config.assert_production_scheduled_media_allowed(
                    target=target,
                    post_id=post_id,
                    post_code=post_code,
                    status=self.expected_post_status,
                    operation=operation,
                    manifest_sha256=self.batch_manifest_sha256,
                    request_count=request_count,
                )
            else:
                config.assert_production_batch_media_allowed(
                    target=target,
                    post_id=post_id,
                    post_code=post_code,
                    status=self.expected_post_status,
                    operation=operation,
                    manifest_sha256=self.batch_manifest_sha256,
                    request_count=request_count,
                )
            self.batch_request_state["count"] = request_count + 1
        elif config.production_media_draft_only:
            config.assert_production_media_draft_allowed(
                target=target,
                post_id=post_id,
                post_code=post_code,
                status="draft",
                operation=operation,
                request_count=self.request_count,
            )
        else:
            config.assert_write_allowed(
                target=target,
                fields={operation},
                allowed_fields={"upload", "attach", "content"},
            )
            assert_staging_target(target, os.getenv("STAGING_BASE_URL", ""))
        self.request_count += 1

    def _existing_media(self, asset: ImageAsset) -> dict[str, Any] | None:
        """Reuse only the exact already-verified asset, never a name collision."""
        filename = Path(asset.path).name
        url = f"{self.base_url}/wp-json/wp/v2/media"
        response = self._request("GET", url, params={"context": "edit", "search": Path(filename).stem, "per_page": 100})
        if response.status_code != 200:
            raise MediaPublisherError(f"Media duplicate check returned HTTP {response.status_code}")
        try:
            values = response.json()
        except ValueError as exc:
            raise MediaPublisherError("Media duplicate check returned invalid JSON") from exc
        for value in values if isinstance(values, list) else []:
            if not isinstance(value, dict):
                continue
            source_url = str(value.get("source_url", ""))
            if source_url.endswith("/" + filename) or value.get("slug") == Path(filename).stem:
                caption_value = value.get("caption")
                if isinstance(caption_value, dict):
                    caption_value = caption_value.get("raw", caption_value.get("rendered", ""))
                if value.get("alt_text") != asset.alt or caption_value != asset.caption:
                    raise MediaPublisherError("an existing Media item has the same filename but different metadata")
                return value
        return None

    def _upload_one(self, asset: ImageAsset, *, post_code: str, post_id: int) -> dict[str, Any]:
        existing = self._existing_media(asset)
        if existing:
            return {"id": int(existing["id"]), "source_url": existing.get("source_url"), "reused": True, "asset": asset.as_dict()}
        target = f"{self.base_url}/wp-json/wp/v2/media"
        self._guard_write(target, post_code=post_code, post_id=post_id, operation="upload")
        path = Path(asset.path)
        with path.open("rb") as handle:
            response = self._request(
                "POST",
                target,
                files={"file": (path.name, handle, asset.mime_type)},
                data={"alt_text": asset.alt, "caption": asset.caption},
            )
        if response.status_code != 201:
            raise MediaPublisherError(f"Media upload returned HTTP {response.status_code}")
        created = response.json()
        media_id = created.get("id") if isinstance(created, dict) else None
        if not isinstance(media_id, int):
            raise MediaPublisherError("Media upload response did not contain a valid media ID")
        verify = self._request("GET", f"{target}/{media_id}", params={"context": "edit"})
        if verify.status_code != 200:
            raise MediaPublisherError(f"Media verification returned HTTP {verify.status_code}")
        verified = verify.json()
        if not isinstance(verified, dict):
            raise MediaPublisherError("Media verification returned invalid JSON")
        verified_caption = verified.get("caption") if isinstance(verified, dict) else None
        if isinstance(verified_caption, dict):
            verified_caption = verified_caption.get("raw", verified_caption.get("rendered", ""))
        if verified.get("id") != media_id or verified.get("alt_text") != asset.alt or verified_caption != asset.caption:
            raise MediaPublisherError("Media verification did not match ALT or caption")
        return {"id": media_id, "source_url": verified.get("source_url"), "reused": False, "asset": asset.as_dict()}

    @staticmethod
    def _canonicalize_inline_styles(content: str) -> str:
        """Ignore harmless WordPress style serialization differences.

        WordPress commonly removes a trailing semicolon from inline styles.
        The Media verification must still fail for a changed declaration, URL,
        caption, status or featured image; it only treats that serialization
        difference as equivalent.
        """
        def normalize(match: re.Match[str]) -> str:
            declarations = [part.strip().rstrip(";") for part in match.group(1).split(";") if part.strip()]
            return 'style="' + ";".join(declarations) + '"'

        return re.sub(r'style="([^"]*)"', normalize, content)

    @classmethod
    def _content_matches(cls, expected: str, actual: str) -> bool:
        return cls._canonicalize_inline_styles(expected) == cls._canonicalize_inline_styles(actual)

    @staticmethod
    def remove_managed_figures(content: str) -> str:
        """Remove only Agent 1 figure markup before a controlled Media repair."""
        return re.sub(
            r'<figure\b[^>]*class="[^"]*\bwp-block-image\b[^"]*"[^>]*>.*?</figure>',
            "",
            content,
            flags=re.IGNORECASE | re.DOTALL,
        )

    @staticmethod
    def inject_images(content: str, media: list[dict[str, Any]]) -> str:
        """Insert verified Media after Sapo or numbered H2 placements."""
        result = content
        for value in media:
            asset = value["asset"]
            source_url = str(value.get("source_url") or "")
            if not source_url or source_url in result:
                continue
            figure = (
                '<figure class="wp-block-image aligncenter" style="text-align:center;">'
                f'<img src="{html.escape(source_url, quote=True)}" '
                f'alt="{html.escape(asset["alt"], quote=True)}" '
                'style="display:block;margin-left:auto;margin-right:auto;" />'
                f'<figcaption style="text-align:center;font-style:italic;">{html.escape(asset["caption"])}</figcaption>'
                '</figure>'
            )
            placement = asset["placement"].strip().lower()
            if placement.startswith("sapo"):
                index = result.find("</p>")
                result = result[: index + 4] + figure + result[index + 4 :] if index >= 0 else figure + result
            elif placement.startswith("h2.") and placement[3:].isdigit():
                target = int(placement[3:])
                positions = []
                for heading in re.finditer(r"<h2\b[^>]*>(.*?)</h2>", result, flags=re.IGNORECASE | re.DOTALL):
                    heading_text = html.unescape(re.sub(r"<[^>]+>", "", heading.group(1))).strip()
                    if heading_text.casefold() in {"mục lục", "câu hỏi thường gặp", "kết luận"}:
                        continue
                    positions.append(heading.end())
                if len(positions) >= target:
                    index = positions[target - 1]
                    result = result[:index] + figure + result[index:]
                else:
                    result += figure
            else:
                result += figure
        return result

    def process(
        self,
        plan: MediaPlan,
        *,
        post_code: str,
        post_id: int,
        content: str,
    ) -> dict[str, Any]:
        if plan.status != "READY" or not plan.assets:
            raise MediaPublisherError("IMAGE_NEEDS_REVIEW: no fully verified authorized image plan")
        uploaded = [self._upload_one(asset, post_code=post_code, post_id=post_id) for asset in plan.assets]
        new_content = self.inject_images(content, uploaded)
        if not uploaded:
            raise MediaPublisherError("no Media was uploaded or reused")

        post_url = f"{self.base_url}/wp-json/wp/v2/posts/{int(post_id)}"
        config = get_safety_config()
        if new_content != content:
            self._guard_write(post_url, post_code=post_code, post_id=post_id, operation="content")
            response = self._request("POST", post_url, json={"content": new_content})
            if response.status_code not in {200, 201}:
                raise MediaPublisherError(f"content image update returned HTTP {response.status_code}")
        self._guard_write(post_url, post_code=post_code, post_id=post_id, operation="attach")
        attach_response = self._request("POST", post_url, json={"featured_media": uploaded[0]["id"]})
        if attach_response.status_code not in {200, 201}:
            raise MediaPublisherError(f"featured_media update returned HTTP {attach_response.status_code}")
        verify = self._request("GET", post_url, params={"context": "edit"})
        if verify.status_code != 200:
            raise MediaPublisherError(f"Post Media verification returned HTTP {verify.status_code}")
        post = verify.json()
        if (
            post.get("status") != self.expected_post_status
            or post.get("featured_media") != uploaded[0]["id"]
            or (
                new_content != content
                and not self._content_matches(new_content, str((post.get("content") or {}).get("raw", "")))
            )
        ):
            raise MediaPublisherError("Post Media verification did not match Draft or featured image")
        return {
            "status": "MEDIA_VERIFIED",
            "featured_media": uploaded[0]["id"],
            "media": uploaded,
            "content_with_images": new_content,
        }
