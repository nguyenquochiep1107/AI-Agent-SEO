"""Generic Markdown and WordPress REST helpers for Agent 1 publishers.

This module intentionally contains no post code, Post ID, category ID, or
article-specific data. The legacy preview script remains available for its
historical test path, but the shared Publisher imports only this module.
"""

from __future__ import annotations

import html
import os
import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse

import requests


REQUEST_TIMEOUT = (10, 25)


class PublisherError(RuntimeError):
    """Safe, non-secret error suitable for Publisher reports."""


def redact_secrets(message: str, username: str = "", password: str = "") -> str:
    safe = str(message)
    for secret in (username, password, os.getenv("WP_USERNAME", ""), os.getenv("WP_APPLICATION_PASSWORD", "")):
        if secret:
            safe = safe.replace(secret, "[REDACTED]")
    return safe.replace("Authorization", "[REDACTED-AUTHORIZATION]")


def parse_draft_source(path: Path) -> tuple[str, str, str]:
    text = path.read_text(encoding="utf-8")
    marker = "## Bản thảo nội dung"
    if marker not in text:
        raise PublisherError("draft is missing the Bản thảo nội dung section")
    metadata, article = text.split(marker, 1)
    slug_match = re.search(r"^- Slug đề xuất:\s*`([^`]+)`", metadata, re.MULTILINE)
    if not slug_match:
        raise PublisherError("draft is missing the proposed slug")
    lines = article.splitlines()
    title_index = next((i for i, line in enumerate(lines) if re.match(r"^#\s+\S", line)), None)
    if title_index is None:
        raise PublisherError("draft is missing the article H1")
    title = re.sub(r"^#\s+", "", lines[title_index]).strip()
    body = "\n".join(lines[title_index + 1 :]).strip()
    if not title or not body or not slug_match.group(1).strip():
        raise PublisherError("draft title, body, and slug must be non-empty")
    return title, body, slug_match.group(1).strip()


def heading_anchor(text: str) -> str:
    value = unicodedata.normalize("NFD", re.sub(r"<[^>]+>", "", text).strip().lower())
    value = "".join(character for character in value if not unicodedata.combining(character))
    value = value.replace("đ", "d")
    value = re.sub(r"[^\w\s-]", "", value, flags=re.UNICODE)
    return re.sub(r"[-\s]+", "-", value).strip("-")


