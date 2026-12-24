import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from seo_agent.excel import create_agent2_brief_template


class Agent2TemplateTests(unittest.TestCase):
    def test_template_has_input_and_instruction_sheets_without_fake_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = create_agent2_brief_template(Path(tmp) / "brief.xlsx")
            workbook = load_workbook(path, read_only=True, data_only=True)
            self.assertEqual(workbook.sheetnames, ["articles", "README"])
            self.assertEqual(
                list(next(workbook["articles"].iter_rows(values_only=True))),
                [
                    "url",
                    "primary_keyword",
                    "secondary_keywords",
                    "site_id",
                    "category",
                    "priority",
                    "optimization_schedule",
                    "conversion_goal",
                    "optimization_scope",
                    "notes",
                ],
            )
            self.assertEqual(workbook["articles"].max_row, 1)
            workbook.close()

