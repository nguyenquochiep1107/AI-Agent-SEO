"""Agent 2 keyword-map ingestion and existing-article selection.

This is intentionally separate from Agent 1's Content Plan reader. The Agent 2
workbook contains one assigned query per row and may repeat a URL. Repeated
URLs form one existing article target; the Sheet1 query list is authoritative.
Rank Math metadata is reference data and does not replace the assigned queries.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from .excel import _iter_rows, normalize_header
from .security import sha256_file, validate_public_url


AGENT2_URL_SCOPE = "https://fuwa.com.vn/"
AGENT2_ALLOWED_HOST = "fuwa.com.vn"


class Agent2BriefError(ValueError):
    """Raised when the Agent 2 keyword workbook cannot be interpreted safely."""


@dataclass(frozen=True)
class Agent2KeywordRow:
    row_number: int
    topic: str
    keyword: str
    volume: Any
    url: str
    monthly_rank: Any
    optimization_schedule: str | None = None


@dataclass(slots=True)
class Agent2ArticleTarget:
    url: str
    keyword_rows: list[Agent2KeywordRow] = field(default_factory=list)
    focus_keyword: str | None = None
    focus_keyword_status: str = "REFERENCE_NOT_READ"
    focus_keyword_source: str = "RANK_MATH_REFERENCE"
    scope_status: str = "SHEET1_URL_SCOPE_VERIFIED"

    @property
    def keywords(self) -> list[str]:
        return list(dict.fromkeys(row.keyword for row in self.keyword_rows))

    @property
    def topics(self) -> list[str]:
        return list(dict.fromkeys(row.topic for row in self.keyword_rows if row.topic))

    @property
    def optimization_schedules(self) -> list[str]:
        return list(dict.fromkeys(row.optimization_schedule for row in self.keyword_rows if row.optimization_schedule))

    def as_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["keywords"] = self.keywords
        payload["topics"] = self.topics
        payload["optimization_schedules"] = self.optimization_schedules
        return payload


@dataclass(slots=True)
class Agent2BriefReport:
    source_path: str
    source_sha256: str
    sheet: str | None
    rows_seen: int
    keyword_rows: list[Agent2KeywordRow]
    targets: list[Agent2ArticleTarget]
    issues: list[dict[str, Any]] = field(default_factory=list)
    schedule_column_present: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "source_path": self.source_path,
            "source_sha256": self.source_sha256,
            "sheet": self.sheet,
            "rows_seen": self.rows_seen,
            "keyword_row_count": len(self.keyword_rows),
            "target_count": len(self.targets),
            "keyword_rows": [asdict(row) for row in self.keyword_rows],
            "targets": [target.as_dict() for target in self.targets],
            "issues": self.issues,
            "url_scope": AGENT2_URL_SCOPE,
            "url_scope_rule": "Chỉ xử lý URL thuộc fuwa.com.vn có trong Sheet1; taxonomy WordPress được giữ nguyên.",
            "schedule_column_present": self.schedule_column_present,
        }


def _cell(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _schedule_cell(value: Any) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    value_text = _cell(value)
    return value_text or None


def _canonical_headers(headers: list[str]) -> list[str]:
    aliases = {
        "topic": {"topic", "chu de", "chu de bai"},
        "keyword": {"tu khoa", "keyword", "tu khoa seo"},
        "volume": {"volume", "search volume", "luong tim kiem"},
        "url": {"url", "link", "duong dan", "duong dan bai viet"},
        "monthly_rank": {"thang 11", "thang 12", "rank", "thu hang", "ranking"},
        "optimization_schedule": {
            "lich toi uu",
            "lich toi uu bai",
            "optimization schedule",
            "optimization date",
            "optimization_date",
            "ngay toi uu",
            "thang toi uu",
            "dot toi uu",
            "schedule",
            "due date",
            "due_date",
        },
    }
    result: list[str] = []
    for raw in headers:
        normalized = normalize_header(raw)
        canonical = next(
            (name for name, values in aliases.items() if normalized == name or normalized in values),
            normalized,
        )
        result.append(canonical)
    return result


def _issue(row: int | None, code: str, message: str, *, field: str | None = None) -> dict[str, Any]:
    return {"row": row, "code": code, "message": message, "field": field}


def load_agent2_keyword_map(path: str | Path, *, sheet: str | None = None) -> Agent2BriefReport:
    """Read the user's Agent 2 keyword map and group repeated URLs."""
    source = Path(path)
    if not source.is_file():
        raise Agent2BriefError(f"Không tìm thấy workbook Agent 2: {source}")
    headers_raw, rows, selected_sheet = _iter_rows(source, sheet)
    headers = _canonical_headers(headers_raw)
    required = {"keyword", "url"}
    missing = sorted(required - set(headers))
    if missing:
        raise Agent2BriefError(f"Workbook Agent 2 thiếu cột: {', '.join(missing)}")

    positions = {name: index for index, name in enumerate(headers) if name}
    keyword_rows: list[Agent2KeywordRow] = []
    issues: list[dict[str, Any]] = []
    for row_number, row in rows:
        values = {name: row[index] if index < len(row) else None for name, index in positions.items()}
        if not any(_cell(value) for value in values.values()):
            continue
        raw_keyword = _cell(values.get("keyword"))
        raw_url = _cell(values.get("url"))
        if not raw_keyword:
            issues.append(_issue(row_number, "EMPTY_KEYWORD", "Từ khóa không được trống", field="keyword"))
            continue
        try:
            url = validate_public_url(raw_url, allowed_hosts={AGENT2_ALLOWED_HOST})
        except ValueError as exc:
            issues.append(_issue(row_number, "INVALID_AGENT2_URL", str(exc), field="url"))
            continue
        keyword_rows.append(
            Agent2KeywordRow(
                row_number=row_number,
                topic=_cell(values.get("topic")),
                keyword=raw_keyword,
                volume=values.get("volume"),
                url=url,
                monthly_rank=values.get("monthly_rank"),
                optimization_schedule=_schedule_cell(values.get("optimization_schedule")),
            )
        )

    grouped: dict[str, Agent2ArticleTarget] = {}
    for row in keyword_rows:
        grouped.setdefault(row.url, Agent2ArticleTarget(url=row.url)).keyword_rows.append(row)
    targets = list(grouped.values())
    if not targets:
        issues.append(_issue(None, "NO_AGENT2_TARGETS", "Không có URL hợp lệ để tối ưu"))

    return Agent2BriefReport(
        source_path=str(source),
        source_sha256=sha256_file(str(source)),
        sheet=selected_sheet,
        rows_seen=len(keyword_rows),
        keyword_rows=keyword_rows,
        targets=targets,
        issues=issues,
        schedule_column_present="optimization_schedule" in headers,
    )


