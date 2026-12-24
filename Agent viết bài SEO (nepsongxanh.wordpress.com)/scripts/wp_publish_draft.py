r"""Publisher Preview Draft cho MỘT Mã bài — Nếp Sống Xanh.

Một thao tác ghi có chủ đích: upload ảnh của bài vào Media Library và tạo
MỘT WordPress Post status=draft. Không Publish, không Schedule, không sửa Post cũ.
Dừng nếu WP_PUBLISH_MODE != draft_only hoặc slug đã tồn tại. Không in token.
Chạy từ folder agent:  .venv\Scripts\python.exe scripts\wp_publish_draft.py --code <Mã bài>
Thư mục bài outputs\agent-1\<Mã bài>\ cần có: post_config.json, ARTICLE_BLOCKS.html, images\.
post_config.json: title, slug, excerpt, category, focus_keyword, featured, images[{file,title,alt,caption}].
Trong ARTICLE_BLOCKS.html đặt <!--IMG:<file>--> tại vị trí chèn ảnh.
Sau khi Draft đọc lại thành công, script tự gọi scripts\update_content_plan.py để ghi Excel.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import requests
from dotenv import dotenv_values

import argparse, subprocess
_ap = argparse.ArgumentParser()
_ap.add_argument("--code", required=True, help="Mã bài trong Content Plan")
_ap.add_argument("--no-excel", action="store_true", help="Không ghi Excel sau khi tạo Draft")
ARGS = _ap.parse_args()
PROJECT = Path(__file__).resolve().parent.parent
HERE = PROJECT / "outputs" / "agent-1" / ARGS.code
SITE_ID = "259284117"
BASE = f"https://public-api.wordpress.com/rest/v1.1/sites/{SITE_ID}"
CFG = json.loads((HERE / "post_config.json").read_text(encoding="utf-8"))

def die(msg):
    print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False)); sys.exit(1)

env = dotenv_values(PROJECT / ".env")
if (env.get("WP_PUBLISH_MODE") or "").strip().lower() != "draft_only":
    die("Dừng an toàn: WP_PUBLISH_MODE phải là draft_only")
token = json.loads((PROJECT / ".wpcom_oauth_token.json").read_text(encoding="utf-8")).get("access_token")
if not token: die("Token OAuth không có access_token")
H = {"Authorization": f"Bearer {token}"}

def get(url, **params):
    r = requests.get(url, headers=H, params=params, timeout=60)
    return r.status_code, (r.json() if r.content else None)

if any(i["alt"].strip().upper() in ("", "PENDING") for i in CFG["images"]):
    die("Còn ALT trống/PENDING trong post_config.json")

# 1) Kiểm tra slug và bài trùng (read-only)
slug = CFG["slug"]
st, existing = get(f"{BASE}/posts/slug:{slug}", fields="ID,status,slug,URL")
if st == 200 and isinstance(existing, dict) and existing.get("ID"):
    die(f"Slug đã tồn tại (ID {existing.get('ID')}, status {existing.get('status')}); không tạo bản thứ hai")
st, found = get(f"{BASE}/posts/", search=CFG.get("focus_keyword") or CFG["title"], status="any", number=50, fields="ID,title,status,slug,URL")
similar = [{k: p.get(k) for k in ("ID", "title", "status", "slug", "URL")} for p in (found or {}).get("posts", [])]

# 2) Kiểm tra và upload ảnh
img_dir = HERE / "images"
media = {}
for im in CFG["images"]:
    p = img_dir / im["file"]
    if not p.is_file(): die(f"Thiếu ảnh {p}")
    from PIL import Image
    with Image.open(p) as I: w, h = I.size
    size = p.stat().st_size
    if w != h or size > 102400: die(f"Ảnh không đạt chuẩn 1:1/≤100KB: {im['file']} {w}x{h} {size}B")
    with p.open("rb") as fh:
        r = requests.post(f"{BASE}/media/new", headers=H, timeout=120,
                          files={"media[]": (im["file"], fh, "image/jpeg")},
                          data={"attrs[0][alt]": im["alt"], "attrs[0][caption]": im["caption"],
                                "attrs[0][title]": im["title"]})
    if r.status_code != 200: die(f"Upload {im['file']} lỗi HTTP {r.status_code}: {r.text[:300]}")
    j = r.json()
    if j.get("errors") or not j.get("media"): die(f"Upload {im['file']} lỗi: {j.get('errors')}")
    m = j["media"][0]
    media[im["file"]] = {"id": m["ID"], "url": m["URL"], "width": w, "height": h, "bytes": size}

# 3) Ghép nội dung với core Image block
content = (HERE / "ARTICLE_BLOCKS.html").read_text(encoding="utf-8")
def esc(s): return s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
for im in CFG["images"]:
    m = media[im["file"]]
    block = (f'<!-- wp:image {{"id":{m["id"]},"sizeSlug":"large","linkDestination":"none"}} -->\n'
             f'<figure class="wp-block-image size-large"><img src="{m["url"]}" alt="{esc(im["alt"])}" '
             f'class="wp-image-{m["id"]}" width="{m["width"]}" height="{m["height"]}"/>'
             f'<figcaption class="wp-element-caption">{esc(im["caption"])}</figcaption></figure>\n<!-- /wp:image -->')
    marker = f'<!--IMG:{im["file"]}-->'
    if marker not in content: die(f"Không thấy vị trí ảnh {marker}")
    content = content.replace(marker, block)

# 4) Tạo Draft
featured = media[CFG["featured"]]["id"]
r = requests.post(f"{BASE}/posts/new/", headers=H, timeout=120, params={"context": "edit"}, data={
    "title": CFG["title"], "content": content, "excerpt": CFG["excerpt"], "slug": slug,
    "status": "draft", "categories": CFG["category"], "featured_image": featured, "publicize": "false",
})
if r.status_code not in (200, 201): die(f"Tạo Draft lỗi HTTP {r.status_code}: {r.text[:400]}")
pid = r.json().get("ID")
if not pid or str(r.json().get("status")).lower() != "draft": die(f"Kết quả không an toàn: {r.json().get('status')}")

# 5) Đọc lại
st, v = get(f"{BASE}/posts/{pid}", context="edit", fields="ID,title,slug,status,URL,short_URL,featured_image,categories,content,excerpt")
if st != 200 or str(v.get("status")).lower() != "draft": die("Readback không khớp status draft")
result = {
    "ok": True, "post_id": pid, "status": v["status"], "slug": v["slug"], "title": v["title"],
    "preview_url": f"https://nepsongxanh.wordpress.com/?p={pid}&preview=true",
    "edit_url": f"https://wordpress.com/post/nepsongxanh.wordpress.com/{pid}",
    "wp_admin_edit": f"https://nepsongxanh.wordpress.com/wp-admin/post.php?post={pid}&action=edit",
    "featured_image": v.get("featured_image"), "categories": list((v.get("categories") or {}).keys()),
    "images_in_content": v.get("content", "").count("wp-image-"), "media": media,
    "similar_posts_checked": similar,
}
(HERE / "PUBLISH_RESULT.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
result.pop("media"); print(json.dumps(result, ensure_ascii=False, indent=2))

# 6) Ghi Excel (Content Plan) cho đúng Mã bài
if not ARGS.no_excel:
    rc = subprocess.run([sys.executable, str(PROJECT / "scripts" / "update_content_plan.py"), "--code", ARGS.code]).returncode
    if rc != 0:
        print("CẢNH BÁO: Draft đã tạo nhưng chưa ghi được Excel — xem lỗi ở trên, đóng file Excel rồi chạy lại "
              f"scripts\\update_content_plan.py --code {ARGS.code}")
