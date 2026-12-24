"""Deterministic campaign planning without remote side effects."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable
from zoneinfo import ZoneInfo

from .idempotency import make_instance_id, make_plan_key
from .models import ALLOWED_PLATFORMS, canonical_hash


@dataclass(frozen=True)
class PlanChoice:
    platform: str
    account_id: str
    placement_id: str
    angle_id: str
    target_id: str | None


@dataclass(frozen=True)
class CampaignPlanRequest:
    campaign_id: str
    choices: tuple[PlanChoice, ...]
    start_date: date
    end_date: date
    timezone_name: str = "Asia/Ho_Chi_Minh"
    max_items: int | None = None


@dataclass(frozen=True)
class PlannedInstance:
    instance_id: str
    campaign_id: str
    platform: str
    account_id: str
    placement_id: str
    angle_id: str
    target_id: str | None
    due_at_utc: str
    revision: int = 1
    skill_id: str = "S03"
    skill_version: str = "0.1.0"
    guard_refs: tuple[str, ...] = ("core/campaign_planner.py", "core/idempotency.py")
    input_hash: str = ""


class CampaignPlanner:
    def plan(self, request: CampaignPlanRequest) -> tuple[PlannedInstance, ...]:
        if not request.campaign_id:
            raise ValueError("campaign_id is required")
        if request.end_date < request.start_date:
            raise ValueError("end_date cannot precede start_date")
        if request.max_items is not None and request.max_items < 0:
            raise ValueError("max_items cannot be negative")
        choices = sorted(request.choices, key=lambda item: (item.platform, item.account_id, item.placement_id, item.angle_id, item.target_id or ""))
        seen: set[str] = set()
        selected = choices if request.max_items is None else choices[: request.max_items]
        total_days = (request.end_date - request.start_date).days + 1
        try:
            local_zone = ZoneInfo(request.timezone_name)
        except Exception as exc:
            if request.timezone_name in ("Asia/Ho_Chi_Minh", "Asia/Bangkok"):
                # Fixed UTC+07:00 fallback when tzdata is unavailable (e.g. Windows).
                local_zone = timezone(timedelta(hours=7), request.timezone_name)
            else:
                raise ValueError(f"unsupported timezone: {request.timezone_name}") from exc
        result: list[PlannedInstance] = []
        for index, choice in enumerate(selected):
            if choice.platform not in ALLOWED_PLATFORMS:
                raise ValueError(f"platform {choice.platform!r} is not allowlisted")
            for field_name, field_value in (("account_id", choice.account_id), ("placement_id", choice.placement_id), ("angle_id", choice.angle_id)):
                if not field_value or not field_value.strip():
                    raise ValueError(f"{field_name} is required")
            key = make_plan_key(request.campaign_id, choice.platform, choice.account_id, choice.placement_id, choice.angle_id, choice.target_id)
            instance_id = make_instance_id(key)
            if instance_id in seen:
                continue
            seen.add(instance_id)
            day = request.start_date + timedelta(days=index % total_days)
            due = datetime.combine(day, time(hour=9), tzinfo=local_zone).astimezone(timezone.utc)
            result.append(PlannedInstance(instance_id, request.campaign_id, choice.platform, choice.account_id, choice.placement_id, choice.angle_id, choice.target_id, due.isoformat(timespec="seconds"), input_hash=canonical_hash({"request": request.campaign_id, "choice": key, "start": request.start_date.isoformat(), "end": request.end_date.isoformat(), "timezone": request.timezone_name})))
        return tuple(result)
