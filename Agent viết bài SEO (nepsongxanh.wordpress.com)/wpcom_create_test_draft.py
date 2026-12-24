"""Create and verify one clearly labelled WordPress.com test Draft.

This script performs one intentional write: a Draft only. It refuses to run
unless WP_PUBLISH_MODE=draft_only, checks for the fixed test slug first, and
reads the created post back by ID. It never publishes, schedules, uploads
media, or changes an existing post.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


PROJECT = Path(__file__).resolve().parent
ENV_PATH = PROJECT / ".env"
TOKEN_PATH = PROJECT / ".wpcom_oauth_token.json"
SITE_ID = "259284117"
TEST_SLUG = "kiem-tra-ket-noi-api-nep-song-xanh"
TEST_TITLE = "Bản nháp kiểm tra kết nối API — Nếp Sống Xanh"
BASE_URL = f"https://public-api.wordpress.com/rest/v1.1/sites/{SITE_ID}"


def load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def request_json(method: str, url: str, token: str, *, form: dict[str, str] | None = None) -> tuple[int, object]:
    data = urlencode(form).encode("utf-8") if form is not None else None
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        if exc.code == 404:
            return 404, None
        raise SystemExit(f"WordPress.com API trả HTTP {exc.code}: {body[:500]}") from exc
    except (URLError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Không gọi được WordPress.com API: {exc}") from exc


def main() -> int:
    if not ENV_PATH.is_file():
        raise SystemExit(f"Không tìm thấy {ENV_PATH}")
    if not TOKEN_PATH.is_file():
        raise SystemExit(f"Không tìm thấy token OAuth: {TOKEN_PATH}")
    env = load_env(ENV_PATH)
    if env.get("WP_PUBLISH_MODE", "").strip().lower() != "draft_only":
        raise SystemExit("Dừng an toàn: WP_PUBLISH_MODE phải là draft_only")
    token_data = json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
    token = str(token_data.get("access_token", ""))
    if not token:
        raise SystemExit("Token OAuth không có access_token")

    existing_status, existing = request_json(
        "GET",
        f"{BASE_URL}/posts/slug:{TEST_SLUG}?fields=ID,status,slug,URL",
        token,
    )
    if existing_status == 200 and isinstance(existing, dict):
        print("Draft kiểm tra đã tồn tại; không tạo bản thứ hai.")
        print(f"ID: {existing.get('ID')}")
        print(f"Status: {existing.get('status')}")
        print(f"URL: {existing.get('URL')}")
        return 0

    content = (
        "<p>Đây là bản nháp kiểm tra kết nối API cho website Nếp Sống Xanh.</p>"
        "<p>Bản nháp này được tạo tự động để xác nhận agent có thể gửi nội dung ở trạng thái Draft.</p>"
        "<p>Nội dung này chưa phải bài SEO chính thức và không được xuất bản tự động.</p>"
    )
    status, response = request_json(
        "POST",
        f"{BASE_URL}/posts/new/?context=edit",
        token,
        form={
            "title": TEST_TITLE,
            "content": content,
            "slug": TEST_SLUG,
            "status": "draft",
            "publicize": "false",
        },
    )
    if status not in {200, 201} or not isinstance(response, dict):
        raise SystemExit("API không trả về post Draft hợp lệ")
    post_id = response.get("ID")
    if not post_id or str(response.get("status", "")).lower() != "draft":
        raise SystemExit(f"API trả kết quả không an toàn: status={response.get('status')!r}")

    verify_status, verified = request_json(
        "GET",
        f"{BASE_URL}/posts/{int(post_id)}?context=edit&fields=ID,title,slug,status,URL",
        token,
    )
    if verify_status != 200 or not isinstance(verified, dict):
        raise SystemExit("Không đọc lại được Draft vừa tạo để xác minh")
    if str(verified.get("status", "")).lower() != "draft" or verified.get("slug") != TEST_SLUG:
        raise SystemExit("Draft read-back không khớp trạng thái hoặc slug an toàn")

    print("Tạo Draft kiểm tra thành công.")
    print(f"ID: {verified.get('ID')}")
    print(f"Status: {verified.get('status')}")
    print(f"Slug: {verified.get('slug')}")
    print(f"URL: {verified.get('URL')}")
    print("Không tải media và không xuất bản.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("Đã hủy.", file=sys.stderr)
        raise SystemExit(130)
