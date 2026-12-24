import unittest
from unittest.mock import patch

from wordpress_campaign_publisher import (
    ArticlePackage,
    CampaignPublisherError,
    create_campaign_draft,
    create_campaign_scheduled_post,
    schedule_campaign_post,
)


def package(schedule_at=None, qa_status="PASS", target_status="publish"):
    media = tuple(f"https://cdn.example/{index}.webp" for index in range(1, 5))
    body = (
        '<p><a href="https://fuwa.com.vn/source/" rel="nofollow">keyword</a></p>'
        '<p><a href="https://nepsongxanh.wordpress.com/internal/">Đọc thêm</a></p>'
        + "".join(f'<figure><img src="{url}" alt="ảnh" /></figure>' for url in media)
    )
    return ArticlePackage(
        instance_id="2026-11-wp-200:POST-001:001",
        campaign_id="2026-11-wp-200",
        post_code="POST-001",
        title="Góc nhìn độc lập",
        body_html=body,
        target_url="https://fuwa.com.vn/source/",
        anchor="keyword",
        rel="nofollow",
        slug="goc-nhin-doc-lap",
        media_urls=media,
        category_id=21754687,
        category_name="Eco Enzyme",
        featured_media_id=2395,
        internal_link_url="https://nepsongxanh.wordpress.com/internal/",
        qa_status=qa_status,
        target_status=target_status,
        schedule_at=schedule_at,
    )


