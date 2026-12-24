"""Synchronise verified Agent 2 WordPress readbacks into the control workbook.

The user-facing workbook is the source of truth.  JSON/package files remain
audit artifacts, but a Publisher run is not complete until this module has
written the verified Post ID and status to the workbook.
"""

from __future__ import annotations

import argparse
import json
import re
from copy import copy
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from openpyxl import load_workbook
    from openpyxl.styles import PatternFill
except ImportError as exc:  # pragma: no cover - environment-specific dependency
    raise RuntimeError("Workbook sync requires openpyxl") from exc


WP_HEADERS = [
    "STT", "THỜI GIAN", "URL BÀI VIẾT", "BACKLINK", "NGƯỜI THỰC HIỆN",
    "NGƯỜI CHECK", "MÃ BÀI", "TỪ KHÓA CHÍNH", "GÓC NHÌN RIÊNG", "TRẠNG THÁI",
    "WP POST ID", "SỐ KÝ TỰ", "ANCHOR THỰC TẾ", "REL LINK", "THÁNG TRIỂN KHAI",
    "CHỌN VIẾT?", "DUYỆT DRAFT", "DUYỆT PUBLISH", "GHI CHÚ / QA", "XÁC MINH LÚC",
]

ALLOCATION_HEADERS = [
    "INSTANCE ID", "CAMPAIGN ID", "NGÀY DỰ KIẾN", "THỜI GIAN LÊN LỊCH",
    "MÃ BÀI", "URL SEO ĐÍCH", "TARGET STATUS", "TRẠNG THÁI", "WP POST ID",
    "PERMALINK", "GHI CHÚ",
]


def _as_text(value: Any) -> str:
    return "" if value is None else str(value)


def _month(value: str | None) -> str:
    if not value:
        return ""
    return value[:7]


def _pretty_time(value: str | None) -> str:
    if not value:
        return ""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value
    return parsed.strftime("%Y-%m-%d %H:%M %z").replace("+0700", "+07:00")


def _planned_permalink(readback: dict[str, Any]) -> str:
    """Build the user-facing slug URL for a future/draft post.

    A preview URL, editor URL, or ``?p=ID`` is not a backlink.  Until the
    post is public, the workbook may carry the planned slug URL only when the
    package/readback provides an explicit slug.
    """
    slug = _as_text(readback.get("slug")).strip().strip("/")
    if not slug:
        return ""
    return f"https://nepsongxanh.wordpress.com/{slug}/"


def _copy_row_style(ws: Any, source_row: int, target_row: int) -> None:
    for column in range(1, ws.max_column + 1):
        source = ws.cell(source_row, column)
        target = ws.cell(target_row, column)
        if source.has_style:
            target._style = copy(source._style)
        if source.number_format:
            target.number_format = source.number_format
        if source.alignment:
            target.alignment = copy(source.alignment)
        if source.protection:
            target.protection = copy(source.protection)


def _find_header_row(ws: Any, header: str, preferred: int = 2) -> int:
    for row in range(1, min(ws.max_row, 10) + 1):
        if _as_text(ws.cell(row, 1).value).strip() == header:
            return row
    return preferred


def _next_data_row(ws: Any, header_row: int) -> int:
    for row in range(header_row + 1, ws.max_row + 2):
        if all(ws.cell(row, col).value is None for col in range(1, 21)):
            return row
    return ws.max_row + 1


def _find_wp_row(ws: Any, post_id: int, source_row: int | None) -> int | None:
    if source_row and source_row > 2:
        return source_row
    for row in range(3, ws.max_row + 1):
        if str(ws.cell(row, 11).value or "") == str(post_id):
            return row
    return None


