"""Deterministic GSC performance windows and operational priority scoring.

This module only transforms rows actually returned by Search Console or an
explicitly labelled fixture. Missing rows are kept as unavailable; they are
never converted into zero traffic or a ranking claim.
"""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any, Iterable


def build_performance_windows(
    as_of: date,
    *,
    periods: Iterable[int] = (7, 14, 28, 56, 90),
) -> list[dict[str, Any]]:
    """Build inclusive date windows ending at ``as_of`` without duplicates."""

    result: list[dict[str, Any]] = []
    seen: set[int] = set()
    for raw_days in periods:
        days = int(raw_days)
        if days < 1 or days in seen:
            continue
        seen.add(days)
        start = as_of - timedelta(days=days - 1)
        result.append(
            {
                "label": f"{days}d",
                "days": days,
                "start": start.isoformat(),
                "end": as_of.isoformat(),
            }
        )
    if not result:
        raise ValueError("Cần ít nhất một performance window có số ngày >= 1")
    return result


def _number(value: Any, *, minimum: float = 0.0) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number < minimum:
        return None
    return number


def aggregate_gsc_rows(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate one query/page window while preserving unavailable metrics."""

    materialized = [row for row in rows if isinstance(row, dict)]
    if not materialized:
        return {
            "status": "NOT_AVAILABLE",
            "rows_returned": 0,
            "clicks": None,
            "impressions": None,
            "ctr": None,
            "position": None,
            "note": "GSC không trả dòng; không coi là zero.",
        }

    clicks = [_number(row.get("clicks")) for row in materialized]
    impressions = [_number(row.get("impressions")) for row in materialized]
    positions = [_number(row.get("position"), minimum=0.0) for row in materialized]
    valid_clicks = [value for value in clicks if value is not None]
    valid_impressions = [value for value in impressions if value is not None]
    valid_positions = [
        (position, impression)
        for position, impression in zip(positions, impressions)
        if position is not None and impression is not None
    ]

    total_clicks = sum(valid_clicks) if len(valid_clicks) == len(materialized) else None
    total_impressions = sum(valid_impressions) if len(valid_impressions) == len(materialized) else None
    ctr = total_clicks / total_impressions if total_clicks is not None and total_impressions and total_impressions > 0 else None
    if total_impressions and total_impressions > 0 and valid_positions:
        position = sum(item_position * item_impressions for item_position, item_impressions in valid_positions) / sum(
            item_impressions for _item_position, item_impressions in valid_positions
        )
    else:
        position = None
    status = "AVAILABLE_ZERO" if total_clicks == 0 and total_impressions == 0 else "AVAILABLE"
    return {
        "status": status,
        "rows_returned": len(materialized),
        "clicks": total_clicks,
        "impressions": total_impressions,
        "ctr": ctr,
        "position": position,
        "note": "Average position là weighted average theo impressions khi đủ dữ liệu.",
    }


def compare_performance(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Compare two windows without manufacturing deltas for missing baselines."""

    comparable = before.get("status") in {"AVAILABLE", "AVAILABLE_ZERO"} and after.get("status") in {"AVAILABLE", "AVAILABLE_ZERO"}
    if not comparable:
        return {
            "status": "BASELINE_UNAVAILABLE",
            "delta_clicks": None,
            "delta_impressions": None,
            "delta_ctr": None,
            "delta_position": None,
            "note": "Không đủ hai cửa sổ GSC có dữ liệu; không tính delta.",
        }

    def delta(field: str) -> float | None:
        left, right = before.get(field), after.get(field)
        return right - left if isinstance(left, (int, float)) and isinstance(right, (int, float)) else None

    return {
        "status": "COMPARABLE",
        "delta_clicks": delta("clicks"),
        "delta_impressions": delta("impressions"),
        "delta_ctr": delta("ctr"),
        "delta_position": delta("position"),
        "note": "Delta mô tả thay đổi giữa hai cửa sổ, không quy kết nhân quả cho lần tối ưu.",
    }


def score_priority(
    *,
    mapping_status: str,
    performance: dict[str, Any],
    schedule_status: str,
) -> dict[str, Any]:
    """Score an operational queue priority from verified data only.

    The score is a triage heuristic, not a ranking prediction. It is blocked
    for query/page conflicts or missing GSC rows.
    """

    if mapping_status != "MAPPING_VERIFIED":
        return {
            "status": "BLOCKED",
            "priority": "BLOCKED",
            "score": None,
            "reasons": [f"mapping_status={mapping_status}"],
        }
    if performance.get("status") == "NOT_AVAILABLE":
        return {
            "status": "NO_DATA",
            "priority": "REVIEW",
            "score": None,
            "reasons": ["GSC không có dòng trong cửa sổ; không coi là zero."],
        }

    impressions = performance.get("impressions")
    ctr = performance.get("ctr")
    position = performance.get("position")
    score = 0.0
    reasons: list[str] = []
    if isinstance(impressions, (int, float)) and impressions > 0:
        score += min(30.0, math.log10(impressions + 1) * 10.0)
        reasons.append(f"impressions={impressions:g}")
    if isinstance(position, (int, float)):
        if position > 10:
            score += 40.0
            reasons.append(f"position>{10}: {position:.2f}")
        elif position >= 4:
            score += 25.0
            reasons.append(f"position 4–10: {position:.2f}")
        else:
            score += 8.0
            reasons.append(f"position top 3: {position:.2f}")
    if isinstance(ctr, (int, float)) and isinstance(impressions, (int, float)) and impressions > 0 and ctr < 0.02:
        score += 20.0
        reasons.append(f"CTR thấp: {ctr:.2%}")
    if schedule_status == "DUE":
        score += 10.0
        reasons.append("đã đến lịch tối ưu")

    priority = "HIGH" if score >= 70 else "MEDIUM" if score >= 40 else "LOW"
    return {
        "status": "SCORED",
        "priority": priority,
        "score": round(min(score, 100.0), 2),
        "reasons": reasons,
        "note": "Operational triage only; không phải dự báo ranking hoặc traffic.",
    }
