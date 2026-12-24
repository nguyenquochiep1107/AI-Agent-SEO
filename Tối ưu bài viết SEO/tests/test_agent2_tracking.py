import tempfile
import unittest
from datetime import date
from pathlib import Path

from openpyxl import Workbook, load_workbook

from seo_agent.agent2_tracking import (
    build_agent2_tracking_workbook,
    mark_agent2_tracker_after_batch,
    mark_agent2_tracker_after_write,
    rehome_current_optimization_to_round1,
    reconcile_agent2_tracker_completion,
)


class Agent2TrackingWorkbookTests(unittest.TestCase):
    def test_live_completion_requires_metadata_and_content_receipts_and_writes_explicit_details(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_path = root / "input.xlsx"
            tracking_path = root / "tracking.xlsx"
            source = Workbook()
            sheet = source.active
            sheet.append(["Lịch tối ưu", "Topic", "Từ khóa", "Volume", "URL"])
            sheet.append(["2026-12-08", "Dầu mỡ", "nước tẩy dầu mỡ", 100, "https://fuwa.com.vn/bai-viet/"])
            source.save(input_path)
            build_agent2_tracking_workbook(input_path, tracking_path, as_of=date(2026, 12, 8))

            with self.assertRaisesRegex(ValueError, "thiếu mô tả bắt buộc"):
                reconcile_agent2_tracker_completion(
                    tracking_path,
                    url="https://fuwa.com.vn/bai-viet/",
                    round_number=1,
                    field_details={"content": "đã sửa nội dung"},
                    receipts=[{"status": "CONTENT_WRITE_VERIFIED", "write_fields": ["content"]}],
                    candidate_path=root / "candidate.html",
                )

            result = reconcile_agent2_tracker_completion(
                tracking_path,
                url="https://fuwa.com.vn/bai-viet/",
                round_number=1,
                field_details={
                    "title_des": "SEO Title mới [CMS_WRITE_VERIFIED]; Meta Description mới [CMS_WRITE_VERIFIED]",
                    "internal_links": "Giữ 2 liên kết liên quan; gỡ liên kết không phù hợp [CONTENT_WRITE_VERIFIED]",
                    "content": "Candidate v3 đã ghi và GET readback khớp [CONTENT_WRITE_VERIFIED]",
                    "gsc_queries": "GSC_UNAVAILABLE; giữ nguyên query Sheet1.",
                    "gsc_queries_added": "Không thêm query mới sau kiểm tra GSC.",
                },
                receipts=[
                    {
                        "status": "CONTENT_WRITE_VERIFIED",
                        "write_fields": ["content"],
                        "candidate_sha256": "abc123",
                        "receipt_path": "content_receipt.json",
                        "backup_path": "before.json",
                        "rollback_available": True,
                    },
                    {
                        "status": "METADATA_WRITE_VERIFIED",
                        "write_fields": ["seo_title", "meta_description"],
                        "candidate_sha256": "abc123",
                        "receipt_path": "metadata_receipt.json",
                        "backup_path": "metadata_before.json",
                        "rollback_available": True,
                    },
                ],
                candidate_path=root / "candidate.html",
                optimized_at=date(2026, 12, 8),
                gsc_status="GSC_UNAVAILABLE",
                rank_math_focus_keyword="keyword chính",
                rank_math_focus_keyword_status="VERIFIED",
            )
            self.assertEqual(result["status"], "TRACKER_RECONCILED")
            workbook = load_workbook(tracking_path, data_only=False)
            tracking = workbook["Sheet2_Theo_doi"]
            self.assertEqual(tracking["K3"].value, "ĐÃ GHI WP")
            self.assertEqual(tracking["D3"].value, "keyword chính")
            self.assertEqual(tracking["E3"].value, "GSC_UNAVAILABLE")
            self.assertEqual(tracking["J3"].value, "DUE")
            self.assertIn("Focus Keyword Rank Math GET-only: VERIFIED", tracking["BP3"].value)
            self.assertIn("SEO Title mới", tracking["M3"].value)
            self.assertIn("Giữ 2 liên kết", tracking["N3"].value)
            self.assertIn("Candidate v3", tracking["O3"].value)
            self.assertEqual(tracking["BM3"].value, "CONTENT+METADATA_WRITE_VERIFIED")
            self.assertIn("LIVE_OPTIMIZATION_COMPLETE", tracking["BP3"].value)
            workbook.close()

    def test_normalizes_input_into_two_sheet_tracking_workbook(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_path = root / "input.xlsx"
            output_path = root / "tracking.xlsx"

            source = Workbook()
            sheet = source.active
            sheet.append(["Lịch tối ưu", "Topic", "Từ khóa", "Volume", "URL", "Tháng 11"])
            sheet.append(["2026-12-04", "Dầu mỡ", "nước tẩy dầu mỡ", 100, "https://fuwa.com.vn/bai-viet/", 12])
            sheet.append(["2026-12-20", "Dầu mỡ", "cách tẩy dầu mỡ", 50, "https://fuwa.com.vn/bai-viet/", 8])
            source.save(input_path)

            legacy_path = root / "legacy.xlsx"
            legacy = Workbook()
            legacy_sheet = legacy.active
            legacy_sheet.append([None, None, None, None, "Tối ưu lần 1"])
            legacy_sheet.append(["STT", "URL bài sửa", "Từ khóa chính", "Từ khóa phụ", "Title, Des", "Liên kết nội bộ", "Content", "GSC", "GSC thêm", "Ngày tối ưu"])
            legacy_sheet.append([1, "https://fuwa.com.vn/bai-cu/", "keyword cũ", "keyword phụ", True, False, True, True, "", "2026-01-01"])
            legacy.save(legacy_path)

            result = build_agent2_tracking_workbook(
                input_path,
                output_path,
                template_path=legacy_path,
                as_of=date(2026, 12, 4),
            )

            self.assertEqual(result["status"], "TRACKING_WORKBOOK_READY")
            self.assertEqual(result["target_count"], 1)
            self.assertEqual(result["tracking_row_count"], 1)
            self.assertEqual(result["preserved_tracking_url_count"], 0)
            self.assertFalse(result["template_data_imported"])
            workbook = load_workbook(output_path, data_only=False)
            self.assertEqual(workbook.sheetnames, ["Sheet1_Input", "Sheet2_Theo_doi"])
            tracking = workbook["Sheet2_Theo_doi"]
            self.assertEqual(tracking["A2"].value, "STT")
            self.assertEqual(tracking["D2"].value, "Focus Keyword (Rank Math)")
            self.assertEqual(tracking["B3"].value, "https://fuwa.com.vn/bai-viet")
            self.assertEqual(tracking["E3"].value, "GSC_URL_MAPPING_UNVERIFIED")
            self.assertEqual(tracking["I3"].value, "2026-12-04")
            self.assertEqual(tracking["J3"].value, "DUE")
            self.assertIn("nước tẩy dầu mỡ", tracking["G3"].value)
            self.assertIn("cách tẩy dầu mỡ", tracking["G3"].value)
            self.assertTrue(str(tracking["AG3"].value).startswith("=IF("))
            self.assertIsNone(tracking["B4"].value)
            workbook.close()

            preserved = load_workbook(output_path)
            preserved["Sheet2_Theo_doi"]["R3"] = "Đã thêm đoạn hướng dẫn sử dụng"
            preserved.save(output_path)
            build_agent2_tracking_workbook(input_path=output_path, output_path=output_path, as_of=date(2026, 12, 5))
            reloaded = load_workbook(output_path, data_only=False)
            self.assertEqual(reloaded["Sheet2_Theo_doi"]["R3"].value, "Đã thêm đoạn hướng dẫn sử dụng")
            reloaded.close()

            tracker_result = mark_agent2_tracker_after_write(
                output_path,
                url="https://fuwa.com.vn/bai-viet/",
                write_result={
                    "status": "CONTENT_WRITE_VERIFIED",
                    "write_fields": ["content"],
                    "backup_path": "runtime/backup.json",
                    "rollback_available": True,
                },
                candidate_path=root / "candidate.html",
                changed_fields={"content"},
                optimized_at=date(2026, 12, 4),
            )
            self.assertEqual(tracker_result["status"], "TRACKER_UPDATED")
            written = load_workbook(output_path, data_only=False)
            tracked = written["Sheet2_Theo_doi"]
            self.assertEqual(tracked["K3"].value, "ĐÃ GHI WP")
            self.assertEqual(tracked["L3"].value, "2026-12-04")
            self.assertEqual(tracked["M3"].value, "Không sửa Title/Description trong lần này.")
            self.assertEqual(tracked["N3"].value, "Không sửa liên kết nội bộ trong lần này.")
            self.assertIn("Đã thực hiện content", tracked["O3"].value)
            self.assertEqual(tracked.cell(3, 65).value, "CONTENT_WRITE_VERIFIED")
            written.close()

            dry_run_after_write = mark_agent2_tracker_after_batch(
                output_path,
                run_date=date(2026, 12, 8),
                results=[
                    {
                        "url": "https://fuwa.com.vn/bai-viet/",
                        "status": "DRY_RUN_COMPLETE",
                        "queue_status": "COMPLETED",
                        "schedule_status": "DUE",
                        "audit_verdict": "PASS",
                        "candidate_changes": 2,
                        "provenance": "FIXTURE",
                        "artifact_dir": str(root / "runtime" / "job-after-write"),
                    }
                ],
            )
            self.assertEqual(dry_run_after_write["status"], "TRACKER_UPDATED")
            preserved_status = load_workbook(output_path, data_only=False)
            self.assertEqual(preserved_status["Sheet2_Theo_doi"]["K3"].value, "ĐÃ GHI WP")
            preserved_status.close()

            pending_review = mark_agent2_tracker_after_batch(
                output_path,
                run_date=date(2026, 12, 8),
                results=[
                    {
                        "url": "https://fuwa.com.vn/bai-viet/",
                        "status": "LIVE_REVIEW_READY",
                        "queue_status": "COMPLETED",
                        "audit_verdict": "PASS",
                        "candidate_changes": 2,
                        "provenance": "LIVE",
                        "title_des_note": "Candidate Title/Description riêng; chưa ghi metadata.",
                        "internal_links_note": "Candidate internal links đã kiểm tra; chưa ghi Content.",
                        "content_note": "Giữ Content đã ghi ở vòng trước; candidate mới chờ duyệt.",
                        "gsc_queries_note": "query Sheet1 giữ nguyên.",
                        "gsc_queries_added_note": "Không thêm query mới.",
                        "changed_sections": "SEO metadata; Internal links",
                        "artifact_dir": str(root / "runtime" / "job-pending-review"),
                    }
                ],
            )
            self.assertEqual(pending_review["status"], "TRACKER_UPDATED")
            pending = load_workbook(output_path, data_only=False)
            pending_sheet = pending["Sheet2_Theo_doi"]
            self.assertEqual(pending_sheet["K3"].value, "CHỜ DUYỆT")
            self.assertEqual(pending_sheet["L3"].value, "2026-12-08")
            self.assertIn("Title/Description", pending_sheet["M3"].value)
            self.assertIn("internal links", pending_sheet["N3"].value)
            pending.close()

            build_agent2_tracking_workbook(
                input_path=output_path,
                output_path=output_path,
                as_of=date(2026, 12, 5),
                reset_tracking=True,
            )
            reset = load_workbook(output_path, data_only=False)
            self.assertEqual(reset["Sheet2_Theo_doi"]["K3"].value, "CHỜ XỬ LÝ")
            self.assertIsNone(reset["Sheet2_Theo_doi"]["R3"].value)
            reset.close()

    def test_idempotent_completion_repairs_focus_keyword_and_schedule_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_path = root / "input.xlsx"
            tracking_path = root / "tracking.xlsx"
            source = Workbook()
            sheet = source.active
            sheet.append(["Lịch tối ưu", "Topic", "Từ khóa", "Volume", "URL"])
            sheet.append(["2026-12-10", "Giặt xả", "nước giặt xả", 1000, "https://fuwa.com.vn/bai-viet/"])
            source.save(input_path)
            build_agent2_tracking_workbook(input_path, tracking_path, as_of=date(2026, 12, 9))

            common = {
                "workbook_path": tracking_path,
                "url": "https://fuwa.com.vn/bai-viet/",
                "round_number": 1,
                "field_details": {
                    "title_des": "Title/Meta đã ghi và GET xác minh",
                    "internal_links": "Link đã ghi và GET xác minh",
                    "content": "Content đã ghi và GET xác minh",
                    "gsc_queries": "GSC status: URL_MAPPING_CONFLICT",
                    "gsc_queries_added": "Không thêm query",
                },
                "receipts": [
                    {"status": "CONTENT_WRITE_VERIFIED", "write_fields": ["content"], "candidate_sha256": "same", "rollback_available": True},
                    {"status": "METADATA_WRITE_VERIFIED", "write_fields": ["seo_title", "meta_description"], "candidate_sha256": "same", "rollback_available": True},
                ],
                "candidate_path": root / "candidate.html",
                "optimized_at": date(2026, 12, 10),
                "gsc_status": "URL_MAPPING_CONFLICT",
                "rank_math_focus_keyword": "nước giặt xả thái lan",
                "rank_math_focus_keyword_status": "VERIFIED",
            }
            reconcile_agent2_tracker_completion(**common)
            workbook = load_workbook(tracking_path)
            tracking = workbook["Sheet2_Theo_doi"]
            tracking["D3"] = ""
            tracking["E3"] = "CHỜ ĐỌC RANK MATH"
            tracking["J3"] = "UPCOMING"
            workbook.save(tracking_path)
            workbook.close()

            result = reconcile_agent2_tracker_completion(**common)
            self.assertEqual(result["status"], "TRACKER_ALREADY_RECONCILED")
            workbook = load_workbook(tracking_path, data_only=False)
            tracking = workbook["Sheet2_Theo_doi"]
            self.assertEqual(tracking["D3"].value, "nước giặt xả thái lan")
            self.assertEqual(tracking["E3"].value, "URL_MAPPING_CONFLICT")
            self.assertEqual(tracking["J3"].value, "DUE")
            self.assertIn("GET-only: VERIFIED", tracking["BP3"].value)
            workbook.close()

    def test_batch_dry_run_records_progress_without_claiming_wordpress_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_path = root / "input.xlsx"
            tracking_path = root / "tracking.xlsx"
            source = Workbook()
            sheet = source.active
            sheet.append(["Lịch tối ưu", "Topic", "Từ khóa", "Volume", "URL"])
            sheet.append(["2026-12-08", "Dầu mỡ", "nước tẩy dầu mỡ", 100, "https://fuwa.com.vn/bai-viet/"])
            source.save(input_path)

            build_agent2_tracking_workbook(input_path, tracking_path, as_of=date(2026, 12, 8))
            result = mark_agent2_tracker_after_batch(
                tracking_path,
                run_date=date(2026, 12, 8),
                results=[
                    {
                        "url": "https://fuwa.com.vn/bai-viet/",
                        "status": "DRY_RUN_COMPLETE",
                        "queue_status": "COMPLETED",
                        "audit_verdict": "PASS",
                        "audit_score": 95.0,
                        "candidate_changes": 6,
                        "provenance": "FIXTURE",
                        "artifact_dir": str(root / "runtime" / "job-1"),
                    }
                ],
            )

            self.assertEqual(result["status"], "TRACKER_UPDATED")
            self.assertTrue(result["no_cms_write"])
            workbook = load_workbook(tracking_path, data_only=False)
            tracking = workbook["Sheet2_Theo_doi"]
            self.assertEqual(tracking["K3"].value, "FIXTURE_DRY_RUN")
            self.assertEqual(tracking["J3"].value, "DUE")
            self.assertIsNone(tracking["L3"].value)
            self.assertIsNone(tracking["M3"].value)
            self.assertIsNone(tracking["O3"].value)
            self.assertIn("PASS (FIXTURE)", tracking["BJ3"].value)
            self.assertEqual(tracking["BK3"].value, "NOT_REQUIRED_DRY_RUN")
            self.assertEqual(tracking["BM3"].value, "DISABLED_DRY_RUN")
            self.assertIn("cần approval", tracking["BP3"].value)
            self.assertIn("provenance=FIXTURE", tracking["BP3"].value)
            workbook.close()

            seeded = load_workbook(tracking_path, data_only=False)
            seeded_sheet = seeded["Sheet2_Theo_doi"]
            seeded_sheet["L3"] = "2026-12-07"
            seeded_sheet["V3"] = "runtime/old-live/candidate.json"
            seeded_sheet["AK3"] = "2026-12-08"
            seeded_sheet["AR3"] = "DRY_RUN_COMPLETE; provenance=FIXTURE"
            seeded_sheet["AT3"] = "runtime/fixture/candidate.json"
            seeded.save(tracking_path)
            seeded.close()

            live_after_fixture = mark_agent2_tracker_after_batch(
                tracking_path,
                run_date=date(2026, 12, 8),
                results=[
                    {
                        "url": "https://fuwa.com.vn/bai-viet/",
                        "status": "LIVE_REVIEW_READY",
                        "queue_status": "COMPLETED",
                        "audit_verdict": "PASS",
                        "candidate_changes": 2,
                        "provenance": "LIVE",
                        "title_des_note": "Metadata candidate chờ duyệt.",
                        "internal_links_note": "Internal-link candidate chờ duyệt.",
                        "content_note": "Content candidate chờ duyệt.",
                        "gsc_queries_note": "query Sheet1 giữ nguyên.",
                        "gsc_queries_added_note": "Không thêm query mới.",
                        "changed_sections": "SEO metadata; Internal links",
                        "artifact_dir": str(root / "runtime" / "job-live-after-fixture"),
                    }
                ],
            )
            self.assertEqual(live_after_fixture["status"], "TRACKER_UPDATED")
            replaced = load_workbook(tracking_path, data_only=False)
            replaced_sheet = replaced["Sheet2_Theo_doi"]
            self.assertEqual(replaced_sheet["K3"].value, "CHỜ DUYỆT")
            self.assertEqual(replaced_sheet["L3"].value, "2026-12-08")
            self.assertIn("Metadata candidate", replaced_sheet["M3"].value)
            self.assertNotIn("dọn slot tối ưu", replaced_sheet["BP3"].value)
            replaced.close()

    def test_blocked_live_batch_updates_status_without_claiming_optimization_round(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_path = root / "input.xlsx"
            tracking_path = root / "tracking.xlsx"
            source = Workbook()
            sheet = source.active
            sheet.append(["Lịch tối ưu", "Topic", "Từ khóa", "Volume", "URL"])
            sheet.append(["2026-12-08", "Dầu mỡ", "nước tẩy dầu mỡ", 100, "https://fuwa.com.vn/bai-viet/"])
            source.save(input_path)
            build_agent2_tracking_workbook(input_path, tracking_path, as_of=date(2026, 12, 8))

            result = mark_agent2_tracker_after_batch(
                tracking_path,
                run_date=date(2026, 12, 8),
                results=[
                    {
                        "url": "https://fuwa.com.vn/bai-viet/",
                        "status": "BLOCKED",
                        "queue_status": "BLOCKED",
                        "provenance": "LIVE",
                        "error": "GSC unavailable",
                        "artifact_dir": str(root / "runtime" / "job-live-blocked"),
                    }
                ],
            )
            self.assertEqual(result["status"], "TRACKER_UPDATED")
            workbook = load_workbook(tracking_path, data_only=False)
            tracking = workbook["Sheet2_Theo_doi"]
            self.assertEqual(tracking["K3"].value, "BLOCKED")
            self.assertIsNone(tracking["L3"].value)
            self.assertIn("GSC unavailable", tracking["BP3"].value)
            self.assertEqual(tracking["BJ3"].value, "BLOCKED (LIVE)")
            self.assertEqual(tracking["BM3"].value, "NOT_WRITTEN_BLOCKED")
            workbook.close()

    def test_rank_math_readback_is_separate_from_sheet1_target_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_path = root / "input.xlsx"
            tracking_path = root / "tracking.xlsx"
            source = Workbook()
            sheet = source.active
            sheet.append(["Lịch tối ưu", "Topic", "Từ khóa", "Volume", "URL"])
            sheet.append(["2026-12-08", "Tẩy rửa", "query Sheet1", 100, "https://fuwa.com.vn/bai-viet/"])
            source.save(input_path)
            build_agent2_tracking_workbook(input_path, tracking_path, as_of=date(2026, 12, 8))

            mark_agent2_tracker_after_batch(
                tracking_path,
                run_date=date(2026, 12, 8),
                results=[{
                    "url": "https://fuwa.com.vn/bai-viet/",
                    "status": "BLOCKED",
                    "queue_status": "BLOCKED",
                    "provenance": "LIVE",
                    "rank_math_focus_keyword_status": "VERIFIED",
                    "rank_math_focus_keyword": "Rank Math value",
                    "artifact_dir": str(root / "runtime" / "job-rank-math"),
                }],
            )
            workbook = load_workbook(tracking_path, data_only=False)
            tracking = workbook["Sheet2_Theo_doi"]
            self.assertEqual(tracking["D3"].value, "Rank Math value")
            self.assertEqual(tracking["G3"].value, "query Sheet1")
            workbook.close()

    def test_only_primary_keyword_volume_is_written_and_focus_is_removed_from_secondary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_path = root / "input.xlsx"
            output_path = root / "tracking.xlsx"
            focus_path = root / "focus.json"

            source = Workbook()
            sheet = source.active
            sheet.append(["Lịch tối ưu", "Topic", "Từ khóa", "Volume", "URL", "Tháng 11"])
            sheet.append(["2026-12-04", "Dầu mỡ", "nước tẩy dầu mỡ", 100, "https://fuwa.com.vn/bai-viet/", 12])
            sheet.append(["2026-12-04", "Dầu mỡ", "cách tẩy dầu mỡ", 50, "https://fuwa.com.vn/bai-viet/", 8])
            source.save(input_path)
            focus_path.write_text('{"https://fuwa.com.vn/bai-viet": "nước tẩy dầu mỡ"}', encoding="utf-8")

            build_agent2_tracking_workbook(input_path, output_path, rank_math_map_path=focus_path, as_of=date(2026, 12, 4))
            workbook = load_workbook(output_path, data_only=False)
            tracking = workbook["Sheet2_Theo_doi"]
            self.assertEqual(tracking["D3"].value, "nước tẩy dầu mỡ")
            self.assertEqual(tracking["H3"].value, "nước tẩy dầu mỡ: 100\ncách tẩy dầu mỡ: 50")
            self.assertIn("nước tẩy dầu mỡ", tracking["G3"].value or "")
            self.assertIn("cách tẩy dầu mỡ", tracking["G3"].value or "")
            workbook.close()

    def test_rehomes_first_live_optimization_from_round2_to_round1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_path = root / "input.xlsx"
            tracking_path = root / "tracking.xlsx"
            source = Workbook()
            sheet = source.active
            sheet.append(["Lịch tối ưu", "Topic", "Từ khóa", "Volume", "URL"])
            sheet.append(["2026-12-08", "Tẩy rửa", "query Sheet1", 60, "https://fuwa.com.vn/bai-viet/"])
            source.save(input_path)
            build_agent2_tracking_workbook(input_path, tracking_path, as_of=date(2026, 12, 8))

            workbook = load_workbook(tracking_path, data_only=False)
            tracking = workbook["Sheet2_Theo_doi"]
            round2_values = [f"round2-{index}" for index in range(10)]
            for index, value in enumerate(round2_values):
                tracking.cell(row=3, column=37 + index, value=value)
            workbook.save(tracking_path)
            workbook.close()

            result = rehome_current_optimization_to_round1(
                tracking_path,
                url="https://fuwa.com.vn/bai-viet/",
            )
            self.assertEqual(result["status"], "TRACKER_ROUND_REHOMED")
            workbook = load_workbook(tracking_path, data_only=False)
            tracking = workbook["Sheet2_Theo_doi"]
            self.assertEqual([tracking.cell(row=3, column=12 + index).value for index in range(10)], round2_values)
            self.assertTrue(all(tracking.cell(row=3, column=37 + index).value in (None, "") for index in range(10)))
            self.assertIn("ROUND_REHOMED_TO_TOT_UU_LAN_1", tracking["BP3"].value or "")
            workbook.close()


if __name__ == "__main__":
    unittest.main()
