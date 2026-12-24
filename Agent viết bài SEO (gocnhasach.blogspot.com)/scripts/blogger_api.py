"""Phần dùng chung để gọi Blogger API v3. Không in token hay client secret."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import requests
from dotenv import dotenv_values

PROJECT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT / ".env"
CLIENT_PATH = PROJECT / ".secrets" / "google_oauth_client.json"
TOKEN_PATH = PROJECT / ".secrets" / "blogger_oauth_token.json"
BLOG_ID = "3901644644331715245"
BLOG_HOST = "gocnhasach.blogspot.com"
SCOPE = "https://www.googleapis.com/auth/blogger"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/blogger/v3"


class BloggerError(RuntimeError):
    """Lỗi hiển thị được cho người dùng, không chứa bí mật."""


def require_draft_only() -> dict[str, str]:
    env = {k: (v or "").strip() for k, v in dotenv_values(ENV_PATH).items()}
    if env.get("BLOG_PUBLISH_MODE", "").lower() != "draft_only":
        raise BloggerError("Dừng an toàn: BLOG_PUBLISH_MODE trong .env phải là draft_only")
    return env


def load_client() -> tuple[str, str]:
    try:
        data = json.loads(CLIENT_PATH.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise BloggerError(r"Chưa có tệp .secrets\google_oauth_client.json") from None
    except ValueError:
        raise BloggerError("Tệp google_oauth_client.json không hợp lệ; hãy tải lại từ Google Cloud") from None
    client = data.get("installed") if isinstance(data, dict) else None
    if not client or not client.get("client_id") or not client.get("client_secret"):
        raise BloggerError("OAuth Client phải là loại Desktop app; hãy tạo lại đúng loại")
    return client["client_id"], client["client_secret"]


def token_request(fields: dict[str, str]) -> dict[str, Any]:
    try:
        response = requests.post(TOKEN_URL, data=fields, timeout=30)
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise BloggerError(f"Không gọi được Google: {type(exc).__name__}") from None
    if response.status_code != 200 or not data.get("access_token"):
        reason = data.get("error", "")
        if reason == "invalid_grant":
            raise BloggerError("Quyền đã hết hạn hoặc bị thu hồi; hãy chạy lại blogger_oauth_connect.py")
        raise BloggerError(f"Google từ chối cấp token: HTTP {response.status_code} {reason}")
    return data


def save_token(data: dict[str, Any], refresh_token: str) -> None:
    TOKEN_PATH.parent.mkdir(exist_ok=True)
    temporary = TOKEN_PATH.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(
            {
                "access_token": data["access_token"],
                "refresh_token": refresh_token,
                "expires_at": time.time() + int(data.get("expires_in", 0)),
            }
        ),
        encoding="utf-8",
    )
    os.replace(temporary, TOKEN_PATH)


def access_token() -> str:
    if not TOKEN_PATH.is_file():
        raise BloggerError("Chưa cấp quyền; hãy chạy blogger_oauth_connect.py")
    token = json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
    if token["expires_at"] > time.time() + 60:
        return token["access_token"]
    client_id, client_secret = load_client()
    fresh = token_request(
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": token["refresh_token"],
            "grant_type": "refresh_token",
        }
    )
    save_token(fresh, fresh.get("refresh_token") or token["refresh_token"])
    return fresh["access_token"]


def call(method: str, path: str, *, params: Any = None, body: Any = None) -> dict[str, Any]:
    try:
        response = requests.request(
            method,
            f"{API}{path}",
            headers={"Authorization": f"Bearer {access_token()}"},
            params=params,
            json=body,
            timeout=60,
        )
    except requests.RequestException as exc:
        hint = "" if method == "GET" else "; hãy kiểm tra mục Bản nháp trên Blogger trước khi chạy lại để tránh tạo bài trùng"
        raise BloggerError(f"Lỗi mạng khi gọi Blogger: {type(exc).__name__}{hint}") from None
    if response.status_code != 200:
        try:
            message = response.json()["error"]["message"]
        except (ValueError, KeyError, TypeError):
            message = ""
        raise BloggerError(f"Blogger trả HTTP {response.status_code}: {message}")
    return response.json()


def verify_blog() -> str:
    """Kiểm tra đúng blog và tài khoản có quyền quản trị; trả tên blog."""
    info = call("GET", f"/users/self/blogs/{BLOG_ID}")
    blog = info.get("blog") or {}
    if str(blog.get("id")) != BLOG_ID or BLOG_HOST not in str(blog.get("url", "")):
        raise BloggerError(f"Blog trả về không phải {BLOG_HOST}")
    if not (info.get("blog_user_info") or {}).get("hasAdminAccess"):
        raise BloggerError("Tài khoản Google này không có quyền quản trị blog; hãy cấp quyền bằng tài khoản khác")
    return str(blog.get("name", ""))


def list_posts() -> list[dict[str, Any]]:
    """Mọi bài nháp, đã lên lịch và đã đăng (không kèm nội dung)."""
    posts: list[dict[str, Any]] = []
    params: list[tuple[str, str]] = [
        ("view", "ADMIN"),
        ("fetchBodies", "false"),
        ("maxResults", "100"),
        ("status", "DRAFT"),
        ("status", "SCHEDULED"),
        ("status", "LIVE"),
    ]
    page = ""
    while True:
        data = call("GET", f"/blogs/{BLOG_ID}/posts", params=params + ([("pageToken", page)] if page else []))
        posts += data.get("items", [])
        page = data.get("nextPageToken", "")
        if not page:
            return posts


def normalise(text: str) -> str:
    return " ".join(text.casefold().split())


def find_by_title(title: str) -> dict[str, Any] | None:
    return next((p for p in list_posts() if normalise(p.get("title", "")) == normalise(title)), None)


def create_draft(title: str, content: str, labels: list[str]) -> dict[str, Any]:
    """Tạo đúng một bản nháp rồi đọc lại để xác minh."""
    created = call(
        "POST",
        f"/blogs/{BLOG_ID}/posts",
        params={"isDraft": "true"},
        body={"kind": "blogger#post", "blog": {"id": BLOG_ID}, "title": title, "content": content, "labels": labels},
    )
    post = call("GET", f"/blogs/{BLOG_ID}/posts/{created['id']}", params={"view": "ADMIN"})
    if post.get("status") != "DRAFT":
        raise BloggerError(f"Bài {created['id']} không ở trạng thái DRAFT (đang là {post.get('status')}); hãy kiểm tra trên Blogger")
    return post


def edit_url(post_id: str) -> str:
    return f"https://www.blogger.com/blog/post/edit/{BLOG_ID}/{post_id}"
