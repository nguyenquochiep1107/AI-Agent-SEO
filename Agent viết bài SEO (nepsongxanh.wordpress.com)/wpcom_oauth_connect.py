"""Run the local WordPress.com OAuth2 callback for the SEO agent.

This helper is intentionally limited to authentication and a read-only
connection check. It does not create, edit, upload, or publish any content.
Credentials are read from the local .env file and tokens are written to an
ignored local token file without printing secret values.
"""

from __future__ import annotations

import json
import secrets
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen


PROJECT = Path(__file__).resolve().parent
ENV_PATH = PROJECT / ".env"
TOKEN_PATH = PROJECT / ".wpcom_oauth_token.json"
AUTHORIZE_URL = "https://public-api.wordpress.com/oauth2/authorize"
TOKEN_URL = "https://public-api.wordpress.com/oauth2/token"
SITES_URL = "https://public-api.wordpress.com/rest/v1.1/me/sites"


def load_dotenv(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise SystemExit(f"Không tìm thấy file cấu hình: {path}")
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value
    return values


def required(values: dict[str, str], key: str) -> str:
    value = values.get(key, "").strip()
    if not value or value.startswith("ĐIỀN_"):
        raise SystemExit(f"Thiếu hoặc chưa điền {key} trong {ENV_PATH}")
    return value


def post_form(url: str, data: dict[str, str]) -> dict[str, Any]:
    body = urlencode(data).encode("utf-8")
    request = Request(
        url,
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            raw = response.read().decode("utf-8")
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"WordPress.com từ chối đổi code lấy token: HTTP {exc.code}; {detail[:500]}") from exc
    except URLError as exc:
        raise SystemExit(f"Không kết nối được WordPress.com: {exc.reason}") from exc
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit("WordPress.com trả về dữ liệu token không hợp lệ") from exc
    if not isinstance(result, dict) or not result.get("access_token"):
        raise SystemExit("Phản hồi token không có access_token")
    return result


def get_json(url: str, access_token: str) -> Any:
    request = Request(
        url,
        headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
        method="GET",
    )
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"API read-only trả HTTP {exc.code}: {detail[:500]}") from exc
    except (URLError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Không đọc được API read-only: {exc}") from exc


def verify_site_access(site_id: str, access_token: str) -> dict[str, str]:
    base = f"https://public-api.wordpress.com/rest/v1.1/sites/{site_id}"
    checks: dict[str, str] = {}
    for label, url in {
        "posts": f"{base}/posts/?number=1&fields=ID,post_status",
        "categories": f"{base}/categories/",
        "media": f"{base}/media/?number=1",
    }.items():
        try:
            data = get_json(url, access_token)
        except SystemExit as exc:
            raise SystemExit(f"Endpoint {label} thất bại: {exc}") from exc
        if label == "posts" and not isinstance(data, dict):
            raise SystemExit(f"Endpoint {label} không trả về dữ liệu hợp lệ")
        if label in {"categories", "media"} and not isinstance(data, dict):
            raise SystemExit(f"Endpoint {label} không trả về dữ liệu hợp lệ")
        checks[label] = "ok"
    return checks


class CallbackHandler(BaseHTTPRequestHandler):
    expected_path = "/callback"
    expected_state = ""
    result: dict[str, str] = {}

    def do_GET(self) -> None:  # noqa: N802
        incoming = urlsplit(self.path)
        if incoming.path.rstrip("/") != self.expected_path.rstrip("/"):
            type(self).result = {"error": f"callback_path_mismatch; received_path={incoming.path}"}
            self.send_error(404, "OAuth callback path does not match")
            return
        query = parse_qs(incoming.query)
        if query.get("state", [""])[0] != self.expected_state:
            type(self).result = {"error": "oauth_state_mismatch"}
            self.send_error(400, "OAuth state mismatch")
            return
        if query.get("error"):
            type(self).result = {"error": query.get("error", ["unknown"])[0]}
        else:
            code = query.get("code", [""])[0]
            type(self).result = {"code": code} if code else {"error": f"missing_authorization_code; query_keys={','.join(sorted(query))}"}
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(
            "<html><meta charset='utf-8'><body><h2>Đã nhận phản hồi WordPress.com.</h2>"
            "<p>Bạn có thể quay lại cửa sổ terminal.</p></body></html>".encode("utf-8")
        )

    def log_message(self, format: str, *args: object) -> None:
        return


def main() -> int:
    values = load_dotenv(ENV_PATH)
    site_id = required(values, "WP_SITE_ID")

    if len(sys.argv) > 1 and sys.argv[1] == "--check-existing":
        if not TOKEN_PATH.is_file():
            raise SystemExit(f"Chưa có token tại {TOKEN_PATH}")
        try:
            token_data = json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SystemExit("Token file không hợp lệ") from exc
        access_token = str(token_data.get("access_token", ""))
        if not access_token:
            raise SystemExit("Token file không có access_token")
        print("Token hiện có hợp lệ.")
        print(f"Site ID được cấp quyền: {site_id}")
        verify_site_access(site_id, access_token)
        print("Quyền posts/categories/media: đã kiểm tra")
        print("Kiểm tra chỉ đọc thành công; chưa tạo, sửa, tải lên hoặc xuất bản bài viết.")
        return 0

    client_id = required(values, "WP_OAUTH_CLIENT_ID")
    client_secret = required(values, "WP_OAUTH_CLIENT_SECRET")
    redirect_uri = required(values, "WP_OAUTH_REDIRECT_URI")
    scopes = values.get("WP_OAUTH_SCOPES", "sites posts taxonomy media").replace(",", " ").strip()

    parsed = urlsplit(redirect_uri)
    if parsed.scheme != "http" or parsed.hostname not in {"localhost", "127.0.0.1"}:
        raise SystemExit("WP_OAUTH_REDIRECT_URI phải là callback localhost cho lần kết nối này")
    if not parsed.port:
        raise SystemExit("WP_OAUTH_REDIRECT_URI phải có port, ví dụ :8765")

    state = secrets.token_urlsafe(24)
    CallbackHandler.expected_path = parsed.path or "/callback"
    CallbackHandler.expected_state = state
    CallbackHandler.result = {}

    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": scopes,
        "blog": site_id,
        "state": state,
    }
    auth_url = f"{AUTHORIZE_URL}?{urlencode(params)}"
    server = HTTPServer((parsed.hostname, parsed.port), CallbackHandler)
    print(f"Callback đang lắng nghe tại {redirect_uri}")
    print("Mở URL sau trong trình duyệt để cấp quyền WordPress.com:")
    print(auth_url)
    print("Đang chờ phản hồi OAuth... Không đóng cửa sổ này.")
    server.handle_request()
    server.server_close()

    result = CallbackHandler.result
    if result.get("error"):
        raise SystemExit(f"WordPress.com trả về lỗi OAuth: {result['error']}")
    code = result.get("code", "")
    if not code:
        raise SystemExit("Callback không có authorization code")

    token = post_form(
        TOKEN_URL,
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        },
    )
    token["site_id"] = site_id
    token["obtained_at"] = int(time.time())
    TOKEN_PATH.write_text(json.dumps(token, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    access_token = str(token["access_token"])
    verify_site_access(site_id, access_token)
    print("OAuth thành công.")
    print(f"Site ID được cấp quyền: {site_id}")
    print("Quyền posts/categories/media: đã kiểm tra")
    print(f"Token đã lưu an toàn tại: {TOKEN_PATH.name}")
    print("Chưa tạo, sửa, tải lên hoặc xuất bản bài viết.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("Đã hủy kết nối OAuth.", file=sys.stderr)
        raise SystemExit(130)
