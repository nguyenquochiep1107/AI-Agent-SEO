import hashlib
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook, load_workbook

from seo_agent.batch import BatchPreflightError, BatchQueueItem, BatchQueueStore, build_batch_preflight, run_batch_fixture, run_batch_live
from seo_agent.agent2_daily import _require_focus_keyword_in_metadata, _validate_optimization_coverage, prepare_daily, record_daily
from seo_agent.agent2_tracking import build_agent2_tracking_workbook
from seo_agent.dashboard import build_batch_dashboard
from seo_agent.gsc import SearchConsoleError
from seo_agent.knowledge import DEFAULT_KNOWLEDGE_DIR


class DailyCoverageGateTests(unittest.TestCase):
    def test_multiple_rank_math_keywords_check_primary_phrase_only(self):
        metadata = {
            "seo_title": {"candidate_value": "Cách chọn nước rửa chén dùng cho máy rửa chén"},
            "meta_description": {"candidate_value": "Nước rửa chén dùng cho máy rửa chén: lưu ý theo hướng dẫn của máy."},
        }
        rank = {"status": "VERIFIED", "value": "nước rửa chén dùng cho máy rửa chén,nước rửa chén cho máy rửa chén"}
        _require_focus_keyword_in_metadata(metadata, rank)
        metadata["seo_title"]["candidate_value"] = "Chỉ có từ khóa phụ"
        with self.assertRaisesRegex(ValueError, "SEO Title"):
            _require_focus_keyword_in_metadata(metadata, rank)

    def make_coverage(self, directory: Path, *, provenance: str = "LIVE") -> tuple[dict, dict]:
        url = "https://fuwa.com.vn/bai-viet/"
        queries = ["nước rửa chén không hại da tay"]
        candidate = "<h2>Cách chọn nước rửa chén cho da tay</h2>\n"
        (directory / "REVISED_ARTICLE.html").write_text(candidate, encoding="utf-8")
        candidate_hash = hashlib.sha256(candidate.encode("utf-8")).hexdigest()
        rank_math = {"status": "VERIFIED", "value": "nước rửa chén organic", "source": "WORDPRESS_RANK_MATH_BRIDGE"}
        (directory / "SOURCE_AND_RANK_MATH_READBACK.json").write_text(json.dumps({
            "url": url,
            "sheet1_queries": queries,
            "rank_math_focus_keyword": rank_math,
        }), encoding="utf-8")
        coverage = {
            "schema_version": 1,
            "provenance": provenance,
            "url": url,
            "sheet1_queries": queries,
            "gsc": {"status": "URL_MAPPING_CONFLICT", "target_page_evidence": True,
                    "verified_queries": [{"query": queries[0], "status": "VERIFIED"}]},
            "serp": {"status": "SERP_TOP5_PARTIAL", "queries": [
                {"query": queries[0], "status": "SERP_TOP5_PARTIAL", "observed_organic_count": 3},
            ]},
            "aio": {"queries": [{"query": queries[0], "status": "AI_OVERVIEW_NOT_VERIFIED"}]},
            "metadata": {
                "seo_title": {"decision": "UPDATE", "current_value": "Title cũ", "candidate_value": "Title nước rửa chén organic mới", "rationale": "Sát query hơn và giữ Focus Keyword Rank Math."},
                "meta_description": {"decision": "KEEP", "current_value": "Mô tả nước rửa chén organic hiện tại", "candidate_value": "Mô tả nước rửa chén organic hiện tại", "rationale": "Đã mô tả đúng phạm vi và giữ Focus Keyword Rank Math."},
            },
            "rank_math_focus_keyword": rank_math,
            "internal_links": {"reviewed": True, "decision": "KEEP", "rationale": "Các đích hiện có đã xác minh."},
            "target_query_coverage": [{"query": queries[0], "status": "COVERED", "surfaces": ["opening"], "rationale": "Trả lời bằng ngôn ngữ thận trọng."}],
            "independent_audit": {"status": "PASS", "independent": True, "candidate_sha256": candidate_hash},
        }
        (directory / "OPTIMIZATION_COVERAGE.json").write_text(json.dumps(coverage), encoding="utf-8")
        return coverage, {"url": url, "queries": queries, "candidate_sha256": candidate_hash}

    def test_live_coverage_passes_with_sheet1_target_evidence_and_gsc_overlap_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            _, job = self.make_coverage(directory)
            result = {"candidate_sha256": job["candidate_sha256"]}
            _validate_optimization_coverage(directory, job, result)

    def test_live_coverage_passes_when_gsc_is_unavailable_because_sheet1_is_authoritative(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            coverage, job = self.make_coverage(directory)
            coverage["gsc"] = {
                "status": "GSC_UNAVAILABLE", "target_url": job["url"],
                "reason": "TransportError", "target_page_evidence": False,
            }
            (directory / "OPTIMIZATION_COVERAGE.json").write_text(json.dumps(coverage), encoding="utf-8")
            _validate_optimization_coverage(directory, job, {"candidate_sha256": job["candidate_sha256"]})

    def test_fixture_or_sheet1_query_mismatch_cannot_pass_live_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            coverage, job = self.make_coverage(directory, provenance="FIXTURE")
            result = {"candidate_sha256": job["candidate_sha256"]}
            with self.assertRaisesRegex(ValueError, "provenance LIVE"):
                _validate_optimization_coverage(directory, job, result)
            coverage["provenance"] = "LIVE"
            coverage["sheet1_queries"] = ["query khác"]
            (directory / "OPTIMIZATION_COVERAGE.json").write_text(json.dumps(coverage), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "query Sheet1"):
                _validate_optimization_coverage(directory, job, result)

    def test_verified_rank_math_focus_keyword_is_required_in_title_and_description(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            coverage, job = self.make_coverage(directory)
            for field in ("seo_title", "meta_description"):
                coverage["metadata"][field]["candidate_value"] = "Không có từ khóa bắt buộc"
                (directory / "OPTIMIZATION_COVERAGE.json").write_text(json.dumps(coverage), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Focus Keyword.*" + ("SEO Title" if field == "seo_title" else "Meta Description")):
                    _validate_optimization_coverage(directory, job, {"candidate_sha256": job["candidate_sha256"]})
                coverage["metadata"][field]["candidate_value"] = (
                    "Title nước rửa chén organic mới"
                    if field == "seo_title"
                    else "Mô tả nước rửa chén organic hiện tại"
                )


class BatchPreflightTests(unittest.TestCase):
    def make_workbook(self, root: Path) -> Path:
        path = root / "keywords.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Sheet1_Input"
        sheet.append(["Lịch tối ưu", "Topic", "Từ khóa", "Volume", "URL", "Tháng 11"])
        sheet.append([
            "2026-12-07",
            "Sản phẩm tẩy rửa",
            "nước tẩy chén bát",
            10,
            "https://fuwa.com.vn/bai-viet/",
            13,
        ])
        sheet.append([
            "2026-12-07",
            "Sản phẩm tẩy rửa",
            "nước rửa chén tự nhiên",
            20,
            "https://fuwa.com.vn/bai-viet/",
            18,
        ])
        sheet.append([
            "2027-01-01",
            "Sản phẩm tẩy rửa",
            "query chưa đến hạn",
            5,
            "https://fuwa.com.vn/bai-khac/",
            21,
        ])
        workbook.save(path)
        return path

    def test_daily_prepares_live_editorial_without_serp_and_rechecks_incomplete_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workbook = self.make_workbook(root)
            build_agent2_tracking_workbook(input_path=workbook, output_path=workbook, as_of=date(2026, 12, 8))
            args = dict(out_dir=root / "run", as_of=date(2026, 12, 8), wp_env_file="wp", gsc_token_json="gsc", gsc_property="property")
            with (
                patch("seo_agent.agent2_daily.verify_target_query_urls", side_effect=[
                    {"status": "URL_MAPPING_CONFLICT"}, {"status": "GSC_URL_MAPPING_VERIFIED"},
                ]) as mapping,
                patch("seo_agent.agent2_daily.WordPressPostWriteTest") as reader,
                patch("seo_agent.agent2_daily.collect_target_gsc_history", return_value={"status": "GSC_HISTORY_READY"}),
            ):
                instance = reader.return_value
                instance.resolve_post_id.return_value = 42
                instance.get_post_for_edit.return_value = {"link": "https://fuwa.com.vn/bai-viet/"}
                instance._raw_content.return_value = "<p>Nội dung bài hiện tại.</p>"
                first = prepare_daily(workbook, **args)
                self.assertEqual([job["status"] for job in first["jobs"]], ["READY_FOR_EDITORIAL_RESEARCH"])
                ready = prepare_daily(workbook, **args)
                self.assertEqual([job["status"] for job in ready["jobs"]], ["READY_FOR_EDITORIAL_RESEARCH"])
                self.assertEqual(mapping.call_count, 2)
                self.assertEqual(instance.resolve_post_id.call_count, 2)
                self.assertEqual(ready["cms_writes"], 0)
                self.assertTrue((Path(ready["jobs"][0]["artifact_dir"]) / "CURRENT_ARTICLE_SNAPSHOT.html").is_file())
            results = root / "results.json"
            results.write_text(json.dumps([{"url": ready["jobs"][0]["url"], "status": "LIVE_REVIEW_READY", "audit_verdict": "PASS", "provenance": "LIVE"}]))
            recorded = record_daily(root / "run" / "daily-manifest.json", results_path=results)
            self.assertEqual(recorded["status"], "TRACKER_UPDATED")
            tracker = load_workbook(workbook, data_only=False)
            self.assertEqual(tracker["Sheet2_Theo_doi"]["K3"].value, "BLOCKED")
            self.assertIn("Daily gate chưa đạt", tracker["Sheet2_Theo_doi"]["BP3"].value)
            tracker.close()

            results.write_text(json.dumps([{"url": ready["jobs"][0]["url"], "status": "LIVE_REVIEW_READY", "audit_verdict": "PASS", "provenance": "FIXTURE"}]))
            record_daily(root / "run" / "daily-manifest.json", results_path=results)
            tracker = load_workbook(workbook, data_only=False)
            self.assertEqual(tracker["Sheet2_Theo_doi"]["K3"].value, "FIXTURE_DRY_RUN")
            self.assertIsNone(tracker["Sheet2_Theo_doi"]["L3"].value)
            tracker.close()

    def test_daily_gsc_overlap_keeps_sheet1_url_and_prepares_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workbook = self.make_workbook(root)
            target = "https://fuwa.com.vn/bai-viet/"
            other = "https://fuwa.com.vn/bai-khac/"
            mapping = {
                "status": "URL_MAPPING_CONFLICT",
                "mappings": [
                    {"query": query, "assigned_url": target, "observed_pages": [{"page": target}, {"page": other}]}
                    for query in ("nước tẩy chén bát", "nước rửa chén tự nhiên")
                ],
            }
            args = dict(out_dir=root / "run", as_of=date(2026, 12, 8), wp_env_file="wp", gsc_token_json="gsc", gsc_property="property")
            with (
                patch("seo_agent.agent2_daily.verify_target_query_urls", return_value=mapping),
                patch("seo_agent.agent2_daily.WordPressPostWriteTest") as reader,
                patch("seo_agent.agent2_daily.collect_target_gsc_history", return_value={}),
            ):
                reader.return_value.resolve_post_id.return_value = 42
                reader.return_value.get_post_for_edit.return_value = {"link": target}
                reader.return_value._raw_content.return_value = "<p>Nội dung bài hiện tại.</p>"
                job = prepare_daily(workbook, **args)["jobs"][0]
                self.assertEqual(job["status"], "READY_FOR_EDITORIAL_RESEARCH")
                self.assertEqual(job["gsc_status"], "URL_MAPPING_CONFLICT")
                self.assertIn("URL Sheet1", job["editorial_scope_note"])
                reader.return_value.resolve_post_id.assert_called_once_with(target)
                mapping["mappings"][1]["observed_pages"] = [{"page": other}]
                conflicted = prepare_daily(workbook, **args)["jobs"][0]
                self.assertEqual(conflicted["status"], "READY_FOR_EDITORIAL_RESEARCH")
                self.assertEqual(conflicted["gsc_status"], "URL_MAPPING_CONFLICT")
                self.assertIn("không suy diễn", conflicted["editorial_scope_note"])
                self.assertEqual(reader.return_value.resolve_post_id.call_count, 2)

    def test_daily_skips_completed_live_round_but_keeps_content_only_round(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workbook = self.make_workbook(root)
            build_agent2_tracking_workbook(input_path=workbook, output_path=workbook, as_of=date(2026, 12, 8))
            book = load_workbook(workbook)
            row = book["Sheet2_Theo_doi"]
            row["K3"] = "ĐÃ GHI WP"
            row["BM3"] = "CONTENT+METADATA_WRITE_VERIFIED"
            row["BO3"] = "2026-12-08"
            row["BP3"] = "LIVE_OPTIMIZATION_COMPLETE candidate_sha256=abc"
            book.save(workbook)
            book.close()
            with patch("seo_agent.agent2_daily.verify_target_query_urls") as mapping:
                run = prepare_daily(workbook, out_dir=root / "run", as_of=date(2026, 12, 9),
                                    wp_env_file="wp", gsc_token_json="gsc", gsc_property="property")
            self.assertEqual(run["status"], "NO_TARGETS_DUE")
            self.assertEqual(len(run["already_completed_urls"]), 1)
            mapping.assert_not_called()

    def test_daily_gsc_transport_error_does_not_block_sheet1_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workbook = self.make_workbook(root)
            args = dict(out_dir=root / "run", as_of=date(2026, 12, 8), wp_env_file="wp", gsc_token_json="gsc", gsc_property="property")
            with (
                patch("seo_agent.agent2_daily.verify_target_query_urls", side_effect=SearchConsoleError("TransportError")),
                patch("seo_agent.agent2_daily.WordPressPostWriteTest") as reader,
                patch("seo_agent.agent2_daily.collect_target_gsc_history", side_effect=SearchConsoleError("TransportError")),
            ):
                target = "https://fuwa.com.vn/bai-viet/"
                reader.return_value.resolve_post_id.return_value = 42
                reader.return_value.get_post_for_edit.return_value = {"link": target}
                reader.return_value._raw_content.return_value = "<p>Nội dung bài hiện tại.</p>"
                job = prepare_daily(workbook, **args)["jobs"][0]
                self.assertEqual(job["status"], "READY_FOR_EDITORIAL_RESEARCH")
                self.assertEqual(job["gsc_status"], "GSC_UNAVAILABLE")
                self.assertEqual(job["queries"], ["nước tẩy chén bát", "nước rửa chén tự nhiên"])
                directory = Path(job["artifact_dir"])
                self.assertTrue((directory / "CURRENT_ARTICLE_SNAPSHOT.html").is_file())
                self.assertEqual(json.loads((directory / "gsc-history.json").read_text(encoding="utf-8"))["status"], "GSC_HISTORY_UNAVAILABLE")

    def test_daily_workbook_lock_creates_blocked_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workbook = self.make_workbook(root)
            workbook.with_name(f"~${workbook.name}").touch()
            run = prepare_daily(workbook, out_dir=root / "run", as_of=date(2026, 12, 8), wp_env_file="wp", gsc_token_json="gsc", gsc_property="property")
            self.assertEqual(run["status"], "BLOCKED_WORKBOOK_LOCKED")
            self.assertEqual(record_daily(root / "run" / "daily-manifest.json")["status"], "BLOCKED_WORKBOOK_LOCKED")

    def test_reoptimize_urls_queue_only_listed_sheet1_urls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workbook = self.make_workbook(root)
            payload = build_batch_preflight(workbook, out_dir=root / "o", db_path=root / "q.sqlite3", as_of=date(2026, 12, 7),
                                            reoptimize_urls=["https://fuwa.com.vn/bai-viet"])
            self.assertEqual([item["url"] for item in payload["queue"]], ["https://fuwa.com.vn/bai-viet/"])
            with self.assertRaises(BatchPreflightError):
                build_batch_preflight(workbook, out_dir=root / "o2", db_path=root / "q2.sqlite3", as_of=date(2026, 12, 7),
                                      reoptimize_urls=["https://fuwa.com.vn/khong-co/"])

    def test_preflight_is_durable_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workbook = self.make_workbook(root)
            out = root / "out"
            db = root / "queue.sqlite3"

            first = build_batch_preflight(
                workbook,
                out_dir=out,
                db_path=db,
                as_of=date(2026, 12, 7),
            )
            second = build_batch_preflight(
                workbook,
                out_dir=out,
                db_path=db,
                as_of=date(2026, 12, 7),
            )

            self.assertEqual(first["status"], "BATCH_PREFLIGHT_READY")
            self.assertEqual(first["target_count"], 1)
            self.assertEqual(first["enqueued_count"], 1)
            self.assertEqual(first["reused_count"], 0)
            self.assertEqual(second["enqueued_count"], 0)
            self.assertEqual(second["reused_count"], 1)
            self.assertEqual(second["queue_count"], 1)
            self.assertEqual(second["cms_writes"], 0)
            self.assertTrue(second["no_cms_write"])
            self.assertTrue(second["candidate_approval_required"])

            manifest = json.loads((out / "batch-manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["queue"][0]["url"], "https://fuwa.com.vn/bai-viet/")
            self.assertEqual(manifest["queue"][0]["queries"], ["nước tẩy chén bát", "nước rửa chén tự nhiên"])
            self.assertEqual(manifest["queue"][0]["status"], "READY_FOR_RESEARCH")

            restarted = BatchQueueStore(db)
            queue, inserted, reused = restarted.enqueue([])
            self.assertEqual(len(queue), 1)
            self.assertEqual(inserted, 0)
            self.assertEqual(reused, 0)

            claimed = restarted.claim_next()
            self.assertEqual(claimed["status"], "IN_PROGRESS")
            self.assertEqual(claimed["attempts"], 1)
            self.assertIsNone(restarted.claim_next())

            retryable = restarted.finish(claimed["queue_key"], status="RETRYABLE", error="fixture retry")
            self.assertEqual(retryable["status"], "RETRYABLE")
            resumed = BatchQueueStore(db).claim_next()
            self.assertEqual(resumed["queue_key"], claimed["queue_key"])
            self.assertEqual(resumed["attempts"], 2)
            completed = BatchQueueStore(db).finish(resumed["queue_key"], status="COMPLETED")
            self.assertEqual(completed["status"], "COMPLETED")
            self.assertIsNone(BatchQueueStore(db).claim_next())

    def test_fixture_worker_processes_due_queue_without_cms_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workbook = self.make_workbook(root)
            out = root / "batch-run"
            payload = run_batch_fixture(
                workbook,
                out_dir=out,
                db_path=out / "batch.sqlite3",
                as_of=date(2026, 12, 7),
                knowledge_dir=Path(__file__).parents[1] / DEFAULT_KNOWLEDGE_DIR,
                max_items=1,
            )

            self.assertEqual(payload["status"], "BATCH_FIXTURE_COMPLETE")
            self.assertEqual(payload["processed_count"], 1)
            self.assertEqual(payload["completed_count"], 1)
            self.assertEqual(payload["cms_writes"], 0)
            self.assertTrue(payload["no_cms_write"])
            self.assertTrue(payload["candidate_approval_required"])
            result = payload["results"][0]
            self.assertEqual(result["queue_status"], "COMPLETED")
            self.assertEqual(result["audit_verdict"], "PASS")
            artifact_dir = Path(result["artifact_dir"])
            self.assertTrue((artifact_dir / "audit.json").is_file())
            self.assertTrue((out / "batch-run.json").is_file())

            dashboard = build_batch_dashboard(out, out_dir=root / "dashboard")
            self.assertEqual(dashboard["status"], "DASHBOARD_READY")
            self.assertEqual(dashboard["cms_writes"], 0)
            self.assertTrue((root / "dashboard" / "dashboard.html").is_file())

    def test_fixture_worker_processes_all_due_targets_with_overdue_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workbook_path = root / "scheduled.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Sheet1_Input"
            sheet.append(["Lịch tối ưu", "Topic", "Từ khóa", "Volume", "URL"])
            sheet.append([
                "2026-12-04",
                "Sản phẩm tẩy rửa",
                "bài quá hạn",
                10,
                "https://fuwa.com.vn/qua-han/",
            ])
            sheet.append([
                "2026-12-08",
                "Sản phẩm tẩy rửa",
                "bài đúng lịch hôm nay",
                20,
                "https://fuwa.com.vn/hom-nay/",
            ])
            workbook.save(workbook_path)

            out = root / "batch-run"
            payload = run_batch_fixture(
                workbook_path,
                out_dir=out,
                db_path=out / "batch.sqlite3",
                as_of=date(2026, 12, 8),
                knowledge_dir=Path(__file__).parents[1] / DEFAULT_KNOWLEDGE_DIR,
                max_items=None,
            )

            self.assertEqual(payload["processed_count"], 2)
            self.assertEqual(
                [result["url"] for result in payload["results"]],
                ["https://fuwa.com.vn/qua-han/", "https://fuwa.com.vn/hom-nay/"],
            )
            queue_by_url = {item["url"]: item for item in payload["queue"]}
            self.assertEqual(queue_by_url["https://fuwa.com.vn/hom-nay/"]["status"], "COMPLETED")
            self.assertEqual(queue_by_url["https://fuwa.com.vn/qua-han/"]["status"], "COMPLETED")

    def test_queue_reuses_same_work_when_only_source_provenance_hash_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "queue.sqlite3"
            store = BatchQueueStore(db)
            payload = {
                "url": "https://fuwa.com.vn/bai-viet/",
                "queries": ["query"],
                "optimization_schedules": ["2026-12-08"],
            }
            first = BatchQueueItem(
                queue_key="old-hash-key",
                url=payload["url"],
                source_sha256="hash-before-tracker-update",
                schedule_status="DUE",
                payload=payload | {"source_sha256": "hash-before-tracker-update"},
            )
            second = BatchQueueItem(
                queue_key="new-hash-key",
                url=payload["url"],
                source_sha256="hash-after-tracker-update",
                schedule_status="DUE",
                payload=payload | {"source_sha256": "hash-after-tracker-update"},
            )

            queue, inserted, reused = store.enqueue([first])
            self.assertEqual((len(queue), inserted, reused), (1, 1, 0))
            queue, inserted, reused = store.enqueue([second])
            self.assertEqual((len(queue), inserted, reused), (1, 0, 1))
            self.assertEqual(queue[0]["queue_key"], "old-hash-key")
            self.assertEqual(queue[0]["source_sha256"], "hash-after-tracker-update")

    def test_live_batch_rejects_fixture_config_instead_of_falling_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workbook = self.make_workbook(root)
            with self.assertRaises(BatchPreflightError):
                run_batch_live(
                    workbook,
                    out_dir=root / "live",
                    db_path=root / "live" / "batch.sqlite3",
                    as_of=date(2026, 12, 7),
                    config_path=Path(__file__).parents[1] / "config" / "settings.example.yaml",
                    wp_env_file=root / ".env.agent2",
                    gsc_token_json=root / "token.json",
                )


if __name__ == "__main__":
    unittest.main()
