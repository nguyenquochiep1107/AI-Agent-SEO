"""Build the two-sheet Agent 2 keyword and optimization-tracking workbook."""

from __future__ import annotations

import json
import re
import os
from tempfile import NamedTemporaryFile
from copy import copy
from datetime import date
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .agent2_brief import Agent2ArticleTarget, load_agent2_keyword_map, target_schedule_status
from .focus_keyword_selection import FocusKeywordSelection
from .rank_math import resolve_target_focus_keyword
from .security import sha256_file
from .wordpress_rank_math import WordPressRankMathProvider


TRACKING_SHEET = "Sheet2_Theo_doi"
INPUT_SHEET = "Sheet1_Input"

BASE_HEADERS = [
    "STT",
    "URL bài sửa",
    "Topic",
    "Focus Keyword (Rank Math)",
    "Trạng thái GSC query–URL",
    "Keyword chính cũ (tham khảo)",
    "Query mục tiêu từ Sheet1",
    "Volume theo từng query (Sheet1)",
    "Lịch tối ưu",
    "Trạng thái lịch",
    "Trạng thái công việc",
]
ROUND_HEADERS = [
    "Ngày tối ưu",
    "Title, Des",
    "Liên kết nội bộ trong bài viết",
    "Content",
    "Cụm truy vấn từ GSC",
    "Cụm truy vấn thêm sau khi check GSC",
    "Section đã sửa",
    "Thay đổi cụ thể",
    "Evidence / nguồn",
    "Candidate / version",
]
PERFORMANCE_HEADERS = [
    "Kỳ GSC trước",
    "Clicks trước",
    "Impressions trước",
    "CTR trước",
    "Vị trí trước",
    "Kỳ GSC sau",
    "Clicks sau",
    "Impressions sau",
    "CTR sau",
    "Vị trí sau",
    "Δ Clicks",
    "Δ Impressions",
    "Δ CTR",
    "Δ Vị trí",
    "Nhận xét hiệu suất",
]
OPS_HEADERS = [
    "QA",
    "Backup",
    "Diff",
    "CMS write",
    "Rollback",
    "Ngày cập nhật tracker",
    "Ghi chú",
    "Legacy: Rank Math Focus Selection (deprecated)",
    "Legacy: Focus Keyword đã chọn (deprecated)",
    "Legacy: Điểm Rank Math ứng viên",
    "Legacy: Điểm Rank Math cao nhất",
    "Legacy: Nguồn điểm Rank Math",
    "Legacy: Ngày chọn Focus Keyword",
    "Legacy: Volume ứng viên Sheet1",
    "Legacy: Volume keyword đã chọn",
]

GROUPS = [
    ("Thông tin chuẩn hóa", len(BASE_HEADERS), "1F4E78"),
    ("Tối ưu lần 1", len(ROUND_HEADERS), "C55A11"),
    ("Hiệu suất sau lần 1", len(PERFORMANCE_HEADERS), "548235"),
    ("Tối ưu lần 2", len(ROUND_HEADERS), "C55A11"),
    ("Hiệu suất sau lần 2", len(PERFORMANCE_HEADERS), "548235"),
    ("Audit & vận hành", len(OPS_HEADERS), "7030A0"),
]

ALL_HEADERS = BASE_HEADERS + ROUND_HEADERS + PERFORMANCE_HEADERS + ROUND_HEADERS + PERFORMANCE_HEADERS + OPS_HEADERS

OPS_START_COLUMN = len(BASE_HEADERS) + (2 * len(ROUND_HEADERS)) + (2 * len(PERFORMANCE_HEADERS)) + 1
OPS_NOTE_COLUMN = OPS_START_COLUMN + OPS_HEADERS.index("Ghi chú")
FOCUS_SELECTION_COLUMN = OPS_START_COLUMN + OPS_HEADERS.index("Legacy: Rank Math Focus Selection (deprecated)")
SELECTED_FOCUS_COLUMN = OPS_START_COLUMN + OPS_HEADERS.index("Legacy: Focus Keyword đã chọn (deprecated)")
FOCUS_SCORES_COLUMN = OPS_START_COLUMN + OPS_HEADERS.index("Legacy: Điểm Rank Math ứng viên")
FOCUS_MAX_SCORE_COLUMN = OPS_START_COLUMN + OPS_HEADERS.index("Legacy: Điểm Rank Math cao nhất")
FOCUS_SCORE_SOURCE_COLUMN = OPS_START_COLUMN + OPS_HEADERS.index("Legacy: Nguồn điểm Rank Math")
FOCUS_SELECTED_DATE_COLUMN = OPS_START_COLUMN + OPS_HEADERS.index("Legacy: Ngày chọn Focus Keyword")
FOCUS_VOLUME_LIST_COLUMN = OPS_START_COLUMN + OPS_HEADERS.index("Legacy: Volume ứng viên Sheet1")
FOCUS_SELECTED_VOLUME_COLUMN = OPS_START_COLUMN + OPS_HEADERS.index("Legacy: Volume keyword đã chọn")