def inline_markdown(value: str) -> str:
    """Render limited, safe inline Markdown including same-page TOC links."""
    token_re = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\((?:https?://[^)\s]+|#[^)\s]+)\))")
    parts: list[str] = []
    cursor = 0
    for match in token_re.finditer(value):
        parts.append(html.escape(value[cursor : match.start()], quote=False))
        token = match.group(0)
        if token.startswith("**") and token.endswith("**"):
            parts.append(f"<strong>{html.escape(token[2:-2], quote=False)}</strong>")
        elif token.startswith("`") and token.endswith("`"):
            parts.append(f"<code>{html.escape(token[1:-1], quote=False)}</code>")
        else:
            link_match = re.fullmatch(r"\[([^\]]+)\]\((https?://[^)\s]+|#[^)\s]+)\)", token)
            if not link_match:
                parts.append(html.escape(token, quote=False))
            else:
                label, url = link_match.groups()
                if url.startswith("#"):
                    if not re.fullmatch(r"#[\w-]+", url, flags=re.UNICODE):
                        raise PublisherError("same-page Markdown links must target a safe heading anchor")
                else:
                    parsed = urlparse(url)
                    if parsed.scheme != "https" or not parsed.netloc:
                        raise PublisherError("all Markdown links must use an absolute HTTPS URL")
                parts.append(f'<a href="{html.escape(url, quote=True)}">{html.escape(label, quote=False)}</a>')
        cursor = match.end()
    parts.append(html.escape(value[cursor:], quote=False))
    return "".join(parts)


def is_table_row(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith("|") and stripped.endswith("|") and stripped.count("|") >= 2


def table_cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_table_separator(line: str) -> bool:
    cells = table_cells(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells)


def _is_bullet(line: str) -> bool:
    return bool(re.match(r"^\s*(?:•|-|\*)\s+", line))


def _is_numbered(line: str) -> bool:
    return bool(re.match(r"^\s*\d+[.)]\s+", line))


def _list_item(line: str) -> str:
    return re.sub(r"^\s*(?:•|-|\*|\d+[.)])\s+", "", line).strip()


def markdown_to_wordpress(body: str) -> str:
    lines = body.splitlines()
    blocks: list[str] = []
    paragraph: list[str] = []
    pending_anchor = False

    def flush_paragraph() -> None:
        if paragraph:
            joined = " ".join(part.strip() for part in paragraph).strip()
            if joined:
                blocks.append(f"<p>{inline_markdown(joined)}</p>")
            paragraph.clear()

    def flush_list(kind: str, items: Iterable[str]) -> None:
        values = list(items)
        if values:
            blocks.append(f"<{kind}>" + "".join(f"<li>{inline_markdown(item)}</li>" for item in values) + f"</{kind}>")

    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            flush_paragraph()
            index += 1
            continue
        anchor_match = re.fullmatch(r'<a\s+id="([^"]+)"></a>', stripped)
        if anchor_match:
            flush_paragraph()
            blocks.append(f'<a id="{html.escape(anchor_match.group(1), quote=True)}"></a>')
            pending_anchor = True
            index += 1
            continue
        if is_table_row(line) and index + 1 < len(lines) and is_table_separator(lines[index + 1]):
            flush_paragraph()
            headers = table_cells(line)
            index += 2
            rows: list[list[str]] = []
            while index < len(lines) and is_table_row(lines[index]):
                rows.append(table_cells(lines[index]))
                index += 1
            head_html = "<tr>" + "".join(f"<th>{inline_markdown(cell)}</th>" for cell in headers) + "</tr>"
            row_html = "".join("<tr>" + "".join(f"<td>{inline_markdown(cell)}</td>" for cell in row) + "</tr>" for row in rows)
            blocks.append(f"<table><thead>{head_html}</thead><tbody>{row_html}</tbody></table>")
            pending_anchor = False
            continue
        heading_match = re.match(r"^(#{2,4})\s+(.+?)\s*$", line)
        if heading_match:
            flush_paragraph()
            level = len(heading_match.group(1))
            heading_text = heading_match.group(2)
            anchor = "" if pending_anchor else f' id="{html.escape(heading_anchor(heading_text), quote=True)}"'
            blocks.append(f"<h{level}{anchor}>{inline_markdown(heading_text)}</h{level}>")
            pending_anchor = False
            index += 1
            continue
        if _is_bullet(line) or _is_numbered(line):
            flush_paragraph()
            kind = "ul" if _is_bullet(line) else "ol"
            items: list[str] = []
            while index < len(lines) and ((_is_bullet(lines[index]) and kind == "ul") or (_is_numbered(lines[index]) and kind == "ol")):
                items.append(_list_item(lines[index]))
                index += 1
            flush_list(kind, items)
            pending_anchor = False
            continue
        if stripped.startswith("# "):
            flush_paragraph()
            pending_anchor = False
            index += 1
            continue
        paragraph.append(line)
        pending_anchor = False
        index += 1
    flush_paragraph()
    content = "\n".join(blocks).strip()
    if not content:
        raise PublisherError("converted WordPress content is empty")
    return content


def api_call(session: requests.Session, method: str, url: str, *, params: dict[str, Any] | None = None, json_payload: dict[str, Any] | None = None) -> requests.Response:
    try:
        return session.request(method, url, params=params, json=json_payload, timeout=REQUEST_TIMEOUT, allow_redirects=False)
    except requests.RequestException as exc:
        raise PublisherError(f"{method} {url} failed: {redact_secrets(exc)}") from exc


def response_json(response: requests.Response, context: str) -> Any:
    try:
        return response.json()
    except ValueError as exc:
        raise PublisherError(f"{context} returned non-JSON HTTP {response.status_code}") from exc


def require_status(response: requests.Response, expected: int, context: str) -> Any:
    if response.status_code != expected:
        data: Any = {}
        try:
            data = response.json()
        except ValueError:
            pass
        code = data.get("code") if isinstance(data, dict) else None
        suffix = f"; API code={code}" if code else ""
        raise PublisherError(f"{context} returned HTTP {response.status_code}{suffix}")
    return response_json(response, context)


def exact_title_matches(posts: Any, title: str) -> list[dict[str, Any]]:
    if not isinstance(posts, list):
        return []
    matches: list[dict[str, Any]] = []
    for post in posts:
        if not isinstance(post, dict):
            continue
        title_data = post.get("title") if isinstance(post.get("title"), dict) else {}
        rendered = html.unescape(str(title_data.get("rendered", "")).strip())
        raw = str(title_data.get("raw", "")).strip()
        if rendered == title or raw == title:
            matches.append(post)
    return matches


def post_reference(base_url: str, post: dict[str, Any]) -> dict[str, Any]:
    post_id = post.get("id")
    return {
        "id": post_id,
        "status": post.get("status"),
        "slug": post.get("slug"),
        "edit_url": f"{base_url}/wp-admin/post.php?post={post_id}&action=edit" if post_id else None,
    }
