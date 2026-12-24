"""Offline tests for manifest-driven image validation and guarded Media writes."""

from __future__ import annotations

import base64
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from image_pipeline import build_media_plan
from media_publisher import MediaPublisher


PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


class MediaResponse:
    def __init__(self, status_code: int, payload: object) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> object:
        return self._payload


class MediaSession:
    def __init__(self, content: str) -> None:
        self.content = content
        self.featured_media = 0
        self.media: dict[str, object] | None = None
        self.post_calls: list[tuple[str, str]] = []

    def request(self, method: str, url: str, **kwargs: object) -> MediaResponse:
        if method == "GET" and "/media/9001" in url:
            return MediaResponse(200, self.media or {})
        if method == "GET" and url.endswith("/media"):
            return MediaResponse(200, [])
        if method == "POST" and url.endswith("/media"):
            self.post_calls.append((method, url))
            self.media = {
                "id": 9001,
                "slug": "approved",
                "source_url": "https://fuwa.com.vn/wp-content/uploads/approved.png",
                "alt_text": "Ảnh nguyên liệu được cấp quyền",
                "caption": {"raw": "Nguồn ảnh đã được Brand xác nhận."},
            }
            return MediaResponse(201, self.media)
        if method == "POST" and "/posts/22000" in url:
            self.post_calls.append((method, url))
            payload = kwargs.get("json") if isinstance(kwargs.get("json"), dict) else {}
            if "content" in payload:
                self.content = str(payload["content"])
            if "featured_media" in payload:
                self.featured_media = int(payload["featured_media"])
            return MediaResponse(200, {})
        if method == "GET" and "/posts/22000" in url:
            return MediaResponse(
                200,
                {
                    "id": 22000,
                    "status": "draft",
                    "featured_media": self.featured_media,
                    "content": {"raw": self.content},
                },
            )
        raise AssertionError(f"unexpected request: {method} {url}")


class ExistingMediaSession(MediaSession):
    def request(self, method: str, url: str, **kwargs: object) -> MediaResponse:
        if method == "GET" and url.endswith("/media"):
            return MediaResponse(
                200,
                [{
                    "id": 9001,
                    "slug": "approved",
                    "source_url": "https://fuwa.com.vn/wp-content/uploads/approved.png",
                    "alt_text": "Ảnh nguyên liệu được cấp quyền",
                    "caption": {"raw": "Nguồn ảnh đã được Brand xác nhận."},
                }],
            )
        return super().request(method, url, **kwargs)


class ImagePlanTests(unittest.TestCase):
    def test_wordpress_style_serialization_keeps_media_content_verifiable(self) -> None:
        expected = '<figure style="text-align:center;"><figcaption style="text-align:center;font-style:italic;">Ảnh</figcaption></figure>'
        wordpress = '<figure style="text-align:center"><figcaption style="text-align:center;font-style:italic">Ảnh</figcaption></figure>'
        self.assertTrue(MediaPublisher._content_matches(expected, wordpress))
        self.assertFalse(MediaPublisher._content_matches(expected, wordpress.replace("italic", "normal")))

    def test_missing_authorized_asset_stays_needs_review(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "IMAGE_MANIFEST.md").write_text(
                "| # | Placement | File/URL | Source/license | Width | Height | Bytes | ALT | Caption | Status |\n"
                "|---:|---|---|---|---:|---:|---:|---|---|---|\n"
                "| 1 | Sapo | Chưa có | Chưa có | — | — | — | Chưa chốt | Chưa chốt | `IMAGE_NEEDS_REVIEW` |\n",
                encoding="utf-8",
            )
            plan = build_media_plan(root)
            self.assertEqual("IMAGE_NEEDS_REVIEW", plan.status)
            self.assertIn("NO_AUTHORIZED_LOCAL_IMAGE_ASSET", plan.issues)

    def test_ready_manifest_requires_real_local_file_and_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "images").mkdir()
            (root / "images" / "approved.png").write_bytes(PNG_1X1)
            (root / "IMAGE_MANIFEST.md").write_text(
                "| # | Placement | File/URL | Source/license | Width | Height | Bytes | ALT | Caption | Status |\n"
                "|---:|---|---|---|---:|---:|---:|---|---|---|\n"
                "| 1 | Sapo | approved.png | Brand approval 2026-11-06 | 1 | 1 | 68 | Ảnh nguyên liệu được cấp quyền | Nguồn ảnh đã được Brand xác nhận. | `READY` |\n",
                encoding="utf-8",
            )
            plan = build_media_plan(root)
            self.assertEqual("READY", plan.status)
            self.assertEqual(1, len(plan.assets))
            self.assertEqual("Sapo", plan.assets[0].placement)


