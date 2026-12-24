"""Đăng các bài ĐÃ ĐƯỢC CHỦ DỰ ÁN DUYỆT lên Tumblr, Threads, LinkedIn.

    python scripts/publish_approved.py outputs/approved_posts/ENT-001.json            # xem trước, không đăng
    python scripts/publish_approved.py outputs/approved_posts/ENT-001.json --confirm ENT-001

Quy tắc an toàn:
- Mặc định chỉ xem trước. Chỉ đăng khi có --confirm đúng mã bài trong file.
- Mỗi nền tảng: ghi file ý định (intent) TRƯỚC khi gọi API, ghi biên nhận SAU khi đăng.
- Đã có biên nhận đăng thành công thì không đăng lại (chống đăng trùng).
- Không thử lại mù khi lỗi; báo lỗi và dừng nền tảng đó.
- Token chỉ đọc từ biến môi trường, không in ra, không ghi vào file.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from oauth_platforms import PLATFORMS, OAuthError, redact, refresh_token, store_token  # noqa: E402

RECEIPTS = ROOT / "outputs" / "publish_receipts"
VN = timezone(timedelta(hours=7), "Asia/Ho_Chi_Minh")
LIMITS = {"threads": 500, "linkedin": 3000, "tumblr": 8000}
TARGET_HOST = "fuwa.com.vn"


class PublishError(RuntimeError):
    pass


# ------------------------------------------------------------------ helpers
def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def http(method: str, url: str, headers: dict[str, str], body: bytes | None = None) -> tuple[int, dict, dict]:
    req = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=30) as resp:  # noqa: S310 - fixed official hosts
            raw = resp.read().decode("utf-8") or "{}"
            return resp.status, dict(resp.headers), json.loads(raw)
    except HTTPError as exc:
        text = exc.read().decode("utf-8", "replace")[:500]
        raise PublishError(f"HTTP {exc.code} từ {urlparse(url).netloc}: {redact(text)}") from None
    except URLError as exc:
        raise PublishError(f"không kết nối được {urlparse(url).netloc}: {exc.reason}") from None


def env(name: str) -> str:
    """Latest value of a token env var.

    On Windows read the *user* environment first: a refresh in an earlier run
    saves rotated tokens with setx, which does not reach shells that are
    already open (Tumblr refresh tokens are single-use, D-0049)."""
    if sys.platform.startswith("win"):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                value, _ = winreg.QueryValueEx(key, name)
                if value:
                    os.environ[name] = str(value)
                    return str(value)
        except OSError:
            pass
    return os.environ.get(name, "")


def token(platform: str) -> str:
    value = env(f"SB_{platform.upper()}_TOKEN")
    if not value:
        raise PublishError(f"chưa có SB_{platform.upper()}_TOKEN — chạy connect_platform.py {platform}")
    return value


def fresh_tumblr_token() -> str:
    p = PLATFORMS["tumblr"]
    exp = env(p.env("TOKEN_EXPIRES_AT"))
    try:
        expired = not exp or datetime.fromisoformat(exp) - datetime.now(timezone.utc) < timedelta(minutes=5)
    except ValueError:
        expired = True
    refresh = env(p.env("REFRESH_TOKEN"))
    if expired and refresh:
        try:
            store_token(p, refresh_token(p, env(p.env("CLIENT_ID")), env(p.env("CLIENT_SECRET")), refresh))
        except OAuthError as exc:
            raise PublishError(f"làm mới token Tumblr thất bại: {exc}") from None
    return token("tumblr")


def visible_len(text: str) -> int:
    return len(nfc(text))


def check_package(pkg: dict) -> list[str]:
    errors: list[str] = []
    url = pkg.get("target_url", "")
    u = urlparse(url)
    if u.scheme != "https" or u.hostname not in (TARGET_HOST, "www." + TARGET_HOST):
        errors.append("target_url phải là HTTPS trên fuwa.com.vn")
    for name, post in pkg.get("posts", {}).items():
        if name not in LIMITS:
            errors.append(f"{name}: nền tảng không hỗ trợ trong script này")
            continue
        text = post_text(name, post)
        if visible_len(text) > LIMITS[name]:
            errors.append(f"{name}: {visible_len(text)} ký tự > giới hạn {LIMITS[name]}")
        links = set(re.findall(r"https?://[^\s)\]]+", text)) | ({post["link_url"]} if post.get("link_url") else set())
        if any(not l.startswith(url) for l in links):
            errors.append(f"{name}: có link khác ngoài bài đích")
    return errors


def post_text(name: str, post: dict) -> str:
    if name == "tumblr":
        return "\n".join(b["text"] for b in post["blocks"])
    return post["text"]


# ------------------------------------------------------------------ tumblr (NPF)
def tumblr_blocks(post: dict, url: str) -> list[dict]:
    blocks = []
    anchor = nfc(post["anchor"])
    linked = False
    for b in post["blocks"]:
        text = nfc(b["text"])
        block: dict = {"type": "text", "text": text}
        if b.get("subtype"):
            block["subtype"] = b["subtype"]
        if b.get("link_here") and not linked:
            start = text.find(anchor)
            if start < 0:
                raise PublishError("tumblr: không tìm thấy anchor trong đoạn đánh dấu link_here")
            block["formatting"] = [{"start": start, "end": start + len(anchor), "type": "link", "url": url}]
            linked = True
        blocks.append(block)
    if not linked:
        raise PublishError("tumblr: thiếu đoạn chứa link (link_here)")
    return blocks


def publish_tumblr(pkg: dict, post: dict) -> dict:
    tok = fresh_tumblr_token()
    blog = post["blog"]
    body = {"content": tumblr_blocks(post, pkg["target_url"]), "tags": ",".join(post.get("tags", [])), "state": "published"}
    hdr = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json", "Accept": "application/json"}
    _, _, data = http("POST", f"https://api.tumblr.com/v2/blog/{blog}/posts", hdr, json.dumps(body, ensure_ascii=False).encode())
    post_id = str((data.get("response") or {}).get("id_string") or (data.get("response") or {}).get("id") or "")
    if not post_id:
        raise PublishError("tumblr: phản hồi không có post id")
    time.sleep(3)
    _, _, rb = http("GET", f"https://api.tumblr.com/v2/blog/{blog}/posts/{post_id}?post_format=npf", {"Authorization": f"Bearer {tok}", "Accept": "application/json"})
    r = rb.get("response") or {}
    content = json.dumps(r.get("content", []), ensure_ascii=False)
    return {"post_id": post_id, "url": r.get("post_url"), "state": r.get("state"),
            "readback": {"link_present": pkg["target_url"] in content, "state": r.get("state")}}


# ------------------------------------------------------------------ threads
def publish_threads(pkg: dict, post: dict) -> dict:
    tok = token("threads")
    base = "https://graph.threads.net/v1.0"
    params = {"media_type": "TEXT", "text": nfc(post["text"]), "access_token": tok}
    if post.get("link_url"):
        params["link_attachment"] = post["link_url"]
    _, _, c = http("POST", f"{base}/me/threads", {"Accept": "application/json"}, urlencode(params).encode())
    creation = c.get("id")
    if not creation:
        raise PublishError("threads: không tạo được container")
    time.sleep(8)
    _, _, p = http("POST", f"{base}/me/threads_publish", {"Accept": "application/json"}, urlencode({"creation_id": creation, "access_token": tok}).encode())
    media_id = p.get("id")
    if not media_id:
        raise PublishError(f"threads: publish không trả id (container {creation})")
    time.sleep(3)
    _, _, rb = http("GET", f"{base}/{media_id}?{urlencode({'fields': 'id,permalink,text,timestamp', 'access_token': tok})}", {"Accept": "application/json"})
    return {"post_id": media_id, "container_id": creation, "url": rb.get("permalink"),
            "readback": {"link_present": pkg["target_url"] in (rb.get("text") or "") or bool(post.get("link_url")), "timestamp": rb.get("timestamp")}}


# ------------------------------------------------------------------ linkedin
LITTLE_RESERVED = r"\|{}@[]()<>#*_~"


def linkedin_escape(text: str) -> str:
    return "".join("\\" + ch if ch in LITTLE_RESERVED else ch for ch in nfc(text))


def linkedin_version(now: datetime | None = None) -> str:
    now = now or datetime.now(VN)
    y, m = now.year, now.month - 2
    if m <= 0:
        y, m = y - 1, m + 12
    return os.environ.get("SB_LINKEDIN_VERSION") or f"{y}{m:02d}"


def publish_linkedin(pkg: dict, post: dict) -> dict:
    tok = token("linkedin")
    _, _, me = http("GET", "https://api.linkedin.com/v2/userinfo", {"Authorization": f"Bearer {tok}"})
    sub = me.get("sub")
    if not sub:
        raise PublishError("linkedin: không đọc được member id")
    body = {
        "author": f"urn:li:person:{sub}",
        "commentary": linkedin_escape(post["text"]),
        "visibility": "PUBLIC",
        "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
        "content": {"article": {"source": pkg["target_url"], "title": nfc(post.get("article_title") or pkg.get("target_title", "")), "description": nfc(post.get("article_description", ""))}},
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    hdr = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json", "X-Restli-Protocol-Version": "2.0.0", "LinkedIn-Version": linkedin_version()}
    _, headers, _ = http("POST", "https://api.linkedin.com/rest/posts", hdr, json.dumps(body, ensure_ascii=False).encode())
    urn = {k.lower(): v for k, v in headers.items()}.get("x-restli-id", "")
    if not urn:
        raise PublishError("linkedin: phản hồi không có id bài")
    # Đọc lại bài cần quyền r_member_social (LinkedIn hạn chế), nên chủ dự án kiểm tra bằng link.
    return {"post_id": urn, "url": f"https://www.linkedin.com/feed/update/{quote(urn, safe=':')}/",
            "readback": {"api_readback": "KHONG_CO_QUYEN_DOC (r_member_social bị hạn chế) — kiểm tra bằng link"}}


PUBLISHERS = {"tumblr": publish_tumblr, "threads": publish_threads, "linkedin": publish_linkedin}


# ------------------------------------------------------------------ main
def receipt_path(pkg: dict, name: str) -> Path:
    """One receipt per MÃ BÀI, posting round ("lan", e.g. the date) and platform."""
    lan = re.sub(r"[^0-9A-Za-z-]", "", str(pkg.get("lan", "")))
    return RECEIPTS / (f"{pkg['code']}_{lan}_{name}.json" if lan else f"{pkg['code']}_{name}.json")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Đăng bài đã duyệt (mặc định chỉ xem trước)")
    ap.add_argument("package")
    ap.add_argument("--confirm", default="", help="gõ đúng mã bài (vd ENT-001) để đăng thật")
    ap.add_argument("--only", nargs="*", default=None, help="chỉ đăng một số nền tảng")
    args = ap.parse_args(argv)
    path = Path(args.package)
    pkg = json.loads(path.read_text(encoding="utf-8"))
    code = pkg["code"]
    errors = check_package(pkg)
    print(f"== {code} → {pkg['target_url']}")
    for name, post in pkg["posts"].items():
        print(f"   {name:<9} {visible_len(post_text(name, post)):>5} ký tự (giới hạn {LIMITS.get(name)})")
    if errors:
        print("\nKHÔNG ĐĂNG — lỗi kiểm tra:\n  - " + "\n  - ".join(errors))
        return 1
    if args.confirm != code:
        print(f"\nXEM TRƯỚC xong. Muốn đăng thật, chạy lại với: --confirm {code}")
        return 0
    RECEIPTS.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    results = {}
    for name, post in pkg["posts"].items():
        if args.only and name not in args.only:
            continue
        receipt = receipt_path(pkg, name)
        if receipt.exists():
            old = json.loads(receipt.read_text(encoding="utf-8"))
            if old.get("status") == "DA_DANG":
                print(f"   {name:<9} ĐÃ ĐĂNG TRƯỚC ĐÓ: {old.get('url')}")
                results[name] = old
                continue
            if old.get("status") == "DANG_GUI":
                print(f"   {name:<9} DỪNG: lần trước gửi dở (không rõ kết quả). Kiểm tra trên nền tảng rồi xóa file {receipt.name} nếu chưa có bài.")
                continue
        intent = {"ma_bai": code, "lan": pkg.get("lan", ""), "platform": name, "target_url": pkg["target_url"], "package_sha256": digest,
                  "status": "DANG_GUI", "started_at": datetime.now(VN).isoformat(timespec="seconds")}
        receipt.write_text(json.dumps(intent, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            out = PUBLISHERS[name](pkg, post)
            rec = {**intent, **out, "status": "DA_DANG", "published_at": datetime.now(VN).isoformat(timespec="seconds")}
            print(f"   {name:<9} ĐÃ ĐĂNG: {out.get('url')}")
        except PublishError as exc:
            rec = {**intent, "status": "LOI", "error": redact(str(exc)), "failed_at": datetime.now(VN).isoformat(timespec="seconds")}
            print(f"   {name:<9} LỖI: {rec['error']}")
        receipt.write_text(redact(json.dumps(rec, ensure_ascii=False, indent=2)), encoding="utf-8")
        results[name] = rec
    print(f"\nBiên nhận: outputs/publish_receipts/{code}_*.json")
    return 0 if all(r.get("status") == "DA_DANG" for r in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
