"""Bước 2: lập kho ảnh miễn phí cho gocnhasach. Chạy từ thư mục agent:

  .venv\\Scripts\\python.exe scripts\\thiet_lap_kho_anh.py

Hỏi mã Cloudflare riêng của gocnhasach (gõ ẩn, không in ra), tạo ảnh thử bằng mã đó,
tạo kho KV và Worker tên "gocnhasach-anh", rồi tải ảnh thử lên và mở lại.
Chỉ ghi .env sau khi mọi bước đều đạt. Chạy lại nhiều lần được, không tạo trùng.
"""
import getpass
import json
import os
import re
import secrets
import subprocess
import sys

import requests
from dotenv import dotenv_values, set_key

from kho_anh import API, ImageStoreError, upload_image
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
NAME = "gocnhasach-anh"
TEST_IMAGE = "outputs/agent-1/test/images/thu-kho-anh.jpg"
WORKER = """const TYPES = { jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", webp: "image/webp" };
export default {
  async fetch(request, env) {
    if (request.method !== "GET" && request.method !== "HEAD") return new Response("Method not allowed", { status: 405 });
    let key;
    try { key = decodeURIComponent(new URL(request.url).pathname.slice(1)); } catch { key = ""; }
    const type = TYPES[key.split(".").pop().toLowerCase()];
    const body = key && type ? await env.IMAGES.get(key, "arrayBuffer") : null;
    if (!body) return new Response("Not found", { status: 404, headers: { "Cache-Control": "no-store" } });
    return new Response(request.method === "HEAD" ? null : body, {
      headers: { "Content-Type": type, "Cache-Control": "public, max-age=604800", "X-Content-Type-Options": "nosniff" },
    });
  },
};
"""


class SetupError(RuntimeError):
    pass


def call(method: str, path: str, token: str, step: str, allow: tuple = (), **kwargs):
    try:
        r = requests.request(method, f"{API}{path}", headers={"Authorization": f"Bearer {token}"}, timeout=60, **kwargs)
        data = r.json()
    except (requests.RequestException, ValueError) as exc:
        raise SetupError(f"{step}: lỗi mạng ({type(exc).__name__})") from None
    if r.status_code in allow:
        return None
    if r.status_code >= 400 or not data.get("success"):
        errors = "; ".join(f"{e.get('code')} {e.get('message')}" for e in data.get("errors") or [])
        raise SetupError(f"{step}: HTTP {r.status_code} {errors}")
    return data.get("result")


def namespace_id(base: str, token: str) -> str:
    page = 1
    while True:
        found = call("GET", f"{base}/storage/kv/namespaces", token, "Đọc kho KV", params={"per_page": 100, "page": page}) or []
        for item in found:
            if item["title"] == NAME:
                return item["id"]
        if len(found) < 100:
            return call("POST", f"{base}/storage/kv/namespaces", token, "Tạo kho KV", json={"title": NAME})["id"]
        page += 1


def subdomain(base: str, token: str) -> str:
    current = call("GET", f"{base}/workers/subdomain", token, "Đọc địa chỉ workers.dev", allow=(404,))
    if current and current.get("subdomain"):
        return current["subdomain"]
    wanted = f"gocnhasach-{secrets.token_hex(2)}"
    return call("PUT", f"{base}/workers/subdomain", token, "Tạo địa chỉ workers.dev", json={"subdomain": wanted})["subdomain"]


def setup(account: str, token: str) -> dict:
    base = f"/accounts/{account}"
    print("1/4 Tạo ảnh thử bằng mã mới...", flush=True)
    done = subprocess.run([
        sys.executable, str(PROJECT / "scripts" / "cf_generate_image.py"),
        "--prompt", "A clean bright Vietnamese home kitchen, folded cotton towels on a wooden counter",
        "--out", TEST_IMAGE,
    ], env={**os.environ, "CLOUDFLARE_ACCOUNT_ID": account, "CLOUDFLARE_API_TOKEN": token})
    if done.returncode:
        raise SetupError("Mã mới chưa tạo được ảnh; kiểm tra quyền Workers AI")

    print("2/4 Tạo kho ảnh...", flush=True)
    kv = namespace_id(base, token)

    print("3/4 Tạo địa chỉ xem ảnh...", flush=True)
    metadata = {
        "main_module": "worker.js", "compatibility_date": "2026-01-01",
        "bindings": [{"type": "kv_namespace", "name": "IMAGES", "namespace_id": kv}],
    }
    call("PUT", f"{base}/workers/scripts/{NAME}", token, "Tạo Worker", files={
        "metadata": (None, json.dumps(metadata), "application/json"),
        "worker.js": ("worker.js", WORKER, "application/javascript+module"),
    })
    host = subdomain(base, token)
    call("POST", f"{base}/workers/scripts/{NAME}/subdomain", token, "Bật địa chỉ workers.dev",
         json={"enabled": True, "previews_enabled": False})

    values = {
        "CLOUDFLARE_API_TOKEN": token, "CLOUDFLARE_KV_NAMESPACE_ID": kv,
        "CLOUDFLARE_IMAGE_URL": f"https://{NAME}.{host}.workers.dev",
    }
    print("4/4 Tải ảnh thử lên và mở lại (có thể mất vài phút)...", flush=True)
    result = upload_image(PROJECT / TEST_IMAGE, "test/thu-kho-anh.jpg", {"CLOUDFLARE_ACCOUNT_ID": account, **values}, wait_seconds=240)
    print("Mở thử ảnh:", result["url"])
    return values


def clipboard() -> str:
    try:
        return subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
                              capture_output=True, text=True, errors="replace", timeout=20).stdout or ""
    except (OSError, ValueError, subprocess.SubprocessError):
        return ""


def ask_token() -> str:
    """Nhận mã dán bằng chuột phải, bằng Ctrl+V, hoặc chỉ cần Enter sau khi đã sao chép.

    Ô nhập ẩn trên Windows nhận Ctrl+V thành ký tự \\x16, nên khi đó đọc thẳng bộ nhớ sao chép.
    """
    typed = getpass.getpass("Sao chép mã trên Cloudflare, quay lại đây bấm Ctrl+V rồi Enter (mã không hiện ra): ")
    for raw in (typed, clipboard()):
        value = "".join(c for c in raw if c.isprintable()).strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{30,200}", value):
            return value
    return ""


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    env_file = PROJECT / ".env"
    account = (dotenv_values(env_file, encoding="utf-8").get("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    if not account:
        print("Thiếu CLOUDFLARE_ACCOUNT_ID trong .env. Chạy scripts\\thiet_lap_anh.py trước.")
        return 1
    token = ask_token()
    if not token:
        print("CHƯA XONG: chưa nhận được mã. Sao chép lại mã trên Cloudflare rồi chạy lại lệnh này.")
        return 1
    print(f"Đã nhận mã ({len(token)} ký tự).")
    try:
        values = setup(account, token)
    except (SetupError, ImageStoreError) as exc:
        print("CHƯA XONG:", exc)
        print("File .env vẫn giữ nguyên.")
        return 1
    for key, value in values.items():
        set_key(env_file, key, value, quote_mode="never", encoding="utf-8")
    print("XONG: kho ảnh đã chạy và .env đã lưu.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
