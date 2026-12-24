r"""Publisher Preview Draft cho MỘT Mã bài — Góc Nhà Sạch.

Đưa ảnh của bài lên kho ảnh Cloudflare KV và tạo MỘT bản nháp Blogspot. Không đăng công
khai, không lên lịch, không sửa bài cũ. Không in token.
Chạy từ folder agent:  .venv\Scripts\python.exe scripts\blogger_publish_draft.py --code <Mã bài>
Thư mục bài outputs\agent-1\<Mã bài>\ cần có: post_config.json, ARTICLE.html, images\.
post_config.json: title, slug, excerpt, category, focus_keyword, featured, images[{file,title,alt,caption}].
Trong ARTICLE.html đặt <!--IMG:<file>--> tại vị trí chèn ảnh; ảnh featured phải đứng đầu.
Sau khi đọc lại bản nháp thành công, script tự gọi scripts\update_content_plan.py để ghi Excel.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from html import escape
from pathlib import Path

from PIL import Image

import blogger_api as api
import kho_anh

LABELS = ("Bếp & Chén bát", "Giặt giũ", "Nhà tắm & Sàn nhà", "Mẹ & Bé", "Thực phẩm sạch", "Xe hơi")
MAX_BYTES = 102400


def check_package(folder: Path, cfg: dict, article: str) -> None:
    if cfg["category"] not in LABELS:
        raise api.BloggerError(f"Danh mục phải là một trong: {', '.join(LABELS)}")
    markers = re.findall(r"<!--IMG:(.+?)-->", article)
    files = [image["file"] for image in cfg["images"]]
    if sorted(markers) != sorted(files):
        raise api.BloggerError(f"Vị trí ảnh trong ARTICLE.html không khớp danh sách ảnh: {markers} / {files}")
    if markers and markers[0] != cfg["featured"]:
        raise api.BloggerError("Ảnh featured phải là ảnh đầu tiên trong ARTICLE.html")
    for image in cfg["images"]:
        if image["alt"].strip().upper() in ("", "PENDING"):
            raise api.BloggerError(f"Ảnh {image['file']} còn thiếu ALT")
        path = folder / "images" / image["file"]
        if not path.is_file():
            raise api.BloggerError(f"Thiếu ảnh {path}")
        with Image.open(path) as opened:
            width, height = opened.size
        if width != height or path.stat().st_size > MAX_BYTES:
            raise api.BloggerError(f"Ảnh không đạt 1:1 và ≤100 KB: {image['file']} {width}x{height} {path.stat().st_size}B")


def insert_images(article: str, images: list[dict], media: dict[str, dict]) -> str:
    for image in images:
        item = media[image["file"]]
        block = (
            f'<figure><img src="{escape(item["url"])}" alt="{escape(image["alt"])}" '
            f'width="{item["width"]}" height="{item["height"]}" style="max-width:100%;height:auto"/>'
            f'<figcaption>{escape(image["caption"])}</figcaption></figure>'
        )
        article = article.replace(f"<!--IMG:{image['file']}-->", block)
    return article


def run(code: str) -> dict:
    folder = api.PROJECT / "outputs" / "agent-1" / code
    result_path = folder / "PUBLISH_RESULT.json"
    if result_path.exists():
        raise api.BloggerError(f"Bài {code} đã có PUBLISH_RESULT.json; không tạo bản nháp thứ hai")
    env = api.require_draft_only()
    missing = [k for k in kho_anh.KEYS if not env.get(k)]
    if missing:
        raise api.BloggerError("Thiếu trong .env: " + ", ".join(missing))
    cfg = json.loads((folder / "post_config.json").read_text(encoding="utf-8"))
    article = (folder / "ARTICLE.html").read_text(encoding="utf-8")
    check_package(folder, cfg, article)
    api.verify_blog()
    existing = api.find_by_title(cfg["title"])
    if existing:
        raise api.BloggerError(f"Đã có bài cùng tiêu đề (ID {existing['id']}, {existing.get('status')}); không tạo bản thứ hai")

    media = {i["file"]: kho_anh.upload_image(folder / "images" / i["file"], f"{code}/{i['file']}", env) for i in cfg["images"]}
    post = api.create_draft(cfg["title"], insert_images(article, cfg["images"], media), [cfg["category"]])
    result = {
        "ok": True,
        "post_id": post["id"],
        "status": post["status"].lower(),
        "title": post["title"],
        "labels": post.get("labels", []),
        "edit_url": api.edit_url(post["id"]),
        "images_in_content": sum(post.get("content", "").count(m["url"]) for m in media.values()),
        "media": media,
        "dan_tay_truoc_khi_dang": {"Liên kết cố định": cfg["slug"], "Mô tả tìm kiếm": cfg["excerpt"]},
    }
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--code", required=True, help="Mã bài trong Content Plan")
    parser.add_argument("--no-excel", action="store_true", help="Không ghi Excel sau khi tạo bản nháp")
    args = parser.parse_args()
    try:
        result = run(args.code)
    except (api.BloggerError, kho_anh.ImageStoreError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps({k: v for k, v in result.items() if k != "media"}, ensure_ascii=False, indent=2))
    if not args.no_excel:
        update = api.PROJECT / "scripts" / "update_content_plan.py"
        if subprocess.run([sys.executable, str(update), "--code", args.code]).returncode:
            print("CẢNH BÁO: Bản nháp đã tạo nhưng chưa ghi được Excel. Đóng file Excel rồi chạy lại "
                  f"scripts\\update_content_plan.py --code {args.code}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