class CampaignPublisherTests(unittest.TestCase):
    def test_draft_payload_is_forced_to_draft_and_is_generic(self):
        captured = {}

        def fake_post(endpoint, payload, token):
            captured.update(payload)
            return {"ID": 7001}, 201

        with (
            patch("wordpress_campaign_publisher.legacy._load_publisher_context", return_value=({}, "token-not-printed")),
            patch("wordpress_campaign_publisher.legacy._corresponding_posts", return_value=[]),
            patch("wordpress_campaign_publisher.legacy._post_form", side_effect=fake_post),
            patch("wordpress_campaign_publisher._readback", return_value={"post_id": 7001, "status": "draft"}),
        ):
            result = create_campaign_draft(package(), confirmation="2026-11-wp-200:POST-001:001")
        self.assertEqual(captured["status"], "draft")
        self.assertEqual(captured["publicize"], "false")
        self.assertEqual(result["operation"], "DRAFT_CREATED")

    def test_non_pass_qa_is_rejected_before_any_write(self):
        with self.assertRaises(CampaignPublisherError):
            create_campaign_draft(package(qa_status="FAIL"), confirmation="2026-11-wp-200:POST-001:001")

    def test_future_target_is_allowed_for_draft_before_schedule(self):
        captured = {}

        def fake_post(endpoint, payload, token):
            captured.update(payload)
            return {"ID": 7005}, 201

        with (
            patch("wordpress_campaign_publisher.legacy._load_publisher_context", return_value=({}, "token-not-printed")),
            patch("wordpress_campaign_publisher.legacy._corresponding_posts", return_value=[]),
            patch("wordpress_campaign_publisher.legacy._post_form", side_effect=fake_post),
            patch("wordpress_campaign_publisher._readback", return_value={"post_id": 7005, "status": "draft"}),
        ):
            result = create_campaign_draft(
                package(target_status="future"),
                confirmation="2026-11-wp-200:POST-001:001",
            )
        self.assertEqual(captured["status"], "draft")
        self.assertEqual(result["operation"], "DRAFT_CREATED")

    def test_unknown_target_is_rejected_before_any_write(self):
        with self.assertRaises(CampaignPublisherError):
            create_campaign_draft(package(target_status="unknown"), confirmation="2026-11-wp-200:POST-001:001")

    def test_same_target_and_anchor_do_not_block_a_different_campaign_article(self):
        existing = {
            "ID": 2394,
            "status": "publish",
            "title": "Bài backlink cũ",
            "slug": "bai-backlink-cu",
            "content": '<a href="https://fuwa.com.vn/source/" rel="nofollow">keyword</a>',
        }
        captured = {}

        def fake_post(endpoint, payload, token):
            captured.update(payload)
            return {"ID": 7002}, 201

        with (
            patch("wordpress_campaign_publisher.legacy._load_publisher_context", return_value=({}, "token-not-printed")),
            patch("wordpress_campaign_publisher.legacy._corresponding_posts", return_value=[existing]),
            patch("wordpress_campaign_publisher.legacy._post_form", side_effect=fake_post),
            patch("wordpress_campaign_publisher._readback", return_value={"post_id": 7002, "status": "draft"}),
        ):
            result = create_campaign_draft(package(), confirmation="2026-11-wp-200:POST-001:001")
        self.assertEqual(result["operation"], "DRAFT_CREATED")
        self.assertEqual(captured["status"], "draft")

    def test_schedule_payload_uses_future_and_readback(self):
        captured = {}

        def fake_post(endpoint, payload, token):
            captured.update(payload)
            return {"ID": 7001}, 200

        with (
            patch("wordpress_campaign_publisher.legacy._load_publisher_context", return_value=({}, "token-not-printed")),
            patch("wordpress_campaign_publisher.legacy._assert_existing_draft"),
            patch("wordpress_campaign_publisher._readback", side_effect=[None, {"post_id": 7001, "status": "future", "date": "2099-01-01T09:00:00+07:00"}]),
            patch("wordpress_campaign_publisher.legacy._post_form", side_effect=fake_post),
        ):
            result = schedule_campaign_post(package(schedule_at="2099-01-01T09:00:00+07:00"), post_id=7001, confirmation="2026-11-wp-200:POST-001:001")
        self.assertEqual(captured["status"], "future")
        self.assertEqual(result["operation"], "SCHEDULED_VERIFIED")

    def test_schedule_create_uses_draft_then_future_with_readbacks(self):
        captured = []

        def fake_post(endpoint, payload, token):
            captured.append(dict(payload))
            return {"ID": 7003}, 201 if len(captured) == 1 else 200

        with (
            patch("wordpress_campaign_publisher.legacy._load_publisher_context", return_value=({}, "token-not-printed")),
            patch("wordpress_campaign_publisher.legacy._corresponding_posts", return_value=[]),
            patch("wordpress_campaign_publisher.legacy._post_form", side_effect=fake_post),
            patch("wordpress_campaign_publisher.legacy._assert_existing_draft"),
            patch(
                "wordpress_campaign_publisher._readback",
                side_effect=[
                    {"post_id": 7003, "status": "draft"},
                    None,
                    {"post_id": 7003, "status": "future", "date": "2099-01-01T09:00:00+07:00"},
                ],
            ),
        ):
            result = create_campaign_scheduled_post(
                package(schedule_at="2099-01-01T09:00:00+07:00"),
                confirmation="2026-11-wp-200:POST-001:001",
            )
        self.assertEqual([payload["status"] for payload in captured], ["draft", "future"])
        self.assertEqual(captured[1]["date"], "2099-01-01T09:00:00+07:00")
        self.assertEqual(captured[0]["publicize"], "false")
        self.assertEqual(captured[1]["publicize"], "false")
        self.assertEqual(result["operation"], "SCHEDULED_VERIFIED")

    def test_verified_future_target_is_allowed_for_draft_then_schedule(self):
        captured = []

        def fake_post(endpoint, payload, token):
            captured.append(dict(payload))
            return ({"ID": 7004}, 201 if len(captured) == 1 else 200)

        with (
            patch("wordpress_campaign_publisher.legacy._load_publisher_context", return_value=({}, "token-not-printed")),
            patch("wordpress_campaign_publisher._existing_match", return_value=[]),
            patch("wordpress_campaign_publisher.legacy._corresponding_posts", return_value=[]),
            patch("wordpress_campaign_publisher.legacy._assert_existing_draft"),
            patch(
                "wordpress_campaign_publisher._readback",
                side_effect=[
                    {"post_id": 7004, "status": "draft"},
                    None,
                    {"post_id": 7004, "status": "future", "date": "2099-01-01T09:00:00+07:00"},
                ],
            ),
            patch("wordpress_campaign_publisher.legacy._post_form", side_effect=fake_post),
        ):
            result = create_campaign_scheduled_post(
                package(schedule_at="2099-01-01T09:00:00+07:00", target_status="future"),
                confirmation="2026-11-wp-200:POST-001:001",
            )
        self.assertEqual([payload["status"] for payload in captured], ["draft", "future"])
        self.assertEqual(result["operation"], "SCHEDULED_VERIFIED")


if __name__ == "__main__":
    unittest.main()
