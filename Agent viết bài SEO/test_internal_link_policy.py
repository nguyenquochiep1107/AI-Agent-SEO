"""Regression tests for same-category, relevant, non-duplicated links."""

from __future__ import annotations

import unittest

from internal_link_policy import audit_internal_links, insert_related_post_links


class InternalLinkPolicyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.categories = {"POST-002": 681, "POST-003": 681, "POST-010": 680}
        self.slugs = {
            "fuwa3e-la-gi": "POST-002",
            "fuwa3e-home-care": "POST-003",
            "chung-nhan-fuwa3e": "POST-010",
        }

    def test_wrong_category_non_post_self_and_duplicate_are_reported(self) -> None:
        content = (
            '<p><a href="https://fuwa.com.vn/fuwa3e-home-care/">A</a></p>'
            '<p><a href="https://fuwa.com.vn/fuwa3e-home-care/">B</a></p>'
            '<p><a href="https://fuwa.com.vn/chung-nhan-fuwa3e/">C</a></p>'
            '<p><a href="https://fuwa.com.vn/fuwa3e-la-gi/">D</a></p>'
            '<p><a href="https://fuwa.com.vn/nuoc-rua-chen-fuwa3e/">E</a></p>'
        )
        issues = audit_internal_links(
            content,
            source_code="POST-002",
            code_to_category=self.categories,
            slug_to_code=self.slugs,
        )
        issue_names = {issue.issue for issue in issues}
        self.assertIn("INTERNAL_LINK_DUPLICATED_IN_ARTICLE", issue_names)
        self.assertIn("INTERNAL_LINK_WRONG_CATEGORY", issue_names)
        self.assertIn("INTERNAL_LINK_SELF", issue_names)
        self.assertIn("INTERNAL_LINK_NOT_AGENT1_POST", issue_names)

    def test_repair_is_related_same_category_and_idempotent(self) -> None:
        posts = {
            "POST-011": {"slug": "fuwa3e-thuan-chay", "title": "FUWA3E thuần chay"},
        }
        source = '<h2 id="ket-luan">Kết luận</h2><p>Tóm tắt.</p>'
        repaired = insert_related_post_links(source, source_code="POST-010", code_to_post=posts)
        self.assertEqual(1, repaired.count("Xem thêm:"))
        self.assertEqual(repaired.strip(), insert_related_post_links(repaired, source_code="POST-010", code_to_post=posts).strip())


if __name__ == "__main__":
    unittest.main()
