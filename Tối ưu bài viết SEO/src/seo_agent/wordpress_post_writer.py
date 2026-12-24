"""Guarded one-Post WordPress write test for Agent 2.

This is not the content optimizer write path. It exists only to verify that the
separate Agent 2 credential can update the existing Post content field. The
operation saves the complete pre-write response, writes one invisible HTML
comment marker, and verifies it with a GET readback.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import secrets
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .wordpress_rank_math import WordPressConnectionError, _normalize_url, _read_env_file


ALLOWED_SITE = "https://fuwa.com.vn"
USER_AGENT = "SEO-Content-Optimization-Agent/0.1 (+one-post-write-test)"


class WordPressPostWriteError(RuntimeError):
    """Raised when the guarded write test cannot be verified safely."""


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req: Request, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        return None


class _SeoHeadParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_title = False
        self.title = ""
        self.description = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "meta" and attributes.get("name") == "description":
            self.description = attributes.get("content") or ""

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def focus_keyword_phrases(value: str | None) -> tuple[str, ...]:
    """Normalize a Rank Math Focus Keyword ("a, b, c") into ordered phrases.

    Whitespace is collapsed and case folded; empty phrases are dropped. Order
    is kept because the first phrase is the primary keyword (DECISIONS 65).
    """
    return tuple(
        phrase for phrase in (" ".join(part.split()).casefold() for part in str(value or "").split(","))
        if phrase
    )


def expected_focus_keyword_from_readback(status: str | None, value: str | None) -> str | None:
    """Full Focus Keyword the live value must still equal at metadata write time.

    VERIFIED → the full readback value; NOT_SET → "" (must still be empty);
    anything else (NOT_EXPOSED, CONNECTION_ERROR...) → None (not verifiable).
    """
    state = str(status or "").upper()
    if state == "VERIFIED" and str(value or "").strip():
        return str(value)
    if state == "NOT_SET":
        return ""
    return None


class WordPressPostWriteTest:
    def __init__(self, env_file: str | Path, *, allowed_site: str = ALLOWED_SITE) -> None:
        self.env_file = Path(env_file)
        values = _read_env_file(env_file)
        self.base_url = _normalize_url(values.get("WP_BASE_URL", ""))
        if self.base_url.rstrip("/") != allowed_site:
            raise WordPressPostWriteError(f"Write test chỉ cho phép đúng site {allowed_site}")
        self.username = values.get("WP_USERNAME", "").strip()
        self.application_password = values.get("WP_APPLICATION_PASSWORD", "").strip()
        if not self.username or not self.application_password:
            raise WordPressPostWriteError("Thiếu WP_USERNAME hoặc WP_APPLICATION_PASSWORD trong env Agent 2")
        token = f"{self.username}:{self.application_password}".encode("utf-8")
        self.authorization = "Basic " + base64.b64encode(token).decode("ascii")
        self.opener = build_opener(_NoRedirectHandler())

    def _json_request(self, method: str, url: str, *, query: dict[str, str] | None = None, payload: dict[str, Any] | None = None) -> Any:
        request_url = url
        if query:
            request_url = f"{url}?{urlencode(query)}"
        body = None
        headers = {
            "Accept": "application/json",
            "Authorization": self.authorization,
            "User-Agent": USER_AGENT,
        }
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(request_url, data=body, method=method, headers=headers)
        try:
            with self.opener.open(request, timeout=20) as response:
                raw = response.read()
        except HTTPError as exc:
            raise WordPressPostWriteError(f"WordPress {method} lỗi HTTP {exc.code}: {url}") from exc
        except (URLError, TimeoutError, OSError, HTTPException) as exc:
            raise WordPressConnectionError(f"Không kết nối được WordPress qua {method}: {url}") from exc
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise WordPressPostWriteError(f"WordPress trả JSON không hợp lệ cho {method}: {url}") from exc

    def resolve_post_id(self, url: str) -> int:
        normalized = _normalize_url(url)
        parsed = urlparse(normalized)
        if parsed.hostname != urlparse(ALLOWED_SITE).hostname:
            raise WordPressPostWriteError("URL Post không thuộc allowlist fuwa.com.vn")
        slug = parsed.path.rstrip("/").split("/")[-1]
        if not slug:
            raise WordPressPostWriteError("Không trích xuất được Post slug")
        payload = self._json_request(
            "GET",
            f"{self.base_url}/wp-json/wp/v2/posts",
            query={"slug": slug, "per_page": "10", "context": "view"},
        )
        if not isinstance(payload, list):
            raise WordPressPostWriteError("WordPress Posts API không trả danh sách")
        exact = [
            item for item in payload
            if isinstance(item, dict) and str(item.get("link", "")).rstrip("/") == normalized.rstrip("/")
        ]
        if len(exact) != 1:
            if not exact:
                raise WordPressPostWriteError(
                    f"Không tìm thấy đúng một Post khớp permalink: {normalized}"
                )
            raise WordPressPostWriteError(
                f"Có {len(exact)} Post cùng khớp permalink; dừng để tránh ghi nhầm: {normalized}"
            )
        if not isinstance(exact[0].get("id"), int):
            raise WordPressPostWriteError("Post khớp permalink nhưng thiếu ID hợp lệ")
        return int(exact[0]["id"])

    def get_post_for_edit(self, post_id: int) -> dict[str, Any]:
        payload = self._json_request(
            "GET",
            f"{self.base_url}/wp-json/wp/v2/posts/{int(post_id)}",
            query={"context": "edit"},
        )
        if not isinstance(payload, dict) or payload.get("id") != int(post_id) or payload.get("type") != "post":
            raise WordPressPostWriteError("WordPress không trả đúng Post identity")
        return payload

    @staticmethod
    def _raw_content(post: dict[str, Any]) -> str:
        content = post.get("content") if isinstance(post.get("content"), dict) else {}
        raw = content.get("raw")
        if not isinstance(raw, str):
            raise WordPressPostWriteError("Post không trả content.raw trong context=edit")
        return raw

    @staticmethod
    def _identity(post: dict[str, Any]) -> dict[str, Any]:
        title = post.get("title") if isinstance(post.get("title"), dict) else {}
        return {
            "id": post.get("id"),
            "type": post.get("type"),
            "status": post.get("status"),
            "slug": post.get("slug"),
            "title_raw": title.get("raw"),
            "link": post.get("link"),
        }

    @staticmethod
    def _write_verified_backup(output: Path, before: dict[str, Any]) -> Path:
        """Persist and re-read the backup before any CMS write is attempted."""
        backup_path = output / "before.json"
        backup_path.write_text(json.dumps(before, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        try:
            roundtrip = json.loads(backup_path.read_text(encoding="utf-8"))
            original_content = WordPressPostWriteTest._raw_content(before)
            backup_content = WordPressPostWriteTest._raw_content(roundtrip)
        except (OSError, json.JSONDecodeError, WordPressPostWriteError) as exc:
            raise WordPressPostWriteError("Backup trước ghi không đọc lại được") from exc
        if _hash(original_content) != _hash(backup_content):
            raise WordPressPostWriteError("Backup trước ghi không khớp hash content gốc")
        return backup_path

    @staticmethod
    def _visible_text(value: str) -> str:
        value = re.sub(r"<script\b[^>]*>.*?</script\s*>", " ", value, flags=re.IGNORECASE | re.DOTALL)
        value = re.sub(r"<style\b[^>]*>.*?</style\s*>", " ", value, flags=re.IGNORECASE | re.DOTALL)
        value = re.sub(r"<!--.*?-->", " ", value, flags=re.DOTALL)
        value = re.sub(r"<[^>]+>", " ", value)
        return " ".join(html.unescape(value).split())

    def _verify_public_page(self, url: str, candidate_content: str) -> dict[str, Any]:
        """Verify a public 2xx response and a stable visible-content probe."""
        normalized = _normalize_url(url)
        parsed = urlparse(normalized)
        if parsed.hostname != urlparse(ALLOWED_SITE).hostname:
            raise WordPressPostWriteError("Public URL không thuộc allowlist fuwa.com.vn")
        # FUWA post permalinks use a trailing slash. Preserve that canonical
        # path because the no-redirect handler must not follow the site's
        # otherwise normal slash-normalization redirect.
        public_url = normalized.rstrip("/") + "/"
        request = Request(
            public_url,
            method="GET",
            headers={"Accept": "text/html", "User-Agent": USER_AGENT},
        )
        try:
            with self.opener.open(request, timeout=20) as response:
                raw = response.read()
                status = int(response.getcode()) if hasattr(response, "getcode") else 200
        except HTTPError as exc:
            raise WordPressPostWriteError(f"Public GET lỗi HTTP {exc.code}: {public_url}") from exc
        except (URLError, TimeoutError, OSError, HTTPException) as exc:
            raise WordPressConnectionError(f"Không xác minh được public GET: {public_url}") from exc
        if not 200 <= status < 300:
            raise WordPressPostWriteError(f"Public GET trả HTTP {status}: {public_url}")
        try:
            public_html = raw.decode("utf-8", errors="replace")
        except AttributeError as exc:
            raise WordPressPostWriteError("Public GET không trả body hợp lệ") from exc
        expected_text = self._visible_text(candidate_content)
        probe = expected_text[:120].strip()
        if len(probe) < 20 or probe not in self._visible_text(public_html):
            raise WordPressPostWriteError("Public GET không chứa probe nội dung candidate")
        return {"status_code": status, "probe": probe}

    def restore_published_post(
        self, *, post_id: int, url: str, expected_content_sha256: str,
        previous_published_backup: str | Path, output_dir: str | Path,
    ) -> dict[str, Any]:
        """Restore a previously published post accidentally left as draft.

        Changes only status, with a fresh backup, identity and content guards.
        This path is intentionally separate from content and metadata writes.
        """
        target = _normalize_url(url)
        if urlparse(target).hostname != urlparse(ALLOWED_SITE).hostname:
            raise WordPressPostWriteError("Restore URL không thuộc Fuwa")
        historic = json.loads(Path(previous_published_backup).read_text(encoding="utf-8"))
        if historic.get("id") != post_id or historic.get("status") != "publish" or str(historic.get("link", "")).rstrip("/") != target:
            raise WordPressPostWriteError("Backup lịch sử không xác minh được Post đã publish ở URL Sheet1")
        before = self.get_post_for_edit(post_id)
        expected_slug = urlparse(target).path.rstrip("/").split("/")[-1]
        if (before.get("status") != "draft" or before.get("slug") != expected_slug
                or before.get("type") != "post" or _hash(self._raw_content(before)) != expected_content_sha256
                or (before.get("title") or {}).get("raw") != (historic.get("title") or {}).get("raw")):
            raise WordPressPostWriteError("Post hiện tại khác bản đã xác minh; không khôi phục status")
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        backup = self._write_verified_backup(output, before)
        try:
            self._json_request("POST", f"{self.base_url}/wp-json/wp/v2/posts/{post_id}", payload={"status": "publish"})
        except WordPressConnectionError:
            # A timeout might occur after commit. Reconcile once, never retry POST.
            pass
        after = self.get_post_for_edit(post_id)
        if (after.get("status") != "publish" or str(after.get("link", "")).rstrip("/") != target
                or after.get("slug") != expected_slug or _hash(self._raw_content(after)) != expected_content_sha256):
            raise WordPressPostWriteError("Khôi phục status chưa được GET xác minh; không tiếp tục ghi")
        public = self._verify_public_page(url, self._raw_content(after))
        (output / "after.json").write_text(json.dumps(after, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        receipt = {
            "status": "PUBLISHED_STATUS_RESTORED", "post_id": post_id, "url": target,
            "write_fields": ["status"], "before_status": "draft", "after_status": "publish",
            "content_sha256": expected_content_sha256, "backup_path": str(backup),
            "public_http_status": public["status_code"], "rollback_available": True,
        }
        (output / "status_restore_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return receipt

    def _public_seo(self, url: str, *, fresh: bool = False) -> dict[str, str]:
        public_url = _normalize_url(url).rstrip("/") + "/"
        if urlparse(public_url).hostname != urlparse(ALLOWED_SITE).hostname:
            raise WordPressPostWriteError("SEO readback URL không thuộc Fuwa")
        if fresh:
            public_url += "?seo_agent_verify=" + secrets.token_hex(8)
        request = Request(public_url, headers={"Accept": "text/html", "User-Agent": USER_AGENT, "Cache-Control": "no-cache" if fresh else "max-age=0"})
        try:
            with self.opener.open(request, timeout=20) as response:
                if response.getcode() != 200:
                    raise WordPressPostWriteError("Public SEO GET không trả 200")
                markup = response.read().decode("utf-8", errors="replace")
        except (HTTPError, URLError, TimeoutError, OSError, HTTPException) as exc:
            raise WordPressPostWriteError("Không đọc được public SEO metadata") from exc
        parser = _SeoHeadParser()
        parser.feed(markup)
        if not parser.title:
            raise WordPressPostWriteError("Public SEO title chưa đọc được")
        return {"seo_title": html.unescape(parser.title).strip(), "meta_description": html.unescape(parser.description).strip()}

    def write_rank_math_metadata(
        self, *, post_id: int, url: str, seo_title: str, meta_description: str,
        focus_keyword: str, expected_content_sha256: str, output_dir: str | Path,
        expected_focus_keyword: str | None = None,
    ) -> dict[str, Any]:
        """Write two Rank Math fields through its verified REST route, then read back.

        ``focus_keyword`` is the primary keyword the Title/Meta must contain
        (only its first comma phrase is used). ``expected_focus_keyword`` is the
        full Rank Math Focus Keyword value read at research time: the live value
        must still match it phrase by phrase (DECISIONS 65). ``None`` means the
        value was not verifiable then, so no pre-write equality is asserted; the
        post-write check that the Focus Keyword did not change always runs.
        """
        from .wordpress_rank_math import WordPressRankMathProvider

        target = _normalize_url(url)
        primary_focus = " ".join(focus_keyword.split(",", 1)[0].split()).casefold()
        if primary_focus and not all(primary_focus in " ".join(value.split()).casefold() for value in (seo_title, meta_description)):
            raise WordPressPostWriteError("Focus Keyword thiếu trong SEO Title hoặc Meta Description")
        before = self.get_post_for_edit(post_id)
        if (before.get("status") != "publish" or str(before.get("link", "")).rstrip("/") != target
                or _hash(self._raw_content(before)) != expected_content_sha256):
            raise WordPressPostWriteError("Identity/content hiện tại khác candidate đã duyệt")
        bridge = WordPressRankMathProvider.from_env_file(self.env_file)
        rank = bridge._get_json(f"{bridge.bridge_base_url}/{post_id}")
        current_focus_keyword = rank.get("meta", {}).get("rank_math_focus_keyword", {}).get("value") or ""
        if (rank.get("status") != "publish" or str(rank.get("link", "")).rstrip("/") != target
                or (expected_focus_keyword is not None
                    and focus_keyword_phrases(current_focus_keyword) != focus_keyword_phrases(expected_focus_keyword))):
            raise WordPressPostWriteError("Focus Keyword/identity bridge đã thay đổi")
        original_meta = self._public_seo(url)
        desired = {"seo_title": seo_title, "meta_description": meta_description}
        fresh_before = self._public_seo(url, fresh=True)
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        backup = self._write_verified_backup(output, before)
        (output / "seo_before.json").write_text(json.dumps(original_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if fresh_before != desired:
            try:
                self._json_request("POST", f"{self.base_url}/wp-json/rankmath/v1/updateMeta", payload={
                    "objectType": "post", "objectID": post_id,
                    "meta": {"rank_math_title": seo_title, "rank_math_description": meta_description},
                })
            except (WordPressConnectionError, WordPressPostWriteError):
                # A rejected request or timeout can have an uncertain commit; read back.
                if self._public_seo(url, fresh=True) != desired:
                    raise
        after_meta = self._public_seo(url, fresh=True)
        if after_meta != desired:
            raise WordPressPostWriteError("Rank Math POST chưa được public SEO readback xác minh")
        after = self.get_post_for_edit(post_id)
        if (after.get("status") != "publish" or str(after.get("link", "")).rstrip("/") != target
                or _hash(self._raw_content(after)) != expected_content_sha256):
            raise WordPressPostWriteError("Metadata write làm thay đổi identity/content ngoài phạm vi")
        rank_after = bridge._get_json(f"{bridge.bridge_base_url}/{post_id}")
        if rank_after.get("meta", {}).get("rank_math_focus_keyword", {}).get("value") != current_focus_keyword:
            raise WordPressPostWriteError("Focus Keyword thay đổi ngoài phạm vi")
        receipt = {"status": "METADATA_WRITE_VERIFIED", "post_id": post_id, "url": target,
                   "write_fields": ["seo_title", "meta_description"], "seo_title": seo_title,
                   "meta_description": meta_description, "focus_keyword": current_focus_keyword,
                   "candidate_sha256": expected_content_sha256, "backup_path": str(backup),
                   "seo_backup_path": str(output / "seo_before.json"), "public_readback_verified": True,
                   "canonical_cache_stale": self._public_seo(url) != desired,
                   "post_sent": fresh_before != desired}
        (output / "metadata_write_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return receipt

    def refresh_post_cache_after_metadata(
        self, *, post_id: int, url: str, expected_content_sha256: str,
        seo_title: str, meta_description: str, output_dir: str | Path,
    ) -> dict[str, Any]:
        """Resave identical content to trigger the site's post cache invalidation."""
        target = _normalize_url(url)
        expected_meta = {"seo_title": seo_title, "meta_description": meta_description}
        if self._public_seo(url, fresh=True) != expected_meta:
            raise WordPressPostWriteError("Metadata gốc chưa verified; không làm mới cache")
        before = self.get_post_for_edit(post_id)
        raw = self._raw_content(before)
        if (before.get("status") != "publish" or str(before.get("link", "")).rstrip("/") != target
                or _hash(raw) != expected_content_sha256):
            raise WordPressPostWriteError("Post identity/content khác trước cache refresh")
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        backup = self._write_verified_backup(output, before)
        try:
            self._json_request("POST", f"{self.base_url}/wp-json/wp/v2/posts/{post_id}", payload={"content": raw})
        except WordPressConnectionError:
            pass
        after = self.get_post_for_edit(post_id)
        if (after.get("status") != "publish" or str(after.get("link", "")).rstrip("/") != target
                or _hash(self._raw_content(after)) != expected_content_sha256):
            raise WordPressPostWriteError("Cache refresh làm thay đổi post ngoài phạm vi")
        canonical = self._public_seo(url)
        if canonical != expected_meta:
            raise WordPressPostWriteError("Cache canonical vẫn trả metadata cũ sau resave")
        receipt = {"status": "PUBLIC_CACHE_REFRESH_VERIFIED", "post_id": post_id,
                   "url": target, "content_sha256": expected_content_sha256,
                   "write_fields": ["content"], "backup_path": str(backup),
                   "canonical_seo": canonical}
        (output / "cache_refresh_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return receipt

    def run(self, *, url: str, output_dir: str | Path, confirmation: bool) -> dict[str, Any]:
        if not confirmation:
            raise WordPressPostWriteError("Write test yêu cầu --confirm-write-test")
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        post_id = self.resolve_post_id(url)
        before = self.get_post_for_edit(post_id)
        before_content = self._raw_content(before)
        marker = f"<!-- SEO_AGENT2_WRITE_TEST post_id={post_id} -->"
        if marker in before_content:
            raise WordPressPostWriteError("Post đã có marker write test; không gửi POST lần thứ hai")

        (output / "before.json").write_text(json.dumps(before, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        before_identity = self._identity(before)
        candidate_content = before_content.rstrip() + "\n\n" + marker + "\n"
        self._json_request(
            "POST",
            f"{self.base_url}/wp-json/wp/v2/posts/{post_id}",
            payload={"content": candidate_content},
        )
        after = self.get_post_for_edit(post_id)
        after_content = self._raw_content(after)
        after_identity = self._identity(after)
        if marker not in after_content:
            raise WordPressPostWriteError("POST đã trả về nhưng GET readback không thấy marker")
        for field in ("id", "type", "status", "slug", "title_raw", "link"):
            if after_identity.get(field) != before_identity.get(field):
                raise WordPressPostWriteError(f"Readback identity thay đổi ngoài content: {field}")

        (output / "after.json").write_text(json.dumps(after, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        receipt = {
            "status": "WRITE_TEST_VERIFIED",
            "operation": "ONE_POST_CONTENT_MARKER",
            "url": str(url).rstrip("/"),
            "post_id": post_id,
            "write_method": "POST",
            "write_endpoint": f"{self.base_url}/wp-json/wp/v2/posts/{post_id}",
            "write_fields": ["content"],
            "marker": marker,
            "before_content_sha256": _hash(before_content),
            "after_content_sha256": _hash(after_content),
            "backup_path": str(output / "before.json"),
            "rollback_available": True,
            "no_rank_math_write": True,
            "no_status_write": True,
            "no_url_write": True,
        }
        (output / "write_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return receipt

    def write_content(
        self,
        *,
        url: str,
        candidate_path: str | Path,
        approval_path: str | Path,
        audit_path: str | Path,
        output_dir: str | Path,
        confirmation: bool,
        expected_before_sha256: str,
    ) -> dict[str, Any]:
        """Publish one reviewed HTML candidate, changing only the content field.

        This is deliberately separate from the marker write test.  The method
        performs an optimistic-concurrency check, saves the complete edit
        response immediately before POST, writes only ``content``, and then
        verifies the response with a second GET.  Title, slug, status and link
        are never included in the POST payload.
        """
        if not confirmation:
            raise WordPressPostWriteError("Content write yêu cầu --confirm-content-write")
        if not expected_before_sha256:
            raise WordPressPostWriteError("Content write yêu cầu hash hiện tại đã được xác minh trước khi ghi")
        candidate_file = Path(candidate_path)
        if not candidate_file.is_file():
            raise WordPressPostWriteError(f"Không tìm thấy candidate HTML: {candidate_file}")
        try:
            # Read bytes directly so the candidate hash covers the exact
            # newline bytes that were audited and approved. Text-mode reads on
            # Windows normalize CRLF and can invalidate a valid receipt.
            candidate_content = candidate_file.read_bytes().decode("utf-8")
        except OSError as exc:
            raise WordPressPostWriteError(f"Không đọc được candidate HTML: {candidate_file}") from exc
        if not candidate_content.strip():
            raise WordPressPostWriteError("Candidate HTML rỗng; không được ghi CMS")
        if "SEO_AGENT2_WRITE_TEST" in candidate_content:
            raise WordPressPostWriteError("Candidate còn marker write test; hãy loại marker trước khi publish")

        try:
            approval = json.loads(Path(approval_path).read_text(encoding="utf-8"))
            audit = json.loads(Path(audit_path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise WordPressPostWriteError("Thiếu hoặc không đọc được approval/audit cho candidate") from exc

        candidate_hash = _hash(candidate_content)
        normalized_url = str(url).rstrip("/")
        approval_status = str(approval.get("status") or "").strip().upper()
        approval_is_valid = approval_status == "OWNER_APPROVED" or (
            approval_status == "AUTO_APPROVED_POLICY"
            and approval.get("auto_policy") is True
            and str(approval.get("policy_version") or "").strip()
        )
        if (
            not approval_is_valid
            or approval.get("url", "").rstrip("/") != normalized_url
            or approval.get("candidate_sha256") != candidate_hash
            or approval.get("content_only") is not True
            or approval.get("write_fields") != ["content"]
        ):
            raise WordPressPostWriteError("Approval không khớp URL/candidate hash/phạm vi content-only")
        if (
            audit.get("status") != "PASS"
            or audit.get("url", "").rstrip("/") != normalized_url
            or audit.get("candidate_sha256") != candidate_hash
            or audit.get("write_fields") != ["content"]
            or not isinstance(audit.get("checks"), dict)
            or not audit["checks"]
            or not all(value is True for value in audit["checks"].values())
        ):
            raise WordPressPostWriteError("Independent audit chưa PASS cho đúng candidate và phạm vi")

        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        post_id = self.resolve_post_id(url)
        if approval.get("post_id") != post_id or audit.get("post_id") != post_id:
            raise WordPressPostWriteError("Approval/audit không khớp WordPress Post ID đã resolve")
        before = self.get_post_for_edit(post_id)
        before_content = self._raw_content(before)
        before_hash = _hash(before_content)
        if approval.get("original_sha256") != before_hash or audit.get("original_sha256") != before_hash:
            raise WordPressPostWriteError("Approval/audit không khớp fingerprint nội dung WordPress hiện tại")
        if before_hash != expected_before_sha256:
            raise WordPressPostWriteError(
                "Content hiện tại khác expected-before-sha256; dừng để tránh ghi đè thay đổi mới"
            )
        before_identity = self._identity(before)
        backup_path = self._write_verified_backup(output, before)

        reconciled_after_timeout = False
        try:
            self._json_request(
                "POST",
                f"{self.base_url}/wp-json/wp/v2/posts/{post_id}",
                payload={"content": candidate_content},
            )
        except WordPressConnectionError as exc:
            # A timeout can happen after WordPress committed the POST. Reconcile
            # with GET once; never retry the write blindly.
            try:
                after = self.get_post_for_edit(post_id)
            except Exception as reconcile_exc:
                raise WordPressPostWriteError(
                    "POST có kết quả không xác định; GET reconcile cũng thất bại"
                ) from reconcile_exc
            if _hash(self._raw_content(after)) != _hash(candidate_content):
                raise WordPressPostWriteError(
                    "POST có kết quả không xác định; GET reconcile không khớp candidate"
                ) from exc
            reconciled_after_timeout = True
        else:
            after = self.get_post_for_edit(post_id)
        after_content = self._raw_content(after)
        after_identity = self._identity(after)
        if _hash(after_content) != _hash(candidate_content):
            raise WordPressPostWriteError("GET readback không khớp candidate HTML")
        for field in ("id", "type", "status", "slug", "title_raw", "link"):
            if after_identity.get(field) != before_identity.get(field):
                raise WordPressPostWriteError(f"Readback identity thay đổi ngoài content: {field}")

        try:
            public_verification = self._verify_public_page(url, candidate_content)
        except (WordPressPostWriteError, WordPressConnectionError) as public_exc:
            # If raw readback succeeded but the public view cannot verify the
            # candidate, restore only when the current raw content is still the
            # candidate. This avoids overwriting an intervening editor change.
            try:
                current_for_restore = self.get_post_for_edit(post_id)
                current_for_restore_content = self._raw_content(current_for_restore)
                if _hash(current_for_restore_content) != candidate_hash:
                    raise WordPressPostWriteError(
                        "Không tự rollback vì content hiện tại đã khác candidate"
                    )
                self._json_request(
                    "POST",
                    f"{self.base_url}/wp-json/wp/v2/posts/{post_id}",
                    payload={"content": before_content},
                )
                restored = self.get_post_for_edit(post_id)
                if _hash(self._raw_content(restored)) != before_hash:
                    raise WordPressPostWriteError("Auto-rollback không khớp backup")
                (output / "verification_rollback.json").write_text(
                    json.dumps(
                        {
                            "status": "VERIFICATION_FAILED_RESTORED",
                            "post_id": post_id,
                            "reason": str(public_exc),
                            "restored_content_sha256": before_hash,
                            "write_fields": ["content"],
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            except Exception as restore_exc:
                raise WordPressPostWriteError(
                    "Public GET thất bại và auto-rollback không xác minh được; cần can thiệp thủ công"
                ) from restore_exc
            raise WordPressPostWriteError(
                "Public GET thất bại; candidate đã được khôi phục backup"
            ) from public_exc
        (output / "after.json").write_text(json.dumps(after, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        receipt = {
            "status": "CONTENT_WRITE_VERIFIED",
            "operation": "ONE_POST_CONTENT_OPTIMIZATION",
            "url": str(url).rstrip("/"),
            "post_id": post_id,
            "write_method": "POST",
            "write_endpoint": f"{self.base_url}/wp-json/wp/v2/posts/{post_id}",
            "write_fields": ["content"],
            "candidate_path": str(candidate_file),
            "candidate_sha256": candidate_hash,
            "approval_path": str(approval_path),
            "audit_path": str(audit_path),
            "approval_verified": True,
            "approval_type": approval_status,
            "independent_audit_verified": True,
            "before_content_sha256": before_hash,
            "after_content_sha256": _hash(after_content),
            "backup_path": str(backup_path),
            "after_path": str(output / "after.json"),
            "rollback_available": True,
            "no_rank_math_write": True,
            "no_status_write": True,
            "no_url_write": True,
            "get_readback_verified": True,
            "public_get_verified": True,
            "public_http_status": public_verification["status_code"],
            "public_probe": public_verification["probe"],
            "reconciled_after_timeout": reconciled_after_timeout,
        }
        (output / "content_write_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return receipt

    def rollback(
        self,
        *,
        backup_path: str | Path,
        output_dir: str | Path,
        confirmation: bool,
        expected_current_sha256: str,
    ) -> dict[str, Any]:
        if not confirmation:
            raise WordPressPostWriteError("Rollback yêu cầu --confirm-rollback")
        backup = Path(backup_path)
        if not backup.is_file():
            raise WordPressPostWriteError(f"Không tìm thấy backup: {backup}")
        try:
            before = json.loads(backup.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise WordPressPostWriteError(f"Backup không đọc được: {backup}") from exc
        if not isinstance(before, dict) or not isinstance(before.get("id"), int):
            raise WordPressPostWriteError("Backup thiếu Post ID")
        post_id = int(before["id"])
        before_content = self._raw_content(before)
        current = self.get_post_for_edit(post_id)
        current_identity = self._identity(current)
        before_identity = self._identity(before)
        for field in ("id", "type", "status", "slug", "title_raw", "link"):
            if current_identity.get(field) != before_identity.get(field):
                raise WordPressPostWriteError(f"Rollback bị chặn vì identity hiện tại khác backup: {field}")
        current_hash = _hash(self._raw_content(current))
        if not expected_current_sha256 or current_hash != expected_current_sha256:
            raise WordPressPostWriteError(
                "Rollback bị chặn: content hiện tại khác hash được xác nhận; không ghi đè chỉnh sửa mới"
            )
        self._json_request(
            "POST",
            f"{self.base_url}/wp-json/wp/v2/posts/{post_id}",
            payload={"content": before_content},
        )
        after = self.get_post_for_edit(post_id)
        after_content = self._raw_content(after)
        if _hash(after_content) != _hash(before_content):
            raise WordPressPostWriteError("Rollback readback không khớp content backup")
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        result = {
            "status": "ROLLBACK_VERIFIED",
            "post_id": post_id,
            "backup_path": str(backup),
            "previous_current_content_sha256": current_hash,
            "expected_current_content_sha256": expected_current_sha256,
            "restored_content_sha256": _hash(after_content),
            "write_fields": ["content"],
        }
        (output / "rollback_receipt.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return result