HEADER_FILL = PatternFill("solid", fgColor="F2C230")
SUBHEADER_FILL = PatternFill("solid", fgColor="FFF2CC")
WHITE_FONT = Font(color="FFFFFF", bold=True)
HEADER_FONT = Font(color="000000", bold=True)
THIN_BORDER = Border(
    left=Side(style="thin", color="D9E1F2"),
    right=Side(style="thin", color="D9E1F2"),
    top=Side(style="thin", color="D9E1F2"),
    bottom=Side(style="thin", color="D9E1F2"),
)


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _unique_lines(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        clean = _text(value)
        key = clean.casefold()
        if clean and key not in seen:
            seen.add(key)
            result.append(clean)
    return result


def _split_keyword_text(value: Any, *, commas: bool = False) -> list[str]:
    text = _text(value)
    if not text:
        return []
    separators = r"[,;\n]+" if commas else r"[;\n]+"
    return [part.strip() for part in re.split(separators, text) if part.strip()]


def _keyword_key(value: Any) -> str:
    return re.sub(r"\s+", " ", _text(value)).casefold()


def _copy_cell(source, target) -> None:
    target.value = source.value
    if source.has_style:
        target._style = copy(source._style)
    target.number_format = source.number_format
    target.alignment = copy(source.alignment)
    target.protection = copy(source.protection)
    if source.hyperlink:
        target._hyperlink = copy(source.hyperlink)
    if source.comment:
        target.comment = copy(source.comment)


def _normalize_url(value: Any) -> str:
    return _text(value).rstrip("/")


def _extract_tracking_rows(sheet) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    is_agent2_tracking = _text(sheet.cell(row=2, column=4).value).casefold() == "focus keyword (rank math)"
    for row in range(3, sheet.max_row + 1):
        url = _normalize_url(sheet.cell(row=row, column=2).value)
        if not url:
            continue
        if is_agent2_tracking:
            rows[url] = {
                "existing_values": [sheet.cell(row=row, column=column).value for column in range(1, len(ALL_HEADERS) + 1)],
                "topic": _text(sheet.cell(row=row, column=3).value),
                "legacy_primary": _text(sheet.cell(row=row, column=6).value),
                "legacy_secondary": _text(sheet.cell(row=row, column=7).value),
                "round1": [],
                "round2": [],
            }
        else:
            rows[url] = {
                "topic": "",
                "legacy_primary": _text(sheet.cell(row=row, column=3).value),
                "legacy_secondary": _text(sheet.cell(row=row, column=4).value),
                "round1": [
                    sheet.cell(row=row, column=10).value,
                    sheet.cell(row=row, column=5).value,
                    sheet.cell(row=row, column=6).value,
                    sheet.cell(row=row, column=7).value,
                    sheet.cell(row=row, column=8).value,
                    sheet.cell(row=row, column=9).value,
                ],
                "round2": [
                    sheet.cell(row=row, column=15).value,
                    sheet.cell(row=row, column=11).value,
                    sheet.cell(row=row, column=12).value,
                    sheet.cell(row=row, column=13).value,
                    sheet.cell(row=row, column=14).value,
                ],
            }
    return rows


def _load_existing_tracking_rows(input_path: str | Path) -> dict[str, dict[str, Any]]:
    workbook = load_workbook(input_path, data_only=False)
    if TRACKING_SHEET not in workbook.sheetnames:
        workbook.close()
        return {}
    rows = _extract_tracking_rows(workbook[TRACKING_SHEET])
    workbook.close()
    return rows


def _prepare_input_sheet(workbook, *, input_sheet: str | None = None):
    sheet = workbook[input_sheet or workbook.sheetnames[0]]
    if sheet.title != INPUT_SHEET:
        sheet.title = INPUT_SHEET
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(max(sheet.max_column, 6))}{sheet.max_row}"
    sheet.sheet_view.showGridLines = False
    for cell in sheet[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    sheet.row_dimensions[1].height = 30
    comments = {
        "Lịch tối ưu": "Bắt buộc dùng YYYY-MM-DD hoặc YYYY-MM. Không dùng cột Tháng 11 làm lịch.",
        "Từ khóa": "Mỗi dòng một từ khóa. Các dòng trùng URL sẽ được gom ở Sheet2.",
        "URL": "URL bài viết hiện có cần tối ưu; không nhập URL mới.",
        "Tháng 11": "Dữ liệu thứ hạng/đối chiếu, không phải lịch tối ưu.",
    }
    for cell in sheet[1]:
        if cell.value in comments:
            cell.comment = Comment(comments[cell.value], "SEO Agent 2")
    return sheet


def _set_group_header(sheet, start: int, width: int, title: str, color: str) -> None:
    end = start + width - 1
    sheet.merge_cells(start_row=1, start_column=start, end_row=1, end_column=end)
    cell = sheet.cell(row=1, column=start, value=title)
    cell.fill = PatternFill("solid", fgColor=color)
    cell.font = WHITE_FONT
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for column in range(start, end + 1):
        sheet.cell(row=1, column=column).fill = PatternFill("solid", fgColor=color)
        sheet.cell(row=1, column=column).border = THIN_BORDER


def _build_tracking_sheet(workbook, targets: list[Agent2ArticleTarget], legacy: dict[str, dict[str, Any]], *, as_of: date) -> Any:
    if TRACKING_SHEET in workbook.sheetnames:
        del workbook[TRACKING_SHEET]
    sheet = workbook.create_sheet(TRACKING_SHEET)
    sheet.sheet_view.showGridLines = False
    sheet.freeze_panes = "A3"
    sheet.row_dimensions[1].height = 26
    sheet.row_dimensions[2].height = 54

    offset = 1
    for title, width, color in GROUPS:
        _set_group_header(sheet, offset, width, title, color)
        offset += width
    for index, header in enumerate(ALL_HEADERS, start=1):
        cell = sheet.cell(row=2, column=index, value=header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER

    for row_index, target in enumerate(targets, start=3):
        url = _normalize_url(target.url)
        old = legacy.get(url, {})
        keywords = _unique_lines(target.keywords)
        old_primary = _text(old.get("legacy_primary"))
        old_secondary = _text(old.get("legacy_secondary"))
        topic = "; ".join(target.topics)
        schedules = target.optimization_schedules
        schedule = schedules[0] if schedules else None
        schedule_status = target_schedule_status(target, as_of=as_of) if schedules else "UNSCHEDULED"
        focus_parts = _unique_lines(_split_keyword_text(target.focus_keyword, commas=True))
        existing_values = old.get("existing_values", [])
        for column, value in enumerate(existing_values, start=1):
            sheet.cell(row=row_index, column=column, value=value)
        focus_status = "GSC_URL_MAPPING_UNVERIFIED"
        existing_focus = _text(existing_values[3]) if len(existing_values) > 3 else ""
        existing_focus_status = _text(existing_values[4]) if len(existing_values) > 4 else ""
        existing_job_status = _text(existing_values[10]) if len(existing_values) > 10 else ""
        values = {
            1: row_index - 2,
            2: url,
            3: topic,
            4: ", ".join(focus_parts) or existing_focus,
            5: focus_status if focus_parts else (existing_focus_status or focus_status),
            6: old_primary,
            7: "\n".join(keywords),
            8: "\n".join(
                f"{row.keyword}: {_text(row.volume)}"
                for row in target.keyword_rows
                if _text(row.volume)
            ),
            9: schedule,
            10: schedule_status,
            11: existing_job_status or ("ĐÃ CÓ DỮ LIỆU CŨ" if old else "CHỜ XỬ LÝ"),
        }
        for column, value in values.items():
            sheet.cell(row=row_index, column=column, value=value)
        note_column = OPS_NOTE_COLUMN
        if not sheet.cell(row=row_index, column=note_column).value:
            sheet.cell(
                row=row_index,
                column=note_column,
                value="Danh sách query mục tiêu lấy nguyên từ Sheet1. Cần xác minh từng cặp query–URL bằng GSC trước khi tạo candidate.",
            )

        round1_start = len(BASE_HEADERS) + 1
        legacy_round1 = old.get("round1", [])
        if legacy_round1:
            # Legacy order is date, Title/Des, internal links, Content, GSC, added GSC.
            for index, value in enumerate(legacy_round1, start=round1_start):
                sheet.cell(row=row_index, column=index, value=value)
        round2_start = len(BASE_HEADERS) + len(ROUND_HEADERS) + len(PERFORMANCE_HEADERS) + 1
        legacy_round2 = old.get("round2", [])
        if legacy_round2:
            # Legacy order is date, Title/Des, internal links, Content, GSC.
            for index, value in enumerate(legacy_round2, start=round2_start):
                sheet.cell(row=row_index, column=index, value=value)

        tracker_date_column = OPS_START_COLUMN + OPS_HEADERS.index("Ngày cập nhật tracker")
        sheet.cell(row=row_index, column=tracker_date_column, value=None)
        for column in range(1, len(ALL_HEADERS) + 1):
            cell = sheet.cell(row=row_index, column=column)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = THIN_BORDER
            if column in {9, round1_start, round2_start, tracker_date_column}:
                cell.number_format = "yyyy-mm-dd"

        # Performance delta formulas remain blank until the user enters both snapshots.
        first_perf = len(BASE_HEADERS) + len(ROUND_HEADERS) + 1
        first_before_clicks = get_column_letter(first_perf + 1)
        first_after_clicks = get_column_letter(first_perf + 6)
        first_before_impressions = get_column_letter(first_perf + 2)
        first_after_impressions = get_column_letter(first_perf + 7)
        first_before_ctr = get_column_letter(first_perf + 3)
        first_after_ctr = get_column_letter(first_perf + 8)
        first_before_position = get_column_letter(first_perf + 4)
        first_after_position = get_column_letter(first_perf + 9)
        sheet.cell(row=row_index, column=first_perf + 10, value=f'=IF(OR({first_before_clicks}{row_index}="",{first_after_clicks}{row_index}=""),"",{first_after_clicks}{row_index}-{first_before_clicks}{row_index})')
        sheet.cell(row=row_index, column=first_perf + 11, value=f'=IF(OR({first_before_impressions}{row_index}="",{first_after_impressions}{row_index}=""),"",{first_after_impressions}{row_index}-{first_before_impressions}{row_index})')
        sheet.cell(row=row_index, column=first_perf + 12, value=f'=IF(OR({first_before_ctr}{row_index}="",{first_after_ctr}{row_index}=""),"",{first_after_ctr}{row_index}-{first_before_ctr}{row_index})')
        sheet.cell(row=row_index, column=first_perf + 13, value=f'=IF(OR({first_before_position}{row_index}="",{first_after_position}{row_index}=""),"",{first_before_position}{row_index}-{first_after_position}{row_index})')

        second_perf = round2_start + len(ROUND_HEADERS)
        second_before_clicks = get_column_letter(second_perf + 1)
        second_after_clicks = get_column_letter(second_perf + 6)
        second_before_impressions = get_column_letter(second_perf + 2)
        second_after_impressions = get_column_letter(second_perf + 7)
        second_before_ctr = get_column_letter(second_perf + 3)
        second_after_ctr = get_column_letter(second_perf + 8)
        second_before_position = get_column_letter(second_perf + 4)
        second_after_position = get_column_letter(second_perf + 9)
        sheet.cell(row=row_index, column=second_perf + 10, value=f'=IF(OR({second_before_clicks}{row_index}="",{second_after_clicks}{row_index}=""),"",{second_after_clicks}{row_index}-{second_before_clicks}{row_index})')
        sheet.cell(row=row_index, column=second_perf + 11, value=f'=IF(OR({second_before_impressions}{row_index}="",{second_after_impressions}{row_index}=""),"",{second_after_impressions}{row_index}-{second_before_impressions}{row_index})')
        sheet.cell(row=row_index, column=second_perf + 12, value=f'=IF(OR({second_before_ctr}{row_index}="",{second_after_ctr}{row_index}=""),"",{second_after_ctr}{row_index}-{second_before_ctr}{row_index})')
        sheet.cell(row=row_index, column=second_perf + 13, value=f'=IF(OR({second_before_position}{row_index}="",{second_after_position}{row_index}=""),"",{second_before_position}{row_index}-{second_after_position}{row_index})')

    widths = {
        1: 8, 2: 38, 3: 24, 4: 28, 5: 24, 6: 28, 7: 42, 8: 16, 9: 15, 10: 18, 11: 22,
    }
    for column in range(12, len(ALL_HEADERS) + 1):
        header = ALL_HEADERS[column - 1]
        widths[column] = 23 if header in {"Thay đổi cụ thể", "Evidence / nguồn", "Ghi chú", "Nhận xét hiệu suất"} else 17
    for column, width in widths.items():
        sheet.column_dimensions[get_column_letter(column)].width = width

    last_row = max(2, 2 + len(targets))
    sheet.auto_filter.ref = f"A2:{get_column_letter(len(ALL_HEADERS))}{last_row}"
    sheet.print_title_rows = "1:2"

    focus_validation = DataValidation(type="list", formula1='"GSC_URL_MAPPING_UNVERIFIED,URL_MAPPING_CONFLICT,MAPPING_VERIFIED,GSC_URL_MAPPING_VERIFIED"', allow_blank=True)
    focus_selection_validation = DataValidation(type="list", formula1='"RANK_MATH_SCORE_UNAVAILABLE,RANK_MATH_SCORE_INCOMPLETE,RANK_MATH_SCORE_TIE_REVIEW,RANK_MATH_SINGLE_FOCUS_SELECTED,ALREADY_SINGLE_FOCUS_KEYWORD,SHEET1_VOLUME_INCOMPLETE,SHEET1_VOLUME_TIE_REVIEW,SHEET1_VOLUME_CONFLICT,SHEET1_VOLUME_SINGLE_FOCUS_SELECTED"', allow_blank=True)
    job_validation = DataValidation(type="list", formula1='"CHỜ XỬ LÝ,ĐANG NGHIÊN CỨU,CHỜ DUYỆT,FIXTURE_DRY_RUN,ĐÃ GHI WP,ROLLED BACK,BLOCKED"', allow_blank=True)
    yes_no_validation = DataValidation(type="list", formula1='"TRUE,FALSE,ĐÃ,CHƯA"', allow_blank=True)
    for validation in (focus_validation, focus_selection_validation, job_validation, yes_no_validation):
        sheet.add_data_validation(validation)
    focus_validation.add(f"E3:E{last_row}")
    focus_selection_validation.add(f"{get_column_letter(FOCUS_SELECTION_COLUMN)}3:{get_column_letter(FOCUS_SELECTION_COLUMN)}{last_row}")
    job_validation.add(f"K3:K{last_row}")
    for column in (13, 14, 15, 16, 17, 38, 39, 40, 41, 42, OPS_START_COLUMN, OPS_START_COLUMN + 1, OPS_START_COLUMN + 2, OPS_START_COLUMN + 3, OPS_START_COLUMN + 4):
        yes_no_validation.add(f"{get_column_letter(column)}3:{get_column_letter(column)}{last_row}")

    sheet.conditional_formatting.add(
        f"K3:K{last_row}",
        FormulaRule(formula=[f'$K3="BLOCKED"'], fill=PatternFill("solid", fgColor="F4CCCC")),
    )
    sheet.conditional_formatting.add(
        f"E3:E{last_row}",
        FormulaRule(formula=[f'$E3="GSC_URL_MAPPING_UNVERIFIED"'], fill=PatternFill("solid", fgColor="FFF2CC")),
    )
    comments = {
        4: "Rank Math Focus Keyword chỉ để tham khảo; không dùng để thêm, bỏ hoặc chọn query mục tiêu.",
        5: "Trạng thái xác minh mapping từng query–URL qua GSC query + page. Hiện mặc định chưa xác minh.",
        6: "Giá trị legacy được giữ để tham khảo, không phải phạm vi mục tiêu của đợt tối ưu hiện tại.",
        7: "Danh sách query mục tiêu lấy nguyên từ Sheet1; không tự thêm/bớt hoặc phân loại lại.",
        8: "Volume được ghi theo từng query từ Sheet1, không dùng để chọn query chính.",
        18: "Mô tả cụ thể section/đoạn nào đã sửa, thêm, giữ nguyên hoặc loại bỏ.",
        19: "Ghi evidence ID và URL nguồn; không ghi claim không có nguồn.",
        OPS_START_COLUMN + 3: "Chỉ ghi CONTENT_WRITE_VERIFIED sau khi có receipt và GET readback xác minh.",
        FOCUS_SELECTION_COLUMN: "Cột legacy, không dùng trong quy trình hiện tại; Sheet1 là danh sách query mục tiêu.",
        SELECTED_FOCUS_COLUMN: "Cột legacy, không dùng để chọn query mục tiêu hoặc thay đổi Rank Math.",
        FOCUS_SCORES_COLUMN: "Cột legacy từ thử nghiệm chọn Rank Math; không tham gia quy trình hiện tại.",
    }
    for column, comment in comments.items():
        sheet.cell(row=2, column=column).comment = Comment(comment, "SEO Agent 2")
    return sheet


def build_agent2_tracking_workbook(
    input_path: str | Path,
    output_path: str | Path,
    *,
    template_path: str | Path | None = None,
    sheet: str | None = None,
    as_of: date | None = None,
    rank_math_map_path: str | Path | None = None,
    wp_env_file: str | Path | None = None,
    reset_tracking: bool = False,
) -> dict[str, Any]:
    """Normalize only the first input sheet and create/update the tracking sheet.

    ``template_path`` is retained for CLI compatibility, but its rows are never
    imported. The workbook supplied by the user is a layout reference only.
    """

    input_file = Path(input_path)
    output_file = Path(output_path)
    report = load_agent2_keyword_map(input_file, sheet=sheet)
    existing_tracking = _load_existing_tracking_rows(input_file)
    input_urls = {_normalize_url(target.url) for target in report.targets}
    legacy = {} if reset_tracking else {url: record for url, record in existing_tracking.items() if url in input_urls}
    if as_of is None:
        as_of = date.today()

    if rank_math_map_path and wp_env_file:
        raise ValueError("Chỉ dùng một trong --rank-math-map hoặc --wp-env-file")
    focus_map: dict[str, str] = {}
    if rank_math_map_path:
        focus_map = json.loads(Path(rank_math_map_path).read_text(encoding="utf-8"))
        focus_map = {_normalize_url(key): _text(value) for key, value in focus_map.items() if _text(value)}
    provider = WordPressRankMathProvider.from_env_file(wp_env_file) if wp_env_file else None
    for target in report.targets:
        normalized_target_url = _normalize_url(target.url)
        if normalized_target_url in focus_map:
            target.focus_keyword = focus_map[normalized_target_url]
            target.focus_keyword_status = "VERIFIED"
        elif provider is not None:
            resolution = resolve_target_focus_keyword(target, provider)
            if resolution.status != "VERIFIED":
                target.focus_keyword_status = resolution.status

    tracking_targets = list(report.targets)

    source_workbook = load_workbook(input_file)
    input_sheet = _prepare_input_sheet(source_workbook, input_sheet=sheet)
    tracking_sheet = _build_tracking_sheet(source_workbook, tracking_targets, legacy, as_of=as_of)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    source_workbook.save(output_file)
    return {
        "status": "TRACKING_WORKBOOK_READY",
        "input_workbook": str(input_file),
        "output_workbook": str(output_file),
        "source_sha256": sha256_file(str(input_file)),
        "input_sheet": input_sheet.title,
        "tracking_sheet": tracking_sheet.title,
        "target_count": len(report.targets),
        "tracking_row_count": len(tracking_targets),
        "preserved_tracking_url_count": len(legacy),
        "template_data_imported": False,
        "tracking_reset": reset_tracking,
        "rank_math_reference_status": "READ_FROM_MAP" if focus_map else ("READ_FROM_WORDPRESS_GET_ONLY" if provider else "NOT_READ"),
        "gsc_url_mapping_status": "GSC_URL_MAPPING_UNVERIFIED",
        "no_cms_write": True,
        "next_action": "Xác minh từng cặp query–URL trong Sheet1 bằng dữ liệu GSC query + page trước khi tạo candidate.",
    }


def mark_agent2_tracker_after_write(
    workbook_path: str | Path,
    *,
    url: str,
    write_result: dict[str, Any],
    candidate_path: str | Path,
    changed_fields: set[str] | None = None,
    field_details: dict[str, str] | None = None,
    optimized_at: date | None = None,
) -> dict[str, Any]:
    """Mark one optimization round only after a verified CMS content write."""

    if write_result.get("status") != "CONTENT_WRITE_VERIFIED":
        raise ValueError("Chỉ được đánh dấu Sheet2 sau khi CMS trả CONTENT_WRITE_VERIFIED")
    workbook_file = Path(workbook_path)
    workbook = load_workbook(workbook_file)
    if TRACKING_SHEET not in workbook.sheetnames:
        workbook.close()
        raise ValueError(f"Workbook thiếu sheet {TRACKING_SHEET}")
    sheet = workbook[TRACKING_SHEET]
    normalized_url = _normalize_url(url)
    row_number = next(
        (
            row
            for row in range(3, sheet.max_row + 1)
            if _normalize_url(sheet.cell(row=row, column=2).value) == normalized_url
        ),
        None,
    )
    if row_number is None:
        workbook.close()
        raise ValueError(f"URL chưa có trong Sheet2: {normalized_url}")
    receipt_hash = str(write_result.get("candidate_sha256") or "")
    receipt_marker = f"CONTENT_WRITE_VERIFIED candidate_sha256={receipt_hash}"
    existing_note = _text(sheet.cell(row=row_number, column=OPS_NOTE_COLUMN).value)
    if receipt_hash and receipt_marker in existing_note:
        workbook.close()
        return {
            "status": "TRACKER_ALREADY_UPDATED",
            "workbook": str(workbook_file),
            "url": normalized_url,
            "row": row_number,
            "cms_write_status": "CONTENT_WRITE_VERIFIED",
            "no_additional_cms_write": True,
        }

    fields = {item.strip().casefold() for item in (changed_fields or {"content"}) if item.strip()}
    aliases = {
        "title": "title_des",
        "title_des": "title_des",
        "meta": "title_des",
        "description": "title_des",
        "internal_link": "internal_links",
        "internal_links": "internal_links",
        "content": "content",
        "body": "content",
        "gsc": "gsc_queries",
        "gsc_queries": "gsc_queries",
        "gsc_queries_added": "gsc_queries_added",
    }
    normalized_fields = {aliases.get(field, field) for field in fields}
    allowed_fields = {"title_des", "internal_links", "content", "gsc_queries", "gsc_queries_added"}
    unknown = normalized_fields - allowed_fields
    if unknown:
        workbook.close()
        raise ValueError(f"changed_fields không hỗ trợ: {', '.join(sorted(unknown))}")

    # A content-only receipt cannot truthfully mark metadata as changed.
    # Internal links and query clusters are content changes, while Title/Des
    # requires a separate metadata-capable CMS transaction and readback.
    cms_fields = {str(item).strip().casefold() for item in (write_result.get("write_fields") or [])}
    if "title_des" in normalized_fields and not ({"title", "seo_title", "meta_description"} & cms_fields):
        workbook.close()
        raise ValueError("Title/Des chỉ được đánh dấu sau metadata write có write_fields title/seo_title/meta_description")
    if normalized_fields & {"internal_links", "gsc_queries", "gsc_queries_added", "content"} and "content" not in cms_fields:
        workbook.close()
        raise ValueError("Content/internal link/GSC query chỉ được đánh dấu sau write_fields có content")

    round_specs = [
        {"name": "Tối ưu lần 1", "start": len(BASE_HEADERS) + 1},
        {"name": "Tối ưu lần 2", "start": len(BASE_HEADERS) + len(ROUND_HEADERS) + len(PERFORMANCE_HEADERS) + 1},
    ]
    selected = next((spec for spec in round_specs if not sheet.cell(row=row_number, column=spec["start"]).value), None)
    optimized_date = (optimized_at or date.today()).isoformat()
    # Round columns: date, title/meta, internal links, content, GSC, GSC-added,
    # changed sections, concrete change, evidence, candidate/version. Store
    # human-readable details instead of booleans so the workbook is auditable.
    default_details = {
        "title_des": "Không sửa Title/Description trong lần này.",
        "internal_links": "Không sửa liên kết nội bộ trong lần này.",
        "content": "Không sửa Content trong lần này.",
        "gsc_queries": "Không có cụm truy vấn GSC được dùng trong candidate.",
        "gsc_queries_added": "Không có cụm truy vấn mới được thêm sau khi kiểm tra GSC.",
    }
    changed_labels = ["Content"] if "content" in normalized_fields else sorted(normalized_fields)
    if selected is not None:
        start = int(selected["start"])
        details = dict(default_details)
        for field_name in normalized_fields:
            details[field_name] = f"Đã thực hiện {field_name}; xem diff/candidate và Evidence / nguồn."
        for field_name, text in (field_details or {}).items():
            canonical = aliases.get(field_name.casefold(), field_name.casefold())
            if canonical in details and isinstance(text, str) and text.strip():
                details[canonical] = text.strip()
        for offset, field_name in ((1, "title_des"), (2, "internal_links"), (3, "content"), (4, "gsc_queries"), (5, "gsc_queries_added")):
            sheet.cell(row=row_number, column=start + offset, value=details[field_name])
        sheet.cell(row=row_number, column=start, value=optimized_date)
        section_labels = {
            "title_des": "Title/Description",
            "internal_links": "Internal links",
            "content": "Content",
            "gsc_queries": "GSC query clusters",
            "gsc_queries_added": "Additional GSC query clusters",
        }
        changed_labels = [section_labels[field] for field in ("title_des", "internal_links", "content", "gsc_queries", "gsc_queries_added") if field in normalized_fields]
        sheet.cell(row=row_number, column=start + 6, value="; ".join(changed_labels))
        sheet.cell(row=row_number, column=start + 7, value=f"Agent đã tối ưu: {', '.join(changed_labels)}; GET readback xác minh thành công.")
        sheet.cell(row=row_number, column=start + 8, value=write_result.get("evidence") or str(write_result.get("audit_path") or "Xem candidate/audit artifacts"))
        sheet.cell(row=row_number, column=start + 9, value=str(candidate_path))

    ops_start = OPS_START_COLUMN
    backup_path = write_result.get("backup_path") or ""
    candidate = Path(candidate_path)
    diff_path = ""
    for name in ("CONTENT_DIFF.md", "diff.html", "diff.txt"):
        candidate_diff = candidate.parent / name
        if candidate_diff.is_file():
            diff_path = str(candidate_diff)
            break
    sheet.cell(row=row_number, column=11, value="ĐÃ GHI WP")
    sheet.cell(row=row_number, column=ops_start, value=f"PASS (LIVE; SHA256 {receipt_hash})")
    sheet.cell(row=row_number, column=ops_start + 1, value=str(backup_path))
    sheet.cell(row=row_number, column=ops_start + 2, value=diff_path)
    sheet.cell(row=row_number, column=ops_start + 3, value="CONTENT_WRITE_VERIFIED")
    sheet.cell(row=row_number, column=ops_start + 4, value="AVAILABLE" if write_result.get("rollback_available", True) else "UNKNOWN")
    sheet.cell(row=row_number, column=ops_start + 5, value=optimized_date)
    note = (
        f"{receipt_marker}; post_id={write_result.get('post_id')}; "
        f"GET readback=verified; public HTTP={write_result.get('public_http_status')}; "
        f"approval={write_result.get('approval_path')}; audit={write_result.get('audit_path')}; "
        f"candidate={candidate_path}"
    )
    if existing_note and receipt_marker not in existing_note:
        note = f"{existing_note} | {note}"
    sheet.cell(row=row_number, column=OPS_NOTE_COLUMN, value=note)
    for column in range(1, sheet.max_column + 1):
        sheet.cell(row=row_number, column=column).alignment = Alignment(vertical="top", wrap_text=True)

    with NamedTemporaryFile(dir=workbook_file.parent, suffix=".xlsx", delete=False) as temporary:
        temporary_path = Path(temporary.name)
    try:
        workbook.save(temporary_path)
        os.replace(temporary_path, workbook_file)
    finally:
        workbook.close()
        if temporary_path.exists():
            temporary_path.unlink()
    return {
        "status": "TRACKER_UPDATED",
        "workbook": str(workbook_file),
        "url": normalized_url,
        "row": row_number,
        "round": selected["name"] if selected else None,
        "round_fields_full": selected is None,
        "changed_fields": sorted(normalized_fields),
        "optimized_at": optimized_date,
        "cms_write_status": "CONTENT_WRITE_VERIFIED",
        "no_additional_cms_write": True,
    }


def reconcile_agent2_tracker_completion(
    workbook_path: str | Path,
    *,
    url: str,
    round_number: int,
    field_details: dict[str, str],
    receipts: list[dict[str, Any]],
    candidate_path: str | Path,
    optimized_at: date | None = None,
    qa_status: str = "PASS",
    gsc_status: str | None = None,
    rank_math_focus_keyword: str | None = None,
    rank_math_focus_keyword_status: str | None = None,
) -> dict[str, Any]:
    """Close a live round only after every user-visible field is reconciled.

    This is deliberately separate from ``mark_agent2_tracker_after_write``.
    Content and Rank Math metadata are independent CMS transactions, so a
    single receipt must not make Sheet2 look complete.  The function updates
    an existing round in place and refuses to create a new round when one
    field is still missing.
    """

    required = {"title_des", "internal_links", "content"}
    details = {str(key).strip().casefold(): _text(value) for key, value in field_details.items()}
    missing = sorted(field for field in required if not details.get(field))
    if missing:
        raise ValueError(
            "Không thể chốt vòng live; thiếu mô tả bắt buộc trong Sheet2: "
            + ", ".join(missing)
        )
    if round_number not in (1, 2):
        raise ValueError("round_number chỉ nhận 1 hoặc 2")
    if not isinstance(receipts, list) or not receipts:
        raise ValueError("Vòng live phải có receipt content và metadata riêng")

    valid_statuses = {
        "CONTENT_WRITE_VERIFIED",
        "METADATA_WRITE_VERIFIED",
        "COMBINED_WRITE_VERIFIED",
    }
    content_receipts = []
    metadata_receipts = []
    for receipt in receipts:
        if not isinstance(receipt, dict):
            raise ValueError("Receipt live không hợp lệ")
        status = _text(receipt.get("status"))
        if status not in valid_statuses:
            raise ValueError(f"Receipt live chưa verified: {status or 'UNKNOWN'}")
        write_fields = {str(item).strip().casefold() for item in (receipt.get("write_fields") or [])}
        if "content" in write_fields:
            content_receipts.append(receipt)
        if write_fields & {"title", "seo_title", "meta_description", "metadata"}:
            metadata_receipts.append(receipt)
    if not content_receipts:
        raise ValueError("Thiếu receipt CONTENT_WRITE_VERIFIED cho Content/internal links")
    if not metadata_receipts:
        raise ValueError("Thiếu receipt METADATA_WRITE_VERIFIED cho SEO Title/Meta Description")

    workbook_file = Path(workbook_path)
    workbook = load_workbook(workbook_file)
    try:
        if TRACKING_SHEET not in workbook.sheetnames:
            raise ValueError(f"Workbook thiếu sheet {TRACKING_SHEET}")
        sheet = workbook[TRACKING_SHEET]
        normalized_url = _normalize_url(url)
        row_number = next(
            (
                row
                for row in range(3, sheet.max_row + 1)
                if _normalize_url(sheet.cell(row=row, column=2).value) == normalized_url
            ),
            None,
        )
        if row_number is None:
            raise ValueError(f"URL chưa có trong Sheet2: {normalized_url}")

        # Rank Math Focus Keyword is a separate GET-only reference.  It must be
        # visible in Sheet2 even though it never replaces the Sheet1 query.
        focus_status = _text(rank_math_focus_keyword_status).upper()
        focus_keyword = _text(rank_math_focus_keyword)
        focus_tracking_note = ""
        if focus_status:
            if focus_status == "VERIFIED" and focus_keyword:
                sheet.cell(row=row_number, column=4, value=focus_keyword)
                focus_tracking_note = (
                    f"Focus Keyword Rank Math GET-only: VERIFIED ({focus_keyword}); "
                    "audit đã xác minh xuất hiện trong SEO Title và Meta Description; không thay query Sheet1."
                )
            elif focus_status == "NOT_SET":
                sheet.cell(row=row_number, column=4, value="NOT_SET")
                focus_tracking_note = "Focus Keyword Rank Math GET-only: NOT_SET; không thay query Sheet1."
            else:
                sheet.cell(row=row_number, column=4, value=f"NOT_VERIFIED ({focus_status})")
                focus_tracking_note = f"Focus Keyword Rank Math GET-only: NOT_VERIFIED ({focus_status}); không thay query Sheet1."
        if gsc_status:
            sheet.cell(row=row_number, column=5, value=str(gsc_status))
        # A run proves the scheduled date is due on the run date. Keep the
        # schedule column date-derived (DUE/UPCOMING); completion itself lives
        # in the separate work-status column K.
        sheet.cell(row=row_number, column=10, value="DUE")

        all_hashes = _unique_lines([_text(item.get("candidate_sha256")) for item in receipts])
        if len(all_hashes) > 1:
            raise ValueError("Receipt content và metadata không cùng candidate_sha256")
        candidate_hash = all_hashes[0] if all_hashes else ""
        marker = f"LIVE_OPTIMIZATION_COMPLETE candidate_sha256={candidate_hash}"
        existing_note = _text(sheet.cell(row=row_number, column=OPS_NOTE_COLUMN).value)
        if marker in existing_note:
            # Keep user-visible round details aligned with the latest verified
            # live run even when an idempotent retry reuses the same receipt.
            round_start = len(BASE_HEADERS) + 1 if round_number == 1 else (
                len(BASE_HEADERS) + len(ROUND_HEADERS) + len(PERFORMANCE_HEADERS) + 1
            )
            sheet.cell(row=row_number, column=round_start + 1, value=details["title_des"])
            sheet.cell(row=row_number, column=round_start + 2, value=details["internal_links"])
            sheet.cell(row=row_number, column=round_start + 3, value=details["content"])
            if details.get("gsc_queries"):
                sheet.cell(row=row_number, column=round_start + 4, value=details["gsc_queries"])
            if details.get("gsc_queries_added"):
                sheet.cell(row=row_number, column=round_start + 5, value=details["gsc_queries_added"])
            if focus_tracking_note and focus_tracking_note not in existing_note:
                sheet.cell(
                    row=row_number,
                    column=OPS_NOTE_COLUMN,
                    value=f"{existing_note} | {focus_tracking_note}" if existing_note else focus_tracking_note,
                )
            workbook.save(workbook_file)
            return {
                "status": "TRACKER_ALREADY_RECONCILED",
                "workbook": str(workbook_file),
                "url": normalized_url,
                "row": row_number,
                "round": round_number,
                "no_additional_cms_write": True,
            }

        round_start = len(BASE_HEADERS) + 1 if round_number == 1 else (
            len(BASE_HEADERS) + len(ROUND_HEADERS) + len(PERFORMANCE_HEADERS) + 1
        )
        optimized_date = (optimized_at or date.today()).isoformat()
        sheet.cell(row=row_number, column=round_start, value=optimized_date)
        sheet.cell(row=row_number, column=round_start + 1, value=details["title_des"])
        sheet.cell(row=row_number, column=round_start + 2, value=details["internal_links"])
        sheet.cell(row=row_number, column=round_start + 3, value=details["content"])
        sheet.cell(row=row_number, column=round_start + 4, value=details.get("gsc_queries") or f"GSC status: {gsc_status or 'NOT_REQUESTED'}; không dùng GSC để đổi query Sheet1.")
        sheet.cell(row=row_number, column=round_start + 5, value=details.get("gsc_queries_added") or "Không thêm query mới; query mục tiêu giữ nguyên từ Sheet1.")
        sheet.cell(row=row_number, column=round_start + 6, value="Title/Description; Internal links; Content")
        sheet.cell(row=row_number, column=round_start + 7, value="LIVE_OPTIMIZATION_COMPLETE; chỉ đóng vòng sau khi content + metadata có receipt và readback riêng.")
        evidence = _unique_lines(
            [_text(item.get("receipt_path")) for item in receipts]
            + [_text(item.get("audit_path")) for item in receipts]
        )
        sheet.cell(row=row_number, column=round_start + 8, value="; ".join(evidence) or "Xem receipts/audit artifacts")
        sheet.cell(row=row_number, column=round_start + 9, value=str(candidate_path))

        backup_paths = _unique_lines([_text(item.get("backup_path")) for item in receipts])
        diff_path = ""
        candidate_file = Path(candidate_path)
        for name in ("CONTENT_DIFF.md", "diff.html", "diff.txt"):
            possible = candidate_file.parent / name
            if possible.is_file():
                diff_path = str(possible)
                break
        sheet.cell(row=row_number, column=11, value="ĐÃ GHI WP")
        sheet.cell(row=row_number, column=OPS_START_COLUMN, value=f"{qa_status} (LIVE; candidate_sha256={candidate_hash})")
        sheet.cell(row=row_number, column=OPS_START_COLUMN + 1, value="; ".join(backup_paths))
        sheet.cell(row=row_number, column=OPS_START_COLUMN + 2, value=diff_path)
        sheet.cell(row=row_number, column=OPS_START_COLUMN + 3, value="CONTENT+METADATA_WRITE_VERIFIED")
        rollback_ok = all(item.get("rollback_available", True) for item in receipts)
        sheet.cell(row=row_number, column=OPS_START_COLUMN + 4, value="AVAILABLE" if rollback_ok else "UNKNOWN")
        sheet.cell(row=row_number, column=OPS_START_COLUMN + 5, value=optimized_date)
        receipt_refs = _unique_lines([_text(item.get("receipt_path")) for item in receipts])
        note = (
            f"{marker}; url={normalized_url}; post_id={content_receipts[0].get('post_id') or metadata_receipts[0].get('post_id')}; "
            f"content_readback=verified; metadata_readback=verified; gsc={gsc_status or 'NOT_REQUESTED'}; "
            f"receipts={'; '.join(receipt_refs) or 'embedded'}"
        )
        if focus_tracking_note:
            note = f"{focus_tracking_note} | {note}"
        if existing_note and marker not in existing_note:
            note = f"{existing_note} | {note}"
        sheet.cell(row=row_number, column=OPS_NOTE_COLUMN, value=note)
        for column in range(1, sheet.max_column + 1):
            sheet.cell(row=row_number, column=column).alignment = Alignment(vertical="top", wrap_text=True)

        with NamedTemporaryFile(dir=workbook_file.parent, suffix=".xlsx", delete=False) as temporary:
            temporary_path = Path(temporary.name)
        try:
            workbook.save(temporary_path)
            os.replace(temporary_path, workbook_file)
        finally:
            if temporary_path.exists():
                temporary_path.unlink()
    finally:
        workbook.close()

    return {
        "status": "TRACKER_RECONCILED",
        "workbook": str(workbook_file),
        "url": normalized_url,
        "row": row_number,
        "round": round_number,
        "required_fields": sorted(required),
        "cms_write_status": "CONTENT+METADATA_WRITE_VERIFIED",
        "no_additional_cms_write": True,
    }


def rehome_current_optimization_to_round1(
    workbook_path: str | Path,
    *,
    url: str,
    source_round_number: int = 2,
) -> dict[str, Any]:
    """Move the current optimization record back to round 1.

    This repairs the historical tracker mistake where the first live
    optimization was written into ``Tối ưu lần 2``. It changes Sheet2 only,
    preserves Sheet1 and leaves the future round-2 cells empty.
    """
    if source_round_number != 2:
        raise ValueError("Chỉ hỗ trợ dọn bản ghi hiện tại khỏi Tối ưu lần 2")
    workbook_file = Path(workbook_path)
    lock_file = workbook_file.with_name(f"~${workbook_file.name}")
    if lock_file.exists():
        return {"status": "TRACKER_UPDATE_BLOCKED_WORKBOOK_LOCKED", "workbook": str(workbook_file), "url": _normalize_url(url)}
    workbook = load_workbook(workbook_file)
    try:
        if TRACKING_SHEET not in workbook.sheetnames:
            raise ValueError(f"Workbook thiếu sheet {TRACKING_SHEET}")
        sheet = workbook[TRACKING_SHEET]
        normalized_url = _normalize_url(url)
        row_number = next(
            (row for row in range(3, sheet.max_row + 1) if _normalize_url(sheet.cell(row=row, column=2).value) == normalized_url),
            None,
        )
        if row_number is None:
            raise ValueError(f"URL chưa có trong Sheet2: {normalized_url}")
        round1_start = len(BASE_HEADERS) + 1
        round2_start = len(BASE_HEADERS) + len(ROUND_HEADERS) + len(PERFORMANCE_HEADERS) + 1
        source_values = [sheet.cell(row=row_number, column=round2_start + offset).value for offset in range(len(ROUND_HEADERS))]
        if not any(value not in (None, "") for value in source_values):
            return {"status": "TRACKER_NO_ROUND2_RECORD", "workbook": str(workbook_file), "url": normalized_url, "row": row_number}
        for offset, value in enumerate(source_values):
            sheet.cell(row=row_number, column=round1_start + offset, value=value)
            sheet.cell(row=row_number, column=round2_start + offset).value = None
        existing_note = _text(sheet.cell(row=row_number, column=OPS_NOTE_COLUMN).value)
        marker = "ROUND_REHOMED_TO_TOT_UU_LAN_1"
        note = f"{marker}; bản ghi hiện tại chuyển từ Tối ưu lần 2 về Tối ưu lần 1; Tối ưu lần 2 để dành cho lịch sau."
        sheet.cell(row=row_number, column=OPS_NOTE_COLUMN, value=(existing_note + " | " if existing_note else "") + note)
        for column in range(1, sheet.max_column + 1):
            sheet.cell(row=row_number, column=column).alignment = Alignment(vertical="top", wrap_text=True)
        with NamedTemporaryFile(dir=workbook_file.parent, suffix=".xlsx", delete=False) as temporary:
            temporary_path = Path(temporary.name)
        try:
            workbook.save(temporary_path)
            os.replace(temporary_path, workbook_file)
        finally:
            if temporary_path.exists():
                temporary_path.unlink()
        return {"status": "TRACKER_ROUND_REHOMED", "workbook": str(workbook_file), "url": normalized_url, "row": row_number, "source_round": 2, "target_round": 1}
    finally:
        workbook.close()


def mark_agent2_tracker_after_batch(
    workbook_path: str | Path,
    *,
    results: list[dict[str, Any]],
    run_date: date,
) -> dict[str, Any]:
    """Record batch progress in Sheet2 without mixing fixture and live rounds.

    Fixture progress is labeled ``FIXTURE_DRY_RUN`` and kept in operational
    notes; only a live candidate that passed the full daily gate can occupy an
    optimization round. ``ĐÃ GHI WP`` remains reserved for the verified
    publishing receipt handled by :func:`mark_agent2_tracker_after_write`.
    Sheet1 is never edited.
    """

    workbook_file = Path(workbook_path)
    lock_file = workbook_file.with_name(f"~${workbook_file.name}")
    if lock_file.exists():
        return {
            "status": "TRACKER_UPDATE_BLOCKED_WORKBOOK_LOCKED",
            "workbook": str(workbook_file),
            "lock_file": str(lock_file),
            "updated_urls": [],
            "errors": [],
            "no_cms_write": True,
        }
    if not workbook_file.is_file():
        return {
            "status": "TRACKER_UPDATE_FAILED",
            "workbook": str(workbook_file),
            "updated_urls": [],
            "errors": [f"Không tìm thấy workbook: {workbook_file}"],
            "no_cms_write": True,
        }

    workbook = load_workbook(workbook_file)
    try:
        if TRACKING_SHEET not in workbook.sheetnames:
            return {
                "status": "TRACKER_UPDATE_FAILED",
                "workbook": str(workbook_file),
                "updated_urls": [],
                "errors": [f"Workbook thiếu sheet {TRACKING_SHEET}"],
                "no_cms_write": True,
            }
        sheet = workbook[TRACKING_SHEET]
        rows_by_url = {
            _normalize_url(sheet.cell(row=row, column=2).value): row
            for row in range(3, sheet.max_row + 1)
            if _normalize_url(sheet.cell(row=row, column=2).value)
        }
        round_specs = [
            {"name": "Tối ưu lần 1", "start": len(BASE_HEADERS) + 1},
            {"name": "Tối ưu lần 2", "start": len(BASE_HEADERS) + len(ROUND_HEADERS) + len(PERFORMANCE_HEADERS) + 1},
        ]

        def round_contains_fixture(spec: dict[str, int]) -> bool:
            start = int(spec["start"])
            values = [sheet.cell(row=row_number, column=start + offset).value for offset in (7, 8, 9)]
            marker = " ".join(_text(value) for value in values).casefold()
            return "fixture" in marker or "provenance=fixture" in marker

        updated_urls: list[str] = []
        errors: list[str] = []
        run_date_text = run_date.isoformat()

        for result in results:
            normalized_url = _normalize_url(result.get("url"))
            row_number = rows_by_url.get(normalized_url)
            if not normalized_url or row_number is None:
                errors.append(f"URL chưa có trong Sheet2: {normalized_url or result.get('url')}")
                continue

            status = str(result.get("status") or "").strip()
            queue_status = str(result.get("queue_status") or "").strip()
            audit_verdict = str(result.get("audit_verdict") or "UNKNOWN").strip()
            provenance = str(result.get("provenance") or "UNKNOWN").strip()
            artifact_dir = Path(str(result.get("artifact_dir") or ""))
            if not artifact_dir.is_absolute():
                artifact_dir = Path.cwd() / artifact_dir
            artifact_dir = artifact_dir.resolve()

            if provenance.upper() in {"FIXTURE", "SYNTHETIC"} or status == "DRY_RUN_COMPLETE":
                job_status = "FIXTURE_DRY_RUN"
            elif queue_status == "COMPLETED" and status == "LIVE_REVIEW_READY" and provenance.upper() == "LIVE" and audit_verdict == "PASS":
                job_status = "CHỜ DUYỆT"
            elif queue_status in {"BLOCKED", "FAILED"} or status in {"BLOCKED", "FAILED", "NEEDS_REVIEW"}:
                job_status = "BLOCKED"
            else:
                job_status = "ĐANG NGHIÊN CỨU"
            existing_job_status = _text(sheet.cell(row=row_number, column=11).value)
            # A fixture review must never downgrade a previously verified CMS
            # write. Keep that historical terminal status and append the new
            # dry-run details to the audit note below.
            allow_new_live_review_round = (
                job_status == "CHỜ DUYỆT"
                and provenance.upper() == "LIVE"
                and status == "LIVE_REVIEW_READY"
                and audit_verdict == "PASS"
            )
            if existing_job_status == "ĐÃ GHI WP" and job_status != "ĐÃ GHI WP" and not allow_new_live_review_round:
                job_status = existing_job_status
            sheet.cell(row=row_number, column=11, value=job_status)
            rank_math_status = str(result.get("rank_math_focus_keyword_status") or "").strip().upper()
            rank_math_keyword = _text(result.get("rank_math_focus_keyword"))
            if provenance.upper() == "LIVE" and rank_math_status:
                if rank_math_status == "VERIFIED" and rank_math_keyword:
                    sheet.cell(row=row_number, column=4, value=rank_math_keyword)
                elif rank_math_status == "NOT_SET":
                    sheet.cell(row=row_number, column=4, value="NOT_SET")
                else:
                    sheet.cell(row=row_number, column=4, value=f"NOT_VERIFIED ({rank_math_status})")
            if result.get("schedule_status"):
                sheet.cell(row=row_number, column=10, value=str(result["schedule_status"]))
            if result.get("gsc_status"):
                sheet.cell(row=row_number, column=5, value=str(result["gsc_status"]))

            selected_round = None
            review_filename = "REVISED_ARTICLE.html" if (artifact_dir / "REVISED_ARTICLE.html").is_file() else "candidate.json"
            review_path = str(artifact_dir / review_filename)
            already_recorded = any(sheet.cell(row=row_number, column=spec["start"] + 9).value == review_path for spec in round_specs)
            if (
                job_status == "CHỜ DUYỆT"
                and provenance.upper() == "LIVE"
                and status == "LIVE_REVIEW_READY"
                and audit_verdict == "PASS"
                and not already_recorded
            ):
                round1 = round_specs[0]
                round1_complete = (
                    "LIVE_OPTIMIZATION_COMPLETE" in _text(sheet.cell(row=row_number, column=OPS_NOTE_COLUMN).value)
                    or _text(sheet.cell(row=row_number, column=OPS_START_COLUMN + 3).value) == "CONTENT+METADATA_WRITE_VERIFIED"
                )
                selected_round = next(
                    (
                        spec
                        for spec in [round1]
                        if not round1_complete
                    ),
                    None,
                )
            if selected_round is not None:
                start = int(selected_round["start"])
                if round_contains_fixture(selected_round):
                    fixture_summary = _unique_lines(
                        _text(sheet.cell(row=row_number, column=start + offset).value)
                        for offset in (7, 8, 9)
                    )
                    existing_note = _text(sheet.cell(row=row_number, column=OPS_NOTE_COLUMN).value)
                    replacement_note = (
                        "Đã dọn slot tối ưu khỏi active round vì dữ liệu fixture không được tính là tối ưu live"
                        + (f": {' | '.join(fixture_summary)}." if fixture_summary else ".")
                    )
                    sheet.cell(row=row_number, column=OPS_NOTE_COLUMN, value=(f"{existing_note} | " if existing_note else "") + replacement_note)
                    for offset in range(len(ROUND_HEADERS)):
                        sheet.cell(row=row_number, column=start + offset, value=None)
                    performance_start = start + len(ROUND_HEADERS)
                    for offset in range(len(PERFORMANCE_HEADERS)):
                        cell = sheet.cell(row=row_number, column=performance_start + offset)
                        if not (isinstance(cell.value, str) and cell.value.startswith("=")):
                            cell.value = None
                candidate_changes = result.get("candidate_changes", 0)
                sheet.cell(row=row_number, column=start, value=run_date_text)
                sheet.cell(row=row_number, column=start + 1, value=result.get("title_des_note") or "Không ghi Title/Description trong fixture dry-run.")
                sheet.cell(row=row_number, column=start + 2, value=result.get("internal_links_note") or "Không ghi liên kết nội bộ trong fixture dry-run.")
                sheet.cell(row=row_number, column=start + 3, value=result.get("content_note") or f"Candidate fixture tạo {candidate_changes} thay đổi; chưa ghi WordPress.")
                sheet.cell(row=row_number, column=start + 4, value=result.get("gsc_queries_note") or "NOT_REQUESTED / không có dữ liệu GSC live trong fixture.")
                sheet.cell(row=row_number, column=start + 5, value=result.get("gsc_queries_added_note") or "NOT_REQUESTED / không có dữ liệu GSC live trong fixture.")
                sheet.cell(row=row_number, column=start + 6, value=result.get("changed_sections") or "Research; Content GAP; Candidate; Diff; Audit")
                sheet.cell(row=row_number, column=start + 7, value=f"{status}; queue={queue_status}; audit={audit_verdict}; provenance={provenance}; không CMS write.")
                evidence_path = artifact_dir / ("CLAIMS_AND_SOURCES.md" if (artifact_dir / "CLAIMS_AND_SOURCES.md").is_file() else "evidence.json")
                sheet.cell(row=row_number, column=start + 8, value=str(evidence_path))
                sheet.cell(row=row_number, column=start + 9, value=review_path)

            diff_path = next(
                (artifact_dir / name for name in ("CONTENT_DIFF.md", "diff.html", "diff.txt") if (artifact_dir / name).is_file()),
                artifact_dir / "diff.html",
            )
            live_review_only = (
                provenance.upper() == "LIVE"
                and status == "LIVE_REVIEW_READY"
                and audit_verdict == "PASS"
                and queue_status == "COMPLETED"
            )
            live_blocked = (
                provenance.upper() == "LIVE"
                and not live_review_only
                and (queue_status in {"BLOCKED", "FAILED"} or status in {"BLOCKED", "FAILED", "NEEDS_REVIEW"})
            )
            sheet.cell(row=row_number, column=OPS_START_COLUMN, value=f"{audit_verdict} (LIVE_REVIEW_ONLY)" if live_review_only else ("BLOCKED (LIVE)" if live_blocked else f"{audit_verdict} ({provenance})"))
            sheet.cell(row=row_number, column=OPS_START_COLUMN + 1, value="PENDING_APPROVAL" if live_review_only else ("NOT_CREATED_BLOCKED" if live_blocked else "NOT_REQUIRED_DRY_RUN"))
            sheet.cell(row=row_number, column=OPS_START_COLUMN + 2, value=str(diff_path))
            sheet.cell(row=row_number, column=OPS_START_COLUMN + 3, value="NOT_WRITTEN_REVIEW_ONLY" if live_review_only else ("NOT_WRITTEN_BLOCKED" if live_blocked else "DISABLED_DRY_RUN"))
            sheet.cell(row=row_number, column=OPS_START_COLUMN + 4, value="PENDING_CMS_WRITE" if live_review_only else ("NOT_APPLICABLE_BLOCKED" if live_blocked else "NOT_APPLICABLE_DRY_RUN"))
            sheet.cell(row=row_number, column=OPS_START_COLUMN + 5, value=run_date_text)
            note = (
                f"Batch {status}; queue={queue_status}; audit={audit_verdict}; "
                f"provenance={provenance}; candidate={result.get('candidate_changes', 0)} thay đổi; "
                f"CMS write=0; cần approval trước publish."
            )
            if result.get("error"):
                note += f" Error: {result['error']}."
            if result.get("editorial_scope_note"):
                note += f" {result['editorial_scope_note']}"
            note += f" Artifact: {artifact_dir}"
            existing_note = _text(sheet.cell(row=row_number, column=OPS_NOTE_COLUMN).value)
            if existing_note and note not in existing_note:
                note = f"{existing_note} | {note}"
            sheet.cell(row=row_number, column=OPS_NOTE_COLUMN, value=note)
            for column in range(1, sheet.max_column + 1):
                sheet.cell(row=row_number, column=column).alignment = Alignment(vertical="top", wrap_text=True)
            updated_urls.append(normalized_url)

        if errors and not updated_urls:
            return {
                "status": "TRACKER_UPDATE_FAILED",
                "workbook": str(workbook_file),
                "updated_urls": [],
                "errors": errors,
                "no_cms_write": True,
            }

        with NamedTemporaryFile(dir=workbook_file.parent, suffix=".xlsx", delete=False) as temporary:
            temporary_path = Path(temporary.name)
        try:
            workbook.save(temporary_path)
            os.replace(temporary_path, workbook_file)
        finally:
            if temporary_path.exists():
                temporary_path.unlink()
        return {
            "status": "TRACKER_UPDATED" if not errors else "TRACKER_UPDATED_WITH_ERRORS",
            "workbook": str(workbook_file),
            "updated_urls": updated_urls,
            "errors": errors,
            "no_cms_write": True,
            "dry_run_not_publish_verified": True,
        }
    except Exception as exc:  # noqa: BLE001 - report tracker failure without hiding batch artifacts
        return {
            "status": "TRACKER_UPDATE_FAILED",
            "workbook": str(workbook_file),
            "updated_urls": [],
            "errors": [str(exc)],
            "no_cms_write": True,
        }
    finally:
        workbook.close()


def mark_agent2_focus_selection(
    workbook_path: str | Path,
    *,
    url: str,
    selection: FocusKeywordSelection,
) -> dict[str, Any]:
    """Record a verified score-based selection without claiming a CMS write."""

    workbook_file = Path(workbook_path)
    workbook = load_workbook(workbook_file)
    if TRACKING_SHEET not in workbook.sheetnames:
        workbook.close()
        raise ValueError(f"Workbook thiếu sheet {TRACKING_SHEET}")
    sheet = workbook[TRACKING_SHEET]
    normalized_url = _normalize_url(url)
    row_number = next(
        (
            row
            for row in range(3, sheet.max_row + 1)
            if _normalize_url(sheet.cell(row=row, column=2).value) == normalized_url
        ),
        None,
    )
    if row_number is None:
        workbook.close()
        raise ValueError(f"URL chưa có trong Sheet2: {normalized_url}")

    score_text = "; ".join(f"{item.keyword}={item.score:g}" for item in selection.scores)
    sheet.cell(row=row_number, column=FOCUS_SELECTION_COLUMN, value=selection.status)
    sheet.cell(row=row_number, column=SELECTED_FOCUS_COLUMN, value=selection.selected_keyword or "")
    sheet.cell(row=row_number, column=FOCUS_SCORES_COLUMN, value=score_text)
    sheet.cell(row=row_number, column=FOCUS_MAX_SCORE_COLUMN, value=selection.selected_score)
    sheet.cell(row=row_number, column=FOCUS_SCORE_SOURCE_COLUMN, value=selection.source)
    sheet.cell(row=row_number, column=FOCUS_SELECTED_DATE_COLUMN, value=selection.captured_at)
    sheet.cell(
        row=row_number,
        column=OPS_NOTE_COLUMN,
        value=f"{selection.message} Không ghi Rank Math trong bước chọn.",
    )
    for column in range(1, sheet.max_column + 1):
        sheet.cell(row=row_number, column=column).alignment = Alignment(vertical="top", wrap_text=True)

    with NamedTemporaryFile(dir=workbook_file.parent, suffix=".xlsx", delete=False) as temporary:
        temporary_path = Path(temporary.name)
    try:
        workbook.save(temporary_path)
        os.replace(temporary_path, workbook_file)
    finally:
        workbook.close()
        if temporary_path.exists():
            temporary_path.unlink()
    return {
        "status": "TRACKER_FOCUS_SELECTION_UPDATED",
        "workbook": str(workbook_file),
        "url": normalized_url,
        "row": row_number,
        "selection_status": selection.status,
        "selected_keyword": selection.selected_keyword,
        "selected_score": selection.selected_score,
        "no_cms_write": True,
    }


def mark_agent2_volume_selection(workbook_path: str | Path, *, url: str, selection: dict[str, Any]) -> dict[str, Any]:
    """Record campaign-volume comparison, including unavailable cases, in Sheet2."""
    workbook_file = Path(workbook_path)
    workbook = load_workbook(workbook_file)
    try:
        sheet = workbook[TRACKING_SHEET]
        normalized_url = _normalize_url(url)
        row_number = next((row for row in range(3, sheet.max_row + 1)
                           if _normalize_url(sheet.cell(row=row, column=2).value) == normalized_url), None)
        if row_number is None:
            raise ValueError(f"URL chưa có trong Sheet2: {normalized_url}")
        comparisons = selection.get("volumes", [])
        volume_text = "; ".join(f"{item['keyword']}={item['volume'] if item['volume'] is not None else 'thiếu'}"
                                for item in comparisons)
        sheet.cell(row_number, FOCUS_SELECTION_COLUMN, selection["status"])
        sheet.cell(row_number, SELECTED_FOCUS_COLUMN, selection.get("selected_keyword"))
        sheet.cell(row_number, FOCUS_VOLUME_LIST_COLUMN, volume_text)
        sheet.cell(row_number, FOCUS_SELECTED_VOLUME_COLUMN, selection.get("selected_volume"))
        sheet.cell(row_number, FOCUS_SCORE_SOURCE_COLUMN, selection.get("source", "SHEET1_INPUT_VOLUME"))
        sheet.cell(row_number, OPS_NOTE_COLUMN, selection.get("message"))
        with NamedTemporaryFile(dir=workbook_file.parent, suffix=".xlsx", delete=False) as temporary:
            temporary_path = Path(temporary.name)
        try:
            workbook.save(temporary_path)
            os.replace(temporary_path, workbook_file)
        finally:
            if temporary_path.exists():
                temporary_path.unlink()
        return {"status": "TRACKER_FOCUS_SELECTION_UPDATED", "row": row_number,
                "selection_status": selection["status"], "no_cms_write": True}
    finally:
        workbook.close()
