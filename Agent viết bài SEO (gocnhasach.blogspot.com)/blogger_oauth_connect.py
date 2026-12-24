r"""Cấp quyền Blogger cho agent và kiểm tra kết nối chỉ đọc.

  .venv\Scripts\python.exe blogger_oauth_connect.py                   cấp quyền
  .venv\Scripts\python.exe blogger_oauth_connect.py --check-existing  kiểm tra quyền đang có

Script không tạo, sửa hay đăng bài. Token lưu trong .secrets và không được in ra.
"""
from __future__ import annotations

import base64
import hashlib
import secrets
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
import blogger_api as api

WAIT_SECONDS = 300


def authorize() -> None:
    client_id, client_secret = api.load_client()
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    result: dict[str, str] = {}

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            query = parse_qs(urlsplit(self.path).query)
            if query.get("state", [""])[0] != state:
                self.send_error(400)
                return
            result.update({key: query[key][0] for key in ("code", "error") if key in query})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<p>Đã nhận phản hồi. Bạn có thể đóng trang này.</p>".encode("utf-8"))

        def log_message(self, format: str, *args: object) -> None:
            return

    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        redirect_uri = f"http://127.0.0.1:{server.server_port}"
        url = api.AUTH_URL + "?" + urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": api.SCOPE,
                "state": state,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
                "access_type": "offline",
                "prompt": "consent select_account",
            }
        )
        print("Hãy chọn tài khoản Google quản trị blog Góc Nhà Sạch trong trình duyệt.")
        print("Nếu trình duyệt không tự mở, dán địa chỉ này:\n" + url)
        webbrowser.open(url)
        server.timeout = 1
        deadline = time.monotonic() + WAIT_SECONDS
        while not result and time.monotonic() < deadline:
            server.handle_request()
    if "code" not in result:
        raise api.BloggerError("Chưa nhận được cấp quyền; hãy chạy lại")
    token = api.token_request(
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "code": result["code"],
            "code_verifier": verifier,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    )
    if not token.get("refresh_token"):
        raise api.BloggerError("Google không trả refresh token; hãy chạy lại")
    api.save_token(token, token["refresh_token"])


def main() -> int:
    try:
        if "--check-existing" not in sys.argv[1:]:
            authorize()
        print(f"Kết nối thành công với blog: {api.verify_blog()}")
        print("Chưa tạo, sửa hoặc đăng bài nào.")
        return 0
    except api.BloggerError as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
