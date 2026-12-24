import json
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

from seo_agent.agent2_tracking import ALL_HEADERS, mark_agent2_focus_selection
from seo_agent.focus_keyword_selection import (
    FocusKeywordSelectionError,
    RankMathKeywordScore,
    RankMathScoreMapProvider,
    select_highest_rank_math_score,
    select_highest_sheet1_volume,
)
from seo_agent.agent2_brief import Agent2KeywordRow


class FocusKeywordSelectionTests(unittest.TestCase):
    def test_volume_selection_requires_matching_sheet1_keywords(self):
        url = "https://fuwa.com.vn/bai-viet/"
        rows = [Agent2KeywordRow(2, "Test", "keyword một", 10, url, None),
                Agent2KeywordRow(3, "Test", "keyword hai", 25, url, None)]
        result = select_highest_sheet1_volume(url, ["keyword một", "keyword hai"], rows)
        self.assertEqual(result["selected_keyword"], "keyword hai")
        self.assertEqual(result["status"], "SHEET1_VOLUME_SINGLE_FOCUS_SELECTED")
        missing = select_highest_sheet1_volume(url, ["keyword một", "keyword ba"], rows)
        self.assertEqual(missing["status"], "SHEET1_VOLUME_INCOMPLETE")
        self.assertIsNone(missing["selected_keyword"])

    def test_volume_tie_is_not_broken_by_order(self):
        url = "https://fuwa.com.vn/bai-viet/"
        rows = [Agent2KeywordRow(2, "Test", "keyword một", 10, url, None),
                Agent2KeywordRow(3, "Test", "keyword hai", 10, url, None)]
        result = select_highest_sheet1_volume(url, ["keyword một", "keyword hai"], rows)
        self.assertEqual(result["status"], "SHEET1_VOLUME_TIE_REVIEW")
        self.assertIsNone(result["selected_keyword"])

    def test_selects_unique_highest_score(self):
        result = select_highest_rank_math_score(
            "https://fuwa.com.vn/bai-viet/",
            ["keyword một", "keyword hai"],
            [
                RankMathKeywordScore("keyword một", 71, "RANK_MATH_EDITOR_CAPTURE"),
                RankMathKeywordScore("keyword hai", 86, "RANK_MATH_EDITOR_CAPTURE"),
            ],
            source="RANK_MATH_EDITOR_CAPTURE",
            captured_at="2026-12-04T10:00:00+07:00",
        )
        self.assertEqual(result.status, "RANK_MATH_SINGLE_FOCUS_SELECTED")
        self.assertEqual(result.selected_keyword, "keyword hai")
        self.assertEqual(result.selected_score, 86)

    def test_incomplete_score_capture_never_guesses(self):
        result = select_highest_rank_math_score(
            "https://fuwa.com.vn/bai-viet/",
            ["keyword một", "keyword hai"],
            [RankMathKeywordScore("keyword một", 71, "RANK_MATH_EDITOR_CAPTURE")],
            source="RANK_MATH_EDITOR_CAPTURE",
        )
        self.assertEqual(result.status, "RANK_MATH_SCORE_INCOMPLETE")
        self.assertIsNone(result.selected_keyword)

    def test_tie_requires_review(self):
        result = select_highest_rank_math_score(
            "https://fuwa.com.vn/bai-viet/",
            ["keyword một", "keyword hai"],
            [
                RankMathKeywordScore("keyword một", 80, "RANK_MATH_EDITOR_CAPTURE"),
                RankMathKeywordScore("keyword hai", 80, "RANK_MATH_EDITOR_CAPTURE"),
            ],
            source="RANK_MATH_EDITOR_CAPTURE",
        )
        self.assertEqual(result.status, "RANK_MATH_SCORE_TIE_REVIEW")
        self.assertIsNone(result.selected_keyword)

    def test_invalid_score_is_rejected(self):
        with self.assertRaises(FocusKeywordSelectionError):
            select_highest_rank_math_score(
                "https://fuwa.com.vn/bai-viet/",
                ["keyword"],
                [RankMathKeywordScore("keyword", 101, "RANK_MATH_EDITOR_CAPTURE")],
                source="RANK_MATH_EDITOR_CAPTURE",
            )

    def test_score_map_and_tracker_record_are_auditable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            score_path = root / "scores.json"
            score_path.write_text(
                json.dumps(
                    {
                        "https://fuwa.com.vn/bai-viet": {
                            "source": "RANK_MATH_EDITOR_CAPTURE",
                            "captured_at": "2026-12-04T10:00:00+07:00",
                            "content_sha256": "abc123",
                            "scores": [
                                {"keyword": "keyword một", "score": 70},
                                {"keyword": "keyword hai", "score": 88},
                            ],
                        }
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            provider = RankMathScoreMapProvider(score_path)
            source, captured_at, content_sha256, scores = provider.scores_for(
                "https://fuwa.com.vn/bai-viet/", ["keyword một", "keyword hai"]
            )
            selection = select_highest_rank_math_score(
                "https://fuwa.com.vn/bai-viet/",
                ["keyword một", "keyword hai"],
                scores,
                source=source,
                captured_at=captured_at,
                content_sha256=content_sha256,
            )

            workbook_path = root / "tracking.xlsx"
            workbook = Workbook()
            tracking = workbook.active
            tracking.title = "Sheet2_Theo_doi"
            tracking.append([None] * 74)
            tracking.append(ALL_HEADERS)
            tracking.append([1, "https://fuwa.com.vn/bai-viet", "Test", "keyword một, keyword hai"] + [None] * (len(ALL_HEADERS) - 4))
            workbook.save(workbook_path)
            result = mark_agent2_focus_selection(
                workbook_path,
                url="https://fuwa.com.vn/bai-viet/",
                selection=selection,
            )
            self.assertEqual(result["status"], "TRACKER_FOCUS_SELECTION_UPDATED")
            updated = load_workbook(workbook_path, data_only=False)
            sheet = updated["Sheet2_Theo_doi"]
            headers = {sheet.cell(row=2, column=column).value: column for column in range(1, sheet.max_column + 1)}
            self.assertEqual(sheet.cell(3, headers["Legacy: Rank Math Focus Selection (deprecated)"]).value, "RANK_MATH_SINGLE_FOCUS_SELECTED")
            self.assertEqual(sheet.cell(3, headers["Legacy: Focus Keyword đã chọn (deprecated)"]).value, "keyword hai")
            self.assertEqual(sheet.cell(3, headers["Legacy: Điểm Rank Math cao nhất"]).value, 88)
            updated.close()


if __name__ == "__main__":
    unittest.main()
