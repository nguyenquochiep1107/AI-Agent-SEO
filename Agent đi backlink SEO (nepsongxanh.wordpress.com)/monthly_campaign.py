"""Deterministic monthly allocation for the Agent 2 WordPress.com campaign.

This module plans work only.  It never calls WordPress and never creates a
post.  The publisher/scheduler may consume an instance only after its target
post is GET-verified as public, its article package is QA-PASS, and the
instance has not already been executed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence


SITE_ID = 259284117
SITE_URL = "https://nepsongxanh.wordpress.com"
DEFAULT_TIMEZONE = timezone(timedelta(hours=7))
# Danh mục nguồn (fuwa.com.vn, do người dùng cung cấp) -> danh mục trên nepsongxanh.wordpress.com.
# ID đã đọc bằng GET public-api.wordpress.com/rest/v1.1/sites/259284117/categories ngày 2026-12-11.
CATEGORY_MAP = {
    "Eco Enzyme": {"id": 52185190, "name": "Sống xanh"},
    "Sản Phẩm Tẩy Rửa": {"id": 793724876, "name": "Nhà cửa xanh"},
    "Mô Hình Kinh Tế Tuần Hoàn": {"id": 52185190, "name": "Sống xanh"},
    "Chứng Nhận An Toàn": {"id": 30123717, "name": "Tiêu dùng thông minh"},
}
PUBLIC_TARGET_STATUS = "publish"
BLOCKED_TARGET_STATUS = "BLOCKED_TARGET_NOT_PUBLISHED"
PLAN_BLOCKED_STATUS = "MONTHLY_PLAN_BLOCKED"
PLANNED_STATUS = "PLANNED"


class CampaignPlanError(ValueError):
    """Raised when a campaign cannot be planned safely."""


@dataclass(frozen=True)
class TargetPost:
    """User-supplied backlink target and its latest read-only verification."""

    post_code: str
    focus_keyword: str
    category: str
    target_url: str
    target_post_id: int | None = None
    target_status: str = "unknown"
    target_publish_at: str | None = None
    verification_source: str = "user_input"
    article_title: str | None = None
    article_brief: str | None = None
    source: str = "user_input"

    @property
    def is_public(self) -> bool:
        return self.target_status.casefold() == PUBLIC_TARGET_STATUS


def _normalise_codes(codes: Iterable[str]) -> list[str]:
    values = [str(code).strip().upper() for code in codes if str(code).strip()]
    if not values or len(values) != len(set(values)):
        raise CampaignPlanError("post_codes must be non-empty and unique")
    return values


def allocate_evenly(total: int, keys: Sequence[str]) -> dict[str, int]:
    """Allocate ``total`` using floor plus deterministic round-robin remainder."""

    if total < 0:
        raise CampaignPlanError("total must be non-negative")
    if not keys:
        raise CampaignPlanError("at least one allocation key is required")
    base, remainder = divmod(total, len(keys))
    return {str(key): base + (1 if index < remainder else 0) for index, key in enumerate(keys)}


def _spread_remainder(length: int, remainder: int) -> set[int]:
    """Return evenly spaced indices, stable for a given calendar length."""

    if remainder <= 0:
        return set()
    if remainder >= length:
        return set(range(length))
    if remainder == 1:
        return {length // 2}
    return {
        round(index * (length - 1) / (remainder - 1))
        for index in range(remainder)
    }


def campaign_dates(start: date, end: date) -> list[date]:
    if end < start:
        raise CampaignPlanError("campaign end date must not precede start date")
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def allocate_by_day(total: int, dates: Sequence[date]) -> dict[str, int]:
    """Allocate to dates with evenly-spaced extra slots."""

    if total < 0 or not dates:
        raise CampaignPlanError("total must be non-negative and dates must be non-empty")
    base, remainder = divmod(total, len(dates))
    extras = _spread_remainder(len(dates), remainder)
    return {
        current.isoformat(): base + (1 if index in extras else 0)
        for index, current in enumerate(dates)
    }


def _parse_target_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=DEFAULT_TIMEZONE)
    return parsed


def _earliest_eligible_date(target: TargetPost) -> str | None:
    """Return the first safe calendar date for a non-public target."""

    if target.is_public:
        return None
    published = _parse_target_datetime(target.target_publish_at)
    if published is None:
        return None
    return (published.astimezone(DEFAULT_TIMEZONE).date() + timedelta(days=1)).isoformat()


def _scheduled_at(
    day: date,
    ordinal_in_day: int,
    count_in_day: int,
    instance_id: str,
    window_start_hour: int,
    window_end_hour: int,
) -> str:
    """Spread the day's instances over the posting window with stable jitter.

    Each instance gets its own slot (window / count); the minute inside the
    slot is derived from a hash of the instance ID, so times look natural but
    re-running the planner gives the same result.
    """

    window_minutes = (window_end_hour - window_start_hour) * 60
    slot = window_minutes / max(count_in_day, 1)
    digest = int(hashlib.sha256(instance_id.encode("utf-8")).hexdigest()[:8], 16)
    fraction = 0.15 + (digest % 7001) / 7000 * 0.70
    offset = int(ordinal_in_day * slot + fraction * slot)
    moment = datetime.combine(day, time(window_start_hour, 0), tzinfo=DEFAULT_TIMEZONE)
    moment += timedelta(minutes=offset)
    return moment.isoformat(timespec="minutes")


def _validate_targets(targets: Sequence[TargetPost], post_codes: Sequence[str]) -> dict[str, TargetPost]:
    by_code = {target.post_code.upper(): target for target in targets}
    expected = set(post_codes)
    if set(by_code) != expected:
        missing = sorted(expected - set(by_code))
        extra = sorted(set(by_code) - expected)
        raise CampaignPlanError(f"target registry mismatch; missing={missing}; extra={extra}")
    for target in targets:
        if not target.target_url.startswith("https://"):
            raise CampaignPlanError(f"{target.post_code} target URL must use HTTPS")
        if not target.target_url.startswith("https://fuwa.com.vn/"):
            raise CampaignPlanError(f"{target.post_code} target URL is outside the configured fuwa.com.vn target site")
        if target.target_status.casefold() not in {"publish", "future", "draft", "unknown"}:
            raise CampaignPlanError(f"{target.post_code} has an unsupported target status")
    return by_code


def build_plan(
    *,
    campaign_id: str,
    platform: str,
    total: int,
    start: date,
    end: date,
    targets: Sequence[TargetPost],
    window_start_hour: int = 10,
    window_end_hour: int = 21,
    max_per_day: int | None = None,
    auto_publish: bool = False,
    allow_scheduled_targets: bool = False,
) -> dict[str, Any]:
    """Build a 200-instance-style plan without performing external writes."""

    if platform.casefold() != "wordpress.com":
        raise CampaignPlanError("this planner is restricted to WordPress.com")
    if not campaign_id.strip():
        raise CampaignPlanError("campaign_id is required")
    if total <= 0:
        raise CampaignPlanError("total must be greater than zero")
    if not 0 <= window_start_hour < window_end_hour <= 24:
        raise CampaignPlanError("invalid posting window; need 0 <= start < end <= 24")

    post_codes = _normalise_codes([target.post_code for target in targets])
    target_by_code = _validate_targets(targets, post_codes)
    dates = campaign_dates(start, end)
    post_quota = allocate_evenly(total, post_codes)
    day_quota = allocate_by_day(total, dates)
    if max_per_day is not None:
        busiest = max(day_quota.values())
        if busiest > max_per_day:
            raise CampaignPlanError(
                f"{busiest} backlinks/day exceeds max_per_day={max_per_day}; "
                "lengthen the campaign window or lower the total"
            )

    # Pair two deterministic round-robin sequences.  This preserves both the
    # per-post quotas and per-day quotas without random scheduling.
    post_sequence = [code for code in post_codes for _ in range(post_quota[code])]
    day_sequence = [day for day in dates for _ in range(day_quota[day.isoformat()])]
    instances: list[dict[str, Any]] = []
    day_ordinals: dict[str, int] = {}
    blocked_count = 0
    for index, (code, day) in enumerate(zip(post_sequence, day_sequence), start=1):
        target = target_by_code[code]
        day_key = day.isoformat()
        ordinal = day_ordinals.get(day_key, 0)
        day_ordinals[day_key] = ordinal + 1
        instance_id = f"{campaign_id}:{code}:{index:03d}"
        earliest = _earliest_eligible_date(target)
        target_is_scheduled = target.target_status.casefold() == "future" and bool(target.target_publish_at)
        target_is_eligible = target.is_public or (allow_scheduled_targets and target_is_scheduled)
        if not target_is_eligible:
            status = BLOCKED_TARGET_STATUS
            scheduled_at = None
            blocked_count += 1
            note = (
                "GET xác minh mục tiêu chưa publish; không tạo hoặc schedule backlink. "
                "Scheduler phải đánh giá lại sau khi target public."
            )
        else:
            status = PLANNED_STATUS
            scheduled_at = _scheduled_at(
                day, ordinal, day_quota[day_key], instance_id, window_start_hour, window_end_hour
            )
            note = (
                "Target do người dùng cung cấp đã GET xác minh; chờ article package QA-PASS và idempotency preflight trước khi gọi Publisher."
                if target.is_public
                else "Target do người dùng cung cấp là future nhưng đã có lịch GET xác minh; monthly override cho phép schedule, không cộng +1 ngày."
            )
        instances.append(
            {
                "instance_id": instance_id,
                "campaign_id": campaign_id,
                "platform": platform,
                "site_id": SITE_ID,
                "site_url": SITE_URL,
                "post_code": code,
                "target_url": target.target_url,
                "target_post_id": target.target_post_id,
                "target_status_at_plan": target.target_status,
                "target_publish_at": target.target_publish_at,
                "earliest_eligible_date": earliest,
                "planned_date": day_key,
                "planned_schedule_at": scheduled_at,
                "status": status,
                "wp_post_id": None,
                "permalink": None,
                "note": note,
            }
        )

    safe_count = total - blocked_count
    target_records = []
    for code in post_codes:
        record = asdict(target_by_code[code])
        mapping = CATEGORY_MAP.get(target_by_code[code].category)
        if mapping:
            record["wordpress_category_id"] = mapping["id"]
            record["wordpress_category_name"] = mapping["name"]
        target_records.append(record)

    plan_status = PLAN_BLOCKED_STATUS if blocked_count else "READY_FOR_ARTICLE_PACKAGES"
    return {
        "campaign_id": campaign_id,
        "platform": platform,
        "site_id": SITE_ID,
        "site_url": SITE_URL,
        "total_requested": total,
        "planned_total": len(instances),
        "safe_planned_total": safe_count,
        "blocked_total": blocked_count,
        "plan_status": plan_status,
        "target_publication_required": True,
        "allow_scheduled_targets": bool(allow_scheduled_targets),
        "auto_publish_authorized": bool(auto_publish),
        "publish_policy": "auto_schedule_or_publish_only_after_QA_PASS_and_readback" if auto_publish else "schedule_or_publish_requires_campaign_opt_in",
        "window": {"start": start.isoformat(), "end": end.isoformat(), "days": len(dates)},
        "posting_mode": "daily",
        "posting_hours": {"start": window_start_hour, "end": window_end_hour},
        "post_quota": post_quota,
        "daily_quota": day_quota,
        "targets": target_records,
        "instances": instances,
    }


def load_targets(path: Path) -> list[TargetPost]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    records = payload.get("targets") if isinstance(payload, dict) else payload
    if not isinstance(records, list):
        raise CampaignPlanError("target registry must contain a targets list")
    normalised: list[TargetPost] = []
    for record in records:
        if not isinstance(record, dict):
            raise CampaignPlanError("target registry contains a non-object target")
        values = dict(record)
        values.setdefault("verification_source", f"live registry readback: {path.name}")
        normalised.append(TargetPost(**values))
    return normalised


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Plan Agent 2 monthly WordPress.com instances")
    parser.add_argument("--targets", required=True, type=Path)
    parser.add_argument("--campaign-id", required=True)
    parser.add_argument("--total", required=True, type=int)
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--window-start-hour", type=int, default=10, help="earliest posting hour (+07:00)")
    parser.add_argument("--window-end-hour", type=int, default=21, help="latest posting hour (+07:00)")
    parser.add_argument("--max-per-day", type=int, default=10, help="refuse plans with more backlinks than this on any day")
    parser.add_argument("--auto-publish", action="store_true", help="record explicit campaign authorization to publish after QA")
    parser.add_argument("--allow-scheduled-targets", action="store_true", help="allow verified user-supplied future targets in an explicit campaign override")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = build_plan(
            campaign_id=args.campaign_id,
            platform="wordpress.com",
            total=args.total,
            start=args.start,
            end=args.end,
            targets=load_targets(args.targets),
            window_start_hour=args.window_start_hour,
            window_end_hour=args.window_end_hour,
            max_per_day=args.max_per_day,
            auto_publish=args.auto_publish,
            allow_scheduled_targets=args.allow_scheduled_targets,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({key: result[key] for key in ("campaign_id", "plan_status", "total_requested", "safe_planned_total", "blocked_total")}, ensure_ascii=False))
        return 0
    except (CampaignPlanError, OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc), "external_writes": False}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