def _set_wp_row(ws: Any, readback: dict[str, Any], row: int, *, stt: int) -> None:
    status = _as_text(readback.get("status")).casefold()
    workflow_status = _as_text(readback.get("workflow_status")).strip().upper()
    if status == "publish":
        display_status = "PUBLISHED_VERIFIED"
        backlink = readback.get("public_permalink") or readback.get("backlink") or readback.get("permalink") or ""
        public_time = _pretty_time(readback.get("publish_at") or readback.get("date"))
    elif status == "future":
        display_status = "SCHEDULED_VERIFIED"
        backlink = readback.get("backlink") or readback.get("planned_permalink") or _planned_permalink(readback)
        public_time = ""
    elif status == "draft":
        display_status = "DRAFT_CREATED"
        # A Draft does not have a public backlink. Keep the public backlink
        # column empty until a future/publish readback supplies a planned or
        # public permalink.
        backlink = ""
        public_time = ""
    else:
        display_status = _as_text(readback.get("operation") or status).upper() or "READBACK_VERIFIED"
        backlink = readback.get("permalink") or ""
        public_time = ""
    if workflow_status:
        display_status = workflow_status

    existing_stt = ws.cell(row, 1).value
    ws.cell(row, 1).value = existing_stt if existing_stt is not None else stt
    values = {
        2: public_time,
        3: readback.get("target_url") or "",
        4: backlink,
        5: readback.get("operator") or "Claude Agent 2",
        6: readback.get("reviewer") or "User-authorized",
        7: readback.get("post_code") or "",
        8: readback.get("anchor") or "",
        9: readback.get("angle") or "",
        10: display_status,
        11: readback.get("post_id"),
        12: f"{readback['word_count']:,} từ" if readback.get("word_count") else "",
        13: readback.get("anchor") or "",
        14: readback.get("rel") or "",
        15: _month(readback.get("verified_at") or readback.get("publish_at") or readback.get("scheduled_at")),
        16: "YES",
        17: readback.get("draft_approval") or "DA_DUYET",
        18: readback.get("publish_approval") or "DA_DUYET",
        19: readback.get("qa_summary") or "GET readback verified; credentials not recorded",
        20: _pretty_time(readback.get("verified_at")) or _as_text(readback.get("verified_at")),
    }
    for column, value in values.items():
        ws.cell(row, column).value = value


def _group_wp_rows(ws: Any, header_row: int) -> dict[str, Any]:
    """Keep every backlink instance for one Agent 1 post in adjacent rows."""
    data_rows = [
        row
        for row in range(header_row + 1, ws.max_row + 1)
        if any(ws.cell(row, column).value is not None for column in range(1, 21))
    ]

    def sort_key(row: int) -> tuple[int, int, int]:
        code = _as_text(ws.cell(row, 7).value).strip().upper()
        match = re.search(r"(\d+)$", code)
        if match:
            return (0, int(match.group(1)), row)
        return (1, 0, row)

    ordered_rows = sorted(data_rows, key=sort_key)
    if ordered_rows != data_rows:
        snapshots = {
            row: [ws.cell(row, column).value for column in range(1, 21)]
            for row in data_rows
        }
        for destination, source in zip(data_rows, ordered_rows):
            for column, value in enumerate(snapshots[source], start=1):
                ws.cell(destination, column).value = value

    for index, row in enumerate(data_rows, start=1):
        ws.cell(row, 1).value = index

    groups: dict[str, list[int]] = {}
    for row in data_rows:
        code = _as_text(ws.cell(row, 7).value).strip()
        if code:
            groups.setdefault(code, []).append(row)
    return {
        "reordered": ordered_rows != data_rows,
        "groups": {code: rows for code, rows in groups.items()},
    }


def _sync_allocation_sheet(wb: Any, allocation: dict[str, Any]) -> None:
    if "MONTHLY_ALLOCATION" in wb.sheetnames:
        del wb["MONTHLY_ALLOCATION"]
    ws = wb.create_sheet("MONTHLY_ALLOCATION")
    ws.append(ALLOCATION_HEADERS)
    for cell in ws[1]:
        cell.fill = PatternFill("solid", fgColor="D9EAF7")
        cell.font = copy(wb["WP"].cell(2, 1).font)
    for instance in allocation.get("instances", []):
        ws.append([
            instance.get("instance_id"),
            instance.get("campaign_id"),
            instance.get("planned_date"),
            instance.get("planned_schedule_at"),
            instance.get("post_code"),
            instance.get("target_url"),
            instance.get("target_status_at_plan"),
            instance.get("status"),
            instance.get("wp_post_id"),
            instance.get("permalink"),
            instance.get("note"),
        ])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    widths = [36, 20, 14, 25, 12, 70, 16, 22, 14, 60, 100]
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[chr(64 + index)].width = width


