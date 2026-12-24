"""Create at most one explicitly approved WordPress Production Draft.

This is a narrow Publisher Preview path for POST-001. It is intentionally
separate from the generic write clients and from ``test_wp_create_draft.py``.
The script performs read-only preflight checks first, sends at most one POST,
and never retries an ambiguous POST. A one-time environment opt-in is required
for the Production Draft exception; the project ``.env`` is not modified.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse

import requests

from safety import (
    PRODUCTION_DRAFT_ALLOWED_FIELDS,
    PRODUCTION_DRAFT_SITE,
    SafetyError,
    get_safety_config,
    load_project_env,
)
from content_plan import ContentPlanError, load_content_plan_post
from rank_math_metadata_client import RankMathMetadataClient
from agent1_quality_gate import QualityGateError, assert_agent1_quality_gate


POST_ID = "POST-001"
CATEGORY_ID = 679
CATEGORY_NAME = "Eco Enzyme"
DEFAULT_DRAFT = Path("outputs/agent-1/POST-001/run-2026-11-05-v1.1/DRAFT.md")
DEFAULT_REPORT = Path("outputs/agent-1/POST-001/run-2026-11-06-wp-preview/WP_DRAFT_PREVIEW_REPORT.md")
REQUEST_TIMEOUT = (10, 25)


class PublisherPreviewError(RuntimeError):
    """A safe, non-secret error suitable for the preview report."""


def redact_secrets(message: str, username: str = "", password: str = "") -> str:
    """Remove credential values from errors before they reach stdout or disk."""
    safe = str(message)
    for secret in (username, password):
        if secret:
            safe = safe.replace(secret, "[REDACTED]")
    return safe.replace("Authorization", "[REDACTED-AUTHORIZATION]")


def parse_draft_source(path: Path) -> tuple[str, str, str]:
    """Return the article H1, article body, and proposed slug.

    The SEO metadata section is deliberately discarded. The WordPress title is
    the article H1, while that H1 is not duplicated in the post content.
    """
    text = path.read_text(encoding="utf-8")
    marker = "## Bản thảo nội dung"
    if marker not in text:
        raise PublisherPreviewError("draft is missing the Bản thảo nội dung section")
    metadata, article = text.split(marker, 1)
    slug_match = re.search(r"^- Slug đề xuất:\s*`([^`]+)`", metadata, re.MULTILINE)
    if not slug_match:
        raise PublisherPreviewError("draft is missing the proposed slug")
    slug = slug_match.group(1).strip()
    lines = article.splitlines()
    title_index = next((i for i, line in enumerate(lines) if re.match(r"^#\s+\S", line)), None)
    if title_index is None:
        raise PublisherPreviewError("draft is missing the article H1")
    title = re.sub(r"^#\s+", "", lines[title_index]).strip()
    body = "\n".join(lines[title_index + 1 :]).strip()
    if not title or not body or not slug:
        raise PublisherPreviewError("draft title, body, and slug must be non-empty")
    return title, body, slug


def heading_anchor(text: str) -> str:
    """Create a stable Unicode slug compatible with the source TOC anchors."""
    value = unicodedata.normalize("NFC", re.sub(r"<[^>]+>", "", text).strip().lower())
    value = re.sub(r"[^\w\s-]", "", value, flags=re.UNICODE)
    return re.sub(r"[-\s]+", "-", value).strip("-")


def inline_markdown(value: str) -> str:
    """Convert the limited Markdown inline syntax used by the approved draft."""
    token_re = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\(https?://[^)\s]+\))")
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
            link_match = re.fullmatch(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", token)
            if not link_match:
                parts.append(html.escape(token, quote=False))
            else:
                label, url = link_match.groups()
                parsed = urlparse(url)
                if parsed.scheme != "https" or not parsed.netloc:
                    raise PublisherPreviewError("all Markdown links must use an absolute HTTPS URL")
                parts.append(
                    f'<a href="{html.escape(url, quote=True)}">{html.escape(label, quote=False)}</a>'
                )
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
    """Convert the approved draft's Markdown structures to safe post HTML."""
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

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            flush_paragraph()
            i += 1
            continue

        anchor_match = re.fullmatch(r'<a\s+id="([^"]+)"></a>', stripped)
        if anchor_match:
            flush_paragraph()
            anchor_id = html.escape(anchor_match.group(1), quote=True)
            blocks.append(f'<a id="{anchor_id}"></a>')
            pending_anchor = True
            i += 1
            continue

        if is_table_row(line) and i + 1 < len(lines) and is_table_separator(lines[i + 1]):
            flush_paragraph()
            headers = table_cells(line)
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and is_table_row(lines[i]):
                rows.append(table_cells(lines[i]))
                i += 1
            head_html = "<tr>" + "".join(f"<th>{inline_markdown(cell)}</th>" for cell in headers) + "</tr>"
            row_html = "".join(
                "<tr>" + "".join(f"<td>{inline_markdown(cell)}</td>" for cell in row) + "</tr>"
                for row in rows
            )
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
            i += 1
            continue

        if _is_bullet(line) or _is_numbered(line):
            flush_paragraph()
            kind = "ul" if _is_bullet(line) else "ol"
            items: list[str] = []
            while i < len(lines) and ((_is_bullet(lines[i]) and kind == "ul") or (_is_numbered(lines[i]) and kind == "ol")):
                items.append(_list_item(lines[i]))
                i += 1
            flush_list(kind, items)
            pending_anchor = False
            continue

        if stripped.startswith("# "):
            # The article H1 is the WordPress title and is not duplicated.
            flush_paragraph()
            pending_anchor = False
            i += 1
            continue

        paragraph.append(line)
        pending_anchor = False
        i += 1

    flush_paragraph()
    content = "\n".join(blocks).strip()
    if not content:
        raise PublisherPreviewError("converted WordPress content is empty")
    return content