class GuardedMediaPublisherTests(unittest.TestCase):
    def test_exact_existing_media_is_reused_after_metadata_check(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "images").mkdir()
            (root / "images" / "approved.png").write_bytes(PNG_1X1)
            (root / "IMAGE_MANIFEST.md").write_text(
                "| # | Placement | File/URL | Source/license | Width | Height | Bytes | ALT | Caption | Status |\n"
                "|---:|---|---|---|---:|---:|---:|---|---|---|\n"
                "| 1 | Sapo | approved.png | Brand approval 2026-11-06 | 1 | 1 | 68 | Ảnh nguyên liệu được cấp quyền | Nguồn ảnh đã được Brand xác nhận. | `READY` |\n",
                encoding="utf-8",
            )
            plan = build_media_plan(root)
            session = ExistingMediaSession("<p>Sapo</p><h2 id=\"h2\">Tiêu đề</h2>")
            env = {
                "DRY_RUN": "true",
                "WP_ENVIRONMENT": "production",
                "PRODUCTION_MEDIA_DRAFT_ONLY": "true",
                "PRODUCTION_MEDIA_CONFIRMATION": "POST-002",
                "PRODUCTION_MEDIA_ALLOWED_SITE": "https://fuwa.com.vn",
                "PRODUCTION_MEDIA_MAX_PER_RUN": "2",
            }
            with patch.dict(os.environ, env, clear=True):
                result = MediaPublisher(session, "https://fuwa.com.vn").process(
                    plan,
                    post_code="POST-002",
                    post_id=22000,
                    content=session.content,
                )
            self.assertEqual("MEDIA_VERIFIED", result["status"])
            self.assertTrue(result["media"][0]["reused"])
            self.assertEqual(2, len(session.post_calls))

    def test_ready_media_is_uploaded_attached_and_read_back_as_draft(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "images").mkdir()
            (root / "images" / "approved.png").write_bytes(PNG_1X1)
            (root / "IMAGE_MANIFEST.md").write_text(
                "| # | Placement | File/URL | Source/license | Width | Height | Bytes | ALT | Caption | Status |\n"
                "|---:|---|---|---|---:|---:|---:|---|---|---|\n"
                "| 1 | Sapo | approved.png | Brand approval 2026-11-06 | 1 | 1 | 68 | Ảnh nguyên liệu được cấp quyền | Nguồn ảnh đã được Brand xác nhận. | `READY` |\n",
                encoding="utf-8",
            )
            plan = build_media_plan(root)
            session = MediaSession("<p>Sapo</p><h2 id=\"h2\">Tiêu đề</h2>")
            env = {
                "DRY_RUN": "true",
                "WP_ENVIRONMENT": "production",
                "PRODUCTION_MEDIA_DRAFT_ONLY": "true",
                "PRODUCTION_MEDIA_CONFIRMATION": "POST-002",
                "PRODUCTION_MEDIA_ALLOWED_SITE": "https://fuwa.com.vn",
                "PRODUCTION_MEDIA_MAX_PER_RUN": "3",
            }
            with patch.dict(os.environ, env, clear=True):
                result = MediaPublisher(session, "https://fuwa.com.vn").process(
                    plan,
                    post_code="POST-002",
                    post_id=22000,
                    content=session.content,
                )
            self.assertEqual("MEDIA_VERIFIED", result["status"])
            self.assertEqual(9001, result["featured_media"])
            self.assertEqual(3, len(session.post_calls))
            self.assertIn('class="wp-block-image aligncenter"', result["content_with_images"])
            self.assertIn('style="text-align:center;font-style:italic;"', result["content_with_images"])


if __name__ == "__main__":
    unittest.main()
