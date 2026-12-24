"""Tạo và đọc lại một bản nháp kiểm tra trên Blogspot.

Script chỉ chạy khi BLOG_PUBLISH_MODE=draft_only, không tạo bản thứ hai nếu
bản nháp kiểm tra đã có, và không bao giờ đăng công khai.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
import blogger_api as api

TITLE = "Bản nháp kiểm tra kết nối API — Góc Nhà Sạch"
CONTENT = "<p>Đây là bản nháp kiểm tra kết nối. Bạn có thể xóa sau khi kiểm tra.</p>"


def main() -> int:
    try:
        env = api.require_draft_only()
        api.verify_blog()
        post = api.find_by_title(TITLE)
        if post:
            print("Bản nháp kiểm tra đã tồn tại; không tạo bản thứ hai.")
        else:
            content = CONTENT
            if env.get("CLOUDFLARE_IMAGE_URL"):  # ảnh thử do scripts/thiet_lap_kho_anh.py tải lên
                url = env["CLOUDFLARE_IMAGE_URL"].rstrip("/") + "/test/thu-kho-anh.jpg"
                content += f'<figure><img src="{url}" alt="Ảnh thử kho ảnh" width="1024" height="1024" style="max-width:100%;height:auto"/></figure>'
            post = api.create_draft(TITLE, content, [])
            print("Tạo bản nháp kiểm tra thành công.")
        print(f"ID: {post['id']}\nTrạng thái: {post.get('status')}\nMở để xem: {api.edit_url(post['id'])}")
        return 0
    except api.BloggerError as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
