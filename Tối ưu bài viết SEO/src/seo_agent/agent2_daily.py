"""Prepare current schedule targets for the same evidence-led review as the pilot."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date, timedelta
from pathlib import Path
from openpyxl import load_workbook

from .agent2_brief import load_agent2_keyword_map, scheduled_agent2_targets
from .agent2_tracking import mark_agent2_tracker_after_batch
from .batch import BatchPreflightError, _item_payload, _queue_identity, _queue_priority, _schedule_window
from .gsc import SearchConsoleError, collect_target_gsc_history, has_sheet1_query_page_evidence, verify_target_query_urls
from .knowledge import DEFAULT_KNOWLEDGE_DIR, load_rule_pack
from .wordpress_post_writer import WordPressPostWriteError, WordPressPostWriteTest
from .wordpress_rank_math import WordPressConnectionError, WordPressRankMathProvider


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _completed_urls_for_schedule(workbook_path: Path, targets: list, *, as_of: date) -> set[str]:
    """Skip a completed live round only when it covers every due Sheet1 date."""
    completed: set[str] = set()
    workbook = load_workbook(workbook_path, read_only=True, data_only=False)
    try:
        if "Sheet2_Theo_doi" not in workbook.sheetnames:
            return completed
        sheet = workbook["Sheet2_Theo_doi"]
        rows = {str(sheet.cell(r, 2).value or "").rstrip("/"): r for r in range(3, sheet.max_row + 1)}
        for target in targets:
            row = rows.get(target.url.rstrip("/"))
            if row is None:
                continue
            status = str(sheet.cell(row, 11).value or "")
            cms = str(sheet.cell(row, 65).value or "")
            note = str(sheet.cell(row, 68).value or "")
            optimized_text = str(sheet.cell(row, 67).value or "")[:10]
            try:
                optimized = date.fromisoformat(optimized_text)
            except ValueError:
                continue
            if (status != "ĐÃ GHI WP" or cms != "CONTENT+METADATA_WRITE_VERIFIED"
                    or "LIVE_OPTIMIZATION_COMPLETE candidate_sha256=" not in note):
                continue
            due_windows = [window for value in target.optimization_schedules if (window := _schedule_window(value)) and window[0] <= as_of]
            if due_windows and all(optimized >= window[0] for window in due_windows):
                completed.add(target.url.rstrip("/"))
    finally:
        workbook.close()
    return completed


def _normalized_values(values) -> list[str]:
    if not isinstance(values, list):
        return []
    return [re.sub(r"\s+", " ", str(value)).strip().casefold() for value in values if str(value).strip()]


def _normalized_text(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def _primary_rank_math_keyword(value) -> str:
    """Rank Math stores multiple keywords as a comma list, primary first."""
    return _normalized_text(str(value or "").split(",", 1)[0])


def _require_focus_keyword_in_metadata(metadata: dict, rank_math: dict) -> None:
    """Require a verified Rank Math Focus Keyword in both SEO metadata fields.

    Sheet1 remains the source of the target query.  This check is an additional
    Rank Math consistency gate: a candidate may target the Sheet1 query, but it
    must also keep the separately read Focus Keyword visible in both fields so
    Rank Math does not report a title/meta mismatch after publishing.
    """
    if str(rank_math.get("status") or "").upper() != "VERIFIED":
        return
    focus_keyword = _primary_rank_math_keyword(rank_math.get("value"))
    if not focus_keyword:
        raise ValueError("Rank Math Focus Keyword VERIFIED nhưng không có giá trị để kiểm tra metadata")
    missing = []
    for field in ("seo_title", "meta_description"):
        item = metadata.get(field) if isinstance(metadata, dict) else None
        candidate_value = _normalized_text(item.get("candidate_value") if isinstance(item, dict) else "")
        if focus_keyword not in candidate_value:
            missing.append(field)
    if missing:
        labels = {"seo_title": "SEO Title", "meta_description": "Meta Description"}
        raise ValueError(
            "Rank Math Focus Keyword phải xuất hiện trong cả SEO Title và Meta Description; "
            "thiếu: " + ", ".join(labels[field] for field in missing)
        )


def _require_query_rows(payload: dict, field: str, expected_queries: list[str], allowed_statuses: set[str]) -> list[dict]:
    rows = payload.get(field)
    if not isinstance(rows, list):
        raise ValueError(f"OPTIMIZATION_COVERAGE thiếu danh sách {field}")
    expected = _normalized_values(expected_queries)
    actual = _normalized_values([row.get("query") for row in rows if isinstance(row, dict)])
    if len(actual) != len(expected) or set(actual) != set(expected):
        raise ValueError(f"{field} không khớp đầy đủ danh sách query Sheet1")
    for row in rows:
        if not isinstance(row, dict) or str(row.get("status") or "").upper() not in allowed_statuses:
            raise ValueError(f"{field} có trạng thái thiếu hoặc chưa đạt")
    return rows


def _validate_optimization_coverage(directory: Path, job: dict, result: dict) -> None:
    """Fail closed unless a live candidate has explicit, complete SEO coverage."""
    coverage_path = directory / "OPTIMIZATION_COVERAGE.json"
    try:
        coverage = json.loads(coverage_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("Thiếu hoặc JSON lỗi: OPTIMIZATION_COVERAGE.json") from exc
    if not isinstance(coverage, dict) or coverage.get("schema_version") != 1:
        raise ValueError("OPTIMIZATION_COVERAGE không đúng schema_version=1")
    if str(coverage.get("provenance") or "").upper() != "LIVE":
        raise ValueError("Candidate không có provenance LIVE")
    if str(coverage.get("url") or "").rstrip("/") != str(job.get("url") or "").rstrip("/"):
        raise ValueError("OPTIMIZATION_COVERAGE URL không khớp URL Sheet1")
    expected_queries = [str(value).strip() for value in job.get("queries", []) if str(value).strip()]
    if _normalized_values(coverage.get("sheet1_queries")) != _normalized_values(expected_queries):
        raise ValueError("OPTIMIZATION_COVERAGE phải giữ nguyên toàn bộ query Sheet1")

    gsc = coverage.get("gsc")
    if not isinstance(gsc, dict) or not str(gsc.get("status") or "").strip():
        raise ValueError("Thiếu trạng thái GSC; ghi rõ đã xác minh, chưa có dữ liệu hoặc không khả dụng")
    gsc_status = str(gsc.get("status") or "").upper()
    allowed_gsc_statuses = {
        "MAPPING_VERIFIED", "GSC_URL_MAPPING_VERIFIED", "URL_MAPPING_CONFLICT",
        "GSC_URL_MAPPING_UNVERIFIED", "GSC_UNAVAILABLE", "GSC_HISTORY_UNAVAILABLE", "NOT_REQUESTED",
    }
    if gsc_status not in allowed_gsc_statuses:
        raise ValueError("Trạng thái GSC không hợp lệ; GSC không quyết định URL/query tối ưu")
    gsc_url = str(gsc.get("target_url") or gsc.get("url") or "").strip()
    if gsc_url and gsc_url.rstrip("/") != str(job.get("url") or "").rstrip("/"):
        raise ValueError("GSC artifact trỏ sang URL khác URL Sheet1")

    serp = coverage.get("serp")
    if not isinstance(serp, dict) or str(serp.get("status") or "").upper() not in {"SERP_TOP5_VERIFIED", "SERP_TOP5_PARTIAL"}:
        raise ValueError("Thiếu nghiên cứu SERP live cho query Sheet1")
    serp_rows = _require_query_rows(serp, "queries", expected_queries, {"SERP_TOP5_VERIFIED", "SERP_TOP5_PARTIAL"})
    for row in serp_rows:
        count = row.get("observed_organic_count")
        if not isinstance(count, int) or count < 1 or count > 5:
            raise ValueError("SERP cần ghi số kết quả organic Top 1–5 đã quan sát cho từng query")

    aio = coverage.get("aio")
    allowed_aio = {"AVAILABLE", "AIO_NOT_OBSERVED", "AI_OVERVIEW_NOT_VERIFIED", "AIO_UNAVAILABLE", "NOT_AVAILABLE", "FETCH_FAILED", "NOT_REQUESTED", "PARTIAL"}
    if not isinstance(aio, dict):
        raise ValueError("Thiếu trạng thái AI Overview theo từng query")
    _require_query_rows(aio, "queries", expected_queries, allowed_aio)

    metadata = coverage.get("metadata")
    if not isinstance(metadata, dict):
        raise ValueError("Thiếu review SEO Title/Meta Description")
    for field in ("seo_title", "meta_description"):
        item = metadata.get(field)
        if not isinstance(item, dict) or str(item.get("decision") or "").upper() not in {"KEEP", "UPDATE"}:
            raise ValueError(f"Metadata {field} thiếu quyết định KEEP/UPDATE")
        if not str(item.get("current_value") or "").strip() or not str(item.get("rationale") or "").strip():
            raise ValueError(f"Metadata {field} thiếu giá trị hiện tại hoặc lý do")
        if not str(item.get("candidate_value") or "").strip():
            raise ValueError(f"Metadata {field} thiếu giá trị trong candidate")

    rank_math = coverage.get("rank_math_focus_keyword")
    allowed_rank_math = {"VERIFIED", "NOT_SET", "NOT_EXPOSED", "NOT_CONFIGURED", "CONNECTION_ERROR"}
    if not isinstance(rank_math, dict) or str(rank_math.get("status") or "").upper() not in allowed_rank_math:
        raise ValueError("Rank Math Focus Keyword phải có trạng thái GET-only tường minh; không dùng làm query Sheet1")
    _require_focus_keyword_in_metadata(metadata, rank_math)
    readback_path = directory / "SOURCE_AND_RANK_MATH_READBACK.json"
    try:
        readback = json.loads(readback_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("Thiếu hoặc JSON lỗi: SOURCE_AND_RANK_MATH_READBACK.json") from exc
    if (
        not isinstance(readback, dict)
        or str(readback.get("url") or "").rstrip("/") != str(job.get("url") or "").rstrip("/")
        or _normalized_values(readback.get("sheet1_queries")) != _normalized_values(expected_queries)
        or str((readback.get("rank_math_focus_keyword") or {}).get("status") or "").upper() != str(rank_math.get("status") or "").upper()
    ):
        raise ValueError("Rank Math readback không khớp URL/query Sheet1 hoặc trạng thái coverage")

    internal_links = coverage.get("internal_links")
    if (
        not isinstance(internal_links, dict)
        or internal_links.get("reviewed") is not True
        or str(internal_links.get("decision") or "").upper() not in {"KEEP", "UPDATE"}
        or not str(internal_links.get("rationale") or "").strip()
    ):
        raise ValueError("Thiếu đánh giá liên kết nội bộ có quyết định và lý do")

    query_coverage = _require_query_rows(coverage, "target_query_coverage", expected_queries, {"COVERED"})
    if any(not isinstance(row.get("surfaces"), list) or not row["surfaces"] or not str(row.get("rationale") or "").strip() for row in query_coverage):
        raise ValueError("Mỗi query Sheet1 cần có vị trí phủ và lý do audit")

    candidate_path = directory / "REVISED_ARTICLE.html"
    if not candidate_path.is_file():
        raise ValueError("Thiếu REVISED_ARTICLE.html")
    candidate_text = candidate_path.read_text(encoding="utf-8")
    candidate_hash = hashlib.sha256(candidate_text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")).hexdigest()
    audit = coverage.get("independent_audit")
    if (
        not isinstance(audit, dict)
        or audit.get("status") != "PASS"
        or audit.get("independent") is not True
        or audit.get("candidate_sha256") != candidate_hash
        or result.get("candidate_sha256") != candidate_hash
    ):
        raise ValueError("Audit độc lập không PASS hoặc không gắn đúng hash candidate")


def prepare_daily(input_path, *, out_dir, as_of, wp_env_file, gsc_token_json, gsc_property) -> dict:
    workbook = Path(input_path).resolve()
    output = Path(out_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    manifest = {"as_of": as_of.isoformat(), "source_workbook": str(workbook), "jobs": [], "cms_writes": 0}
    if workbook.with_name(f"~${workbook.name}").exists():
        manifest["status"] = "BLOCKED_WORKBOOK_LOCKED"
    else:
        report = load_agent2_keyword_map(workbook)
        if report.issues or not report.schedule_column_present:
            raise BatchPreflightError(f"Lịch trong workbook chưa hợp lệ: {report.issues}")
        rules = load_rule_pack(DEFAULT_KNOWLEDGE_DIR)
        if rules.status != "APPROVED":
            raise BatchPreflightError("Rule Pack chưa được duyệt")
        jobs = []
        scheduled = scheduled_agent2_targets(report, as_of=as_of)
        completed_urls = _completed_urls_for_schedule(workbook, scheduled, as_of=as_of)
        manifest["already_completed_urls"] = sorted(completed_urls)
        for target in scheduled:
            if target.url.rstrip("/") in completed_urls:
                continue
            payload = _item_payload(target, source_workbook=report.source_path, source_sha256=report.source_sha256, as_of=as_of)
            key = hashlib.sha256(_queue_identity(url=target.url, payload=payload).encode()).hexdigest()
            priority = _queue_priority({"payload_json": json.dumps(payload), "created_at": "", "queue_key": key}, as_of=as_of)
            jobs.append((priority, target, payload, key))
        for _, target, payload, key in sorted(jobs, key=lambda item: item[0]):
            directory = output / key
            directory.mkdir(exist_ok=True)
            job = {**payload, "artifact_dir": str(directory), "provenance": "LIVE", "status": "BLOCKED", "queue_status": "BLOCKED"}
            try:
                try:
                    mapping = verify_target_query_urls(
                        target=target, token_json=gsc_token_json, property_url=gsc_property,
                        start_date=(as_of - timedelta(days=90)).isoformat(), end_date=as_of.isoformat(),
                    )
                except SearchConsoleError as exc:
                    mapping = {
                        "status": "GSC_UNAVAILABLE", "target_url": target.url,
                        "source": "GOOGLE_SEARCH_CONSOLE_SEARCH_ANALYTICS_API",
                        "provenance": "LIVE", "error": str(exc), "no_cms_write": True,
                    }
                _write_json(directory / "QUERY_URL_MAPPING_VERIFICATION.json", mapping)
                job["gsc_status"] = mapping["status"]
                if mapping["status"] == "URL_MAPPING_CONFLICT":
                    has_target_evidence = has_sheet1_query_page_evidence(mapping, target.url, payload["queries"])
                    job["editorial_scope_note"] = (
                        "GSC thấy truy vấn Sheet1 trên nhiều URL; giữ nguyên URL Sheet1 làm đích."
                        if has_target_evidence else
                        "GSC báo URL chồng lấn/chưa xác minh đủ; giữ nguyên URL Sheet1 làm đích và không suy diễn từ GSC."
                    )
                elif mapping["status"] in {"GSC_UNAVAILABLE", "GSC_URL_MAPPING_UNVERIFIED"}:
                    job["editorial_scope_note"] = "GSC không có dữ liệu đọc được; tiếp tục dùng URL và truy vấn nguyên trạng từ Sheet1."

                reader = WordPressPostWriteTest(wp_env_file)
                post_id = reader.resolve_post_id(target.url)
                post = reader.get_post_for_edit(post_id)
                raw = reader._raw_content(post)
                if not raw.strip() or str(post.get("link", "")).rstrip("/") != target.url.rstrip("/"):
                    raise WordPressPostWriteError("Post snapshot thiếu nội dung hoặc permalink đã thay đổi")
                (directory / "CURRENT_ARTICLE_SNAPSHOT.html").write_text(raw, encoding="utf-8")
                _write_json(directory / "source.json", {
                    "url": target.url, "post_id": post_id, "modified_gmt": post.get("modified_gmt"),
                    "title": post.get("title"), "excerpt": post.get("excerpt"),
                    "content_sha256": hashlib.sha256(raw.encode()).hexdigest(),
                })
                try:
                    rank_math_readback = WordPressRankMathProvider.from_env_file(wp_env_file).resolve(target.url)
                    rank_math_status = rank_math_readback.status
                    rank_math_value = rank_math_readback.focus_keyword
                    rank_math_source = rank_math_readback.source
                    rank_math_message = rank_math_readback.message
                except (WordPressConnectionError, OSError, ValueError) as exc:
                    rank_math_status = "CONNECTION_ERROR"
                    rank_math_value = None
                    rank_math_source = "WORDPRESS_RANK_MATH_BRIDGE"
                    rank_math_message = str(exc)
                rank_math_payload = {
                    "status": rank_math_status,
                    "value": rank_math_value,
                    "source": rank_math_source,
                    "read_only": True,
                    "message": rank_math_message,
                }
                _write_json(directory / "SOURCE_AND_RANK_MATH_READBACK.json", {
                    "url": target.url,
                    "post_id": post_id,
                    "sheet1_queries": payload["queries"],
                    "rank_math_focus_keyword": rank_math_payload,
                    "target_query_source": "Sheet1_Input",
                })
                job["rank_math_focus_keyword_status"] = rank_math_status
                job["rank_math_focus_keyword"] = rank_math_value
                try:
                    history = collect_target_gsc_history(
                        target=target, token_json=gsc_token_json, property_url=gsc_property, as_of=as_of.isoformat(),
                    )
                except SearchConsoleError as exc:
                    history = {
                        "status": "GSC_HISTORY_UNAVAILABLE", "target_url": target.url,
                        "source": "GOOGLE_SEARCH_CONSOLE_SEARCH_ANALYTICS_API",
                        "provenance": "LIVE", "error": str(exc), "no_cms_write": True,
                    }
                _write_json(directory / "gsc-history.json", history)
                job.update(status="READY_FOR_EDITORIAL_RESEARCH", queue_status="READY_FOR_RESEARCH")
            except (SearchConsoleError, WordPressPostWriteError, OSError, ValueError) as exc:
                job["error"] = str(exc)
            manifest["jobs"].append(job)
        manifest["status"] = "DAILY_PREPARED" if jobs else "NO_TARGETS_DUE"
    _write_json(output / "daily-manifest.json", manifest)
    return manifest


def record_daily(manifest_path, *, results_path=None) -> dict:
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if manifest["status"] == "BLOCKED_WORKBOOK_LOCKED":
        return {"status": manifest["status"], "updated_urls": []}
    jobs = {job["url"]: job for job in manifest["jobs"]}
    if jobs:
        current = load_agent2_keyword_map(manifest["source_workbook"])
        current_identities = {
            _queue_identity(url=target.url, payload={"queries": target.keywords, "optimization_schedules": target.optimization_schedules})
            for target in current.targets
        }
        if current.issues or any(_queue_identity(url=url, payload=job) not in current_identities for url, job in jobs.items()):
            raise ValueError("Sheet1 đã thay đổi từ lúc chuẩn bị. Chạy lại preflight trước khi ghi Sheet2.")
    if results_path is not None:
        for result in json.loads(Path(results_path).read_text(encoding="utf-8")):
            job = jobs.get(result["url"])
            if job is None or job["status"] != "READY_FOR_EDITORIAL_RESEARCH":
                raise ValueError("Kết quả biên tập phải trỏ tới URL đã qua preflight trong manifest")
            provenance = str(result.get("provenance") or "UNKNOWN").upper()
            if provenance in {"FIXTURE", "SYNTHETIC"}:
                result["status"] = "DRY_RUN_COMPLETE"
                result["error"] = result.get("error") or "Fixture result chỉ để thử flow; không đại diện cho tối ưu live."
                job["queue_status"] = "COMPLETED"
            elif provenance != "LIVE":
                result["status"] = "BLOCKED"
                result["error"] = "Daily editorial result thiếu provenance LIVE; không được coi là candidate thật."
                job["queue_status"] = "BLOCKED"
            elif result["status"] == "LIVE_REVIEW_READY":
                try:
                    directory = Path(job["artifact_dir"])
                    for name in ("SERP_TOP5_ANALYSIS.md", "AI_OVERVIEW_ANALYSIS.md", "SEO_METADATA_REVIEW.json",
                                 "CONTENT_GAP_MATRIX.md", "OPTIMIZATION_PLAN.md",
                                 "REVISED_ARTICLE.html", "CONTENT_DIFF.md", "CLAIMS_AND_SOURCES.md", "QA_REPORT.md",
                                 "NUMERIC_EVIDENCE.json", "SOURCE_AND_RANK_MATH_READBACK.json", "OPTIMIZATION_COVERAGE.json"):
                        artifact = directory / name
                        if not artifact.is_file() or not artifact.stat().st_size:
                            raise ValueError(f"Thiếu artifact: {name}")
                    if result.get("audit_verdict") != "PASS":
                        raise ValueError("QA độc lập chưa PASS")
                    _validate_optimization_coverage(directory, job, result)
                    for field in ("title_des_note", "internal_links_note", "content_note", "gsc_queries_note", "gsc_queries_added_note"):
                        if not str(result.get(field) or "").strip():
                            raise ValueError(f"Thiếu mô tả kết quả cho Sheet2: {field}")
                except (OSError, ValueError) as exc:
                    result["status"] = "NEEDS_REVIEW"
                    result["audit_verdict"] = "NEEDS_REVIEW"
                    result["error"] = f"Daily gate chưa đạt: {exc}"
                    job["queue_status"] = "BLOCKED"
                else:
                    job["queue_status"] = "COMPLETED"
            elif result["status"] in {"BLOCKED", "NEEDS_REVIEW"} and result.get("error"):
                job["queue_status"] = "BLOCKED"
            else:
                result["status"] = "NEEDS_REVIEW"
                result["error"] = result.get("error") or "Trạng thái biên tập không được công nhận; yêu cầu review."
                job["queue_status"] = "BLOCKED"
            for field in ("status", "error", "audit_verdict", "candidate_changes", "candidate_sha256", "title_des_note",
                          "internal_links_note", "content_note", "gsc_queries_note", "gsc_queries_added_note", "changed_sections",
                          "provenance", "rank_math_focus_keyword_status", "rank_math_focus_keyword"):
                if field in result:
                    job[field] = result[field]
    if not jobs:
        return {"status": "NO_TARGETS_DUE", "updated_urls": []}
    return mark_agent2_tracker_after_batch(
        manifest["source_workbook"], results=list(jobs.values()), run_date=date.fromisoformat(manifest["as_of"]),
    )
