"""Read the approved Agent 1 Content Plan without modifying the workbook."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


DEFAULT_CONTENT_PLAN_PATH = Path(
    "Content plant/FUWA3E_AGENT1_CONTENT_PLAN_SEO_GEO_LICH_07_30_11_2026.xlsx"
)
REQUIRED_SHEET = "01_CONTENT_PLAN"


class ContentPlanError(RuntimeError):
    """Raised when the approved Content Plan cannot be read unambiguously."""


@dataclass(frozen=True)
class ContentPlanPost:
    post_code: str
    publish_date: date
    category: str
    focus_keyword: str
    title: str
    meta_description: str


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _publish_date(value: Any, post_code: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raise ContentPlanError(f"Ngày đăng is missing or invalid for {post_code}")


def _open_plan(project_path: str | Path, workbook_path: str | Path | None) -> tuple[Path, Any, Any, dict[str, int]]:
    project = Path(project_path)
    source = Path(workbook_path) if workbook_path else project / DEFAULT_CONTENT_PLAN_PATH
    if not source.is_absolute():
        source = project / source
    if not source.is_file():
        raise ContentPlanError(f"Content Plan not found: {source}")

    workbook = load_workbook(source, read_only=True, data_only=True)
    if REQUIRED_SHEET not in workbook.sheetnames:
        workbook.close()
        raise ContentPlanError(f"missing required sheet: {REQUIRED_SHEET}")
    sheet = workbook[REQUIRED_SHEET]
    rows = sheet.iter_rows(values_only=True)
    try:
        header_values = next(rows)
    except StopIteration as exc:
        workbook.close()
        raise ContentPlanError(f"sheet {REQUIRED_SHEET} is empty") from exc
    headers = {_text(value): index for index, value in enumerate(header_values) if _text(value)}
    required_headers = {"Ngày đăng", "Mã bài", "Danh mục", "Từ khóa chính"}
    missing = required_headers - set(headers)
    if missing:
        workbook.close()
        raise ContentPlanError(f"Content Plan is missing columns: {sorted(missing)}")
    return source, workbook, rows, headers


def _post_from_row(row: tuple[Any, ...], headers: dict[str, int]) -> ContentPlanPost:
    def value(header: str) -> str:
        index = headers.get(header)
        return _text(row[index]) if index is not None and index < len(row) else ""

    post_code = value("Mã bài")
    if not post_code:
        raise ContentPlanError("Content Plan contains a row without Mã bài")
    focus_keyword = value("Từ khóa chính")
    if not focus_keyword:
        raise ContentPlanError(f"Focus Keyword is empty for {post_code}")
    publish_index = headers["Ngày đăng"]
    return ContentPlanPost(
        post_code=post_code,
        publish_date=_publish_date(row[publish_index] if publish_index < len(row) else None, post_code),
        category=value("Danh mục"),
        focus_keyword=focus_keyword,
        title=value("Tiêu đề (Codex điền)"),
        meta_description=value("Meta description (Codex điền)"),
    )


def load_content_plan_post(
    project_path: str | Path,
    post_code: str,
    *,
    workbook_path: str | Path | None = None,
) -> ContentPlanPost:
    """Load exactly one post row and its Focus Keyword from ``01_CONTENT_PLAN``."""
    _, workbook, rows, headers = _open_plan(project_path, workbook_path)

    matches: list[tuple[Any, ...]] = []
    code_index = headers["Mã bài"]
    for row in rows:
        if row and code_index < len(row) and _text(row[code_index]) == post_code:
            matches.append(row)
    if len(matches) != 1:
        raise ContentPlanError(
            f"expected exactly one Content Plan row for {post_code}; found {len(matches)}"
        )

    result = _post_from_row(matches[0], headers)
    workbook.close()
    return result


def load_content_plan_posts(
    project_path: str | Path,
    *,
    workbook_path: str | Path | None = None,
) -> list[ContentPlanPost]:
    """Load every approved row in Content Plan order without modifying it."""
    _, workbook, rows, headers = _open_plan(project_path, workbook_path)
    codes: set[str] = set()
    posts: list[ContentPlanPost] = []
    code_index = headers["Mã bài"]
    try:
        for row in rows:
            if not row or code_index >= len(row) or not _text(row[code_index]):
                continue
            post = _post_from_row(row, headers)
            if post.post_code in codes:
                raise ContentPlanError(f"duplicate Mã bài in Content Plan: {post.post_code}")
            codes.add(post.post_code)
            posts.append(post)
    finally:
        workbook.close()
    if not posts:
        raise ContentPlanError("Content Plan does not contain any Post rows")
    return posts


def content_plan_manifest_sha256(
    project_path: str | Path,
    posts: list[ContentPlanPost],
    *,
    schedule_time: str,
    workbook_path: str | Path | None = None,
) -> str:
    """Hash the exact approved plan fields and runtime schedule-time policy.

    The value is supplied only in a one-process Production opt-in. It binds a
    batch write to the content-plan version, ordered codes, dates, categories,
    focus keywords, and selected date-only scheduling policy.
    """
    project = Path(project_path)
    source = Path(workbook_path) if workbook_path else project / DEFAULT_CONTENT_PLAN_PATH
    if not source.is_absolute():
        source = project / source
    if not source.is_file():
        raise ContentPlanError(f"Content Plan not found: {source}")
    payload = {
        "workbook_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "schedule_time": schedule_time,
        "posts": [
            {
                "post_code": post.post_code,
                "publish_date": post.publish_date.isoformat(),
                "category": post.category,
                "focus_keyword": post.focus_keyword,
            }
            for post in posts
        ],
    }
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def focus_keyword_for_post(
    project_path: str | Path,
    post_code: str,
    *,
    workbook_path: str | Path | None = None,
) -> str:
    """Return the unmodified Focus Keyword assigned to one Agent 1 post."""
    return load_content_plan_post(project_path, post_code, workbook_path=workbook_path).focus_keyword
