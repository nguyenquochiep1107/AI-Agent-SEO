import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook


class WorkbookFixtureTests(unittest.TestCase):
    def test_round_trip_preserves_stable_ids_and_editable_values(self):
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "ACCOUNTS"
            sheet.append(["account_id", "platform", "enabled", "row_revision"])
            sheet.append(["acct_x_fuwa3e", "x", False, 1])
            workbook.save(path)

            loaded = load_workbook(path, read_only=True, data_only=True)
            values = list(loaded["ACCOUNTS"].values)
            self.assertEqual(values[1][0], "acct_x_fuwa3e")
            self.assertEqual(values[1][1], "x")
            self.assertFalse(values[1][2])
            self.assertEqual(values[1][3], 1)
            loaded.close()
