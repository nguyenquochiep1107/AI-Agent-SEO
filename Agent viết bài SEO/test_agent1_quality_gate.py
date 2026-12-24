"""Tests for the real Agent 1 pre-handoff Quality Gate entry point."""

from __future__ import annotations

import unittest
import tempfile
from pathlib import Path

from agent1_quality_gate import (
    QualityGateError,
    assert_agent1_quality_gate,
    evaluate_brand_capitalization,
    evaluate_major_image_coverage,
    evaluate_paragraphs,
    run_agent1_quality_gate,
)


class Agent1QualityGateTests(unittest.TestCase):
    def test_current_post_001_draft_is_blocked_before_handoff(self) -> None:
        draft = Path("outputs/agent-1/POST-001/run-2026-11-05-v1.1/DRAFT.md")
        result = run_agent1_quality_gate(draft)
        self.assertEqual("FAIL", result["qa_status"])
        self.assertFalse(result["handoff_allowed"])
        self.assertIn("paragraphs", result)
        self.assertIn("focus_keyword_heading", result)
        with self.assertRaises(QualityGateError):
            assert_agent1_quality_gate(draft)

    def test_long_paragraphs_fail_sentence_and_word_limits(self) -> None:
        three_sentences = "Một câu ngắn. Câu thứ hai. Câu thứ ba."
        self.assertEqual("PASS", evaluate_paragraphs(three_sentences)["status"])
        self.assertIn("PARAGRAPH_TOO_LONG", evaluate_paragraphs(three_sentences + " Câu thứ tư.")["issues"])
        long_paragraph = " ".join(["Từ"] * 101) + "."
        self.assertIn("PARAGRAPH_TOO_LONG", evaluate_paragraphs(long_paragraph)["issues"])

    def test_focus_keyword_heading_is_checked_from_content_plan(self) -> None:
        draft = """# POST-002 — Test

## Bản thảo nội dung

# FUWA3E là gì?

## FUWA3E là gì? Cách hiểu tên gọi

Đây là một đoạn ngắn. Đoạn này có câu thứ hai.
"""
        with tempfile.TemporaryDirectory() as temp:
            draft_path = Path(temp) / "DRAFT.md"
            draft_path.write_text(draft, encoding="utf-8")
            with self.subTest("matching heading"):
                result = run_agent1_quality_gate(draft_path)
                self.assertEqual("PASS", result["focus_keyword_heading"]["status"])
                self.assertIn("FUWA3E là gì? Cách hiểu tên gọi", result["focus_keyword_heading"]["matching_headings"])
            draft_path.write_text(
                draft.replace("## FUWA3E là gì? Cách hiểu tên gọi", "## Tên gọi và dữ liệu thương hiệu"),
                encoding="utf-8",
            )
            result = run_agent1_quality_gate(draft_path)
            self.assertEqual("FAIL", result["focus_keyword_heading"]["status"])
            self.assertIn("FOCUS_KEYWORD_MISSING_FROM_SUBHEADING", result["focus_keyword_heading"]["issues"])

    def test_visible_brand_must_use_official_uppercase_but_urls_are_unchanged(self) -> None:
        self.assertEqual("PASS", evaluate_brand_capitalization("FUWA3E có thông tin công bố rõ ràng.")["status"])
        result = evaluate_brand_capitalization(
            "Fuwa3e là cách viết không hợp lệ. Xem https://fuwa.com.vn/fuwa3e-co-tot-khong/."
        )
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(["Fuwa3e"], result["invalid_visible_forms"])

    def test_missing_primary_h2_images_blocks_handoff(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            result = evaluate_major_image_coverage(Path(temp))
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(list(("h2.1", "h2.2", "h2.3", "h2.4")), result["missing_placements"])


if __name__ == "__main__":
    unittest.main()
