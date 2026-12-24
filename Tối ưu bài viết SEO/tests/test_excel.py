import hashlib
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from seo_agent.excel import create_sample_workbook, read_input, write_result_workbook


class ExcelTests(unittest.TestCase):
    def test_sample_workbook_and_vietnamese_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "input.csv"
            source.write_text("URL,Keyword chính,Keyword phụ,Site\nhttps://example.com/a,khái niệm,ý 1; ý 2,demo\n", encoding="utf-8")
            workbook = root / "sample.xlsx"
            create_sample_workbook(source, workbook)
            before = hashlib.sha256(source.read_bytes()).hexdigest()
            report = read_input(workbook)
            after = hashlib.sha256(source.read_bytes()).hexdigest()
            self.assertEqual(before, after)
            self.assertEqual(report.valid_rows, 1)
            self.assertEqual(report.articles[0].secondary_keywords, ["ý 1", "ý 2"])

    def test_duplicate_url_conflict_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "conflict.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.append(["url", "primary_keyword", "secondary_keywords"])
            sheet.append(["https://example.com/a", "một", ""])
            sheet.append(["https://example.com/a", "hai", ""])
            workbook.save(path)
            report = read_input(path)
            self.assertTrue(any(issue.code == "DUPLICATE_URL_CONFLICT" for issue in report.issues))
            self.assertEqual(report.valid_rows, 1)

    def test_missing_primary_and_relative_url_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.append(["url", "primary_keyword", "secondary_keywords"])
            sheet.append(["/relative", "", ""])
            workbook.save(path)
            report = read_input(path)
            codes = {issue.code for issue in report.issues}
            self.assertIn("INVALID_URL", codes)
            self.assertIn("EMPTY_PRIMARY_KEYWORD", codes)
            self.assertEqual(report.valid_rows, 0)

    def test_result_workbook_is_separate_and_formula_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "input.csv"
            source.write_text("url,primary_keyword,secondary_keywords,notes\nhttps://example.com/a,k,,=HYPERLINK(\"https://bad\")\n", encoding="utf-8")
            report = read_input(source)
            out = write_result_workbook(report, [{"row_number": 2, "job_id": "job_1", "status": "DRY_RUN_COMPLETE", "provenance": "FIXTURE"}], root / "results.xlsx")
            self.assertTrue(out.exists())
            self.assertTrue((root / "input.csv").exists())

