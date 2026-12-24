"""Mock end-to-end tests for the shared Agent 1 Publisher."""

from __future__ import annotations

import os
import tempfile
import unittest
import base64
from pathlib import Path
from unittest.mock import patch

import requests

from agent1_publisher import Agent1Publisher
from content_plan import load_content_plan_post
from publisher_categories import PublisherCategoryError, resolve_category_id
from publisher_common import markdown_to_wordpress
from publisher_identity import PublisherIdentityError
from safety import SafetyError


PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScL5dwAAAABJRU5ErkJggg=="
)


def write_required_image_manifest(directory: Path) -> None:
    images = directory / "images"
    images.mkdir(exist_ok=True)
    rows = []
    for number in range(1, 5):
        filename = f"h2-{number}.png"
        (images / filename).write_bytes(PNG_1X1)
        rows.append(
            f"| {number} | H2.{number} | images/{filename} | test license | 1 | 1 | {len(PNG_1X1)} | FUWA3E minh họa {number} | Caption {number} | `READY` |"
        )
    (directory / "IMAGE_MANIFEST.md").write_text(
        "| # | Placement | File/URL | Source/license | Width | Height | Bytes | ALT | Caption | Status |\n"
        "|---:|---|---|---|---:|---:|---:|---|---|---|\n"
        + "\n".join(rows) + "\n",
        encoding="utf-8",
    )


class Response:
    def __init__(self, status_code: int, payload: object) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> object:
        return self._payload


def post_002_draft(directory: Path) -> Path:
    path = directory / "DRAFT.md"
    path.write_text(
        """# POST-002 — Bản thảo

## Thông tin SEO

- Slug đề xuất: `fuwa3e-la-gi`

## Bản thảo nội dung

# FUWA3E là gì?

## FUWA3E là gì? Tên gọi, thương hiệu và dữ liệu cần đọc

FUWA3E là thương hiệu sản phẩm làm sạch. Bài viết giải thích thương hiệu, thông tin nguồn gốc, sản phẩm và cách kiểm tra nguồn chính thức bằng dữ liệu đã xác minh.

Nội dung cũng phân biệt tên gọi, phạm vi, trách nhiệm, nhãn, trang riêng lẻ, lựa chọn, đối chiếu, đọc đúng và tránh suy đoán; phần giới thiệu nêu thông tin toàn diện, đơn giản, có hoặc không có dữ liệu chịu trách nhiệm rõ ràng.

## Kết luận

FUWA3E là thương hiệu sản phẩm làm sạch được bài viết giới thiệu qua thông tin nguồn gốc, phạm vi sản phẩm, dữ liệu thương hiệu và cách kiểm tra nguồn chính thức. Người đọc nên phân biệt tên thương hiệu, sản phẩm, đơn vị chịu trách nhiệm và thông tin trên nhãn. Việc đối chiếu dữ liệu giúp lựa chọn đúng thông tin, tránh suy đoán từ tên gọi hoặc một trang riêng lẻ cho toàn bộ thương hiệu.
""",
        encoding="utf-8",
    )
    write_required_image_manifest(directory)
    return path


def post_001_draft(directory: Path) -> Path:
    path = directory / "DRAFT.md"
    path.write_text(
        """# POST-001 — Bản thảo

## Thông tin SEO

- Slug đề xuất: `eco-enzyme-fuwa3e-thanh-phan`

## Bản thảo nội dung

# Eco Enzyme FUWA3E là gì? Hiểu đúng về vỏ dứa và thành phần làm sạch

## Eco Enzyme FUWA3E trong công thức làm sạch

Eco-Enzyme vỏ dứa dịch lên men thành phần làm sạch chất hoạt động bề mặt chất bảo quản công thức sản phẩm nhãn hướng dẫn sử dụng bề mặt nguồn chính thức bằng chứng lựa chọn đúng SKU nền tảng vai trò khác nhau người đọc cần đối chiếu cách dựa phù hợp hơn tránh suy diễn toàn bộ liệu nguyên thể vậy.

## Kết luận

Eco-Enzyme từ vỏ dứa là nền tảng nguyên liệu trong công thức làm sạch; dịch lên men, enzyme cụ thể, chất hoạt động bề mặt và chất bảo quản có vai trò khác nhau. Người đọc cần xem đúng SKU, đối chiếu thành phần, hướng dẫn sử dụng, bề mặt và nguồn chính thức. Cách đọc nhãn dựa trên bằng chứng giúp lựa chọn sản phẩm phù hợp hơn, tránh suy diễn từ một thành phần cho toàn bộ công thức.
""",
        encoding="utf-8",
    )
    write_required_image_manifest(directory)
    return path