def sync_workbook(workbook_path: Path, allocation_path: Path, readback_path: Path) -> dict[str, Any]:
    workbook_path = workbook_path.resolve()
    allocation_path = allocation_path.resolve()
    readback_path = readback_path.resolve()
    allocation = json.loads(allocation_path.read_text(encoding="utf-8"))
    readbacks_payload = json.loads(readback_path.read_text(encoding="utf-8"))
    readbacks = readbacks_payload.get("readbacks", readbacks_payload if isinstance(readbacks_payload, list) else [])
    if not isinstance(readbacks, list):
        raise ValueError("readback file must contain a readbacks list")

    allocation_updates = []
    for readback in readbacks:
        instance_id = _as_text(readback.get("instance_id")).strip()
        post_id = int(readback["post_id"])
        instance = next(
            (
                item
                for item in allocation.get("instances", [])
                if (instance_id and item.get("instance_id") == instance_id)
                or (not instance_id and str(item.get("wp_post_id") or "") == str(post_id))
            ),
            None,
        )
        if instance is None:
            continue
        raw_status = _as_text(readback.get("status")).casefold()
        mapped_status = {
            "publish": "PUBLISHED_VERIFIED",
            "future": "SCHEDULED_VERIFIED",
            "draft": "DRAFT_CREATED",
        }.get(raw_status, _as_text(readback.get("operation") or raw_status).upper())
        instance["status"] = _as_text(readback.get("workflow_status")).strip().upper() or mapped_status
        instance["wp_post_id"] = post_id
        instance["permalink"] = (
            readback.get("public_permalink")
            or readback.get("backlink")
            or readback.get("permalink")
            or _planned_permalink(readback)
        )
        instance["note"] = readback.get("qa_summary") or instance.get("note") or "GET readback verified"
        allocation_updates.append({"instance_id": instance.get("instance_id"), "status": instance["status"]})

    if allocation_updates:
        allocation_path.write_text(
            json.dumps(allocation, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    wb = load_workbook(workbook_path)
    if "WP" not in wb.sheetnames:
        raise ValueError("control workbook is missing the WP sheet")
    ws = wb["WP"]
    header_row = _find_header_row(ws, "STT")
    if header_row != 2:
        raise ValueError("control workbook WP header row is not row 2")
    # Keep the user-facing column name stable even when an older workbook
    # still calls it PERMALINK/PERMARKLINK.
    ws.cell(header_row, 4).value = WP_HEADERS[3]

    synced = []
    for index, readback in enumerate(readbacks, start=1):
        post_id = int(readback["post_id"])
        row = _find_wp_row(ws, post_id, readback.get("source_row"))
        if row is None:
            row = _next_data_row(ws, header_row)
            template_row = row - 1 if row > 3 else 3
            _copy_row_style(ws, template_row, row)
        _set_wp_row(ws, readback, row, stt=row - header_row)
        synced.append({"post_id": post_id, "row": row, "status": ws.cell(row, 10).value})

    grouping = _group_wp_rows(ws, header_row)
    _sync_allocation_sheet(wb, allocation)
    wb.save(workbook_path)
    return {
        "workbook": str(workbook_path),
        "synced": synced,
        "grouping": grouping,
        "allocation_rows": len(allocation.get("instances", [])),
        "allocation_updates": allocation_updates,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sync verified Agent 2 WP readbacks to the control workbook")
    parser.add_argument("--workbook", required=True, type=Path)
    parser.add_argument("--allocation", required=True, type=Path)
    parser.add_argument("--readbacks", required=True, type=Path)
    args = parser.parse_args(argv)
    result = sync_workbook(args.workbook, args.allocation, args.readbacks)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
