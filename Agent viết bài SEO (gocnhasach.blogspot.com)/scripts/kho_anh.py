"""Kho ảnh miễn phí của gocnhasach trên Cloudflare Workers KV (không cần thẻ thanh toán).

Ảnh nằm trong một KV namespace riêng; một Worker nhỏ trả ảnh ra URL công khai *.workers.dev.
Gói Free: 1 GB, 1.000 lần tải lên/ngày, 100.000 lượt xem ảnh/ngày. Vượt mức thì báo lỗi.
"""
from __future__ import annotations

import time
from pathlib import Path
from urllib.parse import quote

import requests
from PIL import Image

API = "https://api.cloudflare.com/client/v4"
KEYS = ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_KV_NAMESPACE_ID", "CLOUDFLARE_IMAGE_URL")


class ImageStoreError(RuntimeError):
    pass


def upload_image(path: Path, key: str, env: dict[str, str], wait_seconds: int = 90) -> dict:
    """Tải một ảnh lên kho rồi mở lại URL công khai để chắc chắn ảnh xem được."""
    data = path.read_bytes()
    public_url = f"{env['CLOUDFLARE_IMAGE_URL'].rstrip('/')}/{quote(key)}"
    try:
        response = requests.put(
            f"{API}/accounts/{env['CLOUDFLARE_ACCOUNT_ID']}/storage/kv/namespaces/"
            f"{env['CLOUDFLARE_KV_NAMESPACE_ID']}/values/{quote(key, safe='')}",
            data=data, timeout=120,
            headers={"Authorization": f"Bearer {env['CLOUDFLARE_API_TOKEN']}", "Content-Type": "application/octet-stream"},
        )
    except requests.RequestException as exc:
        raise ImageStoreError(f"Lỗi mạng khi tải ảnh lên kho: {type(exc).__name__}") from None
    if response.status_code != 200:
        raise ImageStoreError(f"Kho ảnh từ chối {path.name}: HTTP {response.status_code}")

    # URL mới có thể cần một lúc mới hoạt động trên toàn mạng Cloudflare.
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            check = requests.get(public_url, timeout=30)
            if check.status_code == 200 and check.content == data:
                break
            reason = f"HTTP {check.status_code}" if check.status_code != 200 else "nội dung chưa khớp"
        except requests.RequestException as exc:
            reason = type(exc).__name__
        if time.monotonic() >= deadline:
            raise ImageStoreError(f"Ảnh đã tải lên nhưng chưa mở được ở {public_url} ({reason})")
        time.sleep(5)
    with Image.open(path) as opened:
        width, height = opened.size
    return {"key": key, "url": public_url, "width": width, "height": height, "bytes": len(data)}
