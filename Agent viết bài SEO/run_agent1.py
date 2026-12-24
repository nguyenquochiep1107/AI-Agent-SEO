"""Canonical entry point for single-post Drafts and whole-plan finalization."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from agent1_batch_publisher import Agent1BatchDraftPublisher, BatchPublisherError
from agent1_publisher import main as single_post_main
from publication_scheduler import Agent1PublicationScheduler, PublicationScheduleError
from publisher_common import redact_secrets
from safety import SafetyError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--finalize-content-plan", action="store_true")
    parser.add_argument("--draft-content-plan", action="store_true")
    parser.add_argument("--run-content-plan", action="store_true")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--schedule-time", default="09:00")
    parser.add_argument("--post-code", action="append", dest="post_codes")
    parser.add_argument("--report-path", type=Path)
    args, remaining = parser.parse_known_args(argv)
    if not args.finalize_content_plan and not args.draft_content_plan and not args.run_content_plan:
        return single_post_main(argv)
    selected_modes = sum((args.finalize_content_plan, args.draft_content_plan, args.run_content_plan))
    if selected_modes != 1:
        parser.error("choose exactly one batch mode")
    if remaining:
        parser.error(f"unsupported batch arguments: {' '.join(remaining)}")
    try:
        if args.draft_content_plan or args.run_content_plan:
            batch = Agent1BatchDraftPublisher(Path(__file__).resolve().parent)
            session = batch.publisher._session()
            if args.run_content_plan:
                result = (
                    batch.execute_complete(
                        session=session,
                        post_codes=args.post_codes,
                        schedule_time=args.schedule_time,
                    )
                    if args.execute
                    else batch.preflight(session=session, post_codes=args.post_codes)
                )
            else:
                result = (
                    batch.execute(session=session, post_codes=args.post_codes)
                    if args.execute
                    else batch.preflight(session=session, post_codes=args.post_codes)
                )
        else:
            scheduler = Agent1PublicationScheduler(Path(__file__).resolve().parent, schedule_time=args.schedule_time)
            session = scheduler.publisher._session()
            result = (
                scheduler.finalize(session=session, post_codes=args.post_codes)
                if args.execute
                else scheduler.preflight(session=session, post_codes=args.post_codes)
            )
        if args.report_path:
            project = Path(__file__).resolve().parent
            report = args.report_path if args.report_path.is_absolute() else project / args.report_path
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False))
        accepted_statuses = {"BATCH_FINALIZED", "BATCH_DRAFTS_VERIFIED"}
        return 0 if (result.get("ready") is True and not args.execute) or (args.execute and result.get("status") in accepted_statuses) else 2
    except (BatchPublisherError, PublicationScheduleError, SafetyError, OSError) as exc:
        print(f"AGENT1_BATCH_FINALIZATION_BLOCKED: {redact_secrets(exc)}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
