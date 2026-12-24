"""Tạo ảnh minh họa bằng Cloudflare Workers AI (FLUX.1 schnell), cắt 1:1 và nén <= 100 KB.

Cách dùng (chạy từ folder agent):
  .venv\\Scripts\\python.exe scripts\\cf_generate_image.py ^
      --prompt "mô tả ảnh bằng tiếng Anh" ^
      --out "outputs\\agent-1\\NC-01\\images\\nc01-hop-thuy-tinh.jpg"

Cần trong .env: CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN.
Script không bao giờ in giá trị token.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv
from PIL import Image

PROJECT = Path(__file__).resolve().parent.parent
MODEL = "@cf/black-forest-labs/flux-1-schnell"
# Ảnh AI không được chứa chữ, logo, nhãn hay chứng nhận giả (quy tắc Nếp Sống Xanh).
SAFETY_SUFFIX = (
    ", photorealistic, natural light, clean composition, square format, "
    "no text, no letters, no words, no logos, no brand names, no labels, no watermarks"
)


def fail(msg: str, code: int = 1) -> None:
    print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False))
    sys.exit(code)


def generate(prompt: str, steps: int, seed: int | None) -> Image.Image:
    load_dotenv(PROJECT / ".env")
    account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    missing = [n for n, v in (("CLOUDFLARE_ACCOUNT_ID", account), ("CLOUDFLARE_API_TOKEN", token)) if not v]
    if missing:
        fail("Thiếu biến trong .env: " + ", ".join(missing))

    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    body: dict = {"prompt": (prompt + SAFETY_SUFFIX)[:2048], "steps": steps}
    if seed is not None:
        body["seed"] = seed
    try:
        r = requests.post(url, headers={"Authorization": f"Bearer {token}"}, json=body, timeout=120)
    except requests.RequestException as e:
        fail(f"Lỗi mạng khi gọi Cloudflare: {type(e).__name__}")
    if r.status_code != 200:
        try:
            errs = r.json().get("errors")
        except ValueError:
            errs = r.text[:300]
        fail(f"Cloudflare trả HTTP {r.status_code}: {errs}")
    data = r.json()
    b64 = (data.get("result") or {}).get("image")
    if not b64:
        fail("Phản hồi không có trường result.image")
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")


def square(img: Image.Image, size: int) -> Image.Image:
    w, h = img.size
    s = min(w, h)
    img = img.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
    return img.resize((size, size), Image.LANCZOS) if s != size else img


def save_under(img: Image.Image, out: Path, max_bytes: int) -> tuple[int, int, int]:
    out.parent.mkdir(parents=True, exist_ok=True)
    size = img.size[0]
    while size >= 600:
        cur = img if img.size[0] == size else img.resize((size, size), Image.LANCZOS)
        for q in range(88, 54, -4):
            buf = io.BytesIO()
            cur.save(buf, "JPEG", quality=q, optimize=True, progressive=True)
            if buf.tell() <= max_bytes:
                out.write_bytes(buf.getvalue())
                return size, buf.tell(), q
        size -= 100
    # Không đạt: vẫn lưu bản nhỏ nhất và báo để gắn IMAGE_NEEDS_REVIEW
    out.write_bytes(buf.getvalue())
    return cur.size[0], buf.tell(), q


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--prompt", required=True, help="Mô tả ảnh (nên viết tiếng Anh)")
    p.add_argument("--out", required=True, help="Đường dẫn file .jpg đầu ra")
    p.add_argument("--size", type=int, default=1024)
    p.add_argument("--max-kb", type=int, default=100)
    p.add_argument("--steps", type=int, default=6)
    p.add_argument("--seed", type=int)
    a = p.parse_args()

    out = Path(a.out)
    if not out.is_absolute():
        out = PROJECT / out
    if out.suffix.lower() not in {".jpg", ".jpeg"}:
        fail("--out phải là file .jpg")

    img = square(generate(a.prompt, max(1, min(a.steps, 8)), a.seed), a.size)
    px, nbytes, q = save_under(img, out, a.max_kb * 1024)
    print(json.dumps({
        "ok": nbytes <= a.max_kb * 1024,
        "file": str(out), "pixels": f"{px}x{px}", "bytes": nbytes, "jpeg_quality": q,
        "model": MODEL, "status": "OK" if nbytes <= a.max_kb * 1024 else "IMAGE_NEEDS_REVIEW",
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
