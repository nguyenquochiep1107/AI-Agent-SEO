"""Read-only input workbook handling and separate result workbook output."""

from __future__ import annotations

import csv
import hashlib
import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable

from openpyxl import Workbook, load_workbook

from .models import ArticleInput, ValidationIssue, ValidationReport
from .security import sha256_file, validate_public_url


HEADER_ALIASES = {
    "url": {"url", "link", "duong dan", "duong dan bai viet", "dia chi"},
    "primary_keyword": {"primary keyword", "keyword chinh", "tu khoa chinh", "main keyword"},
    "secondary_keywords": {"secondary keywords", "keyword phu", "tu khoa phu", "related keywords"},
    "site_id": {"site id", "site", "website", "ma site"},
    "category": {"category", "chuyen muc", "danh muc"},
    "priority": {"priority", "uu tien"},
    "conversion_goal": {"conversion goal", "muc tieu chuyen doi", "cta"},
    "last_optimized_at": {"last optimized at", "toi uu gan nhat"},
    "notes": {"notes", "ghi chu"},
    "locale": {"locale", "ngon ngu"},
    "device": {"device", "thiet bi"},
}


def normalize_header(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.replace("đ", "d").replace("Đ", "D")
    text = re.sub(r"[_\-]+", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def _canonical_header(value: Any) -> str | None:
    normalized = normalize_header(value)
    for canonical, aliases in HEADER_ALIASES.items():
        if normalized == canonical.replace("_", " ") or normalized in aliases:
            return canonical
    return None


def split_secondary(value: Any) -> list[str]:
    text = str(value or "").strip()
    if not text:
        return []
    return [item.strip() for item in re.split(r"[;\n]", text) if item.strip()]


def _cell(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _iter_rows(path: Path, sheet: str | None) -> tuple[list[str], Iterable[tuple[int, list[Any]]], str | None]:
    if path.suffix.lower() == ".csv":
        handle = path.open("r", encoding="utf-8-sig", newline="")
        reader = csv.reader(handle)
        try:
            rows = list(reader)
        finally:
            handle.close()
        if not rows:
            return [], [], None
        return [str(item) for item in rows[0]], ((index, row) for index, row in enumerate(rows[1:], start=2)), None
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Chỉ hỗ trợ .xlsx hoặc .csv")
    workbook = load_workbook(path, read_only=True, data_only=False)
    chosen = sheet or workbook.sheetnames[0]
    if chosen not in workbook.sheetnames:
        workbook.close()
        raise ValueError(f"Không tìm thấy sheet: {chosen}")
    worksheet = workbook[chosen]
    iterator = worksheet.iter_rows(values_only=True)
    try:
        headers = list(next(iterator))
    except StopIteration:
        headers = []

    def generator() -> Iterable[tuple[int, list[Any]]]:
        try:
            for row_number, row in enumerate(iterator, start=2):
                yield row_number, list(row)
        finally:
            workbook.close()

    return [str(item or "") for item in headers], generator(), chosen


def read_input(
    path: str | Path,
    *,
    sheet: str | None = None,
    base_url: str | None = None,
    default_site_id: str = "default",
    locale: str = "vi-VN",
    device: str = "mobile",
) -> ValidationReport:
    source = Path(path)
    source_hash = sha256_file(str(source))
    headers_raw, rows, selected_sheet = _iter_rows(source, sheet)
    canonical_headers: list[str] = []
    issues: list[ValidationIssue] = []
    seen_headers: set[str] = set()
    for header in headers_raw:
        canonical = _canonical_header(header)
        if canonical is None:
            canonical_headers.append(normalize_header(header))
            continue
        canonical_headers.append(canonical)
        if canonical in seen_headers:
            issues.append(ValidationIssue(None, "DUPLICATE_HEADER", f"Header trùng: {canonical}", field=canonical))
        seen_headers.add(canonical)

    required = {"url", "primary_keyword", "secondary_keywords"}
    missing = sorted(required - set(canonical_headers))
    for field in missing:
        issues.append(ValidationIssue(None, "MISSING_HEADER", f"Thiếu cột bắt buộc: {field}", field=field))

    articles: list[ArticleInput] = []
    row_payloads: list[tuple[int, dict[str, Any]]] = []
    for row_number, row in rows:
        values = {canonical_headers[index]: row[index] if index < len(row) else None for index in range(len(canonical_headers)) if canonical_headers[index]}
        if not any(_cell(item) for item in values.values()):
            continue
        row_payloads.append((row_number, values))

    job_key_by_url: dict[str, tuple[str, int]] = {}
    for row_number, values in row_payloads:
        row_errors: list[ValidationIssue] = []
        raw_url = _cell(values.get("url"))
        raw_primary = _cell(values.get("primary_keyword"))
        try:
            url = validate_public_url(raw_url, base_url=base_url)
        except ValueError as exc:
            row_errors.append(ValidationIssue(row_number, "INVALID_URL", str(exc), field="url"))
            url = raw_url
        if not raw_primary:
            row_errors.append(ValidationIssue(row_number, "EMPTY_PRIMARY_KEYWORD", "primary_keyword không được trống", field="primary_keyword"))
        secondary = split_secondary(values.get("secondary_keywords"))
        if len({item.casefold() for item in secondary}) != len(secondary):
            row_errors.append(ValidationIssue(row_number, "DUPLICATE_SECONDARY_KEYWORD", "secondary_keywords có phần tử trùng", field="secondary_keywords", severity="WARNING"))
            secondary = list(dict.fromkeys(item for item in secondary))
        site_id = _cell(values.get("site_id")) or default_site_id
        article = ArticleInput(
            row_number=row_number,
            url=url,
            primary_keyword=raw_primary,
            secondary_keywords=secondary,
            site_id=site_id,
            category=_cell(values.get("category")) or None,
            priority=_cell(values.get("priority")) or None,
            conversion_goal=_cell(values.get("conversion_goal")) or None,
            locale=_cell(values.get("locale")) or locale,
            device=_cell(values.get("device")) or device,
            notes=_cell(values.get("notes")) or None,
            source_hash=source_hash,
        )
        key_payload = "|".join([site_id, url, raw_primary.casefold(), *sorted(item.casefold() for item in secondary)])
        article.job_key = hashlib.sha256(key_payload.encode("utf-8")).hexdigest()
        if url in job_key_by_url:
            previous_primary, previous_row = job_key_by_url[url]
            if previous_primary.casefold() != raw_primary.casefold():
                row_errors.append(ValidationIssue(row_number, "DUPLICATE_URL_CONFLICT", f"URL trùng row {previous_row} nhưng primary keyword khác; cần review", field="url"))
            else:
                row_errors.append(ValidationIssue(row_number, "DUPLICATE_JOB", f"Job trùng row {previous_row}; bỏ qua row này", field="url", severity="WARNING"))
        else:
            job_key_by_url[url] = (raw_primary, row_number)
        issues.extend(row_errors)
        if not any(issue.row == row_number and issue.severity == "ERROR" for issue in row_errors):
            articles.append(article)

    return ValidationReport(
        source_path=str(source),
        source_sha256=source_hash,
        sheet=selected_sheet,
        headers=canonical_headers,
        rows_seen=len(row_payloads),
        valid_rows=len(articles),
        issues=issues,
        articles=articles,
    )


def create_sample_workbook(csv_path: str | Path, output_path: str | Path) -> Path:
    """Create an xlsx fixture from the immutable CSV example."""

    csv_source = Path(csv_path)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with csv_source.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "articles"
    for row in rows:
        worksheet.append(row)
    workbook.save(output)
    return output


def create_agent2_brief_template(output_path: str | Path) -> Path:
    """Create a blank Agent 2 optimization brief without fake article data."""

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "articles"
    worksheet.append(
        [
            "url",
            "primary_keyword",
            "secondary_keywords",
            "site_id",
            "category",
            "priority",
            "optimization_schedule",
            "conversion_goal",
            "optimization_scope",
            "notes",
        ]
    )
    instructions = workbook.create_sheet("README")
    instructions.append(["Trường", "Cách điền"])
    instructions.append(["phạm vi", "Chỉ tối ưu URL bài đã tồn tại trên https://fuwa.com.vn/ và có trong Sheet1; giữ nguyên taxonomy WordPress."])
    instructions.append(["url", "URL bài viết hiện có cần tối ưu; không điền URL mới và không tự đổi URL."])
    instructions.append(["primary_keyword", "Một keyword chính đã được duyệt cho đúng URL."])
    instructions.append(["secondary_keywords", "Keyword phụ, phân cách bằng newline hoặc dấu chấm phẩy."])
    instructions.append(["site_id", "Mã site, ví dụ fuwa3e-home-care."])
    instructions.append(["category", "Danh mục hiện tại của bài; dùng để kiểm tra internal link."])
    instructions.append(["priority", "Cao / Trung bình / Thấp."])
    instructions.append(["optimization_schedule", "Lịch Agent 2 xử lý URL: dùng YYYY-MM-DD hoặc YYYY-MM; các dòng trùng URL được gom thành một bài và chỉ cần một dòng đến hạn."])
    instructions.append(["conversion_goal", "CTA/mục tiêu hiện có; Agent 2 không tự thay khi chưa được duyệt."])
    instructions.append(["optimization_scope", "Ví dụ: body-only; title-meta; body+internal-links. Không mặc định full rewrite."])
    instructions.append(["notes", "Ràng buộc riêng, đoạn không được sửa, claim/CTA được phép nếu có."])
    workbook.save(output)
    return output


def write_result_workbook(report: ValidationReport, results: list[dict[str, Any]], output_path: str | Path) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "results"
    headers = [*report.headers, "job_id", "status", "provenance", "error"]
    worksheet.append(headers)
    by_row = {item.get("row_number"): item for item in results}
    source = Path(report.source_path)
    raw_headers, rows, _ = _iter_rows(source, report.sheet)
    for row_number, row in rows:
        values = list(row) + [None] * max(0, len(report.headers) - len(row))
        result = by_row.get(row_number, {})
        values.extend([result.get("job_id"), result.get("status"), result.get("provenance"), result.get("error")])
        worksheet.append([_safe_excel_value(value) for value in values])
    workbook.save(output)
    return output


def _safe_excel_value(value: Any) -> Any:
    """Prevent formula injection in generated result spreadsheets."""

    if isinstance(value, str) and value[:1] in {"=", "+", "-", "@"}:
        return "'" + value
    return value

