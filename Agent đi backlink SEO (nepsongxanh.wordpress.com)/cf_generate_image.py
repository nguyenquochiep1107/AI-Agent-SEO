"""Tạo ảnh minh họa cho bài backlink bằng Cloudflare Workers AI (FLUX.1 schnell).

Dùng chung cách làm và credential với agent viết bài nepsongxanh:
CLOUDFLARE_ACCOUNT_ID và CLOUDFLARE_API_TOKEN được đọc từ biến môi trường,
hoặc từ file .env của folder này, hoặc từ
..\\Agent viết bài SEO (nepsongxanh.wordpress.com)\\.env (theo thứ tự đó).
Script không bao giờ in giá trị token.

Ảnh đầu ra: JPEG vuông 1:1, <= 100 KB. Sau khi tạo, script so ảnh mới với các
ảnh đã dùng gần đây (average hash); ảnh gần trùng bị gắn IMAGE_NEEDS_REVIEW.

Cách dùng (từ folder agent):
  python cf_generate_image.py --prompt "mô tả bằng tiếng Anh" --out "outputs\\...\\image-1.jpg"
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from PIL import Image

AGENT_DIR = Path(__file__).resolve().parent
ENV_FILES = [
    AGENT_DIR / ".env",
    AGENT_DIR.parent / "Agent viết bài SEO (nepsongxanh.wordpress.com)" / ".env",
]
MODEL = "@cf/black-forest-labs/flux-1-schnell"
# Quy tắc ảnh: không chữ, logo, nhãn, thương hiệu, chứng nhận giả.
SAFETY_SUFFIX = (
    ", photorealistic, natural light, clean composition, square format, "
    "plain unlabeled containers, no text, no letters, no words, no numbers, "
    "no embossed or engraved text, no logos, no brand names, no labels, "
    "no stickers, no watermarks"
)
RECENT_IMAGE_GLOB = "outputs/agent-2/monthly/*/packages/**/media_prepared/*.jpg"
RECENT_LIMIT = 60
DUPLICATE_DISTANCE = 6


def fail(message: str, code: int = 1) -> None:
    print(json.dumps({"ok": False, "error": message}, ensure_ascii=False))
    sys.exit(code)


def _read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return values
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load_credentials() -> tuple[str, str, str]:
    account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    source = "environment"
    for env_file in ENV_FILES:
        if account and token:
            break
        values = _read_env_file(env_file)
        account = account or values.get("CLOUDFLARE_ACCOUNT_ID", "")
        token = token or values.get("CLOUDFLARE_API_TOKEN", "")
        source = str(env_file.name if env_file.parent == AGENT_DIR else env_file.parent.name + "/.env")
    if not account or not token:
        fail("Thiếu CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN (biến môi trường hoặc .env)")
    return account, token, source


def generate(prompt: str, steps: int, seed: int | None) -> Image.Image:
    account, token, _ = load_credentials()
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    # flux-1-schnell trên Cloudflare không nhận tham số "seed" (HTTP 400 code 5006),
    # nên seed chỉ được ghi vào kết quả để theo dõi, không gửi lên API.
    body: dict = {"prompt": (prompt + SAFETY_SUFFIX)[:2048], "steps": steps}
    request = Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        try:
            errors = json.loads(exc.read().decode("utf-8")).get("errors")
        except (ValueError, UnicodeError):
            errors = "unreadable error body"
        fail(f"Cloudflare trả HTTP {exc.code}: {errors}")
    except (URLError, TimeoutError, OSError) as exc:
        fail(f"Lỗi mạng khi gọi Cloudflare: {type(exc).__name__}")
    b64 = (data.get("result") or {}).get("image")
    if not b64:
        fail("Phản hồi không có trường result.image")
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")


def square(image: Image.Image, size: int) -> Image.Image:
    width, height = image.size
    side = min(width, height)
    left, top = (width - side) // 2, (height - side) // 2
    image = image.crop((left, top, left + side, top + side))
    return image.resize((size, size), Image.LANCZOS) if side != size else image


def save_under(image: Image.Image, out: Path, max_bytes: int) -> tuple[int, int, int]:
    out.parent.mkdir(parents=True, exist_ok=True)
    size = image.size[0]
    data = b""
    quality = 88
    while size >= 400:
        current = image if image.size[0] == size else image.resize((size, size), Image.LANCZOS)
        for quality in range(88, 54, -4):
            buffer = io.BytesIO()
            current.save(buffer, "JPEG", quality=quality, optimize=True, progressive=True)
            data = buffer.getvalue()
            if len(data) <= max_bytes:
                out.write_bytes(data)
                return size, len(data), quality
        size -= 100
    out.write_bytes(data)
    return size + 100, len(data), quality


def average_hash(path: Path) -> int:
    with Image.open(path) as image:
        small = image.convert("L").resize((8, 8), Image.LANCZOS)
        pixels = list(small.tobytes())
    mean = sum(pixels) / len(pixels)
    return sum(1 << index for index, value in enumerate(pixels) if value >= mean)


def near_duplicates(path: Path) -> list[dict]:
    candidates = sorted(
        (p for p in AGENT_DIR.glob(RECENT_IMAGE_GLOB) if p.resolve() != path.resolve()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )[:RECENT_LIMIT]
    new_hash = average_hash(path)
    matches = []
    for candidate in candidates:
        distance = bin(new_hash ^ average_hash(candidate)).count("1")
        if distance <= DUPLICATE_DISTANCE:
            matches.append({"file": str(candidate.relative_to(AGENT_DIR)), "distance": distance})
    return matches


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate one 1:1 <=100 KB image with Cloudflare Workers AI")
    parser.add_argument("--prompt", help="mô tả ảnh, nên viết tiếng Anh")
    parser.add_argument("--out", help="file .jpg đầu ra")
    parser.add_argument("--size", type=int, default=1024)
    parser.add_argument("--max-kb", type=int, default=100)
    parser.add_argument("--steps", type=int, default=6)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--check-credentials", action="store_true", help="only check that credentials are found")
    args = parser.parse_args()

    if args.check_credentials:
        _, _, source = load_credentials()
        print(json.dumps({"ok": True, "credentials_from": source}, ensure_ascii=False))
        return
    if not args.prompt or not args.out:
        fail("--prompt và --out là bắt buộc")

    out = Path(args.out)
    if not out.is_absolute():
        out = AGENT_DIR / out
    if out.suffix.lower() not in {".jpg", ".jpeg"}:
        fail("--out phải là file .jpg")

    image = square(generate(args.prompt, max(1, min(args.steps, 8)), args.seed), args.size)
    pixels, size_bytes, quality = save_under(image, out, args.max_kb * 1024)
    duplicates = near_duplicates(out)
    ok = size_bytes <= args.max_kb * 1024 and not duplicates
    print(
        json.dumps(
            {
                "ok": ok,
                "file": str(out),
                "pixels": f"{pixels}x{pixels}",
                "bytes": size_bytes,
                "jpeg_quality": quality,
                "model": MODEL,
                "seed": args.seed,
                "prompt": args.prompt,
                "near_duplicates": duplicates,
                "status": "OK" if ok else "IMAGE_NEEDS_REVIEW",
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
