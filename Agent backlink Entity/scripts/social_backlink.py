"""Offline/local CLI for planning, drafts, human review and mock dry-runs."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.campaign_planner import CampaignPlanRequest, CampaignPlanner, PlanChoice
from core.database import connect, initialize
from core.approval_manager import ApprovalManager
from core.draft_package import DraftPackage
from core.target_verifier import TargetVerifier
from core.workbook_sync import WorkbookSync


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Social Backlink Entity offline CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    plan = sub.add_parser("plan", help="create a deterministic local plan from JSON")
    plan.add_argument("--input", required=True, type=Path)

    draft = sub.add_parser("draft", help="write a local JSON/Markdown draft package")
    draft.add_argument("--input", required=True, type=Path)
    draft.add_argument("--output-dir", type=Path, default=Path("outputs/drafts"))
    draft.add_argument("--db", type=Path)

    review = sub.add_parser("review", help="show an exact local draft for human review")
    review.add_argument("--input", required=True, type=Path)

    approve = sub.add_parser("approve", help="record an exact local/dry-run approval")
    approve.add_argument("--input", required=True, type=Path)
    approve.add_argument("--db", type=Path, default=Path("data/social_backlink.sqlite3"))
    approve.add_argument("--reviewer", required=True)
    approve.add_argument("--scope", required=True)
    approve.add_argument("--expires-at", required=True)
    approve.add_argument("--confirm-approval", action="store_true")

    revoke = sub.add_parser("revoke", help="revoke a local approval")
    revoke.add_argument("approval_id")
    revoke.add_argument("--db", type=Path, default=Path("data/social_backlink.sqlite3"))
    revoke.add_argument("--reviewer", required=True)

    sync = sub.add_parser("sync", help="explicitly import or export the local workbook")
    sync.add_argument("--workbook", required=True, type=Path)
    sync.add_argument("--db", type=Path, default=Path("data/social_backlink.sqlite3"))
    sync.add_argument("--direction", choices=("import", "export"), required=True)
    sync.add_argument("--confirm-import", action="store_true")

    dry_run = sub.add_parser("dry-run-publish", help="validate approval but never call a publisher")
    dry_run.add_argument("--input", required=True, type=Path)
    dry_run.add_argument("--db", type=Path, default=Path("data/social_backlink.sqlite3"))

    verify = sub.add_parser("verify-targets", help="bounded read-only target verification")
    verify.add_argument("url", nargs="+")

    sub.add_parser("show-status", help="show local SQLite workflow counts")
    sub.add_parser("audit", help="show redacted local audit events")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "plan":
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        request = CampaignPlanRequest(
            campaign_id=payload["campaign_id"],
            choices=tuple(PlanChoice(**choice) for choice in payload["choices"]),
            start_date=__import__("datetime").date.fromisoformat(payload["start_date"]),
            end_date=__import__("datetime").date.fromisoformat(payload["end_date"]),
            timezone_name=payload.get("timezone_name", "Asia/Ho_Chi_Minh"),
            max_items=payload.get("max_items"),
        )
        print(json.dumps([asdict(item) for item in CampaignPlanner().plan(request)], ensure_ascii=False, indent=2))
        return 0
    if args.command in {"draft", "review", "approve", "dry-run-publish"}:
        package = DraftPackage.from_dict(json.loads(args.input.read_text(encoding="utf-8")))
        manager = ApprovalManager()
        if args.command == "draft":
            json_path, markdown_path = package.write_local_outputs(args.output_dir)
            if args.db:
                connection = connect(args.db)
                try:
                    initialize(connection)
                    from core.draft_package import DraftStore
                    DraftStore().save(connection, package)
                finally:
                    connection.close()
            print(json.dumps({"status": "DRAFT_WRITTEN", "json": str(json_path), "markdown": str(markdown_path), "package_hash": package.package_hash}, ensure_ascii=False, indent=2))
            return 0
        if args.command == "review":
            print(json.dumps(asdict(manager.review(package)), ensure_ascii=False, indent=2))
            return 0
        connection = connect(args.db)
        try:
            initialize(connection)
            if args.command == "approve":
                if not args.confirm_approval:
                    print(json.dumps({"status": "DENIED", "reason": "EXPLICIT_APPROVAL_CONFIRMATION_REQUIRED"}, ensure_ascii=False, indent=2))
                    return 2
                result = manager.approve(connection, package, args.reviewer, args.scope, args.expires_at)
            else:
                result = manager.dry_run_publish(connection, package)
            print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
            return 0 if result.status not in {"DENIED"} else 2
        finally:
            connection.close()
    if args.command == "revoke":
        connection = connect(args.db)
        try:
            initialize(connection)
            result = ApprovalManager().revoke(connection, args.approval_id, args.reviewer)
            print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
            return 0
        finally:
            connection.close()
    if args.command == "sync":
        connection = connect(args.db)
        try:
            initialize(connection)
            manager = WorkbookSync()
            result = manager.import_workbook(connection, args.workbook, args.confirm_import) if args.direction == "import" else manager.export(connection, args.workbook)
            print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
            return 0 if result.status in {"SYNCED", "CONFLICT"} else 2
        finally:
            connection.close()
    if args.command == "verify-targets":
        verifier = TargetVerifier()
        print(json.dumps([asdict(verifier.verify(url)) for url in args.url], ensure_ascii=False, indent=2))
        return 0

    db_path = Path("data/social_backlink.sqlite3")
    connection = connect(db_path)
    try:
        initialize(connection)
        if args.command == "show-status":
            rows = connection.execute("SELECT state, COUNT(*) AS count FROM post_plans GROUP BY state ORDER BY state").fetchall()
            print(json.dumps({row[0]: row[1] for row in rows}, indent=2))
            return 0
        if args.command == "audit":
            rows = connection.execute("SELECT event_id, correlation_id, event_type, state_from, state_to, reason, occurred_at FROM audit_events ORDER BY occurred_at, event_id").fetchall()
            print(json.dumps([dict(row) for row in rows], ensure_ascii=False, indent=2))
            return 0
    finally:
        connection.close()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
