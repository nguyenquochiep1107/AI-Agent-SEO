"""Read-only duplicate Focus Keyword audit for the FUWA3E keyword workbook.

This script reads prepared source rows from JSON exported by the spreadsheet
runtime, scans WordPress REST endpoints with GET only, and writes a sanitized
JSON result for the workbook builder. It never writes to WordPress and never
stores credentials in the output.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import unicodedata
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv


TIMEOUT_SECONDS = 20
PER_PAGE = 100
FOCUS_META_KEY = "rank_math_focus_keyword"


def normalize_text(value: object) -> str:
    """Normalize Unicode, case, and repeated whitespace for exact matching."""
    text = unicodedata.normalize("NFC", str(value or ""))
    return " ".join(text.strip().split()).casefold()


def split_keyword_cell(value: object, *, allow_commas: bool) -> list[str]:
    if value is None or str(value).strip() == "":
        return []
    separators = r"[;\n\r|•]+"
    if allow_commas:
        separators = r"[;,\n\r|•]+"
    parts = re.split(separators, str(value))
    return [" ".join(part.strip().split()) for part in parts if part.strip()]


def add_keyword(
    records: OrderedDict[str, dict[str, Any]],
    *,
    keyword: str,
    keyword_type: str,
    sheet_name: str,
    cluster: str,
    row_number: int,
) -> None:
    normalized = normalize_text(keyword)
    if not normalized:
        return
    if normalized not in records:
        records[normalized] = {
            "keyword": keyword,
            "normalized": normalized,
            "types": [],
            "sheets": [],
            "clusters": [],
            "source_rows": [],
            "occurrences": 0,
        }
    record = records[normalized]
    record["occurrences"] += 1
    if keyword_type not in record["types"]:
        record["types"].append(keyword_type)
    if sheet_name not in record["sheets"]:
        record["sheets"].append(sheet_name)
    if cluster and cluster not in record["clusters"]:
        record["clusters"].append(cluster)
    record["source_rows"].append(
        {
            "sheet": sheet_name,
            "row": row_number,
            "type": keyword_type,
            "cluster": cluster,
        }
    )


def extract_keywords(source_data: dict[str, list[list[Any]]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    records: OrderedDict[str, dict[str, Any]] = OrderedDict()
    per_sheet: dict[str, dict[str, int]] = {}

    sheet_specs = {
        "01_KEYWORD_CLUSTER": [
            (3, "Primary Keywords", True),
            (4, "Secondary Keywords", True),
            (5, "Long-tail Keywords", False),
        ],
        "02_AGENT1_DE_XUAT": [
            (2, "Primary Keywords", True),
            (4, "Secondary Keywords", True),
            (5, "Long-tail / question", False),
        ],
    }

    for sheet_name, specs in sheet_specs.items():
        rows = source_data.get(sheet_name, [])
        if len(rows) < 5:
            raise RuntimeError(f"required sheet has no data rows: {sheet_name}")
        sheet_keys: set[str] = set()
        occurrences = 0
        for row_index, row in enumerate(rows[4:], start=5):
            if not row or all(value is None for value in row):
                continue
            code = str(row[0] or "").strip()
            cluster_name = str(row[1] or "").strip()
            cluster = f"{code} – {cluster_name}" if cluster_name else code
            for column_index, keyword_type, allow_commas in specs:
                for keyword in split_keyword_cell(
                    row[column_index] if column_index < len(row) else None,
                    allow_commas=allow_commas,
                ):
                    occurrences += 1
                    sheet_keys.add(normalize_text(keyword))
                    add_keyword(
                        records,
                        keyword=keyword,
                        keyword_type=keyword_type,
                        sheet_name=sheet_name,
                        cluster=cluster,
                        row_number=row_index,
                    )
        per_sheet[sheet_name] = {
            "extracted_occurrences": occurrences,
            "unique_keywords": len(sheet_keys),
        }

    return list(records.values()), per_sheet


def load_credentials() -> tuple[str, str, str]:
    dotenv_path = Path(__file__).resolve().with_name(".env")
    if not dotenv_path.is_file():
        raise RuntimeError(".env was not found in the project directory")
    load_dotenv(dotenv_path=dotenv_path, override=True)
    base_url = os.getenv("WP_BASE_URL", "").strip().rstrip("/")
    username = os.getenv("WP_USERNAME", "").strip()
    application_password = os.getenv("WP_APPLICATION_PASSWORD", "").strip()
    missing = [
        name
        for name, value in (
            ("WP_BASE_URL", base_url),
            ("WP_USERNAME", username),
            ("WP_APPLICATION_PASSWORD", application_password),
        )
        if not value
    ]
    if missing:
        raise RuntimeError("missing required .env variable(s): " + ", ".join(missing))
    parsed = urlparse(base_url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise RuntimeError("WP_BASE_URL must be a valid HTTPS URL")
    return base_url, username, application_password


def sanitize_message(message: str, base_url: str, username: str, password: str) -> str:
    safe = message
    for private_value in (base_url, username, password):
        if private_value:
            safe = safe.replace(private_value, "[redacted]")
    return re.sub(r"<[^>]*>", "", safe).strip()


def api_error(response: requests.Response, base_url: str, username: str, password: str) -> dict[str, Any]:
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    return {
        "status": response.status_code,
        "code": str(payload.get("code") or "unavailable"),
        "message": sanitize_message(
            str(payload.get("message") or "response was not valid JSON"),
            base_url,
            username,
            password,
        ),
    }


def request_json(
    session: requests.Session,
    method: str,
    url: str,
    auth: tuple[str, str],
    *,
    base_url: str,
    username: str,
    password: str,
    params: dict[str, Any] | None = None,
) -> tuple[requests.Response | None, dict[str, Any] | list[Any] | None, dict[str, Any] | None]:
    """Perform one GET without following redirects or printing response data."""
    try:
        response = session.request(
            method,
            url,
            auth=auth,
            params=params,
            timeout=TIMEOUT_SECONDS,
            allow_redirects=False,
        )
    except requests.exceptions.RequestException:
        return None, None, {
            "status": None,
            "code": "request_error",
            "message": "HTTPS request could not be completed",
        }
    if 300 <= response.status_code < 400:
        location = response.headers.get("Location", "")
        parsed_location = urlparse(location)
        return response, None, {
            "status": response.status_code,
            "code": "redirect_not_followed",
            "message": "redirect detected; no credential was forwarded",
            "redirect_host": parsed_location.netloc or "relative",
        }
    if not response.ok:
        return response, None, api_error(response, base_url, username, password)
    try:
        return response, response.json(), None
    except ValueError:
        return response, None, {
            "status": response.status_code,
            "code": "invalid_json",
            "message": "response was not valid JSON",
        }


def get_focus_values(item: dict[str, Any]) -> tuple[list[str], bool]:
    """Read Rank Math focus keyword from REST-exposed meta fields only."""
    raw_values: list[Any] = []
    field_observed = False

    top_level = item.get(FOCUS_META_KEY)
    if FOCUS_META_KEY in item:
        field_observed = True
        raw_values.append(top_level)

    meta = item.get("meta")
    if isinstance(meta, dict) and FOCUS_META_KEY in meta:
        field_observed = True
        raw_values.append(meta.get(FOCUS_META_KEY))

    meta_data = item.get("meta_data")
    if isinstance(meta_data, list):
        for entry in meta_data:
            if isinstance(entry, dict) and entry.get("key") == FOCUS_META_KEY:
                field_observed = True
                raw_values.append(entry.get("value"))

    values: list[str] = []
    for raw in raw_values:
        if isinstance(raw, list):
            parts = raw
        else:
            parts = re.split(r"[,;\n\r|•]+", str(raw or ""))
        for part in parts:
            cleaned = " ".join(str(part).strip().split())
            if cleaned and cleaned not in values:
                values.append(cleaned)
    return values, field_observed


def item_metadata(item: dict[str, Any], endpoint_type: str, base_url: str) -> dict[str, Any]:
    focus_values, field_observed = get_focus_values(item)
    title_data = item.get("title")
    if isinstance(title_data, dict):
        title = title_data.get("raw") or title_data.get("rendered") or ""
    else:
        title = item.get("name") or ""
    url = item.get("link") or item.get("permalink") or ""
    post_id = item.get("id")
    if not url and post_id:
        url = f"{base_url}/?p={post_id}"
    return {
        "id": post_id,
        "type": endpoint_type,
        "slug": item.get("slug") or "",
        "status": item.get("status") or "",
        "title": str(title),
        "url": str(url),
        "focus_keywords": focus_values,
        "focus_field_observed": field_observed,
    }


def route_candidates(index_payload: dict[str, Any], base_url: str) -> list[tuple[str, str]]:
    routes = index_payload.get("routes") if isinstance(index_payload, dict) else {}
    candidates: list[tuple[str, str]] = []
    if isinstance(routes, dict):
        for route in routes:
            match = re.fullmatch(r"/wp/v2/(products?|product)", route)
            if match:
                candidates.append(("product", f"{base_url}/wp-json{route}"))
    candidates.extend(
        [
            ("product", f"{base_url}/wp-json/wp/v2/products"),
            ("product", f"{base_url}/wp-json/wp/v2/product"),
            ("product", f"{base_url}/wp-json/wc/v3/products"),
        ]
    )
    deduped: list[tuple[str, str]] = []
    seen: set[str] = set()
    for kind, url in candidates:
        if url not in seen:
            seen.add(url)
            deduped.append((kind, url))
    return deduped


STATUSES_TO_SCAN = ["publish", "future", "draft", "pending", "private"]


def scan_collection_status(
    session: requests.Session,
    *,
    label: str,
    endpoint_type: str,
    endpoint: str,
    base_url: str,
    username: str,
    password: str,
    auth: tuple[str, str],
    status_value: str,
    context_value: str = "edit",
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    items: list[dict[str, Any]] = []
    page = 1
    total_pages: int | None = None
    errors: list[dict[str, Any]] = []
    focus_field_observed = False

    while True:
        response, payload, error = request_json(
            session,
            "GET",
            endpoint,
            auth,
            base_url=base_url,
            username=username,
            password=password,
            params={
                "context": context_value,
                "status": status_value,
                "per_page": PER_PAGE,
                "page": page,
            },
        )
        if error:
            errors.append(error)
            break
        if not isinstance(payload, list):
            errors.append(
                {
                    "status": response.status_code if response else None,
                    "code": "unexpected_json_shape",
                    "message": "collection response was not a JSON array",
                }
            )
            break

        for item in payload:
            if isinstance(item, dict):
                metadata = item_metadata(item, endpoint_type, base_url)
                items.append(metadata)
                focus_field_observed = focus_field_observed or metadata["focus_field_observed"]

        if total_pages is None:
            try:
                total_pages = int(response.headers.get("X-WP-TotalPages", "1")) if response else 1
            except ValueError:
                total_pages = 1
        if page >= total_pages or len(payload) < PER_PAGE:
            break
        page += 1

    complete = not errors and (focus_field_observed or not items)
    note = "complete for records returned by this REST endpoint"
    if not focus_field_observed and items:
        note = "Rank Math focus-keyword field was not exposed in the REST response"
    if errors:
        note = "; ".join(error.get("message", "request failed") for error in errors)

    return {
        "label": label,
        "endpoint": endpoint,
        "status_filter": status_value,
        "context": context_value,
        "status": "ok" if not errors else "incomplete",
        "records_returned": len(items),
        "pages_checked": page,
        "focus_field_observed": focus_field_observed,
        "complete": complete,
        "errors": errors,
        "note": note,
    }, items


def scan_collection(
    session: requests.Session,
    *,
    label: str,
    endpoint_type: str,
    endpoint: str,
    base_url: str,
    username: str,
    password: str,
    auth: tuple[str, str],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Scan status=any, then fall back to individual statuses if needed."""
    any_scope, any_items = scan_collection_status(
        session,
        label=label,
        endpoint_type=endpoint_type,
        endpoint=endpoint,
        base_url=base_url,
        username=username,
        password=password,
        auth=auth,
        status_value="any",
    )
    invalid_status = any(
        error.get("code") == "rest_invalid_param" and "status" in error.get("message", "")
        for error in any_scope.get("errors", [])
    )
    if not invalid_status:
        if any_scope.get("errors") and not any_items:
            view_scope, view_items = scan_collection_status(
                session,
                label=label,
                endpoint_type=endpoint_type,
                endpoint=endpoint,
                base_url=base_url,
                username=username,
                password=password,
                auth=auth,
                status_value="publish",
                context_value="view",
            )
            if view_scope.get("status") == "ok":
                view_scope["complete"] = False
                view_scope["note"] = "public published records only; Rank Math focus-keyword verification is incomplete"
                view_scope["fallback_from"] = any_scope
                return view_scope, view_items
        return any_scope, any_items

    status_scopes: list[dict[str, Any]] = []
    combined_items: list[dict[str, Any]] = []
    for status_value in STATUSES_TO_SCAN:
        status_scope, status_items = scan_collection_status(
            session,
            label=label,
            endpoint_type=endpoint_type,
            endpoint=endpoint,
            base_url=base_url,
            username=username,
            password=password,
            auth=auth,
            status_value=status_value,
        )
        status_scopes.append(status_scope)
        combined_items.extend(status_items)

    deduped_items: list[dict[str, Any]] = []
    seen_ids: set[tuple[Any, str, str]] = set()
    for item in combined_items:
        item_key = (item.get("id"), item.get("type", ""), item.get("url", ""))
        if item_key not in seen_ids:
            seen_ids.add(item_key)
            deduped_items.append(item)

    errors = [
        error
        for scope in status_scopes
        for error in scope.get("errors", [])
    ]
    focus_field_observed = any(scope.get("focus_field_observed") for scope in status_scopes)
    complete = all(scope.get("complete") for scope in status_scopes)
    if not focus_field_observed and deduped_items:
        complete = False
    note = "complete for individually queried statuses returned by this REST endpoint"
    if not focus_field_observed and deduped_items:
        note = "Rank Math focus-keyword field was not exposed in the REST response"
    if errors:
        note = "; ".join(error.get("message", "request failed") for error in errors)

    if errors and not deduped_items:
        view_scope, view_items = scan_collection_status(
            session,
            label=label,
            endpoint_type=endpoint_type,
            endpoint=endpoint,
            base_url=base_url,
            username=username,
            password=password,
            auth=auth,
            status_value="publish",
            context_value="view",
        )
        if view_scope.get("status") == "ok":
            view_scope["complete"] = False
            view_scope["note"] = "public published records only; Rank Math focus-keyword verification is incomplete"
            view_scope["fallback_from"] = {
                "errors": errors,
                "status_scopes": status_scopes,
            }
            return view_scope, view_items

    return {
        "label": label,
        "endpoint": endpoint,
        "status_filter": "publish,future,draft,pending,private",
        "status": "ok" if not errors else "incomplete",
        "records_returned": len(deduped_items),
        "pages_checked": sum(scope.get("pages_checked", 0) for scope in status_scopes),
        "focus_field_observed": focus_field_observed,
        "complete": complete,
        "errors": errors,
        "status_scopes": status_scopes,
        "note": note,
    }, deduped_items


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-data", required=True)
    parser.add_argument("--output-json", required=True)
    args = parser.parse_args()

    source_data = json.loads(Path(args.source_data).read_text(encoding="utf-8"))
    keyword_records, per_sheet = extract_keywords(source_data)
    base_url, username, password = load_credentials()
    auth = (username, password)
    session = requests.Session()
    session.headers.update({"Accept": "application/json"})

    scopes: list[dict[str, Any]] = []
    scanned_items: list[dict[str, Any]] = []

    index_response, index_payload, index_error = request_json(
        session,
        "GET",
        f"{base_url}/wp-json/",
        auth,
        base_url=base_url,
        username=username,
        password=password,
    )
    if index_error or not isinstance(index_payload, dict):
        index_error = index_error or {
            "status": index_response.status_code if index_response else None,
            "code": "invalid_index",
            "message": "REST API index was not available as JSON",
        }
        index_payload = {}

    user_response, user_payload, user_error = request_json(
        session,
        "GET",
        f"{base_url}/wp-json/wp/v2/users/me",
        auth,
        base_url=base_url,
        username=username,
        password=password,
        params={"context": "edit"},
    )
    roles = []
    if isinstance(user_payload, dict) and isinstance(user_payload.get("roles"), list):
        roles = [str(role) for role in user_payload["roles"]]

    for label, endpoint_type, endpoint in [
        ("Posts", "post", f"{base_url}/wp-json/wp/v2/posts"),
        ("Pages", "page", f"{base_url}/wp-json/wp/v2/pages"),
    ]:
        scope, items = scan_collection(
            session,
            label=label,
            endpoint_type=endpoint_type,
            endpoint=endpoint,
            base_url=base_url,
            username=username,
            password=password,
            auth=auth,
        )
        scopes.append(scope)
        scanned_items.extend(items)

    product_attempts: list[dict[str, Any]] = []
    product_scope: tuple[dict[str, Any], list[dict[str, Any]]] | None = None
    for endpoint_type, endpoint in route_candidates(index_payload, base_url):
        scope, items = scan_collection(
            session,
            label="Products",
            endpoint_type=endpoint_type,
            endpoint=endpoint,
            base_url=base_url,
            username=username,
            password=password,
            auth=auth,
        )
        product_attempts.append(scope)
        if scope["status"] == "ok":
            product_scope = (scope, items)
            break
    if product_scope:
        scopes.append(product_scope[0])
        scanned_items.extend(product_scope[1])
    else:
        scopes.append(
            {
                "label": "Products",
                "endpoint": "",
                "status": "unavailable",
                "records_returned": 0,
                "pages_checked": 0,
                "focus_field_observed": False,
                "complete": False,
                "errors": product_attempts,
                "attempts": product_attempts,
                "note": "No readable WordPress/WooCommerce product REST endpoint was found",
            }
        )

    focus_index: dict[str, list[dict[str, Any]]] = {}
    focus_field_urls = 0
    nonempty_focus_urls = 0
    for item in scanned_items:
        if item.get("focus_field_observed"):
            focus_field_urls += 1
        if item.get("focus_keywords"):
            nonempty_focus_urls += 1
        for focus in item.get("focus_keywords", []):
            key = normalize_text(focus)
            if not key:
                continue
            focus_index.setdefault(key, []).append(
                {
                    "focus_keyword": focus,
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "post_id": item.get("id"),
                    "post_type": item.get("type", ""),
                    "status": item.get("status", ""),
                }
            )

    for record in keyword_records:
        matches = focus_index.get(record["normalized"], [])
        deduped_matches: list[dict[str, Any]] = []
        seen_match_keys: set[tuple[Any, str, str]] = set()
        for match in matches:
            match_key = (match.get("post_id"), match.get("focus_keyword", ""), match.get("url", ""))
            if match_key not in seen_match_keys:
                seen_match_keys.add(match_key)
                deduped_matches.append(match)
        record["matches"] = deduped_matches
        if deduped_matches:
            record["result"] = "TRÙNG"
        else:
            record["result"] = "KHÔNG TRÙNG"

    scope_complete = all(bool(scope.get("complete")) for scope in scopes)
    field_available = any(bool(scope.get("focus_field_observed")) for scope in scopes)
    role_visibility_limited = "administrator" not in roles
    verification_complete = scope_complete and field_available and not role_visibility_limited and not index_error and not user_error
    if not verification_complete:
        for record in keyword_records:
            if record["result"] != "TRÙNG":
                record["result"] = "CHƯA XÁC MINH"

    result = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_sheets": ["01_KEYWORD_CLUSTER", "02_AGENT1_DE_XUAT"],
        "per_sheet": per_sheet,
        "unique_keyword_count": len(keyword_records),
        "keywords": keyword_records,
        "scopes": scopes,
        "scanned_items": scanned_items,
        "focus_field_urls": focus_field_urls,
        "nonempty_focus_urls": nonempty_focus_urls,
        "total_urls_checked": len({item.get("url") or f"id:{item.get('id')}" for item in scanned_items}),
        "verification_complete": verification_complete,
        "role_visibility_limited": role_visibility_limited,
        "roles": roles,
        "index_error": index_error,
        "user_error": user_error,
        "limitations": [
            "Results cover only records returned by the authenticated REST API.",
            "A non-administrator role may not expose every private, draft, scheduled, or product record.",
        ],
    }
    Path(args.output_json).write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    counts = {
        "TRÙNG": sum(record["result"] == "TRÙNG" for record in keyword_records),
        "KHÔNG TRÙNG": sum(record["result"] == "KHÔNG TRÙNG" for record in keyword_records),
        "CHƯA XÁC MINH": sum(record["result"] == "CHƯA XÁC MINH" for record in keyword_records),
    }
    print(json.dumps({
        "per_sheet": per_sheet,
        "unique_keyword_count": len(keyword_records),
        "counts": counts,
        "scope_summary": [
            {
                "label": scope["label"],
                "status": scope["status"],
                "records_returned": scope["records_returned"],
                "focus_field_observed": scope["focus_field_observed"],
                "complete": scope["complete"],
            }
            for scope in scopes
        ],
        "total_urls_checked": result["total_urls_checked"],
        "focus_field_urls": focus_field_urls,
        "nonempty_focus_urls": nonempty_focus_urls,
        "verification_complete": verification_complete,
        "roles": roles,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
