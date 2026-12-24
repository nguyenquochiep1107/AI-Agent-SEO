"""Lấy token API cho 1 nền tảng và lưu vào biến môi trường Windows.

Cách dùng (PowerShell, trong thư mục dự án):

    python scripts/connect_platform.py tumblr
    python scripts/connect_platform.py band --paste-token
    python scripts/connect_platform.py tumblr --refresh
    python scripts/connect_platform.py blogger
    python scripts/connect_platform.py bluesky
    python scripts/connect_platform.py mastodon

Script KHÔNG đăng bài, KHÔNG in token ra màn hình. Nó chỉ:
1. hỏi Client ID / Client Secret (gõ ẩn),
2. mở trình duyệt tới trang cho phép của nền tảng,
3. nhận lại URL sau khi anh bấm "Cho phép", đổi mã lấy token,
4. lưu token bằng ``setx`` vào biến môi trường người dùng.
"""

from __future__ import annotations

import argparse
import getpass
import os
import subprocess
from pathlib import Path
import sys
import webbrowser

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oauth_platforms import (  # noqa: E402
    BLOGGER_REDIRECT, DEFAULT_REDIRECT, PLATFORMS, OAuthError, bluesky_login, exchange_code, extract_code,
    new_session, refresh_token, save_env, store_bluesky_session, store_token,
)


def read_secret(label: str) -> str:
    """Đọc bí mật từ clipboard (Windows) để không phải dán vào ô ẩn."""
    if sys.platform.startswith("win"):
        input(f"Copy {label} (Ctrl+C trên trình duyệt), rồi quay lại đây bấm Enter... ")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"], capture_output=True, text=True, encoding="utf-8")  # noqa: S603,S607
        value = (out.stdout or "").strip()
        subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value ' '"], capture_output=True)  # noqa: S603,S607 - xóa clipboard
        return value
    return getpass.getpass(f"Nhập {label} (không hiện ra màn hình): ").strip()


def ask(label: str, env_name: str, secret: bool) -> str:
    current = os.environ.get(env_name, "")
    if current:
        keep = input(f"{label}: đã có trong {env_name}. Dùng lại? [Y/n] ").strip().lower()
        if keep in ("", "y", "yes", "c", "co"):
            return current
    value = read_secret(label) if secret else input(f"Nhập {label}: ").strip()
    if any(ord(ch) < 32 for ch in value):
        raise OAuthError(f"{label} có ký tự lạ. Copy lại cho đúng rồi chạy lại.")
    if not value:
        raise OAuthError(f"thiếu {label}")
    if secret:
        print(f"   -> đã nhận {label}: {len(value)} ký tự, kết thúc bằng ...{value[-3:]}")
    save_env(env_name, value)
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kết nối API một nền tảng (chỉ lấy token, không đăng bài)")
    parser.add_argument("platform", choices=sorted(PLATFORMS))
    parser.add_argument("--redirect-uri", default=None, help=f"phải trùng với URL đã khai trong app (mặc định {DEFAULT_REDIRECT}; Blogger {BLOGGER_REDIRECT})")
    parser.add_argument("--paste-token", action="store_true", help="dán token lấy sẵn từ trang developer (BAND, LinkedIn token generator)")
    parser.add_argument("--refresh", action="store_true", help="làm mới token đã lưu")
    parser.add_argument("--no-browser", action="store_true", help="chỉ in link, không tự mở trình duyệt")
    args = parser.parse_args(argv)
    p = PLATFORMS[args.platform]
    if args.redirect_uri is None:
        args.redirect_uri = BLOGGER_REDIRECT if p.name == "blogger" else DEFAULT_REDIRECT

    try:
        if p.name == "bluesky" and not args.refresh:
            print("== Kết nối BLUESKY (dùng App Password, KHÔNG dùng mật khẩu đăng nhập) ==")
            handle = ask("handle Bluesky (vd: fuwa3e.bsky.social)", p.env("IDENTIFIER"), secret=False).lstrip("@")
            app_password = ask("App Password (dạng xxxx-xxxx-xxxx-xxxx)", p.env("APP_PASSWORD"), secret=True)
            saved = store_bluesky_session(bluesky_login(handle, app_password))
            print("\nĐÃ LƯU: " + ", ".join(saved))
        elif p.name == "mastodon":
            print("== Kết nối MASTODON ==")
            instance = input("Máy chủ Mastodon của bạn [mastodon.social]: ").strip().lower() or "mastodon.social"
            instance = instance.removeprefix("https://").removeprefix("http://").strip("/")
            if not instance or "/" in instance or any(ord(ch) < 33 for ch in instance):
                raise OAuthError("tên máy chủ không hợp lệ, vd: mastodon.social")
            save_env(p.env("INSTANCE"), instance)
            token = read_secret("access token Mastodon (\"Mã truy cập của bạn\")")
            if not token or any(ord(ch) < 33 for ch in token):
                raise OAuthError("token trống hoặc có ký tự lạ")
            print(f"   -> đã nhận token: {len(token)} ký tự, kết thúc bằng ...{token[-3:]}")
            save_env(p.env("TOKEN"), token)
            print(f"\nĐÃ LƯU: {p.env('INSTANCE')}, {p.env('TOKEN')}")
        elif args.paste_token:
            token = read_secret(f"access token {p.name}")
            if not token:
                raise OAuthError("token trống")
            save_env(p.env("TOKEN"), token)
            print(f"\nĐÃ LƯU: {p.env('TOKEN')}")
        elif args.refresh:
            client_id = os.environ.get(p.env("CLIENT_ID"), "")
            client_secret = os.environ.get(p.env("CLIENT_SECRET"), "")
            current = os.environ.get(p.env("REFRESH_TOKEN") if p.name != "threads" else p.env("TOKEN"), "")
            if not current:
                raise OAuthError("chưa có token để làm mới — chạy bước kết nối trước")
            saved = store_token(p, refresh_token(p, client_id, client_secret, current))
            print("\nĐÃ LÀM MỚI: " + ", ".join(saved))
        else:
            print(f"== Kết nối {p.name.upper()} ==")
            print(f"Trang app: {p.developer_portal}")
            print(f"Redirect URI phải khai trong app: {args.redirect_uri}\n")
            client_id = ask("Client ID / App ID / Consumer Key", p.env("CLIENT_ID"), secret=False)
            client_secret = ask("Client Secret / App Secret", p.env("CLIENT_SECRET"), secret=True)
            session = new_session(p, client_id, args.redirect_uri)
            url = session.authorize_url()
            print("\nBƯỚC A. Mở link sau, đăng nhập đúng tài khoản FUWA3E và bấm Cho phép / Allow:\n")
            print(url + "\n")
            if not args.no_browser:
                webbrowser.open(url)
            print("BƯỚC B. Trình duyệt sẽ chuyển tới một trang báo lỗi kiểu 'không kết nối được localhost'.")
            print("        Điều đó là BÌNH THƯỜNG. Copy toàn bộ địa chỉ trên thanh địa chỉ rồi dán vào đây.\n")
            pasted = input("Dán URL: ")
            code = extract_code(pasted, session.state)
            saved = store_token(p, exchange_code(session, client_secret, code))
            print("\nĐÃ LƯU: " + ", ".join(saved))
        print("\nXong. Đóng cửa sổ PowerShell này, mở cửa sổ mới rồi chạy:")
        print(f"    python scripts/check_connections.py {p.name}")
        return 0
    except (OAuthError, KeyboardInterrupt) as exc:
        print(f"\nLỖI: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
