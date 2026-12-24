"""Read-only WordPress/Rank Math provider for Agent 2.

The provider deliberately performs GET requests only. WordPress core REST can
resolve a post URL but normally does not expose Rank Math's private post meta;
the companion GET-only bridge exposes that value to an authenticated editor.
No keyword is inferred from the workbook, title, slug, or article content.
"""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any, Callable
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .agent2_brief import Agent2ArticleTarget
from .rank_math import FocusKeywordResolution, RankMathResolutionError


DEFAULT_BRIDGE_ROUTE = "/wp-json/fuwa3e-agent2/v1/seo-meta"
DEFAULT_TIMEOUT_SECONDS = 20


class WordPressConnectionError(RankMathResolutionError):
    """Raised when the authenticated read-only WordPress request fails."""


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req: Request, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        return None


def _read_env_file(path: str | Path) -> dict[str, str]:
    """Read simple KEY=VALUE dotenv entries without printing secret values."""
    env_path = Path(path)
    if not env_path.is_file():
        raise WordPressConnectionError(f"Không tìm thấy file WordPress env: {env_path}")
    values: dict[str, str] = {}
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise WordPressConnectionError(f"Không đọc được WordPress env: {env_path}") from exc
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value
    return values


def _normalize_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise WordPressConnectionError("WordPress URL phải dùng HTTPS và có hostname")
    return url.rstrip("/")