class PublisherSession:
    def __init__(self, *, existing: bool, content: str, title: str, slug: str, category_id: int = 681, status: str = "draft", post_code: str = "POST-002") -> None:
        self.existing = existing
        self.content = content
        self.title = title
        self.slug = slug
        self.category_id = category_id
        self.status = status
        self.post_code = post_code
        self.post_calls: list[tuple[str, str]] = []
        self.post_bodies: list[dict | None] = []

    def request(self, method: str, url: str, *, params: dict | None = None, json: dict | None = None, **kwargs: object) -> Response:
        if method == "GET" and url.endswith("/wp-json"):
            return Response(200, {})
        if method == "GET" and url.endswith("/users/me"):
            return Response(200, {"id": 10095, "capabilities": {"edit_posts": True}, "roles": ["author"]})
        if method == "OPTIONS":
            return Response(200, {})
        if method == "GET" and "/categories" in url:
            raise AssertionError("Publisher must use the administrator-supplied category ID registry")
        if method == "GET" and url.endswith("/posts"):
            if self.existing:
                return Response(200, [{"id": 22000, "status": self.status, "slug": self.slug, "title": {"rendered": self.title}}])
            return Response(200, [])
        if method == "GET" and "/posts/22000" in url:
            return Response(200, self.post_payload())
        if method == "POST" and url.endswith("/posts"):
            self.post_calls.append((method, url))
            self.post_bodies.append(json)
            return Response(201, {"id": 22000})
        if method == "POST" and "/posts/22000" in url:
            self.post_calls.append((method, url))
            self.post_bodies.append(json)
            if isinstance(json, dict) and isinstance(json.get("content"), str):
                self.content = json["content"]
            return Response(200, {"id": 22000})
        raise AssertionError(f"unexpected mock request: {method} {url}")

    def post_payload(self) -> dict:
        return {
            "id": 22000,
            "type": "post",
            "status": self.status,
            "slug": self.slug,
            "title": {"raw": self.title},
            "categories": [self.category_id],
            "content": {"raw": self.content},
            "meta": {"_fuwa3e_agent1_post_code": self.post_code},
        }


class AmbiguousCreateSession(PublisherSession):
    def __init__(self, *, content: str, title: str, slug: str) -> None:
        super().__init__(existing=False, content=content, title=title, slug=slug)
        self.timed_out = False

    def request(self, method: str, url: str, **kwargs: object) -> Response:
        if method == "POST" and url.endswith("/posts") and not self.timed_out:
            self.timed_out = True
            self.existing = True
            self.post_calls.append((method, url))
            raise requests.Timeout("simulated ambiguous create")
        return super().request(method, url, **kwargs)


