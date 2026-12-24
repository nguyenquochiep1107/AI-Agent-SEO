import unittest
from unittest.mock import patch

import wordpress_publisher as publisher


class PublisherContractTests(unittest.TestCase):
    def test_readback_requires_draft_and_exact_target_link(self) -> None:
        payload = {
            "ID": 123,
            "site_ID": publisher.SITE_ID,
            "title": "Test title",
            "status": "draft",
            "URL": "https://nepsongxanh.wordpress.com/?p=123",
            "slug": "test-title",
            "content": '<p>Text <a href="https://fuwa.com.vn/source/" rel="nofollow">eco enzyme fuwa3e</a></p>',
        }
        result = publisher._validate_readback(
            payload=payload,
            expected_title="Test title",
            expected_site_id=publisher.SITE_ID,
            target_url="https://fuwa.com.vn/source/",
            anchor="eco enzyme fuwa3e",
            rel="nofollow",
        )
        self.assertEqual(result["status"], "draft")
        self.assertEqual(result["target_link_count"], 1)

    def test_readback_requires_four_approved_media_urls(self) -> None:
        media_urls = [f"https://cdn.example/{index}.jpg" for index in range(1, 5)]
        images = "".join(f'<figure><img src="{url}" alt="alt" /></figure>' for url in media_urls)
        payload = {
            "ID": 123,
            "site_ID": publisher.SITE_ID,
            "title": "Test title",
            "status": "draft",
            "URL": "https://nepsongxanh.wordpress.com/?p=123",
            "slug": "test-title",
            "content": (
                '<p>Text <a href="https://fuwa.com.vn/source/" rel="nofollow">eco enzyme fuwa3e</a></p>'
                + images
            ),
        }
        result = publisher._validate_readback(
            payload=payload,
            expected_title="Test title",
            expected_site_id=publisher.SITE_ID,
            target_url="https://fuwa.com.vn/source/",
            anchor="eco enzyme fuwa3e",
            rel="nofollow",
            expected_media_urls=media_urls,
        )
        self.assertTrue(result["media_readback"])
        self.assertEqual(result["media_count"], 4)

    def test_create_payload_is_draft_only(self) -> None:
        captured = {}
        media_urls = [f"https://cdn.example/{index}.jpg" for index in range(1, 5)]

        def fake_post(endpoint, payload, access_token):
            captured.update(payload)
            return {"ID": 123}, 200

        with (
            patch.object(publisher, "_load_publisher_context", return_value=({}, "token-not-printed")),
            patch.object(publisher, "_corresponding_posts", return_value=[]),
            patch.object(publisher, "_post_form", side_effect=fake_post),
            patch.object(publisher, "readback_post", return_value={"post_id": 123, "status": "draft"}),
        ):
            result = publisher.create_one_draft(
                post_id_in_plan="POST-001",
                title="Test title",
                body_html=(
                    '<p><a href="https://fuwa.com.vn/source/" rel="nofollow">eco enzyme fuwa3e</a></p>'
                    f'<p><a href="{publisher.ALLOWLISTED_INTERNAL_URL}">Khi nào nên ưu tiên?</a></p>'
                    + ''.join(f'<figure><img src="{url}" alt="alt" /></figure>' for url in media_urls)
                ),
                target_url="https://fuwa.com.vn/source/",
                anchor="eco enzyme fuwa3e",
                rel="nofollow",
                slug="test-title",
                media_urls=media_urls,
                category_id=publisher.ALLOWLISTED_CATEGORY_ID,
                featured_media_id=publisher.ALLOWLISTED_FEATURED_MEDIA_ID,
                internal_link_url=publisher.ALLOWLISTED_INTERNAL_URL,
                confirmation="POST-001",
            )
        self.assertEqual(captured["status"], "draft")
        self.assertEqual(captured["publicize"], "false")
        self.assertEqual(captured["categories"], str(publisher.ALLOWLISTED_CATEGORY_ID))
        self.assertEqual(captured["featured_image"], str(publisher.ALLOWLISTED_FEATURED_MEDIA_ID))
        self.assertEqual(result["operation"], "DRAFT_CREATED")

    def test_allowlist_rejects_other_post_code(self) -> None:
        with self.assertRaises(publisher.PublisherError):
            publisher.create_one_draft(
                post_id_in_plan="POST-002",
                title="Test title",
                body_html="<p>Body</p>",
                target_url="https://fuwa.com.vn/source/",
                anchor="anchor",
                rel="nofollow",
                slug="test-title",
                media_urls=[f"https://cdn.example/{index}.jpg" for index in range(1, 5)],
                category_id=publisher.ALLOWLISTED_CATEGORY_ID,
                featured_media_id=publisher.ALLOWLISTED_FEATURED_MEDIA_ID,
                internal_link_url=publisher.ALLOWLISTED_INTERNAL_URL,
                confirmation="POST-002",
            )

    def test_publish_is_allowlisted_and_requires_qa_pass(self) -> None:
        with self.assertRaises(publisher.PublisherError):
            publisher.publish_existing_post(
                post_id_in_plan="POST-002",
                post_id=2394,
                title="Test title",
                target_url="https://fuwa.com.vn/source/",
                anchor="eco enzyme fuwa3e",
                rel="nofollow",
                media_urls=[f"https://cdn.example/{index}.jpg" for index in range(1, 5)],
                category_id=publisher.ALLOWLISTED_CATEGORY_ID,
                featured_media_id=publisher.ALLOWLISTED_FEATURED_MEDIA_ID,
                internal_link_url=publisher.ALLOWLISTED_INTERNAL_URL,
                qa_status="FAIL",
                confirmation="POST-002",
            )

    def test_update_payload_forces_draft_and_readback_media(self) -> None:
        captured = {}
        media_urls = [f"https://cdn.example/{index}.jpg" for index in range(1, 5)]

        def fake_post(endpoint, payload, access_token):
            captured.update({"endpoint": endpoint, "payload": payload})
            return {"ID": 2394}, 200

        with (
            patch.object(publisher, "_load_publisher_context", return_value=({}, "token-not-printed")),
            patch.object(publisher, "_assert_existing_draft", return_value={"ID": 2394, "status": "draft"}),
            patch.object(publisher, "_post_form", side_effect=fake_post),
            patch.object(
                publisher,
                "readback_post",
                return_value={"post_id": 2394, "status": "draft", "media_readback": True},
            ),
        ):
            result = publisher.update_existing_draft(
                post_id_in_plan="POST-001",
                post_id=2394,
                title="Test title",
                body_html=(
                    '<p><a href="https://fuwa.com.vn/source/" rel="nofollow">eco enzyme fuwa3e</a></p>'
                    f'<p><a href="{publisher.ALLOWLISTED_INTERNAL_URL}">Khi nào nên ưu tiên?</a></p>'
                ),
                target_url="https://fuwa.com.vn/source/",
                anchor="eco enzyme fuwa3e",
                rel="nofollow",
                media_urls=media_urls,
                category_id=publisher.ALLOWLISTED_CATEGORY_ID,
                featured_media_id=publisher.ALLOWLISTED_FEATURED_MEDIA_ID,
                internal_link_url=publisher.ALLOWLISTED_INTERNAL_URL,
                confirmation="POST-001",
            )
        self.assertEqual(captured["payload"]["status"], "draft")
        self.assertEqual(captured["payload"]["categories"], str(publisher.ALLOWLISTED_CATEGORY_ID))
        self.assertEqual(captured["payload"]["featured_image"], str(publisher.ALLOWLISTED_FEATURED_MEDIA_ID))
        self.assertEqual(captured["endpoint"], f"{publisher.POSTS_ENDPOINT}2394")
        self.assertEqual(result["operation"], "DRAFT_UPDATED")

    def test_readback_requires_category_featured_and_internal_link(self) -> None:
        media_urls = [f"https://cdn.example/{index}.jpg" for index in range(1, 5)]
        images = "".join(f'<figure><img src="{url}" alt="alt" /></figure>' for url in media_urls)
        internal_url = publisher.ALLOWLISTED_INTERNAL_URL
        payload = {
            "ID": 2394,
            "site_ID": publisher.SITE_ID,
            "title": "Test title",
            "status": "draft",
            "URL": "https://nepsongxanh.wordpress.com/?p=2394",
            "slug": "test-title",
            "categories": {"eco-enzyme": {"ID": publisher.ALLOWLISTED_CATEGORY_ID, "name": "Eco Enzyme"}},
            "featured_image": publisher.ALLOWLISTED_FEATURED_MEDIA_ID,
            "post_thumbnail": {"ID": publisher.ALLOWLISTED_FEATURED_MEDIA_ID},
            "content": (
                f'<p><a href="https://fuwa.com.vn/source/" rel="nofollow">eco enzyme fuwa3e</a></p>'
                f'<p><a href="{internal_url}">Khi nào nên ưu tiên?</a></p>' + images
            ),
        }
        result = publisher._validate_readback(
            payload=payload,
            expected_title="Test title",
            expected_site_id=publisher.SITE_ID,
            target_url="https://fuwa.com.vn/source/",
            anchor="eco enzyme fuwa3e",
            rel="nofollow",
            expected_media_urls=media_urls,
            expected_category_id=publisher.ALLOWLISTED_CATEGORY_ID,
            expected_category_name=publisher.ALLOWLISTED_CATEGORY_NAME,
            expected_featured_media_id=publisher.ALLOWLISTED_FEATURED_MEDIA_ID,
            required_internal_url=internal_url,
        )
        self.assertEqual(result["category_ids"], [publisher.ALLOWLISTED_CATEGORY_ID])
        self.assertEqual(result["featured_media_ids"], [publisher.ALLOWLISTED_FEATURED_MEDIA_ID])
        self.assertEqual(result["internal_link_count"], 1)

    def test_publish_payload_is_publish_only_after_preflight(self) -> None:
        captured = {}
        media_urls = [f"https://cdn.example/{index}.jpg" for index in range(1, 5)]

        def fake_post(endpoint, payload, access_token):
            captured.update({"endpoint": endpoint, "payload": payload})
            return {"ID": 2394, "status": "publish"}, 200

        with (
            patch.object(publisher, "_load_publisher_context", return_value=({}, "token-not-printed")),
            patch.object(publisher, "_preflight_allowlisted_post", return_value={"status": "draft"}),
            patch.object(publisher, "_post_form", side_effect=fake_post),
            patch.object(publisher, "readback_post", return_value={"post_id": 2394, "status": "publish", "url": "https://nepsongxanh.wordpress.com/public/"}),
        ):
            result = publisher.publish_existing_post(
                post_id_in_plan="POST-001",
                post_id=2394,
                title="Test title",
                target_url="https://fuwa.com.vn/source/",
                anchor="eco enzyme fuwa3e",
                rel="nofollow",
                media_urls=media_urls,
                category_id=publisher.ALLOWLISTED_CATEGORY_ID,
                featured_media_id=publisher.ALLOWLISTED_FEATURED_MEDIA_ID,
                internal_link_url=publisher.ALLOWLISTED_INTERNAL_URL,
                qa_status="PASS",
                confirmation="POST-001",
            )
        self.assertEqual(captured["payload"]["status"], "publish")
        self.assertEqual(captured["payload"]["publicize"], "false")
        self.assertEqual(result["operation"], "PUBLISHED_VERIFIED")

    def test_schedule_payload_requires_future_time_and_uses_future_status(self) -> None:
        captured = {}
        media_urls = [f"https://cdn.example/{index}.jpg" for index in range(1, 5)]

        def fake_post(endpoint, payload, access_token):
            captured.update({"endpoint": endpoint, "payload": payload})
            return {"ID": 2394, "status": "future"}, 200

        with (
            patch.object(publisher, "_load_publisher_context", return_value=({}, "token-not-printed")),
            patch.object(publisher, "_preflight_allowlisted_post", return_value={"status": "draft"}),
            patch.object(publisher, "_post_form", side_effect=fake_post),
            patch.object(publisher, "readback_post", return_value={"post_id": 2394, "status": "future"}),
        ):
            result = publisher.schedule_existing_post(
                post_id_in_plan="POST-001",
                post_id=2394,
                title="Test title",
                target_url="https://fuwa.com.vn/source/",
                anchor="eco enzyme fuwa3e",
                rel="nofollow",
                media_urls=media_urls,
                category_id=publisher.ALLOWLISTED_CATEGORY_ID,
                featured_media_id=publisher.ALLOWLISTED_FEATURED_MEDIA_ID,
                internal_link_url=publisher.ALLOWLISTED_INTERNAL_URL,
                publish_at="2099-01-01T09:00:00+07:00",
                qa_status="PASS",
                confirmation="POST-001",
            )
        self.assertEqual(captured["payload"]["status"], "future")
        self.assertEqual(captured["payload"]["date"], "2099-01-01T09:00:00+07:00")
        self.assertEqual(result["operation"], "SCHEDULED_VERIFIED")


if __name__ == "__main__":
    unittest.main()
