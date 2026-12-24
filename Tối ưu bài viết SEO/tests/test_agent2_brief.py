import tempfile
import unittest
from datetime import date
from pathlib import Path

from seo_agent.agent2_brief import (
    AGENT2_URL_SCOPE,
    apply_rank_math_focus_keyword,
    load_agent2_keyword_map,
    scheduled_agent2_targets,
    select_agent2_target,
    target_schedule_status,
)


class Agent2BriefTests(unittest.TestCase):
    def test_real_user_workbook_groups_duplicate_urls_without_inferring_focus(self):
        root = Path(__file__).resolve().parents[1]
        path = root / "Bảng từ khóa cần tối ưu" / "bảng từ khóa cần tối ưu.xlsx"
        report = load_agent2_keyword_map(path)
        self.assertEqual(report.rows_seen, 41)
        self.assertEqual(len(report.targets), 24)
        self.assertEqual(report.targets[0].focus_keyword_status, "REFERENCE_NOT_READ")
        target = select_agent2_target(report, "https://fuwa.com.vn/nuoc-tay-rua-dau-mo-nha-bep/")
        self.assertEqual(len(target.keyword_rows), 7)
        self.assertEqual(target.focus_keyword, None)
        self.assertEqual(AGENT2_URL_SCOPE, "https://fuwa.com.vn/")

    def test_rank_math_readback_is_the_only_primary_keyword_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "keywords.xlsx"
            from openpyxl import Workbook

            workbook = Workbook()
            sheet = workbook.active
            sheet.append(["Topic", "Từ khóa", "Volume", "URL", "Tháng 11"])
            sheet.append(["Topic", "keyword phụ", 20, "https://fuwa.com.vn/bai-viet/", 10])
            workbook.save(path)
            report = load_agent2_keyword_map(path)
            target = select_agent2_target(report, "https://fuwa.com.vn/bai-viet/")
            self.assertIsNone(target.focus_keyword)
            apply_rank_math_focus_keyword(target, "keyword chính")
            self.assertEqual(target.focus_keyword, "keyword chính")
            self.assertEqual(target.focus_keyword_status, "VERIFIED")

    def test_schedule_groups_duplicate_url_and_returns_only_due_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scheduled.xlsx"
            from openpyxl import Workbook

            workbook = Workbook()
            sheet = workbook.active
            sheet.append(["Topic", "Từ khóa", "Volume", "URL", "Lịch tối ưu"])
            sheet.append(["Topic", "keyword 1", 20, "https://fuwa.com.vn/due/", "2026-12-04"])
            sheet.append(["Topic", "keyword 2", 20, "https://fuwa.com.vn/due/", "2026-12-20"])
            sheet.append(["Topic", "keyword 3", 20, "https://fuwa.com.vn/future/", "2027-01"])
            workbook.save(path)

            report = load_agent2_keyword_map(path)
            self.assertTrue(report.schedule_column_present)
            due = scheduled_agent2_targets(report, as_of=date(2026, 12, 4))
            self.assertEqual([target.url for target in due], ["https://fuwa.com.vn/due/"])
            self.assertEqual(target_schedule_status(report.targets[0], as_of=date(2026, 12, 4)), "DUE")
            self.assertEqual(target_schedule_status(report.targets[1], as_of=date(2026, 12, 4)), "UPCOMING")

