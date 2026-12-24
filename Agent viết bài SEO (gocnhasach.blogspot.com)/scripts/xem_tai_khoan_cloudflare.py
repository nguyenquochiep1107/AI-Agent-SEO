"""Xem tên tài khoản Cloudflare đang dùng để tạo ảnh. Chỉ đọc, không in token.

  .venv\\Scripts\\python.exe scripts\\xem_tai_khoan_cloudflare.py

Tên mặc định của tài khoản Cloudflare thường chứa email đăng ký.
"""
import sys
from pathlib import Path

import requests
from dotenv import dotenv_values

API = "https://api.cloudflare.com/client/v4"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    env = dotenv_values(Path(__file__).resolve().parent.parent / ".env", encoding="utf-8")
    account = (env.get("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    token = (env.get("CLOUDFLARE_API_TOKEN") or "").strip()
    if not account or not token:
        print("Thiếu mã Cloudflare trong .env")
        return 1

    name = None
    for url in (f"{API}/accounts/{account}", f"{API}/accounts"):
        try:
            data = requests.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=30).json()
        except (requests.RequestException, ValueError):
            continue
        found = data.get("result") or []
        for item in found if isinstance(found, list) else [found]:
            if item.get("id") == account:
                name = item.get("name")
        if name:
            break

    print("Tên tài khoản:", name or "mã hiện tại không có quyền xem tên")
    print("4 ký tự đầu của Account ID:", account[:4])
    return 0


if __name__ == "__main__":
    sys.exit(main())
