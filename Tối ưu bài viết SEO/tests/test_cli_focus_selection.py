import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook, load_workbook

from seo_agent.agent2_tracking import build_agent2_tracking_workbook
from seo_agent.cli import main


class FocusSelectionCliTests(unittest.TestCase):
    def test_content_write_uses_only_url_from_canonical_sheet1(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "canonical.xlsx"
            workbook = Workbook()
            workbook.active.title = "Sheet1_Input"
            workbook.active.append(["Từ khóa", "URL"])
            target = "https://fuwa.com.vn/bai-organic/"
            workbook.active.append(["nước rửa chén organic", target])
            workbook.save(path)
            flags = ["--candidate", "candidate.html", "--approval", "approval.json", "--audit", "audit.json",
                     "--expected-before-sha256", "hash", "--confirm-content-write", "--tracker", ""]
            with (
                patch("seo_agent.cli.AGENT2_CANONICAL_WORKBOOK", str(path)),
                patch("seo_agent.cli.WordPressPostWriteTest") as publisher,
                redirect_stdout(StringIO()),
                redirect_stderr(StringIO()),
            ):
                self.assertEqual(main(["agent2-write-content", "--url", "https://fuwa.com.vn/bai-khac/", *flags]), 2)
                publisher.assert_not_called()
                publisher.return_value.write_content.return_value = {"status": "CONTENT_WRITE_VERIFIED"}
                self.assertEqual(main(["agent2-write-content", "--url", target.rstrip("/"), *flags]), 0)
                self.assertEqual(publisher.return_value.write_content.call_args.kwargs["url"], target)

    def test_cli_keeps_sheet1_queries_and_does_not_select_focus_keyword(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_path = root / "input.xlsx"
            tracker_path = root / "tracker.xlsx"
            rank_map_path = root / "rank-map.json"
            score_map_path = root / "score-map.json"
            out_dir = root / "out"

            workbook = Workbook()
            sheet = workbook.active
            sheet.append(["Lịch tối ưu", "Topic", "Từ khóa", "Volume", "URL"])
            sheet.append(["2026-12-04", "Test", "keyword một", 10, "https://fuwa.com.vn/bai-viet/"])
            sheet.append(["2026-12-04", "Test", "keyword hai", 20, "https://fuwa.com.vn/bai-viet/"])
            workbook.save(input_path)
            rank_map_path.write_text(
                json.dumps({"https://fuwa.com.vn/bai-viet/": "keyword một,keyword hai"}, ensure_ascii=False),
                encoding="utf-8",
            )
            score_map_path.write_text(
                json.dumps(
                    {
                        "https://fuwa.com.vn/bai-viet/": {
                            "source": "RANK_MATH_EDITOR_CAPTURE",
                            "captured_at": "2026-12-04T10:00:00+07:00",
                            "scores": [
                                {"keyword": "keyword một", "score": 70},
                                {"keyword": "keyword hai", "score": 90},
                            ],
                        }
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            build_agent2_tracking_workbook(input_path, tracker_path, rank_math_map_path=rank_map_path)

            with redirect_stdout(StringIO()):
                exit_code = main(
                    [
                        "agent2-focus-select",
                        "--input",
                        str(input_path),
                        "--url",
                        "https://fuwa.com.vn/bai-viet/",
                        "--rank-math-map",
                        str(rank_map_path),
                        "--score-map",
                        str(score_map_path),
                        "--tracker",
                        str(tracker_path),
                        "--out",
                        str(out_dir),
                    ]
                )
            self.assertEqual(exit_code, 2)
            payload = json.loads((out_dir / "focus-selection.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["status"], "DEPRECATED_USE_SHEET1_TARGETS")
            self.assertEqual(payload["target_queries"], ["keyword một", "keyword hai"])
            self.assertTrue(payload["no_cms_write"])
            updated = load_workbook(tracker_path, data_only=False)
            tracking = updated["Sheet2_Theo_doi"]
            headers = {tracking.cell(row=2, column=column).value: column for column in range(1, tracking.max_column + 1)}
            self.assertIsNone(tracking.cell(3, headers["Legacy: Focus Keyword đã chọn (deprecated)"]).value)
            updated.close()


if __name__ == "__main__":
    unittest.main()