def build_base_url() -> str:
    base = os.getenv("WP_BASE_URL", "").strip().rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme != "https" or parsed.netloc.lower() != "fuwa.com.vn" or parsed.path not in ("", "/"):
        raise PublisherPreviewError("WP_BASE_URL must be exactly https://fuwa.com.vn")
    return PRODUCTION_DRAFT_SITE


def api_call(
    session: requests.Session,
    method: str,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    json_payload: dict[str, Any] | None = None,
) -> requests.Response:
    """Make one request with no retry or redirect and no credential logging."""
    try:
        return session.request(
            method,
            url,
            params=params,
            json=json_payload,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        raise PublisherPreviewError(f"{method} {url} failed: {redact_secrets(exc)}") from exc


def response_json(response: requests.Response, context: str) -> Any:
    try:
        return response.json()
    except ValueError as exc:
        raise PublisherPreviewError(f"{context} returned non-JSON HTTP {response.status_code}") from exc


def require_status(response: requests.Response, expected: int, context: str) -> Any:
    if response.status_code != expected:
        data: Any = {}
        try:
            data = response.json()
        except ValueError:
            pass
        code = data.get("code") if isinstance(data, dict) else None
        suffix = f"; API code={code}" if code else ""
        raise PublisherPreviewError(f"{context} returned HTTP {response.status_code}{suffix}")
    return response_json(response, context)


def exact_title_matches(posts: Any, title: str) -> list[dict[str, Any]]:
    if not isinstance(posts, list):
        return []
    matches: list[dict[str, Any]] = []
    for post in posts:
        if not isinstance(post, dict):
            continue
        rendered = html.unescape(str(post.get("title", {}).get("rendered", "")).strip())
        raw = str(post.get("title", {}).get("raw", "")).strip()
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


def preflight(
    session: requests.Session,
    base_url: str,
    *,
    title: str,
    slug: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    api_root = f"{base_url}/wp-json"
    posts_url = f"{api_root}/wp/v2/posts"
    users_url = f"{api_root}/wp/v2/users/me"
    categories_url = f"{api_root}/wp/v2/categories"
    checks: dict[str, Any] = {}

    root = api_call(session, "GET", api_root)
    require_status(root, 200, "GET /wp-json")
    checks["api_root_http"] = root.status_code

    user_response = api_call(session, "GET", users_url, params={"context": "edit"})
    user = require_status(user_response, 200, "GET /users/me")
    capabilities = user.get("capabilities", {}) if isinstance(user, dict) else {}
    if capabilities.get("edit_posts") is not True:
        raise PublisherPreviewError("authenticated account lacks edit_posts capability")
    checks["authenticated_user"] = {
        "id": user.get("id"),
        "role": user.get("roles", []),
        "edit_posts": bool(capabilities.get("edit_posts")),
    }

    options_response = api_call(session, "OPTIONS", posts_url)
    if options_response.status_code != 200:
        raise PublisherPreviewError(f"OPTIONS /posts returned HTTP {options_response.status_code}")
    checks["posts_options_http"] = options_response.status_code

    category_response = api_call(
        session,
        "GET",
        categories_url,
        params={"context": "view", "search": CATEGORY_NAME, "per_page": 100},
    )
    categories = require_status(category_response, 200, "GET /categories")
    category = next(
        (
            item
            for item in categories
            if isinstance(item, dict) and item.get("id") == CATEGORY_ID and item.get("name") == CATEGORY_NAME
        ),
        None,
    )
    if category is None:
        raise PublisherPreviewError(f"category {CATEGORY_NAME!r} with ID {CATEGORY_ID} was not verified")
    checks["category"] = {"id": category.get("id"), "name": category.get("name"), "slug": category.get("slug")}

    slug_response = api_call(
        session,
        "GET",
        posts_url,
        params={"context": "edit", "status": "any", "slug": slug, "per_page": 100},
    )
    slug_posts = require_status(slug_response, 200, "GET /posts by slug")

    title_response = api_call(
        session,
        "GET",
        posts_url,
        params={"context": "edit", "status": "any", "search": title, "per_page": 100},
    )
    title_posts = require_status(title_response, 200, "GET /posts by title")
    existing: list[dict[str, Any]] = []
    if isinstance(slug_posts, list):
        existing.extend(post for post in slug_posts if isinstance(post, dict))
    for post in exact_title_matches(title_posts, title):
        if post.get("id") not in {item.get("id") for item in existing}:
            existing.append(post)
    checks["duplicate_check"] = {
        "slug": slug,
        "exact_title": title,
        "matches": [post_reference(base_url, post) for post in existing],
    }
    return checks, existing


def verify_created_post(
    session: requests.Session,
    base_url: str,
    post_id: int,
    *,
    title: str,
    slug: str,
    content: str,
) -> dict[str, Any]:
    url = f"{base_url}/wp-json/wp/v2/posts/{post_id}"
    response = api_call(session, "GET", url, params={"context": "edit"})
    post = require_status(response, 200, "GET created post")
    title_data = post.get("title", {}) if isinstance(post, dict) else {}
    content_data = post.get("content", {}) if isinstance(post, dict) else {}
    rendered_title = html.unescape(str(title_data.get("rendered", "")).strip())
    raw_title = str(title_data.get("raw", "")).strip()
    checks = {
        "status": post.get("status") == "draft",
        "title": raw_title == title or rendered_title == title,
        "slug": post.get("slug") == slug,
        "category": CATEGORY_ID in (post.get("categories") or []),
        "content": content_data.get("raw") == content,
    }
    return {
        "post": post_reference(base_url, post),
        "checks": checks,
        "all_checks_passed": all(checks.values()),
        "post_status": post.get("status"),
        "post_title": raw_title or rendered_title,
        "post_slug": post.get("slug"),
        "post_categories": post.get("categories", []),
        "content_raw_length": len(content_data.get("raw", "")),
    }


def find_after_ambiguous_post(
    session: requests.Session,
    base_url: str,
    *,
    title: str,
    slug: str,
) -> list[dict[str, Any]]:
    """Verify an unclear POST outcome using GET only; never retry POST."""
    posts_url = f"{base_url}/wp-json/wp/v2/posts"
    slug_response = api_call(
        session,
        "GET",
        posts_url,
        params={"context": "edit", "status": "any", "slug": slug, "per_page": 100},
    )
    slug_posts = require_status(slug_response, 200, "GET after ambiguous POST by slug")
    title_response = api_call(
        session,
        "GET",
        posts_url,
        params={"context": "edit", "status": "any", "search": title, "per_page": 100},
    )
    title_posts = require_status(title_response, 200, "GET after ambiguous POST by title")
    matches: list[dict[str, Any]] = [post for post in (slug_posts if isinstance(slug_posts, list) else []) if isinstance(post, dict)]
    for post in exact_title_matches(title_posts, title):
        if post.get("id") not in {item.get("id") for item in matches}:
            matches.append(post)
    return matches


def write_report(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def apply_rank_math_focus_keyword_if_enabled(
    project: Path,
    post_code: str,
    post_id: int,
    *,
    expected_slug: str,
    expected_title: str,
) -> dict[str, Any]:
    """Run the reusable Rank Math step only with its separate one-time opt-in."""
    config = get_safety_config()
    if not config.production_rank_math_draft_only:
        return {
            "status": "RANK_MATH_FOCUS_KEYWORD_NOT_REQUESTED",
            "post_code": post_code,
            "post_id": post_id,
        }
    try:
        return RankMathMetadataClient(project).update_post_focus_keyword(
            post_code,
            post_id,
            expected_slug=expected_slug,
            expected_title=expected_title,
        )
    except (SafetyError, ContentPlanError, OSError) as exc:
        return {
            "status": "RANK_MATH_FOCUS_KEYWORD_NOT_VERIFIED",
            "reason": redact_secrets(exc),
            "post_code": post_code,
            "post_id": post_id,
            "request_attempts": 0,
        }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post-id", default=POST_ID)
    parser.add_argument("--draft-path", type=Path, default=DEFAULT_DRAFT)
    parser.add_argument("--report-path", type=Path, default=DEFAULT_REPORT)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    project = Path(__file__).resolve().parent
    report_lines = [
        "# WordPress Production Draft Preview Report",
        "",
        f"- Requested article: `{args.post_id}`",
        f"- Draft source: `{args.draft_path}`",
        "- Credentials: not included in this report",
        "",
        "## QA warnings preserved",
        "",
        "- `NEEDS_FOCUS_KEYWORD_VERIFICATION`",
        "- `INTENT_OVERLAP_WARNING`",
        "- `REVIEW_NEAR_DUPLICATE`",
        "- `IMAGE_NEEDS_REVIEW`",
        "- Draft preview is not `READY_FOR_PUBLISHER`; no Rank Math metadata or Media was applied.",
        "",
    ]
    post_attempts = 0
    try:
        load_project_env(project)
        if args.post_id != POST_ID:
            raise SafetyError("this Publisher Preview script is limited to POST-001")
        quality_gate = assert_agent1_quality_gate(args.draft_path)
        title, draft_body, slug = parse_draft_source(args.draft_path)
        content_plan_post = load_content_plan_post(project, args.post_id)
        report_lines.insert(4, f"- Focus Keyword from Content Plan: `{content_plan_post.focus_keyword}`")
        report_lines.insert(5, f"- Agent 1 Quality Gate: `{quality_gate['qa_status']}`")
        content = markdown_to_wordpress(draft_body)
        base_url = build_base_url()
        payload = {
            "title": title,
            "content": content,
            "slug": slug,
            "status": "draft",
            "categories": [CATEGORY_ID],
        }
        config = get_safety_config()
        config.assert_production_draft_allowed(
            target=f"{base_url}/wp-json/wp/v2/posts",
            post_id=args.post_id,
            status=payload["status"],
            fields=set(payload),
            request_count=post_attempts,
        )
        username = os.getenv("WP_USERNAME", "").strip()
        password = os.getenv("WP_APPLICATION_PASSWORD", "").strip()
        if not username or not password:
            raise PublisherPreviewError("WP_USERNAME or WP_APPLICATION_PASSWORD is missing")

        session = requests.Session()
        session.auth = (username, password)
        checks, existing = preflight(session, base_url, title=title, slug=slug)
        report_lines.extend(
            [
                "## Preflight",
                "",
                "- Result: `PASSED`",
                f"- Checks: `{json.dumps(checks, ensure_ascii=False)}`",
                "",
            ]
        )
        if existing:
            report_lines.extend(
                [
                    "## Result",
                    "",
                    "- Result: `WP_DRAFT_EXISTS`",
                    f"- Existing match: `{json.dumps([post_reference(base_url, post) for post in existing], ensure_ascii=False)}`",
                    "- No POST was sent.",
                ]
            )
            write_report(args.report_path, report_lines)
            print("WP_DRAFT_EXISTS")
            print(json.dumps([post_reference(base_url, post) for post in existing], ensure_ascii=False))
            return 0

        posts_url = f"{base_url}/wp-json/wp/v2/posts"
        post_attempts += 1
        response: requests.Response | None = None
        ambiguous_error: str | None = None
        try:
            response = api_call(session, "POST", posts_url, json_payload=payload)
        except PublisherPreviewError as exc:
            ambiguous_error = str(exc)

        if ambiguous_error is not None:
            matches = find_after_ambiguous_post(session, base_url, title=title, slug=slug)
            report_lines.extend(
                [
                    "## Result",
                    "",
                    "- Result: `WP_POST_OUTCOME_AMBIGUOUS`",
                    f"- POST attempts: `{post_attempts}`",
                    f"- Transport result: `{redact_secrets(ambiguous_error, username, password)}`",
                    f"- GET-only verification matches: `{json.dumps([post_reference(base_url, post) for post in matches], ensure_ascii=False)}`",
                    "- No POST retry was attempted.",
                ]
            )
            write_report(args.report_path, report_lines)
            print("WP_POST_OUTCOME_AMBIGUOUS")
            return 2

        if response is None or response.status_code != 201:
            status = response.status_code if response is not None else "unknown"
            report_lines.extend(
                [
                    "## Result",
                    "",
                    "- Result: `WP_POST_REJECTED`",
                    f"- HTTP status: `{status}`",
                    f"- POST attempts: `{post_attempts}`",
                    "- No POST retry was attempted.",
                ]
            )
            write_report(args.report_path, report_lines)
            print(f"WP_POST_REJECTED HTTP {status}")
            return 2

        created = response_json(response, "POST /posts")
        created_id = created.get("id") if isinstance(created, dict) else None
        if not isinstance(created_id, int):
            matches = find_after_ambiguous_post(session, base_url, title=title, slug=slug)
            report_lines.extend(
                [
                    "## Result",
                    "",
                    "- Result: `WP_POST_OUTCOME_AMBIGUOUS`",
                    f"- POST attempts: `{post_attempts}`",
                    "- HTTP 201 was received but the response did not contain a valid Post ID.",
                    f"- GET-only verification matches: `{json.dumps([post_reference(base_url, post) for post in matches], ensure_ascii=False)}`",
                    "- No POST retry was attempted.",
                ]
            )
            write_report(args.report_path, report_lines)
            print("WP_POST_OUTCOME_AMBIGUOUS")
            return 2

        verification = verify_created_post(
            session,
            base_url,
            created_id,
            title=title,
            slug=slug,
            content=content,
        )
        rank_math_result: dict[str, Any] = {
            "status": "RANK_MATH_FOCUS_KEYWORD_NOT_ATTEMPTED",
            "reason": "Post content verification did not pass",
            "post_code": args.post_id,
            "post_id": created_id,
        }
        if verification["all_checks_passed"]:
            rank_math_result = apply_rank_math_focus_keyword_if_enabled(
                project,
                args.post_id,
                created_id,
                expected_slug=slug,
                expected_title=title,
            )
        report_lines.extend(
            [
                "## Result",
                "",
                f"- Result: `{'WP_DRAFT_CREATED' if verification['all_checks_passed'] else 'WP_DRAFT_CREATED_QA_MISMATCH'}`",
                f"- POST attempts: `{post_attempts}`",
                f"- Verification: `{json.dumps(verification, ensure_ascii=False)}`",
                f"- Rank Math: `{json.dumps(rank_math_result, ensure_ascii=False)}`",
                "- No publish, schedule, update, delete, media, or WooCommerce request was made.",
            ]
        )
        write_report(args.report_path, report_lines)
        print("WP_DRAFT_CREATED" if verification["all_checks_passed"] else "WP_DRAFT_CREATED_QA_MISMATCH")
        print(json.dumps(verification["post"], ensure_ascii=False))
        return 0 if verification["all_checks_passed"] else 2
    except (SafetyError, PublisherPreviewError, QualityGateError, OSError) as exc:
        report_lines.extend(
            [
                "## Result",
                "",
                "- Result: `WP_DRAFT_BLOCKED`",
                f"- Reason: `{redact_secrets(exc)}`",
                f"- POST attempts: `{post_attempts}`",
                "- No Production POST was sent.",
            ]
        )
        write_report(args.report_path, report_lines)
        print(f"WP_DRAFT_BLOCKED: {redact_secrets(exc)}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