def select_agent2_target(report: Agent2BriefReport, url: str) -> Agent2ArticleTarget:
    """Select one existing URL; Rank Math state is optional reference data."""
    normalized = validate_public_url(url, allowed_hosts={AGENT2_ALLOWED_HOST})
    for target in report.targets:
        if target.url.rstrip("/") == normalized.rstrip("/"):
            return target
    raise Agent2BriefError(f"URL không có trong workbook Agent 2: {normalized}")


def _month_window(year: int, month: int) -> tuple[date, date]:
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    return date(year, month, 1), date.fromordinal(next_month.toordinal() - 1)


def _schedule_status(value: str, as_of: date) -> str:
    """Return DUE, UPCOMING or SCHEDULE_INVALID for one workbook value."""
    text = re.sub(r"\s+", " ", value.strip())
    if not text:
        return "UNSCHEDULED"
    normalized = text.casefold().replace("/", "-")
    month_match = re.fullmatch(r"(?:tháng\s*)?(\d{1,2})-(\d{4})", normalized)
    year_month_match = re.fullmatch(r"(\d{4})-(\d{1,2})", normalized)
    if month_match or year_month_match:
        if year_month_match:
            year, month = int(year_month_match.group(1)), int(year_month_match.group(2))
        else:
            month, year = int(month_match.group(1)), int(month_match.group(2))
        if not 1 <= month <= 12:
            return "SCHEDULE_INVALID"
        start, end = _month_window(year, month)
        return "DUE" if as_of >= start else "UPCOMING"
    for pattern in ("%Y-%m-%d", "%d-%m-%Y", "%d-%m-%y"):
        try:
            scheduled = datetime.strptime(normalized, pattern).date()
            return "DUE" if scheduled <= as_of else "UPCOMING"
        except ValueError:
            continue
    # A month without a year is intentionally rejected to avoid scheduling a
    # future job against the wrong calendar year.
    if re.fullmatch(r"(?:tháng\s*)?\d{1,2}", normalized):
        return "SCHEDULE_REQUIRES_YEAR"
    return "SCHEDULE_INVALID"


