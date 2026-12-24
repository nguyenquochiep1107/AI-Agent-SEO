"""Command-line interface for fixture validation and Phase 1 research."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

from .agent1_bridge import Agent1ImportError, write_agent1_rule_pack
from .agent2_brief import (
    Agent2BriefError,
    brief_selection_payload,
    load_agent2_keyword_map,
    scheduled_agent2_targets,
    select_agent2_target,
    target_schedule_status,
)
from .config import ConfigError, load_settings
from .dashboard import build_batch_dashboard
from .excel import create_agent2_brief_template, create_sample_workbook
from .agent2_tracking import build_agent2_tracking_workbook, mark_agent2_tracker_after_write
from .agent2_daily import prepare_daily, record_daily
from .batch import BatchPreflightError, build_batch_preflight, run_batch_fixture, run_batch_live
from .knowledge import DEFAULT_KNOWLEDGE_DIR, load_rule_pack
from .monitoring import MonitoringError, MonitoringScheduleStore, run_monitoring_fixture
from .rank_math import RankMathExportProvider, UnconfiguredRankMathProvider, resolve_target_focus_keyword
from .serp_preflight import run_serp_preflight
from .phase2_pilot import build_pilot_artifacts
from .phase2_audit_pilot import build_audit_pilot_artifacts
from .wordpress_rank_math import WordPressRankMathProvider
from .wordpress_post_writer import WordPressPostWriteError, WordPressPostWriteTest
from .workflow import WorkflowOrchestrator
from .gsc import authorize_and_check_property, collect_target_gsc_history, has_sheet1_query_page_evidence, verify_target_query_urls

AGENT2_CANONICAL_WORKBOOK = "Bảng từ khóa cần tối ưu/bảng từ khóa cần tối ưu.xlsx"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="seo-agent", description="Evidence-first SEO research agent (fixture/dry-run mặc định)")
    subparsers = parser.add_subparsers(dest="command")

    fixture = subparsers.add_parser("fixture", help="Tạo dữ liệu fixture không network")
    fixture_sub = fixture.add_subparsers(dest="fixture_command", required=True)
    fixture_create = fixture_sub.add_parser("create", help="Tạo sample .xlsx từ CSV example")
    fixture_create.add_argument("--source", default="examples/input.example.csv")
    fixture_create.add_argument("--out", default="examples/sample.xlsx")
    fixture_template = fixture_sub.add_parser("create-agent2-template", help="Tạo workbook brief trống cho Agent 2")
    fixture_template.add_argument("--out", default="examples/agent2_brief_template.xlsx")

    import_agent1 = subparsers.add_parser(
        "import-agent1-rules",
        help="Nhập rule/brand/claim contract từ Agent 1 vào kho quy tắc canonical; không đọc credential",
    )
    import_agent1.add_argument("--agent1-dir", required=True, help="Thư mục Agent 1 làm nguồn chính thức")
    import_agent1.add_argument("--out-dir", default=DEFAULT_KNOWLEDGE_DIR, help="Thư mục Rule & Knowledge Pack")
    import_agent1.add_argument("--replace", action="store_true", help="Thay thế pack hiện hữu sau khi đã review")

    agent2_select = subparsers.add_parser(
        "agent2-select",
        help="Đọc workbook keyword Agent 2, gom URL và tạo preflight chọn bài",
    )
    agent2_select.add_argument("--input", required=True, help="Workbook keyword Agent 2 của người dùng")
    agent2_select.add_argument("--url", default=None, help="Chọn một URL hiện có trong workbook")
    agent2_select.add_argument("--sheet", default=None)
    agent2_select.add_argument("--out", default="runtime/agent2-selection")
    agent2_select.add_argument("--knowledge-dir", default=DEFAULT_KNOWLEDGE_DIR)
    agent2_select.add_argument("--rank-math-map", default=None, help="JSON export URL → Focus Keyword; không suy diễn nếu thiếu")
    agent2_select.add_argument(
        "--wp-env-file",
        default=None,
        help="File credential riêng của Agent 2; chỉ dùng GET-only bridge để đọc Focus Keyword",
    )
    agent2_select.add_argument("--as-of", default=None, help="Ngày kiểm tra lịch YYYY-MM-DD; mặc định ngày chạy")
    agent2_select.add_argument("--due-only", action="store_true", help="Dừng nếu URL chưa đến lịch tối ưu")
    agent2_select.add_argument("--gsc-token-json", default=None, help="OAuth token chỉ đọc trong .secrets/gsc/token.json")
    agent2_select.add_argument("--gsc-property", default=None, help="Property GSC đã cấp quyền, ví dụ https://fuwa.com.vn/")
    agent2_select.add_argument("--gsc-start-date", default=None, help="Ngày bắt đầu dữ liệu GSC YYYY-MM-DD")
    agent2_select.add_argument("--gsc-end-date", default=None, help="Ngày kết thúc dữ liệu GSC YYYY-MM-DD")

    agent2_gsc_auth = subparsers.add_parser(
        "agent2-gsc-auth",
        help="Đăng nhập OAuth Search Console chỉ đọc và xác minh quyền property",
    )
    agent2_gsc_auth.add_argument("--client-json", required=True, help="OAuth Desktop client JSON đã tải từ Google Cloud")
    agent2_gsc_auth.add_argument("--token-json", default=".secrets/gsc/token.json", help="Token OAuth sẽ lưu cục bộ; mặc định nằm trong .secrets/gsc/")
    agent2_gsc_auth.add_argument("--property", default="https://fuwa.com.vn/", help="GSC URL-prefix hoặc sc-domain property")

    agent2_gsc_history = subparsers.add_parser(
        "agent2-gsc-history",
        help="Đọc performance windows GSC 7/14/28/56/90 ngày cho query–URL trong Sheet1",
    )
    agent2_gsc_history.add_argument("--input", required=True, help="Workbook keyword Agent 2")
    agent2_gsc_history.add_argument("--url", required=True, help="URL đã có trong Sheet1")
    agent2_gsc_history.add_argument("--token-json", default=".secrets/gsc/token.json")
    agent2_gsc_history.add_argument("--property", default="https://fuwa.com.vn/")
    agent2_gsc_history.add_argument("--as-of", required=True, help="Ngày kết thúc cửa sổ YYYY-MM-DD")
    agent2_gsc_history.add_argument("--periods", default="7,14,28,56,90", help="Số ngày, phân tách bằng dấu phẩy")
    agent2_gsc_history.add_argument("--sheet", default=None)
    agent2_gsc_history.add_argument("--out", default="runtime/agent2-gsc-history")

    agent2_focus_select = subparsers.add_parser(
        "agent2-focus-select",
        help="Deprecated: workflow tối ưu hiện dùng các query được gán trong Sheet1, không chọn lại Focus Keyword",
    )
    agent2_focus_select.add_argument("--input", required=True, help="Workbook keyword Agent 2 của người dùng")
    agent2_focus_select.add_argument("--url", required=True, help="Một URL có trong workbook")
    agent2_focus_select.add_argument("--sheet", default=None)
    agent2_focus_select.add_argument("--rank-math-map", default=None, help="Legacy option; command này đã deprecated")
    agent2_focus_select.add_argument("--wp-env-file", default=None, help="Legacy option; command này đã deprecated")
    agent2_focus_select.add_argument("--score-map", default=None, help="Legacy option; command này đã deprecated và không chọn query")
    agent2_focus_select.add_argument("--tracker", default=None, help="Legacy option; command này không cập nhật workbook")
    agent2_focus_select.add_argument("--out", default="runtime/agent2-focus-selection")
    agent2_focus_select.add_argument("--as-of", default=None, help="Legacy option; command này đã deprecated")
    agent2_focus_select.add_argument("--due-only", action="store_true", help="Legacy option; command này đã deprecated")

    agent2_schedule = subparsers.add_parser(
        "agent2-schedule",
        help="Đọc lịch tối ưu trong workbook và chỉ trả các URL đến hạn",
    )
    agent2_schedule.add_argument("--input", required=True, help="Workbook keyword Agent 2 của người dùng")
    agent2_schedule.add_argument("--sheet", default=None)
    agent2_schedule.add_argument("--as-of", default=None, help="Ngày kiểm tra lịch YYYY-MM-DD; mặc định ngày chạy")
    agent2_schedule.add_argument("--include-unscheduled", action="store_true", help="Bao gồm URL chưa có lịch")
    agent2_schedule.add_argument("--out", default="runtime/agent2-schedule")

    daily = subparsers.add_parser("agent2-daily-prepare", help="Chuẩn bị bài đến hạn cho quy trình biên tập như pilot")
    daily.add_argument("--input", default=AGENT2_CANONICAL_WORKBOOK)
    daily.add_argument("--as-of", required=True)
    daily.add_argument("--out", required=True)
    daily.add_argument("--wp-env-file", default=".env.agent2")
    daily.add_argument("--gsc-token-json", default=".secrets/gsc/token.json")
    daily.add_argument("--gsc-property", default="https://fuwa.com.vn/")

    daily_record = subparsers.add_parser("agent2-daily-record", help="Ghi tiến độ live từ manifest vào Sheet2")
    daily_record.add_argument("--manifest", required=True)
    daily_record.add_argument("--results")

    serp_preflight = subparsers.add_parser(
        "agent2-serp-preflight",
        help="Kiểm tra config/credential/budget SERP live, không gọi network và không ghi CMS",
    )
    serp_preflight.add_argument("--config", required=True)
    serp_preflight.add_argument("--serp-env-file", default=".env.serp")
    serp_preflight.add_argument("--web-research-file", default=None)
    serp_preflight.add_argument("--out", default="runtime/agent2-serp-preflight")

    agent2_batch = subparsers.add_parser(
        "agent2-batch-preflight",
        help="Tạo queue bền vững cho toàn bộ URL đến hạn; chỉ dry-run, không ghi CMS",
    )
    agent2_batch.add_argument("--input", required=True, help="Workbook canonical của Agent 2")
    agent2_batch.add_argument("--as-of", default=None, help="Ngày kiểm tra lịch YYYY-MM-DD; mặc định ngày chạy")
    agent2_batch.add_argument("--include-unscheduled", action="store_true", help="Đưa URL chưa có lịch vào queue review")
    agent2_batch.add_argument("--out", default="runtime/agent2-batch-preflight")
    agent2_batch.add_argument("--db", default=None, help="SQLite queue; mặc định nằm trong thư mục --out")

    agent2_batch_run = subparsers.add_parser(
        "agent2-batch-run",
        help="Chạy queue qua research → candidate → audit; fixture mặc định, live read-only có cấu hình",
    )
    agent2_batch_run.add_argument("--input", required=True, help="Workbook canonical của Agent 2")
    agent2_batch_run.add_argument("--as-of", default=None, help="Ngày kiểm tra lịch YYYY-MM-DD; mặc định ngày chạy")
    agent2_batch_run.add_argument("--include-unscheduled", action="store_true", help="Đưa URL chưa có lịch vào queue review")
    agent2_batch_run.add_argument("--out", default="runtime/agent2-batch-run")
    agent2_batch_run.add_argument("--db", default=None, help="SQLite queue; mặc định nằm trong thư mục --out")
    agent2_batch_run.add_argument("--tracker", default=None, help="Workbook canonical để ghi trạng thái batch vào Sheet2_Theo_doi; không sửa Sheet1_Input")
    agent2_batch_run.add_argument("--knowledge-dir", default=DEFAULT_KNOWLEDGE_DIR)
    agent2_batch_run.add_argument("--mode", choices=("fixture", "live"), default="fixture", help="fixture/dry-run mặc định; live dùng WordPress/GSC/SERP đã cấu hình")
    agent2_batch_run.add_argument("--config", default=None, help="Config LIVE có provenance_mode=LIVE; bắt buộc khi --mode live")
    agent2_batch_run.add_argument("--wp-env-file", default=".env.agent2", help="Credential Agent 2 cho live WordPress")
    agent2_batch_run.add_argument("--gsc-token-json", default=".secrets/gsc/token.json", help="OAuth token GSC readonly cho live mode")
    agent2_batch_run.add_argument("--gsc-property", default="https://fuwa.com.vn/", help="Property GSC đã xác minh")
    agent2_batch_run.add_argument("--serp-env-file", default=None, help="Env provider SERP; không ghi secret vào workbook/log")
    agent2_batch_run.add_argument("--web-research-file", default=None, help="Artifact CODEX_WEB do automation tạo; không gọi paid SERP provider")
    agent2_batch_run.add_argument("--content-drafts-file", default=None, help="Artifact AGENT_WRITTEN: section do agent viết theo quy tắc Agent 1. Live auto-publish thiếu draft cho URL thì BLOCKED, không chèn đoạn mẫu")
    agent2_batch_run.add_argument("--gsc-lookback-days", type=int, default=90, help="Số ngày mapping query/page GSC live cần đọc")
    agent2_batch_run.add_argument(
        "--reoptimize-url", action="append", default=None,
        help="DECISIONS 68: chạy lại đúng URL Sheet1 này (lặp lại cho nhiều URL) dù đã hoàn tất; mọi gate giữ nguyên; không dùng với --tracker",
    )
    agent2_batch_run.add_argument(
        "--max-items",
        type=int,
        default=None,
        help="Giới hạn queue item; mặc định xử lý toàn bộ URL đến hạn và quá hạn",
    )
    agent2_batch_run.add_argument("--max-attempts", type=int, default=2, help="Số lần thử tối đa cho một queue item")
    agent2_batch_run.add_argument("--auto-publish", action="store_true", help="Tự publish sau audit PASS; cần config live write và giữ technical gates")

    agent2_dashboard = subparsers.add_parser(
        "agent2-dashboard",
        help="Tạo dashboard JSON/Markdown/HTML offline từ batch-run artifact; không network/CMS",
    )
    agent2_dashboard.add_argument("--input", required=True, help="Thư mục chứa batch-run.json")
    agent2_dashboard.add_argument("--out", default="runtime/agent2-dashboard")

    agent2_monitor = subparsers.add_parser(
        "agent2-monitor-fixture",
        help="Chạy monitoring Phase 5 từ snapshot fixture; scheduler durable, không CMS write",
    )
    agent2_monitor.add_argument("--snapshot", required=True, help="JSON snapshot có provenance FIXTURE")
    agent2_monitor.add_argument("--site-id", required=True)
    agent2_monitor.add_argument("--site-url", required=True)
    agent2_monitor.add_argument("--as-of", required=True, help="Ngày chạy YYYY-MM-DD")
    agent2_monitor.add_argument("--optimized-at", default=None, help="Ngày tối ưu YYYY-MM-DD; mặc định đọc từ snapshot")
    agent2_monitor.add_argument("--out", default="runtime/agent2-monitoring")
    agent2_monitor.add_argument("--db", default=None, help="SQLite monitoring queue; mặc định nằm trong --out")
    agent2_monitor.add_argument("--max-items", type=int, default=20)

    agent2_monitor_control = subparsers.add_parser(
        "agent2-monitor-control",
        help="Bật/tắt kill switch cho một site monitoring; không đụng CMS",
    )
    agent2_monitor_control.add_argument("--site-id", required=True)
    agent2_monitor_control.add_argument("--site-url", required=True)
    agent2_monitor_control.add_argument("--db", default="runtime/agent2-monitoring/monitoring.sqlite3")
    control_switch = agent2_monitor_control.add_mutually_exclusive_group(required=True)
    control_switch.add_argument("--kill-switch-on", action="store_true")
    control_switch.add_argument("--kill-switch-off", action="store_true")
    control_switch.add_argument("--auto-low-risk-on", action="store_true")
    control_switch.add_argument("--auto-low-risk-off", action="store_true")

    agent2_normalize = subparsers.add_parser(
        "agent2-normalize-workbook",
        help="Chuẩn hóa Sheet1 và tạo Sheet2 theo dõi tối ưu; không ghi CMS",
    )
    agent2_normalize.add_argument("--input", required=True, help="Workbook keyword Agent 2, Sheet1 là nguồn nhập tháng")
    agent2_normalize.add_argument("--out", default=AGENT2_CANONICAL_WORKBOOK, help="Đường dẫn workbook canonical; mặc định cập nhật in-place file theo dõi duy nhất")
    agent2_normalize.add_argument("--template", default=None, help="Workbook chỉ tham khảo bố cục; dữ liệu của template không được nhập vào Sheet2")
    agent2_normalize.add_argument("--sheet", default=None, help="Sheet input; mặc định sheet đầu tiên")
    agent2_normalize.add_argument("--as-of", default=None, help="Ngày kiểm tra lịch YYYY-MM-DD; mặc định ngày chạy")
    agent2_normalize.add_argument("--rank-math-map", default=None, help="JSON URL → Focus Keyword đã đọc read-only từ Rank Math")
    agent2_normalize.add_argument("--wp-env-file", default=None, help="Env riêng Agent 2; chỉ GET-only để đọc Focus Keyword từ WordPress/Rank Math")
    agent2_normalize.add_argument("--reset-tracking", action="store_true", help="Xóa toàn bộ trạng thái tối ưu cũ trong Sheet2; giữ lại cấu trúc và dữ liệu nguồn Sheet1")

    agent2_write_test = subparsers.add_parser(
        "agent2-write-test",
        help="Ghi một HTML marker vô hình vào đúng một Post để kiểm tra quyền sửa; luôn backup trước",
    )
    agent2_write_test.add_argument("--url", required=True)
    agent2_write_test.add_argument("--wp-env-file", default=".env.agent2")
    agent2_write_test.add_argument("--out", default="runtime/agent2-write-test")
    agent2_write_test.add_argument("--confirm-write-test", action="store_true", help="Xác nhận một POST content-only")

    agent2_write_content = subparsers.add_parser(
        "agent2-write-content",
        help="Ghi candidate HTML đã QA vào đúng một Post, chỉ sửa content và GET xác minh",
    )
    agent2_write_content.add_argument("--url", required=True)
    agent2_write_content.add_argument("--candidate", required=True, help="File HTML candidate đã QA")
    agent2_write_content.add_argument("--approval", required=True, help="Approval JSON gắn với đúng URL, candidate hash và original hash")
    agent2_write_content.add_argument("--audit", required=True, help="Independent audit JSON có status PASS cho đúng candidate")
    agent2_write_content.add_argument("--wp-env-file", default=".env.agent2")
    agent2_write_content.add_argument("--out", default="runtime/agent2-content-write")
    agent2_write_content.add_argument("--expected-before-sha256", required=True, help="Hash content hiện tại đã xác minh ngay trước khi ghi")
    agent2_write_content.add_argument("--confirm-content-write", action="store_true", help="Xác nhận ghi nội dung thật")
    agent2_write_content.add_argument("--tracker", default=AGENT2_CANONICAL_WORKBOOK, help="Workbook canonical để tự cập nhật Sheet2 sau CONTENT_WRITE_VERIFIED")
    agent2_write_content.add_argument("--changed-fields", default="content", help="Các trường thực sự đã sửa; content-only route nhận content,internal_links,gsc_queries,gsc_queries_added. Title/Des cần metadata transaction riêng.")

    agent2_repair_metadata = subparsers.add_parser(
        "agent2-repair-metadata",
        help="Sửa riêng Rank Math SEO Title + Meta Description của bài đã tối ưu theo quy tắc 2026-12-14; dry-run mặc định",
    )
    agent2_repair_metadata.add_argument("--input", default=AGENT2_CANONICAL_WORKBOOK, help="Workbook canonical (Sheet1 scope)")
    agent2_repair_metadata.add_argument("--url", action="append", required=True, help="URL Sheet1; lặp lại cho nhiều URL")
    agent2_repair_metadata.add_argument("--metadata-file", help="JSON AGENT_WRITTEN: targets[url].seo_title/meta_description")
    agent2_repair_metadata.add_argument("--wp-env-file", default=".env.agent2")
    agent2_repair_metadata.add_argument("--out", default="runtime/agent2-metadata-repair")
    agent2_repair_metadata.add_argument("--confirm-metadata-write", action="store_true", help="Xác nhận ghi Title/Meta thật")

    agent2_rollback = subparsers.add_parser(
        "agent2-rollback",
        help="Khôi phục content từ backup write test đã tạo",
    )
    agent2_rollback.add_argument("--backup", required=True)
    agent2_rollback.add_argument("--wp-env-file", default=".env.agent2")
    agent2_rollback.add_argument("--out", default="runtime/agent2-write-test-rollback")
    agent2_rollback.add_argument("--expected-current-sha256", required=True, help="Hash content hiện tại để chặn rollback đè chỉnh sửa mới")
    agent2_rollback.add_argument("--confirm-rollback", action="store_true", help="Xác nhận POST khôi phục content")

    agent2_pilot = subparsers.add_parser(
        "agent2-build-pilot",
        help="Dựng candidate thật, SERP/AIO/gap/diff/QA artifacts cho pilot đã backup",
    )
    agent2_pilot.add_argument("--source-backup", required=True, help="before.json từ snapshot WordPress context=edit")
    agent2_pilot.add_argument("--out", default="runtime/phase2-pilot-dau-mo")
    agent2_pilot.add_argument("--url", default="https://fuwa.com.vn/nuoc-tay-rua-dau-mo-nha-bep/")

    agent2_audit_pilot = subparsers.add_parser(
        "agent2-build-audit-pilot",
        help="Tạo candidate minimal-diff có numeric evidence để owner audit; không ghi CMS",
    )
    agent2_audit_pilot.add_argument("--source-backup", required=True)
    agent2_audit_pilot.add_argument("--out", default="runtime/phase2-audit-pilot-dau-mo")
    agent2_audit_pilot.add_argument("--url", default="https://fuwa.com.vn/nuoc-tay-rua-dau-mo-nha-bep/")

    for name, help_text in (("validate", "Validate input workbook read-only"), ("research", "Run Phase 1 research"), ("optimize", "Run Phase 1 + Phase 2 candidate/audit dry-run")):
        command = subparsers.add_parser(name, help=help_text)
        command.add_argument("--input", required=True, help="Path tới .xlsx hoặc .csv")
        command.add_argument("--out", default="runtime/run", help="Artifact directory")
        command.add_argument("--config", default=None, help="YAML/JSON config; mặc định fixture")
        command.add_argument("--sheet", default=None)
        command.add_argument("--base-url", default=None, help="Base URL cho relative URL")
        command.add_argument("--knowledge-dir", default=DEFAULT_KNOWLEDGE_DIR, help="Rule & Knowledge Pack directory")
        command.add_argument("--fixture", action="store_true", help="Explicit fixture provider; không gọi network")
    return parser


def _parse_as_of(value: str | None) -> date:
    if not value:
        return date.today()
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ConfigError("--as-of phải có định dạng YYYY-MM-DD") from exc


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    try:
        if args.command == "fixture":
            if args.fixture_command == "create":
                output = create_sample_workbook(args.source, args.out)
                print(json.dumps({"created": str(output), "provenance": "FIXTURE"}, ensure_ascii=False))
                return 0
            if args.fixture_command == "create-agent2-template":
                output = create_agent2_brief_template(args.out)
                print(json.dumps({"created": str(output), "provenance": "TEMPLATE"}, ensure_ascii=False))
                return 0
        if args.command == "import-agent1-rules":
            result = write_agent1_rule_pack(args.agent1_dir, args.out_dir, replace=args.replace)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "agent2-gsc-auth":
            result = authorize_and_check_property(
                client_json=args.client_json,
                token_json=args.token_json,
                property_url=args.property,
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "agent2-gsc-history":
            report = load_agent2_keyword_map(args.input, sheet=args.sheet)
            target = select_agent2_target(report, args.url)
            try:
                periods = tuple(int(value.strip()) for value in args.periods.split(",") if value.strip())
            except ValueError as exc:
                raise ConfigError("--periods phải là các số nguyên, ví dụ 7,14,28,56,90") from exc
            payload = collect_target_gsc_history(
                target=target,
                token_json=args.token_json,
                property_url=args.property,
                as_of=args.as_of,
                periods=periods,
            )
            output = Path(args.out)
            output.mkdir(parents=True, exist_ok=True)
            (output / "history.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0 if payload["status"] == "GSC_HISTORY_READY" else 2
        if args.command == "agent2-select":
            report = load_agent2_keyword_map(args.input, sheet=args.sheet)
            rules = load_rule_pack(args.knowledge_dir)
            requested_gsc = [
                args.gsc_token_json,
                args.gsc_property,
                args.gsc_start_date,
                args.gsc_end_date,
            ]
            if any(requested_gsc) and not args.url:
                raise ConfigError("Cần truyền --url khi yêu cầu xác minh GSC cho một bài viết")
            if args.url:
                if any(requested_gsc) and not all(requested_gsc):
                    raise ConfigError(
                        "Khi xác minh GSC, cần truyền đủ --gsc-token-json, --gsc-property, --gsc-start-date và --gsc-end-date"
                    )
                target = select_agent2_target(report, args.url)
                if args.rank_math_map and args.wp_env_file:
                    raise ConfigError("Chỉ chọn một trong --rank-math-map hoặc --wp-env-file")
                if args.rank_math_map:
                    provider = RankMathExportProvider(args.rank_math_map)
                elif args.wp_env_file:
                    provider = WordPressRankMathProvider.from_env_file(args.wp_env_file)
                else:
                    provider = UnconfiguredRankMathProvider()
                resolution = resolve_target_focus_keyword(target, provider)
                payload = brief_selection_payload(
                    report,
                    target,
                    rule_pack_status=rules.status,
                    rule_pack_dir=str(Path(args.knowledge_dir)),
                )
                if all(requested_gsc):
                    gsc_result = verify_target_query_urls(
                        target=target,
                        token_json=args.gsc_token_json,
                        property_url=args.gsc_property,
                        start_date=args.gsc_start_date,
                        end_date=args.gsc_end_date,
                    )
                    payload["gsc_url_mapping_status"] = gsc_result["status"]
                    payload["gsc_verification"] = gsc_result
                    payload["gsc_status_reason"] = None if gsc_result["status"] == "GSC_URL_MAPPING_VERIFIED" else gsc_result["status"]
                    payload["status"] = gsc_result["status"]
                    payload["sheet1_query_page_evidence"] = has_sheet1_query_page_evidence(gsc_result, target.url, target.keywords)
                payload["rank_math_resolution"] = {
                    "url": resolution.url,
                    "status": resolution.status,
                    "focus_keyword": resolution.focus_keyword,
                    "source": resolution.source,
                    "message": resolution.message,
                }
                as_of = _parse_as_of(args.as_of)
                schedule_status = target_schedule_status(target, as_of=as_of)
                payload["schedule"] = {
                    "as_of": as_of.isoformat(),
                    "status": schedule_status,
                    "values": target.optimization_schedules,
                    "due_only": args.due_only,
                }
                if args.due_only and schedule_status != "DUE":
                    payload["status"] = "SCHEDULE_NOT_DUE"
            else:
                payload = {
                    "status": "TARGETS_READY",
                    "workflow": ["READ_AGENT2_KEYWORD_WORKBOOK", "GROUP_ROWS_BY_URL", "SELECT_EXISTING_ARTICLE"],
                    "url_scope": "https://fuwa.com.vn/",
                    "url_scope_rule": "Chỉ URL thuộc fuwa.com.vn có trong Sheet1; taxonomy WordPress giữ nguyên.",
                    "source_workbook": report.source_path,
                    "source_sha256": report.source_sha256,
                    "keyword_row_count": len(report.keyword_rows),
                    "target_count": len(report.targets),
                    "targets": [target.as_dict() for target in report.targets],
                    "rule_pack": {"status": rules.status, "directory": str(Path(args.knowledge_dir))},
                    "issues": report.issues,
                    "no_keyword_inference": True,
                    "no_cms_write": True,
                }
            output = Path(args.out)
            output.mkdir(parents=True, exist_ok=True)
            (output / "selection.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            if args.url and args.due_only and payload.get("status") == "SCHEDULE_NOT_DUE":
                return 2
            if args.url and not payload.get("sheet1_query_page_evidence"):
                return 2
            return 0 if not report.issues else 2
        if args.command == "agent2-focus-select":
            report = load_agent2_keyword_map(args.input, sheet=args.sheet)
            target = select_agent2_target(report, args.url)
            payload: dict[str, object] = {
                "status": "DEPRECATED_USE_SHEET1_TARGETS",
                "url": target.url,
                "target_queries": target.keywords,
                "message": "Không chọn Focus Keyword theo Volume hoặc Rank Math. Tối ưu các query đã gán cho URL trong Sheet1 sau khi xác minh query–page bằng GSC.",
                "gsc_url_mapping_status": "NOT_CONFIGURED",
                "no_cms_write": True,
            }
            output = Path(args.out)
            output.mkdir(parents=True, exist_ok=True)
            (output / "focus-selection.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 2
        if args.command == "agent2-daily-prepare":
            payload = prepare_daily(
                args.input, out_dir=args.out, as_of=_parse_as_of(args.as_of),
                wp_env_file=args.wp_env_file, gsc_token_json=args.gsc_token_json, gsc_property=args.gsc_property,
            )
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 2 if payload["status"] == "BLOCKED_WORKBOOK_LOCKED" else 0
        if args.command == "agent2-daily-record":
            payload = record_daily(args.manifest, results_path=args.results)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0 if payload["status"] in {"TRACKER_UPDATED", "NO_TARGETS_DUE"} else 2
        if args.command == "agent2-serp-preflight":
            payload = run_serp_preflight(
                args.config,
                serp_credentials_file=args.serp_env_file,
                web_research_file=args.web_research_file,
                out_dir=args.out,
            )
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0 if payload["status"] == "SERP_PROVIDER_READY" else 2
        if args.command == "agent2-schedule":
            report = load_agent2_keyword_map(args.input, sheet=args.sheet)
            as_of = _parse_as_of(args.as_of)
            due_targets = scheduled_agent2_targets(
                report,
                as_of=as_of,
                include_unscheduled=args.include_unscheduled,
            )
            payload = {
                "status": "SCHEDULE_COLUMN_MISSING" if not report.schedule_column_present else ("NO_TARGETS_DUE" if not due_targets else "SCHEDULE_READY"),
                "as_of": as_of.isoformat(),
                "source_workbook": report.source_path,
                "source_sha256": report.source_sha256,
                "schedule_column_present": report.schedule_column_present,
                "schedule_column": "Lịch tối ưu",
                "include_unscheduled": args.include_unscheduled,
                "target_count": len(report.targets),
                "due_count": len(due_targets),
                "due_targets": [
                    {**target.as_dict(), "schedule_status": target_schedule_status(target, as_of=as_of)}
                    for target in due_targets
                ],
                "issues": report.issues,
                "no_cms_write": True,
                "next_action": "Thêm cột 'Lịch tối ưu' với YYYY-MM-DD hoặc YYYY-MM rồi chạy lại." if not report.schedule_column_present else None,
            }
            output = Path(args.out)
            output.mkdir(parents=True, exist_ok=True)
            (output / "schedule.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 2 if report.issues or not report.schedule_column_present else 0
        if args.command == "agent2-batch-preflight":
            as_of = _parse_as_of(args.as_of)
            output = Path(args.out)
            db_path = Path(args.db) if args.db else output / "batch.sqlite3"
            payload = build_batch_preflight(
                args.input,
                out_dir=output,
                db_path=db_path,
                as_of=as_of,
                include_unscheduled=args.include_unscheduled,
            )
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0
        if args.command == "agent2-batch-run":
            as_of = _parse_as_of(args.as_of)
            output = Path(args.out)
            db_path = Path(args.db) if args.db else output / "batch.sqlite3"
            if args.mode == "live":
                if not args.config:
                    raise ConfigError("--mode live bắt buộc có --config với provenance_mode=LIVE")
                payload = run_batch_live(
                    args.input,
                    out_dir=output,
                    db_path=db_path,
                    tracker_path=args.tracker,
                    as_of=as_of,
                    config_path=args.config,
                    wp_env_file=args.wp_env_file,
                    gsc_token_json=args.gsc_token_json,
                    gsc_property=args.gsc_property,
                    serp_credentials_file=args.serp_env_file,
                    web_research_file=args.web_research_file,
                    content_drafts_file=args.content_drafts_file,
                    gsc_lookback_days=args.gsc_lookback_days,
                    knowledge_dir=args.knowledge_dir,
                    include_unscheduled=args.include_unscheduled,
                    max_items=args.max_items,
                    max_attempts=args.max_attempts,
                    auto_publish=True if args.auto_publish else None,
                    reoptimize_urls=args.reoptimize_url,
                )
            else:
                payload = run_batch_fixture(
                    args.input,
                    out_dir=output,
                    db_path=db_path,
                    tracker_path=args.tracker,
                    as_of=as_of,
                    knowledge_dir=args.knowledge_dir,
                    include_unscheduled=args.include_unscheduled,
                    max_items=args.max_items,
                    max_attempts=args.max_attempts,
                )
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0 if payload["failed_count"] == 0 and payload["retryable_count"] == 0 and (args.mode == "fixture" or payload["blocked_count"] == 0) else 2
        if args.command == "agent2-dashboard":
            payload = build_batch_dashboard(args.input, out_dir=args.out)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0
        if args.command == "agent2-monitor-fixture":
            output = Path(args.out)
            db_path = Path(args.db) if args.db else output / "monitoring.sqlite3"
            payload = run_monitoring_fixture(
                args.snapshot,
                site_id=args.site_id,
                site_url=args.site_url,
                as_of=args.as_of,
                out_dir=output,
                db_path=db_path,
                optimized_at=args.optimized_at,
                max_items=args.max_items,
            )
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0 if payload["blocked_count"] == 0 else 2
        if args.command == "agent2-monitor-control":
            store = MonitoringScheduleStore(args.db)
            store.register_site(site_id=args.site_id, site_url=args.site_url)
            if args.auto_low_risk_on or args.auto_low_risk_off:
                payload = store.set_auto_low_risk(args.site_id, args.auto_low_risk_on)
                control = "auto_low_risk_enabled"
            else:
                payload = store.set_kill_switch(args.site_id, args.kill_switch_on)
                control = "kill_switch"
            result = {"status": "MONITORING_CONTROL_UPDATED", "control": control, "site": payload, "no_cms_write": True, "auto_publish": False}
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "agent2-normalize-workbook":
            result = build_agent2_tracking_workbook(
                args.input,
                args.out,
                template_path=args.template,
                sheet=args.sheet,
                as_of=_parse_as_of(args.as_of),
                rank_math_map_path=args.rank_math_map,
                wp_env_file=args.wp_env_file,
                reset_tracking=args.reset_tracking,
            )
            output = Path(args.out)
            output.parent.mkdir(parents=True, exist_ok=True)
            (output.with_suffix(output.suffix + ".json")).write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "agent2-write-test":
            result = WordPressPostWriteTest(args.wp_env_file).run(
                url=args.url,
                output_dir=args.out,
                confirmation=args.confirm_write_test,
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "agent2-write-content":
            assignment = load_agent2_keyword_map(AGENT2_CANONICAL_WORKBOOK, sheet="Sheet1_Input")
            if assignment.issues:
                raise ConfigError("Sheet1 có lỗi dữ liệu; dừng trước khi ghi WordPress")
            assigned_target = select_agent2_target(assignment, args.url)
            result = WordPressPostWriteTest(args.wp_env_file).write_content(
                url=assigned_target.url,
                candidate_path=args.candidate,
                approval_path=args.approval,
                audit_path=args.audit,
                output_dir=args.out,
                confirmation=args.confirm_content_write,
                expected_before_sha256=args.expected_before_sha256,
            )
            if args.tracker and result.get("status") == "CONTENT_WRITE_VERIFIED":
                try:
                    result["tracker_update"] = mark_agent2_tracker_after_write(
                        args.tracker,
                        url=assigned_target.url,
                        write_result=result,
                        candidate_path=args.candidate,
                        changed_fields=set(args.changed_fields.split(",")),
                    )
                except (OSError, ValueError) as exc:
                    result["tracker_update"] = {"status": "TRACKER_UPDATE_FAILED", "message": str(exc)}
                    print(json.dumps(result, ensure_ascii=False, indent=2))
                    return 2
            else:
                result["tracker_update"] = {
                    "status": "NOT_RUN",
                    "reason": "Chỉ cập nhật sau CONTENT_WRITE_VERIFIED và khi có --tracker.",
                }
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "agent2-repair-metadata":
            from .metadata_repair import repair_metadata

            result = repair_metadata(
                workbook=args.input,
                urls=args.url,
                wp_env_file=args.wp_env_file,
                out_dir=args.out,
                metadata_file=args.metadata_file,
                confirm=args.confirm_metadata_write,
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if all(not str(item.get("status", "")).startswith("BLOCKED") for item in result["results"]) else 2
        if args.command == "agent2-rollback":
            result = WordPressPostWriteTest(args.wp_env_file).rollback(
                backup_path=args.backup,
                output_dir=args.out,
                confirmation=args.confirm_rollback,
                expected_current_sha256=args.expected_current_sha256,
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "agent2-build-pilot":
            result = build_pilot_artifacts(
                source_backup=args.source_backup,
                output_dir=args.out,
                url=args.url,
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result["status"] == "PILOT_CANDIDATE_READY" else 2
        if args.command == "agent2-build-audit-pilot":
            result = build_audit_pilot_artifacts(
                source_backup=args.source_backup,
                output_dir=args.out,
                url=args.url,
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result["status"] == "READY_FOR_REVIEW" else 2
        settings = load_settings(args.config)
        if args.command == "validate":
            orchestrator = WorkflowOrchestrator(settings=settings, output_root=args.out, fixture=args.fixture, knowledge_dir=args.knowledge_dir)
            payload = orchestrator.validate(args.input, sheet=args.sheet, base_url=args.base_url)
            print(json.dumps({"valid_rows": payload["valid_rows"], "issues": len(payload["issues"]), "output": str(Path(args.out) / "validation.json")}, ensure_ascii=False))
            return 0 if payload["valid_rows"] else 2
        if args.command == "research":
            orchestrator = WorkflowOrchestrator(settings=settings, output_root=args.out, fixture=args.fixture, knowledge_dir=args.knowledge_dir)
            payload = orchestrator.run_research(args.input, sheet=args.sheet, base_url=args.base_url)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0 if all(item.get("status") == "DRY_RUN_COMPLETE" for item in payload["results"]) else 2
        if args.command == "optimize":
            orchestrator = WorkflowOrchestrator(settings=settings, output_root=args.out, fixture=args.fixture, knowledge_dir=args.knowledge_dir)
            payload = orchestrator.run_optimize(args.input, sheet=args.sheet, base_url=args.base_url)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0 if all(item.get("status") == "DRY_RUN_COMPLETE" for item in payload["results"]) else 2
    except (Agent1ImportError, Agent2BriefError, BatchPreflightError, ConfigError, WordPressPostWriteError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

