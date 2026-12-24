"""Read-only Staging connectivity audit.

This runner never reads production credential names and never sends a write
request. It uses .env.staging only if the user creates it separately. With no
staging credentials, it can still detect an outer HTTP Basic challenge such as
cPanel Directory Privacy.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import dotenv_values


TIMEOUT_SECONDS = 20


def error_fields(response: requests.Response | None) -> dict[str, object] | None:
    if response is None:
        return None
    try:
        payload = response.json()
    except ValueError:
        return {
            "http_status": response.status_code,
            "code": "non_json_response",
            "message": "response was not JSON",
        }
    return {
        "http_status": response.status_code,
        "code": str(payload.get("code") or "unavailable"),
        "message": str(payload.get("message") or "unavailable"),
    }


def response_summary(response: requests.Response | None, *, error: dict[str, object] | None = None) -> dict[str, object]:
    if response is None:
        return {"http_status": None, "status": "FAIL", "error": error}
    location = response.headers.get("Location", "")
    parsed_location = urlparse(location)
    www_auth = response.headers.get("WWW-Authenticate", "")
    is_basic_challenge = response.status_code == 401 and www_auth.lower().startswith("basic")
    return {
        "http_status": response.status_code,
        "status": "PASS" if response.ok else "FAIL",
        "content_type": response.headers.get("Content-Type", "").split(";", 1)[0],
        "basic_challenge": is_basic_challenge,
        "redirect": {
            "detected": 300 <= response.status_code < 400,
            "target_scheme": parsed_location.scheme or None,
            "target_host": parsed_location.netloc or None,
        },
        "error": error or (None if response.ok else error_fields(response)),
    }


def request_check(session: requests.Session, method: str, url: str, auth: tuple[str, str] | None) -> dict[str, object]:
    try:
        response = session.request(
            method,
            url,
            auth=auth,
            timeout=TIMEOUT_SECONDS,
            allow_redirects=False,
        )
    except requests.exceptions.RequestException:
        return {
            "http_status": None,
            "status": "FAIL",
            "basic_challenge": False,
            "redirect": {"detected": False, "target_scheme": None, "target_host": None},
            "error": {"code": "request_error", "message": "request could not be completed"},
        }
    return response_summary(response)


def route_methods(index_payload: object, route: str) -> list[str]:
    if not isinstance(index_payload, dict):
        return []
    route_data = (index_payload.get("routes") or {}).get(route)
    if not isinstance(route_data, dict):
        return []
    methods: set[str] = set()
    for endpoint in route_data.get("endpoints", []):
        if isinstance(endpoint, dict):
            methods.update(str(method) for method in endpoint.get("methods", []))
    return sorted(methods)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    project = Path(args.project)
    staging_env_path = project / ".env.staging"
    staging_values = {
        key: str(value)
        for key, value in (dotenv_values(staging_env_path).items() if staging_env_path.is_file() else [])
        if value is not None
    }
    base_url = staging_values.get("STAGING_BASE_URL", "https://fuwa.com.vn/seo-staging").rstrip("/")
    http_basic = None
    if staging_values.get("STAGING_HTTP_BASIC_USERNAME") and staging_values.get("STAGING_HTTP_BASIC_PASSWORD"):
        http_basic = (
            staging_values["STAGING_HTTP_BASIC_USERNAME"],
            staging_values["STAGING_HTTP_BASIC_PASSWORD"],
        )
    wp_app = None
    if staging_values.get("STAGING_WP_USERNAME") and staging_values.get("STAGING_WP_APPLICATION_PASSWORD"):
        wp_app = (
            staging_values["STAGING_WP_USERNAME"],
            staging_values["STAGING_WP_APPLICATION_PASSWORD"],
        )
    wc_app = None
    if staging_values.get("STAGING_WC_CONSUMER_KEY") and staging_values.get("STAGING_WC_CONSUMER_SECRET"):
        wc_app = (
            staging_values["STAGING_WC_CONSUMER_KEY"],
            staging_values["STAGING_WC_CONSUMER_SECRET"],
        )

    parsed_base = urlparse(base_url)
    session = requests.Session()
    session.headers.update({"Accept": "application/json"})

    checks = {
        "staging_root_get": request_check(session, "GET", base_url + "/", http_basic),
        "staging_root_options": request_check(session, "OPTIONS", base_url + "/", http_basic),
        "wp_json_get": request_check(session, "GET", base_url + "/wp-json/", http_basic),
        "wp_json_options": request_check(session, "OPTIONS", base_url + "/wp-json/", http_basic),
        "wp_auth_get": request_check(session, "GET", base_url + "/wp-json/wp/v2/users/me?context=edit", wp_app),
        "posts_get": request_check(session, "GET", base_url + "/wp-json/wp/v2/posts?per_page=1", wp_app),
        "media_get": request_check(session, "GET", base_url + "/wp-json/wp/v2/media?per_page=1", wp_app),
        "plugins_get": request_check(session, "GET", base_url + "/wp-json/wp/v2/plugins?context=edit&per_page=1", wp_app),
        "wc_products_get": request_check(session, "GET", base_url + "/wp-json/wc/v3/products?per_page=1", wc_app),
        "wc_products_options": request_check(session, "OPTIONS", base_url + "/wp-json/wc/v3/products", wc_app),
        "rank_math_get": request_check(session, "GET", base_url + "/wp-json/rankmath/v1/", wp_app),
    }

    # One harmless JSON read is used only to inspect route methods if the REST index is reachable.
    index_payload = None
    if checks["wp_json_get"]["http_status"] == 200:
        try:
            index_response = session.get(
                base_url + "/wp-json/",
                auth=http_basic,
                timeout=TIMEOUT_SECONDS,
                allow_redirects=False,
            )
            index_payload = index_response.json() if index_response.ok else None
        except (requests.exceptions.RequestException, ValueError):
            index_payload = None

    outer_basic_detected = bool(
        checks["staging_root_get"].get("basic_challenge")
        or checks["wp_json_get"].get("basic_challenge")
    )
    app_auth_not_tested = not wp_app or not wc_app
    auth_header_conflict_risk = bool(http_basic and (wp_app or wc_app))

    result = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "staging_base_url": base_url,
        "base_url_is_https": parsed_base.scheme == "https" and bool(parsed_base.netloc),
        "separate_staging_env_exists": staging_env_path.is_file(),
        "credentials": {
            "directory_basic_configured": bool(http_basic),
            "wp_app_configured": bool(wp_app),
            "wc_consumer_configured": bool(wc_app),
            "production_credentials_used": False,
            "secrets_logged": False,
        },
        "checks": checks,
        "route_methods_if_index_readable": {
            "wp_posts": route_methods(index_payload, "/wp/v2/posts"),
            "wp_media": route_methods(index_payload, "/wp/v2/media"),
            "wc_products": route_methods(index_payload, "/wc/v3/products"),
        },
        "directory_privacy": {
            "status": "PASS" if outer_basic_detected else "NOT_VERIFIED",
            "basic_challenge_detected": outer_basic_detected,
            "authentication_layer": "outer HTTP Basic challenge detected" if outer_basic_detected else "not observed",
            "application_auth_compatibility": "NOT_VERIFIED" if outer_basic_detected else "NOT_VERIFIED",
            "authorization_header_conflict_risk": auth_header_conflict_risk,
        },
        "classification": {
            "wordpress_staging_api": "PASS" if checks["wp_json_get"]["http_status"] == 200 else "FAIL",
            "woocommerce_staging_api": "PASS" if checks["wc_products_get"]["http_status"] == 200 else "FAIL",
            "agent1_authentication": "PASS" if checks["wp_auth_get"]["http_status"] == 200 else "NOT_VERIFIED" if app_auth_not_tested else "FAIL",
            "agent2_authentication": "PASS" if checks["wc_products_get"]["http_status"] == 200 else "NOT_VERIFIED" if app_auth_not_tested else "FAIL",
            "plugin_inventory": "PASS" if checks["plugins_get"]["http_status"] == 200 else "NOT_VERIFIED",
            "staging_isolation": "NOT_VERIFIED",
        },
        "safety": {
            "methods_used": ["GET", "OPTIONS"],
            "write_requests_sent": False,
            "production_credentials_used": False,
            "production_or_staging_configuration_changed": False,
        },
    }
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "base_url_is_https": result["base_url_is_https"],
        "separate_staging_env_exists": result["separate_staging_env_exists"],
        "credentials": result["credentials"],
        "directory_privacy": result["directory_privacy"],
        "classification": result["classification"],
        "key_http_results": {
            key: {"http_status": value.get("http_status"), "status": value.get("status"), "basic_challenge": value.get("basic_challenge")}
            for key, value in checks.items()
        },
        "safety": result["safety"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