def _normalize_link(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value.rstrip("/")


class WordPressRankMathProvider:
    """Resolve a target URL to a Post and read its Rank Math focus keyword."""

    def __init__(
        self,
        *,
        base_url: str,
        username: str,
        application_password: str,
        bridge_base_url: str | None = None,
        allowed_host: str = "fuwa.com.vn",
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
        opener: Any | None = None,
    ) -> None:
        self.base_url = _normalize_url(base_url)
        parsed = urlparse(self.base_url)
        if parsed.hostname != allowed_host:
            raise WordPressConnectionError(f"WordPress host không nằm trong allowlist: {allowed_host}")
        if not username.strip() or not application_password.strip():
            raise WordPressConnectionError("Thiếu WP_USERNAME hoặc WP_APPLICATION_PASSWORD")
        self.username = username
        self.application_password = application_password
        self.bridge_base_url = _normalize_url(bridge_base_url or f"{self.base_url}{DEFAULT_BRIDGE_ROUTE}")
        bridge_host = urlparse(self.bridge_base_url).hostname
        if bridge_host != allowed_host:
            raise WordPressConnectionError("Rank Math bridge phải cùng host với WordPress")
        self.timeout_seconds = timeout_seconds
        self._opener = opener or build_opener(_NoRedirectHandler())
        auth_value = f"{self.username}:{self.application_password}".encode("utf-8")
        self._authorization = "Basic " + base64.b64encode(auth_value).decode("ascii")

    @classmethod
    def from_env_file(cls, path: str | Path) -> "WordPressRankMathProvider":
        values = _read_env_file(path)
        return cls(
            # The file is explicit by design: Agent 2 must never silently
            # inherit Agent 1's process environment or credential.
            base_url=values.get("WP_BASE_URL", ""),
            username=values.get("WP_USERNAME", ""),
            application_password=values.get("WP_APPLICATION_PASSWORD", ""),
            bridge_base_url=values.get("RANK_MATH_AGENT2_READ_BRIDGE_BASE_URL") or None,
        )

    def _get_json(self, url: str, *, query: dict[str, str] | None = None) -> Any:
        request_url = url
        if query:
            encoded = "&".join(f"{quote(str(key))}={quote(str(value))}" for key, value in query.items())
            request_url = f"{url}?{encoded}"
        request = Request(
            request_url,
            method="GET",
            headers={
                "Accept": "application/json",
                "Authorization": self._authorization,
                "User-Agent": "SEO-Content-Optimization-Agent/0.1 (+GET-only)",
            },
        )
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as response:
                raw = response.read()
        except HTTPError as exc:
            raise WordPressConnectionError(f"WordPress GET lỗi HTTP {exc.code}: {url}") from exc
        except (URLError, TimeoutError, OSError, HTTPException) as exc:
            raise WordPressConnectionError(f"Không kết nối được WordPress qua GET: {url}") from exc
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise WordPressConnectionError(f"WordPress trả về JSON không hợp lệ: {url}") from exc

    def _resolve_post(self, url: str) -> dict[str, Any]:
        parsed = urlparse(url)
        slug = parsed.path.rstrip("/").split("/")[-1]
        if not slug or not re.fullmatch(r"[A-Za-z0-9%._~-]+", slug):
            raise WordPressConnectionError(f"Không trích xuất được slug từ URL: {url}")
        payload = self._get_json(
            f"{self.base_url}/wp-json/wp/v2/posts",
            # URL resolution only needs the public Post link and ID. Keeping
            # this request in view context avoids requiring edit capability on
            # the whole Posts collection; the private bridge enforces the
            # stronger permission check for Rank Math metadata below.
            query={"slug": slug, "per_page": "10", "context": "view"},
        )
        if not isinstance(payload, list):
            raise WordPressConnectionError("WordPress Posts API không trả về danh sách")
        normalized_target = _normalize_link(url)
        exact = [item for item in payload if isinstance(item, dict) and _normalize_link(item.get("link")) == normalized_target]
        candidates = exact or [item for item in payload if isinstance(item, dict)]
        if not candidates:
            raise WordPressConnectionError(f"Không tìm thấy WordPress Post cho URL: {url}")
        post = candidates[0]
        if not isinstance(post.get("id"), int):
            raise WordPressConnectionError("WordPress Post không có ID hợp lệ")
        return post

    @staticmethod
    def _extract_focus_keyword(payload: Any) -> tuple[str, str]:
        metadata = payload.get("meta") if isinstance(payload, dict) else None
        field = metadata.get("rank_math_focus_keyword") if isinstance(metadata, dict) else None
        if isinstance(field, dict):
            state = str(field.get("state", "not_exposed"))
            value = field.get("value")
        else:
            state = "not_exposed"
            value = None
        if state in {"set", "readable", "verified"} and isinstance(value, str) and value.strip():
            return "VERIFIED", value.strip()
        if state in {"not_set", "empty"}:
            return "NOT_SET", ""
        return "NOT_EXPOSED", ""

    def resolve(self, url: str) -> FocusKeywordResolution:
        normalized_url = _normalize_link(url)
        try:
            post = self._resolve_post(normalized_url)
            post_id = int(post["id"])
            bridge = self._get_json(f"{self.bridge_base_url}/{post_id}")
            status, keyword = self._extract_focus_keyword(bridge)
        except WordPressConnectionError as exc:
            return FocusKeywordResolution(
                url=url,
                status="CONNECTION_ERROR",
                focus_keyword=None,
                source="WORDPRESS_RANK_MATH_BRIDGE",
                message=str(exc),
            )
        if status == "VERIFIED":
            return FocusKeywordResolution(
                url=url,
                status="VERIFIED",
                focus_keyword=keyword,
                source="WORDPRESS_RANK_MATH_BRIDGE",
                message=f"Đọc Focus Keyword từ WordPress Post {post_id} qua GET-only bridge.",
            )
        return FocusKeywordResolution(
            url=url,
            status=status,
            focus_keyword=None,
            source="WORDPRESS_RANK_MATH_BRIDGE",
            message=f"WordPress Post {post_id} không cung cấp Focus Keyword ở trạng thái đã xác minh ({status}).",
        )


def resolve_target_from_wordpress(target: Agent2ArticleTarget, provider: WordPressRankMathProvider) -> FocusKeywordResolution:
    """Resolve and attach a live readback without changing the CMS."""
    from .rank_math import resolve_target_focus_keyword

    return resolve_target_focus_keyword(target, provider)