def target_schedule_status(target: Agent2ArticleTarget, *, as_of: date) -> str:
    values = target.optimization_schedules
    if not values:
        return "UNSCHEDULED"
    statuses = [_schedule_status(value, as_of) for value in values]
    if any(status == "SCHEDULE_INVALID" for status in statuses):
        return "SCHEDULE_INVALID"
    if any(status == "SCHEDULE_REQUIRES_YEAR" for status in statuses):
        return "SCHEDULE_REQUIRES_YEAR"
    if any(status == "DUE" for status in statuses):
        return "DUE"
    return "UPCOMING"


def scheduled_agent2_targets(
    report: Agent2BriefReport,
    *,
    as_of: date,
    include_unscheduled: bool = False,
) -> list[Agent2ArticleTarget]:
    """Return URL targets due on/before ``as_of`` according to the workbook."""
    selected: list[Agent2ArticleTarget] = []
    for target in report.targets:
        status = target_schedule_status(target, as_of=as_of)
        if status == "DUE" or (include_unscheduled and status == "UNSCHEDULED"):
            selected.append(target)
    return selected


def apply_rank_math_focus_keyword(
    target: Agent2ArticleTarget,
    focus_keyword: str,
    *,
    source: str = "RANK_MATH_READBACK",
) -> Agent2ArticleTarget:
    """Attach an explicitly read-back Focus Keyword; never infer one."""
    value = re.sub(r"\s+", " ", str(focus_keyword or "")).strip()
    if not value:
        raise Agent2BriefError("Rank Math Focus Keyword không được trống")
    target.focus_keyword = value
    parts = [part.strip() for part in re.split(r"[,;\n]+", value) if part.strip()]
    target.focus_keyword_status = "VERIFIED_MULTIPLE_REVIEW" if len(dict.fromkeys(part.casefold() for part in parts)) > 1 else "VERIFIED"
    target.focus_keyword_source = source
    return target


def brief_selection_payload(
    report: Agent2BriefReport,
    target: Agent2ArticleTarget,
    *,
    rule_pack_status: str,
    rule_pack_dir: str,
) -> dict[str, Any]:
    """Create an auditable preflight that remains blocked until GSC mapping is verified."""
    return {
        "status": "GSC_URL_MAPPING_UNVERIFIED",
        "workflow": [
            "READ_AGENT2_KEYWORD_WORKBOOK",
            "GROUP_ROWS_BY_URL",
            "SELECT_EXISTING_ARTICLE",
            "VERIFY_EACH_SHEET1_QUERY_WITH_GSC_QUERY_AND_PAGE_DIMENSIONS",
            "RECORD_GSC_OVERLAP_WITHOUT_CHANGING_SHEET1_URL",
            "TREAT_RANK_MATH_FOCUS_KEYWORD_AS_REFERENCE_ONLY",
            "LOAD_RULE_PACK",
            "RESEARCH_ONLY_ASSIGNED_SHEET1_QUERIES",
            "OPTIMIZE_ONLY_ASSIGNED_SHEET1_QUERIES",
            "TRUST_USER_OUT_OF_TOP_10_FILTER",
            "DO_NOT_ADD_OR_RECLASSIFY_TARGET_QUERIES",
            "BUILD_REVIEWABLE_DIFF",
            "AUDIT_WITHOUT_CMS_WRITE",
        ],
        "source_workbook": report.source_path,
        "source_sha256": report.source_sha256,
        "url_scope": AGENT2_URL_SCOPE,
        "url_scope_rule": "Chỉ xử lý URL thuộc fuwa.com.vn có trong Sheet1; taxonomy WordPress được giữ nguyên.",
        "selected_target": target.as_dict(),
        "target_queries": target.keywords,
        "gsc_url_mapping_status": "GSC_URL_MAPPING_UNVERIFIED",
        "gsc_status_reason": "GSC_NOT_CONFIGURED",
        "rule_pack": {"status": rule_pack_status, "directory": rule_pack_dir},
        "issues": report.issues,
        "no_keyword_inference": True,
        "no_cms_write": True,
    }