class SharedPublisherTests(unittest.TestCase):
    def test_same_page_toc_links_are_rendered_as_safe_html_anchors(self) -> None:
        rendered = markdown_to_wordpress("## Mục lục\n\n1. [Đến phần](#den-phan)\n\n## Đến phần\n\nNội dung hợp lệ.")
        self.assertIn('<a href="#den-phan">Đến phần</a>', rendered)
        self.assertIn('<h2 id="den-phan">Đến phần</h2>', rendered)
        self.assertNotIn('[Đến phần](#den-phan)', rendered)

    def test_existing_draft_with_publisher_figures_keeps_identity_verifiable(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            draft = post_002_draft(Path(temp))
            publisher = Agent1Publisher(Path(__file__).resolve().parent)
            item = publisher.prepare("POST-002", draft)
            managed_figure = '<figure class="wp-block-image"><img src="https://fuwa.com.vn/a.webp" alt="A" /></figure>'
            existing_content = item.content.replace("</p>", "</p>" + managed_figure, 1)
            session = PublisherSession(existing=True, content=existing_content, title=item.identity.title, slug=item.identity.slug)
            verification = publisher._verify_post(session, "https://fuwa.com.vn", 22000, item, 681)
            self.assertTrue(verification["identity_checks"]["content"])
            session.content = existing_content.replace('id="fuwa3e-la-gi', 'id="fuwa3e-là-gì', 1)
            verification = publisher._verify_post(session, "https://fuwa.com.vn", 22000, item, 681)
            self.assertTrue(verification["identity_checks"]["content"])
            session.content = existing_content.replace("thương hiệu", "nội dung khác", 1)
            with self.assertRaises(PublisherIdentityError):
                publisher._verify_post(session, "https://fuwa.com.vn", 22000, item, 681)

    def test_required_rank_math_opt_in_blocks_before_creating_a_draft(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            draft = post_002_draft(Path(temp))
            publisher = Agent1Publisher(Path(__file__).resolve().parent)
            item = publisher.prepare("POST-002", draft)
            session = PublisherSession(existing=False, content=item.content, title=item.identity.title, slug=item.identity.slug)
            env = {"WP_BASE_URL": "https://fuwa.com.vn", "DRY_RUN": "true", "WP_ENVIRONMENT": "production"}
            with patch.dict(os.environ, env, clear=True):
                with self.assertRaises(SafetyError):
                    publisher.run(item, execute=True, require_rank_math=True, session=session)
            self.assertEqual([], session.post_calls)

    def test_all_content_plan_category_names_have_admin_supplied_ids(self) -> None:
        project = Path(__file__).resolve().parent
        expected = {
            "Eco Enzyme": 679,
            "Sản Phẩm Tẩy Rửa": 681,
            "Mô Hình Kinh Tế Tuần Hoàn": 678,
            "Chứng Nhận An Toàn": 680,
        }
        for category_name, category_id in expected.items():
            self.assertEqual(category_id, resolve_category_id(project, category_name)[0])

        for post_number in range(1, 12):
            post_code = f"POST-{post_number:03d}"
            plan = load_content_plan_post(project, post_code)
            resolved_id, _ = resolve_category_id(project, plan.category)
            self.assertEqual(expected[plan.category], resolved_id, post_code)

    def test_unknown_category_is_blocked_before_api_write(self) -> None:
        with self.assertRaises(PublisherCategoryError):
            resolve_category_id(Path(__file__).resolve().parent, "Unmapped category")

    def test_post_002_can_prepare_and_create_new_draft_with_mock_api(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            draft = post_002_draft(Path(temp))
            publisher = Agent1Publisher(Path(__file__).resolve().parent)
            item = publisher.prepare("POST-002", draft)
            session = PublisherSession(existing=False, content=item.content, title=item.identity.title, slug=item.identity.slug)
            env = {
                "WP_BASE_URL": "https://fuwa.com.vn",
                "DRY_RUN": "true",
                "WP_ENVIRONMENT": "production",
                "PRODUCTION_DRAFT_ONLY": "true",
                "PRODUCTION_DRAFT_CONFIRMATION": "POST-002",
                "PRODUCTION_DRAFT_ALLOWED_SITE": "https://fuwa.com.vn",
                "PRODUCTION_DRAFT_MAX_PER_RUN": "1",
            }
            with patch.dict(os.environ, env, clear=True):
                result = publisher.run(item, execute=True, session=session)
            self.assertEqual("DRAFT_CREATED", result["status"])
            self.assertEqual(1, len(session.post_calls))
            self.assertEqual({"_fuwa3e_agent1_post_code": "POST-002"}, session.post_bodies[0]["meta"])
            self.assertEqual([681], session.post_bodies[0]["categories"])

    def test_existing_post_002_is_not_duplicated_without_update_opt_in(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            draft = post_002_draft(Path(temp))
            publisher = Agent1Publisher(Path(__file__).resolve().parent)
            item = publisher.prepare("POST-002", draft)
            session = PublisherSession(existing=True, content=item.content, title=item.identity.title, slug=item.identity.slug)
            env = {
                "WP_BASE_URL": "https://fuwa.com.vn",
                "DRY_RUN": "true",
                "WP_ENVIRONMENT": "production",
                "PRODUCTION_DRAFT_ONLY": "true",
                "PRODUCTION_DRAFT_CONFIRMATION": "POST-002",
                "PRODUCTION_DRAFT_ALLOWED_SITE": "https://fuwa.com.vn",
                "PRODUCTION_DRAFT_MAX_PER_RUN": "1",
            }
            with patch.dict(os.environ, env, clear=True):
                result = publisher.run(item, execute=True, session=session)
            self.assertEqual("DRAFT_EXISTS", result["status"])
            self.assertEqual([], session.post_calls)

    def test_existing_post_002_requires_separate_update_opt_in(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            draft = post_002_draft(Path(temp))
            publisher = Agent1Publisher(Path(__file__).resolve().parent)
            item = publisher.prepare("POST-002", draft)
            session = PublisherSession(existing=True, content=item.content, title=item.identity.title, slug=item.identity.slug)
            env = {
                "WP_BASE_URL": "https://fuwa.com.vn",
                "DRY_RUN": "true",
                "WP_ENVIRONMENT": "production",
                "PRODUCTION_DRAFT_UPDATE_ONLY": "true",
                "PRODUCTION_DRAFT_UPDATE_CONFIRMATION": "POST-002",
                "PRODUCTION_DRAFT_UPDATE_ALLOWED_SITE": "https://fuwa.com.vn",
                "PRODUCTION_DRAFT_UPDATE_MAX_PER_RUN": "1",
            }
            with patch.dict(os.environ, env, clear=True):
                result = publisher.run(item, execute=True, update_existing=True, session=session)
            self.assertEqual("DRAFT_UPDATED", result["status"])
            self.assertEqual(1, len(session.post_calls))

    def test_post_001_can_update_existing_draft_with_shared_publisher(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            draft = post_001_draft(Path(temp))
            publisher = Agent1Publisher(Path(__file__).resolve().parent)
            item = publisher.prepare("POST-001", draft)
            session = PublisherSession(existing=True, content=item.content, title=item.identity.title, slug=item.identity.slug, category_id=679, post_code="POST-001")
            env = {
                "WP_BASE_URL": "https://fuwa.com.vn",
                "DRY_RUN": "true",
                "WP_ENVIRONMENT": "production",
                "PRODUCTION_DRAFT_UPDATE_ONLY": "true",
                "PRODUCTION_DRAFT_UPDATE_CONFIRMATION": "POST-001",
                "PRODUCTION_DRAFT_UPDATE_ALLOWED_SITE": "https://fuwa.com.vn",
                "PRODUCTION_DRAFT_UPDATE_MAX_PER_RUN": "1",
            }
            with patch.dict(os.environ, env, clear=True):
                result = publisher.run(item, execute=True, update_existing=True, session=session)
            self.assertEqual("DRAFT_UPDATED", result["status"])
            self.assertEqual(1, len(session.post_calls))

    def test_explicit_update_replaces_an_old_bound_draft_content(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            draft = post_002_draft(Path(temp))
            publisher = Agent1Publisher(Path(__file__).resolve().parent)
            item = publisher.prepare("POST-002", draft)
            session = PublisherSession(existing=True, content="<p>Nội dung Draft cũ.</p>", title=item.identity.title, slug=item.identity.slug)
            env = {
                "WP_BASE_URL": "https://fuwa.com.vn",
                "DRY_RUN": "true",
                "WP_ENVIRONMENT": "production",
                "PRODUCTION_DRAFT_UPDATE_ONLY": "true",
                "PRODUCTION_DRAFT_UPDATE_CONFIRMATION": "POST-002",
                "PRODUCTION_DRAFT_UPDATE_ALLOWED_SITE": "https://fuwa.com.vn",
                "PRODUCTION_DRAFT_UPDATE_MAX_PER_RUN": "1",
            }
            with patch.dict(os.environ, env, clear=True):
                result = publisher.run(item, execute=True, update_existing=True, session=session)
            self.assertEqual("DRAFT_UPDATED", result["status"])
            self.assertTrue(result["verification"]["identity_checks"]["content"])
            self.assertEqual(item.content, session.content)

    def test_published_matching_post_is_blocked_without_post(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            draft = post_002_draft(Path(temp))
            publisher = Agent1Publisher(Path(__file__).resolve().parent)
            item = publisher.prepare("POST-002", draft)
            session = PublisherSession(existing=True, content=item.content, title=item.identity.title, slug=item.identity.slug, status="publish")
            env = {
                "WP_BASE_URL": "https://fuwa.com.vn",
                "DRY_RUN": "true",
                "WP_ENVIRONMENT": "production",
                "PRODUCTION_DRAFT_UPDATE_ONLY": "true",
                "PRODUCTION_DRAFT_UPDATE_CONFIRMATION": "POST-002",
                "PRODUCTION_DRAFT_UPDATE_ALLOWED_SITE": "https://fuwa.com.vn",
                "PRODUCTION_DRAFT_UPDATE_MAX_PER_RUN": "1",
            }
            with patch.dict(os.environ, env, clear=True):
                with self.assertRaises(Exception):
                    publisher.run(item, execute=True, update_existing=True, session=session)
            self.assertEqual([], session.post_calls)

    def test_ambiguous_create_is_reconciled_by_get_without_retry(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            draft = post_002_draft(Path(temp))
            publisher = Agent1Publisher(Path(__file__).resolve().parent)
            item = publisher.prepare("POST-002", draft)
            session = AmbiguousCreateSession(content=item.content, title=item.identity.title, slug=item.identity.slug)
            env = {
                "WP_BASE_URL": "https://fuwa.com.vn",
                "DRY_RUN": "true",
                "WP_ENVIRONMENT": "production",
                "PRODUCTION_DRAFT_ONLY": "true",
                "PRODUCTION_DRAFT_CONFIRMATION": "POST-002",
                "PRODUCTION_DRAFT_ALLOWED_SITE": "https://fuwa.com.vn",
                "PRODUCTION_DRAFT_MAX_PER_RUN": "1",
            }
            with patch.dict(os.environ, env, clear=True):
                result = publisher.run(item, execute=True, session=session)
            self.assertEqual("DRAFT_CREATED", result["status"])
            self.assertTrue(result["ambiguous_post_reconciled"])
            self.assertEqual(1, len(session.post_calls))


if __name__ == "__main__":
    unittest.main()
