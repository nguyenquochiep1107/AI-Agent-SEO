"""Read-only Google Search Console OAuth and query-to-page verification."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from .agent2_brief import AGENT2_ALLOWED_HOST, Agent2ArticleTarget, target_schedule_status
from .performance import aggregate_gsc_rows, build_performance_windows, score_priority
from .security import validate_public_url


GSC_READONLY_SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
_ALLOWED_PROPERTY = f"https://{AGENT2_ALLOWED_HOST}/"
_ALLOWED_DOMAIN_PROPERTY = f"sc-domain:{AGENT2_ALLOWED_HOST}"


class SearchConsoleError(ValueError):
    """Safe, user-facing error for GSC setup or API requests."""


def _google_dependencies() -> tuple[Any, Any, Any, Any, Any]:
    try:
        from google.auth.exceptions import GoogleAuthError
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError
    except ImportError as exc:
        raise SearchConsoleError(
            'Thiếu thư viện GSC. Cài bằng: .venv\\Scripts\\python.exe -m pip install -e ".[gsc]"'
        ) from exc
    return Credentials, Request, InstalledAppFlow, build, (HttpError, GoogleAuthError)


def _validate_property(property_url: str) -> str:
    value = str(property_url or "").strip()
    if value == _ALLOWED_DOMAIN_PROPERTY:
        return value
    try:
        normalized = validate_public_url(value, allowed_hosts={AGENT2_ALLOWED_HOST})
    except ValueError as exc:
        raise SearchConsoleError(f"Property GSC không hợp lệ: {exc}") from exc
    parsed = urlsplit(normalized)
    if parsed.scheme != "https" or parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise SearchConsoleError(
            f"Property URL-prefix phải là {_ALLOWED_PROPERTY} hoặc dùng {_ALLOWED_DOMAIN_PROPERTY}"
        )
    return _ALLOWED_PROPERTY


def _read_client_config(client_json: str | Path) -> dict[str, Any]:
    path = Path(client_json)
    if not path.is_file():
        raise SearchConsoleError(f"Không tìm thấy OAuth client JSON: {path}")
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SearchConsoleError("OAuth client JSON không đọc được hoặc không hợp lệ") from exc
    if not isinstance(config, dict) or not isinstance(config.get("installed"), dict):
        raise SearchConsoleError("OAuth JSON phải là client loại Desktop app (có mục installed)")
    return config


def _save_credentials(credentials: Any, token_json: str | Path) -> Path:
    path = Path(token_json)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.write_text(credentials.to_json(), encoding="utf-8")
    except OSError as exc:
        raise SearchConsoleError(f"Không lưu được OAuth token vào: {path}") from exc
    return path


def _build_service(token_json: str | Path) -> tuple[Any, Path]:
    Credentials, Request, _InstalledAppFlow, build, google_errors = _google_dependencies()
    HttpError, GoogleAuthError = google_errors
    token_path = Path(token_json)
    if not token_path.is_file():
        raise SearchConsoleError(
            f"Chưa có OAuth token: {token_path}. Chạy lệnh agent2-gsc-auth trước."
        )
    try:
        token_payload = json.loads(token_path.read_text(encoding="utf-8"))
        stored_scopes = token_payload.get("scopes") if isinstance(token_payload, dict) else None
        if not isinstance(stored_scopes, list) or set(stored_scopes) != {GSC_READONLY_SCOPE}:
            raise SearchConsoleError("Token không xác nhận duy nhất scope webmasters.readonly; hãy đăng nhập lại")
        credentials = Credentials.from_authorized_user_file(str(token_path), scopes=[GSC_READONLY_SCOPE])
        active_scopes = set(credentials.scopes or [])
        if active_scopes != {GSC_READONLY_SCOPE}:
            raise SearchConsoleError("OAuth token không chỉ giới hạn ở quyền Search Console đọc dữ liệu")
        if credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
            _save_credentials(credentials, token_path)
        if not credentials.valid:
            raise SearchConsoleError("OAuth token hết hạn hoặc bị thu hồi; chạy lại agent2-gsc-auth")
        service = build("searchconsole", "v1", credentials=credentials, cache_discovery=False)
    except SearchConsoleError:
        raise
    except (OSError, ValueError, HttpError, GoogleAuthError) as exc:
        if isinstance(exc, HttpError):
            detail = f"HTTP {getattr(exc, 'status_code', 'unknown')}"
        else:
            detail = type(exc).__name__
        raise SearchConsoleError(
            f"Không nạp được OAuth token hoặc khởi tạo GSC API ({detail}); cần đăng nhập lại nếu token bị thu hồi"
        ) from exc
    return service, token_path


def _site_entries(service: Any) -> list[dict[str, Any]]:
    try:
        response = service.sites().list().execute()
    except Exception as exc:
        status_code = getattr(exc, "status_code", None)
        detail = f"HTTP {status_code}" if status_code else type(exc).__name__
        raise SearchConsoleError(f"GSC không trả được danh sách property ({detail})") from exc
    entries = response.get("siteEntry", []) if isinstance(response, dict) else []
    return [entry for entry in entries if isinstance(entry, dict)]


def _property_permission(service: Any, property_url: str) -> dict[str, str]:
    requested = _validate_property(property_url)
    entries = _site_entries(service)
    match = next((entry for entry in entries if entry.get("siteUrl") == requested), None)
    if match is None:
        raise SearchConsoleError(
            f"Tài khoản OAuth chưa thấy property '{requested}'. Hãy xác nhận tài khoản Google và quyền truy cập property."
        )
    permission = str(match.get("permissionLevel", "unknown"))
    if permission == "siteUnverifiedUser":
        raise SearchConsoleError("Tài khoản OAuth chưa có quyền đọc property Search Console này")
    return {"property": requested, "permission_level": permission}


def authorize_and_check_property(
    *,
    client_json: str | Path,
    token_json: str | Path,
    property_url: str,
) -> dict[str, Any]:
    """Run local OAuth consent, save a read-only token and check property access."""
    _read_client_config(client_json)
    _Credentials, _Request, InstalledAppFlow, build, google_errors = _google_dependencies()
    _HttpError, GoogleAuthError = google_errors
    property_value = _validate_property(property_url)
    try:
        flow = InstalledAppFlow.from_client_secrets_file(
            str(client_json), scopes=[GSC_READONLY_SCOPE]
        )
        credentials = flow.run_local_server(
            host="127.0.0.1",
            port=0,
            open_browser=True,
            access_type="offline",
            prompt="consent",
        )
        granted_scopes = set(getattr(credentials, "granted_scopes", None) or credentials.scopes or [])
        if granted_scopes != {GSC_READONLY_SCOPE}:
            raise SearchConsoleError("Google không cấp đúng duy nhất scope webmasters.readonly; token chưa được lưu")
        token_path = _save_credentials(credentials, token_json)
        service = build("searchconsole", "v1", credentials=credentials, cache_discovery=False)
    except SearchConsoleError:
        raise
    except Exception as exc:
        detail = type(exc).__name__
        raise SearchConsoleError(
            f"OAuth chưa hoàn tất ({detail}). Kiểm tra tài khoản, test user và scope readonly rồi thử lại"
        ) from exc
    permission = _property_permission(service, property_value)
    return {
        "status": "GSC_READ_ONLY_CONNECTED",
        **permission,
        "scope": GSC_READONLY_SCOPE,
        "token_file": str(token_path),
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "read_only": True,
        "no_cms_write": True,
    }


def _normalize_page_url(value: str) -> str:
    try:
        normalized = validate_public_url(value, allowed_hosts={AGENT2_ALLOWED_HOST})
    except ValueError:
        return ""
    parts = urlsplit(normalized)
    path = parts.path.rstrip("/")
    return urlunsplit((parts.scheme, parts.netloc.lower(), path, "", ""))


def has_sheet1_query_page_evidence(mapping: dict, target_url: str, queries: list[str]) -> bool:
    """Check positive evidence for the assigned page independently of overlap."""
    if mapping.get("status") == "GSC_URL_MAPPING_VERIFIED":
        return True
    if mapping.get("status") != "URL_MAPPING_CONFLICT":
        return False
    expected = _normalize_page_url(target_url)
    observed_queries = {
        row["query"]
        for row in mapping.get("mappings", [])
        if _normalize_page_url(row["assigned_url"]) == expected
        and any(_normalize_page_url(page["page"]) == expected for page in row["observed_pages"])
    }
    return bool(expected and queries and set(queries) <= observed_queries)


def _valid_date(value: str, name: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError) as exc:
        raise SearchConsoleError(f"{name} phải có định dạng YYYY-MM-DD") from exc


def _query_pages(service: Any, *, property_url: str, query: str, start_date: str, end_date: str) -> list[dict[str, Any]]:
    body = {
        "startDate": start_date,
        "endDate": end_date,
        "dimensions": ["query", "page"],
        "dimensionFilterGroups": [
            {
                "groupType": "and",
                "filters": [
                    {"dimension": "query", "operator": "equals", "expression": query},
                ],
            }
        ],
        "type": "web",
        "rowLimit": 25000,
        "startRow": 0,
    }
    try:
        response = service.searchanalytics().query(siteUrl=property_url, body=body).execute()
    except Exception as exc:
        status_code = getattr(exc, "status_code", None)
        detail = f"HTTP {status_code}" if status_code else type(exc).__name__
        raise SearchConsoleError(f"GSC Search Analytics query thất bại ({detail})") from exc
    rows = response.get("rows", []) if isinstance(response, dict) else []
    result: list[dict[str, Any]] = []
    for row in rows:
        keys = row.get("keys", []) if isinstance(row, dict) else []
        if len(keys) < 2:
            continue
        result.append(
            {
                "query": str(keys[0]),
                "page": str(keys[1]),
                "clicks": float(row.get("clicks", 0)),
                "impressions": float(row.get("impressions", 0)),
                "ctr": float(row.get("ctr", 0)),
                "position": float(row.get("position", 0)),
            }
        )
    return result


def verify_target_query_urls(
    *,
    target: Agent2ArticleTarget,
    token_json: str | Path,
    property_url: str,
    start_date: str,
    end_date: str,
) -> dict[str, Any]:
    """Verify all Sheet1 query-to-page pairs for one URL target using GSC data."""
    property_value = _validate_property(property_url)
    start_value = _valid_date(start_date, "start-date")
    end_value = _valid_date(end_date, "end-date")
    if start_value > end_value:
        raise SearchConsoleError("start-date không được lớn hơn end-date")
    _service, token_path = _build_service(token_json)
    permission = _property_permission(_service, property_value)
    cache: dict[str, list[dict[str, Any]]] = {}
    mappings: list[dict[str, Any]] = []
    expected_normalized = _normalize_page_url(target.url)
    if not expected_normalized:
        raise SearchConsoleError("URL mục tiêu không hợp lệ hoặc không thuộc fuwa.com.vn")

    for row in target.keyword_rows:
        query = str(row.keyword).strip()
        cache_key = query.casefold()
        if cache_key not in cache:
            cache[cache_key] = _query_pages(
                _service,
                property_url=property_value,
                query=query,
                start_date=start_value,
                end_date=end_value,
            )
        page_rows = cache[cache_key]
        raw_pages = sorted({str(item["page"]) for item in page_rows})
        pages = sorted({_normalize_page_url(page) for page in raw_pages})
        if not page_rows:
            mapping_status = "GSC_URL_MAPPING_UNVERIFIED"
        elif "" not in pages and expected_normalized in pages and len(pages) == 1:
            mapping_status = "MAPPING_VERIFIED"
        else:
            mapping_status = "URL_MAPPING_CONFLICT"
        mappings.append(
            {
                "workbook_row": row.row_number,
                "query": query,
                "assigned_url": target.url,
                "status": mapping_status,
                "observed_pages": page_rows,
            }
        )

    statuses = {item["status"] for item in mappings}
    if "URL_MAPPING_CONFLICT" in statuses:
        overall_status = "URL_MAPPING_CONFLICT"
    elif mappings and statuses == {"MAPPING_VERIFIED"}:
        overall_status = "GSC_URL_MAPPING_VERIFIED"
    else:
        overall_status = "GSC_URL_MAPPING_UNVERIFIED"
    return {
        "status": overall_status,
        "property": permission["property"],
        "permission_level": permission["permission_level"],
        "target_url": target.url,
        "date_range": {"start": start_value, "end": end_value},
        "search_type": "web",
        "source": "GOOGLE_SEARCH_CONSOLE_SEARCH_ANALYTICS_API",
        "provenance": "LIVE",
        "mappings": mappings,
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "token_file": str(token_path),
        "no_keyword_inference": True,
        "no_cms_write": True,
    }


def collect_target_gsc_history(
    *,
    target: Agent2ArticleTarget,
    token_json: str | Path,
    property_url: str,
    as_of: str,
    periods: tuple[int, ...] = (7, 14, 28, 56, 90),
) -> dict[str, Any]:
    """Collect read-only performance windows for Sheet1 query/page pairs.

    Every query remains tied to its workbook URL. Rows for another page are
    retained as conflict evidence and are never reclassified to the target.
    """

    property_value = _validate_property(property_url)
    as_of_value = _valid_date(as_of, "as-of")
    as_of_date = date.fromisoformat(as_of_value)
    windows = build_performance_windows(as_of_date, periods=periods)
    service, token_path = _build_service(token_json)
    permission = _property_permission(service, property_value)
    expected_normalized = _normalize_page_url(target.url)
    if not expected_normalized:
        raise SearchConsoleError("URL mục tiêu không hợp lệ hoặc không thuộc fuwa.com.vn")

    query_rows: list[dict[str, Any]] = []
    window_payloads: list[dict[str, Any]] = []
    for window in windows:
        window_queries: list[dict[str, Any]] = []
        for row in target.keyword_rows:
            query = str(row.keyword).strip()
            observed = _query_pages(
                service,
                property_url=property_value,
                query=query,
                start_date=window["start"],
                end_date=window["end"],
            )
            observed_pages = sorted({_normalize_page_url(item.get("page", "")) for item in observed if item.get("page")})
            exact_rows = [item for item in observed if _normalize_page_url(item.get("page", "")) == expected_normalized]
            if not observed:
                mapping_status = "GSC_URL_MAPPING_UNVERIFIED"
            elif observed_pages == [expected_normalized]:
                mapping_status = "MAPPING_VERIFIED"
            else:
                mapping_status = "URL_MAPPING_CONFLICT"
            metrics = aggregate_gsc_rows(exact_rows)
            priority = score_priority(
                mapping_status=mapping_status,
                performance=metrics,
                schedule_status=target_schedule_status(target, as_of=as_of_date),
            )
            record = {
                "workbook_row": row.row_number,
                "query": query,
                "assigned_url": target.url,
                "window": window,
                "mapping_status": mapping_status,
                "observed_pages": observed_pages,
                "observed_rows": observed,
                "metrics": metrics,
                "priority": priority,
            }
            window_queries.append(record)
            query_rows.append(record)
        window_payloads.append({**window, "queries": window_queries})

    statuses = {item["mapping_status"] for item in query_rows}
    if "URL_MAPPING_CONFLICT" in statuses:
        overall_status = "GSC_HISTORY_HAS_MAPPING_CONFLICT"
    elif "MAPPING_VERIFIED" in statuses:
        overall_status = "GSC_HISTORY_READY"
    else:
        overall_status = "GSC_HISTORY_UNAVAILABLE"
    return {
        "status": overall_status,
        "property": permission["property"],
        "permission_level": permission["permission_level"],
        "target_url": target.url,
        "date_as_of": as_of_value,
        "windows": window_payloads,
        "query_count": len(query_rows),
        "source": "GOOGLE_SEARCH_CONSOLE_SEARCH_ANALYTICS_API",
        "provenance": "LIVE",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "token_file": str(token_path),
        "no_keyword_inference": True,
        "no_cms_write": True,
        "note": "GSC thiếu dòng được giữ là unavailable; priority chỉ là triage heuristic.",
    }
