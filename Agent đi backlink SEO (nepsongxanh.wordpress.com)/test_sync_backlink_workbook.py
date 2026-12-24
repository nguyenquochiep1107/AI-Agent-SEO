import unittest

from openpyxl import Workbook

from sync_backlink_workbook import _group_wp_rows


class WorkbookGroupingTests(unittest.TestCase):
    def test_same_post_code_is_kept_adjacent_and_stt_is_renumbered(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "WP"
        sheet.cell(2, 1).value = "STT"
        sheet.cell(2, 7).value = "MÃ BÀI"
        sheet.cell(3, 1).value = 1
        sheet.cell(3, 7).value = "POST-001"
        sheet.cell(4, 1).value = 2
        sheet.cell(4, 7).value = "POST-002"
        sheet.cell(5, 1).value = 3
        sheet.cell(5, 7).value = "POST-001"

        result = _group_wp_rows(sheet, 2)

        self.assertTrue(result["reordered"])
        self.assertEqual([sheet.cell(row, 7).value for row in range(3, 6)], ["POST-001", "POST-001", "POST-002"])
        self.assertEqual([sheet.cell(row, 1).value for row in range(3, 6)], [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
