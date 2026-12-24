"""Run one already-QA'd Agent 2 campaign package safely.

This is the executable handoff for the daily automation.  It accepts one
package at a time, so a quota or scheduler loop cannot silently turn one row
into an unbounded publishing loop.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image

from wordpress_campaign_publisher import (
    ArticlePackage,
    CampaignPublisherError,
    create_campaign_scheduled_post,
    create_campaign_draft,
    publish_campaign_post,
    schedule_campaign_post,
)
from sync_backlink_workbook import sync_workbook


PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_WORKBOOK = PROJECT_DIR / "Quản lý backlink" / "Quản lý backlink WP.xlsx"


def _assert_local_media_gate(package_path: Path, package: ArticlePackage) -> None:
    """Fail closed before WordPress writes when package media are not auditable."""

    package_dir = package_path.resolve().parent
    prepared_dir = package_dir / "media_prepared"
    media_dir = prepared_dir if prepared_dir.is_dir() else package_dir / "media"
    media_files = sorted(
        path
        for path in media_dir.glob("*")
        if path.is_file() and path.suffix.casefold() in {".jpg", ".jpeg", ".png", ".webp"}
    )
    if len(media_files) != 4:
        raise CampaignPublisherError("media QA requires exactly four local audit files")
    for media_file in media_files:
        with Image.open(media_file) as image:
            width, height = image.size
        if width != height:
            raise CampaignPublisherError(f"media QA requires 1:1 images; {media_file.name} is {width}x{height}")
        if media_file.stat().st_size > 100_000:
            raise CampaignPublisherError(f"media QA requires files at or below 100 KB; {media_file.name} is too large")


def _default_allocation_path(package_path: Path) -> Path:
    # package/<POST>/<timestamp>/article_package.json -> monthly directory
    candidate = package_path.resolve().parents[3] / "MONTHLY_ALLOCATION.json"
    return candidate


def _readback_for_workbook(package: ArticlePackage, result: dict[str, object]) -> dict[str, object]:
    status = str(result.get("status") or "")
    schedule_note = f"; scheduled_at={result.get('scheduled_for') or result.get('date')}" if status == "future" else ""
    planned_backlink = f"https://nepsongxanh.wordpress.com/{package.slug.strip('/')}/"
    return {
        "instance_id": package.instance_id,
        "post_id": int(result["post_id"]),
        "post_code": package.post_code,
        "status": status,
        "permalink": result.get("url"),
        "preview_url": result.get("url"),
        "backlink": result.get("url") if status == "publish" else planned_backlink,
        "slug": package.slug,
        "publish_at": result.get("date") if status == "publish" else None,
        "scheduled_at": result.get("scheduled_for") or result.get("date"),
        "target_url": package.target_url,
        "anchor": package.anchor,
        "rel": package.rel,
        "word_count": None,
        "angle": package.title,
        "qa_summary": f"{result.get('operation', 'READBACK')}; authenticated GET readback verified{schedule_note}",
        "reviewer": "User-authorized",
        "verified_at": result.get("modified") or result.get("date"),
        "draft_approval": "DA_DUYET",
        "publish_approval": "DA_DUYET",
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run one Agent 2 WordPress.com campaign instance")
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--mode", required=True, choices=["schedule", "publish"])
    parser.add_argument("--confirm-instance", required=True)
    parser.add_argument("--wp-post-id", type=int, help="Use an already verified Draft instead of creating one")
    parser.add_argument("--workbook", type=Path, default=DEFAULT_WORKBOOK)
    parser.add_argument("--allocation", type=Path)
    parser.add_argument("--readback-output", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        payload = json.loads(args.package.read_text(encoding="utf-8"))
        package = ArticlePackage.from_dict(payload)
        if package.instance_id != args.confirm_instance:
            raise CampaignPublisherError("confirm-instance does not match the article package instance")
        _assert_local_media_gate(args.package, package)
        post_id = args.wp_post_id
        if args.mode == "schedule" and post_id is None:
            result = create_campaign_scheduled_post(package, confirmation=args.confirm_instance)
        else:
            if post_id is None:
                draft = create_campaign_draft(package, confirmation=args.confirm_instance)
                post_id = int(draft["post_id"])
            if args.mode == "schedule":
                result = schedule_campaign_post(package, post_id=post_id, confirmation=args.confirm_instance)
            else:
                result = publish_campaign_post(package, post_id=post_id, confirmation=args.confirm_instance)
        allocation_path = args.allocation or _default_allocation_path(args.package)
        readback_path = args.readback_output or args.package.with_name(f"{args.package.stem}_{result['operation']}_READBACK.json")
        readback_path.parent.mkdir(parents=True, exist_ok=True)
        readback_path.write_text(
            json.dumps({"readbacks": [_readback_for_workbook(package, result)]}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        workbook_sync = sync_workbook(args.workbook, allocation_path, readback_path)
        result["workbook_sync"] = workbook_sync
        result["readback_file"] = str(readback_path)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (CampaignPublisherError, OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc), "external_write_reconciled": False, "token_or_secret_recorded": False}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
