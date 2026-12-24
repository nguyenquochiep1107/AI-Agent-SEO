"""Validate the Agent 1 handoff identity before any metadata write."""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from content_plan import ContentPlanError, load_content_plan_post


class PublisherIdentityError(RuntimeError):
    """Raised when a handoff cannot be bound to exactly one WordPress Post."""


@dataclass(frozen=True)
class PublisherIdentity:
    post_code: str
    post_id: int | None
    focus_keyword: str
    title: str
    slug: str
    status: str
    source: str


def _extract_draft_title_slug(draft_path: Path, post_code: str) -> tuple[str, str]:
    text = draft_path.read_text(encoding="utf-8")
    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if not first_line.startswith(f"# {post_code} "):
        raise PublisherIdentityError(f"draft header is not bound to {post_code}")
    slug_match = re.search(r"^- Slug đề xuất:\s*`([^`]+)`", text, re.MULTILINE)
    if not slug_match:
        raise PublisherIdentityError("draft is missing Slug đề xuất")
    marker = "## Bản thảo nội dung"
    if marker not in text:
        raise PublisherIdentityError("draft is missing Bản thảo nội dung")
    article = text.split(marker, 1)[1]
    title_match = re.search(r"^#\s+(.+?)\s*$", article, re.MULTILINE)
    if not title_match:
        raise PublisherIdentityError("draft is missing the article H1")
    return title_match.group(1).strip(), slug_match.group(1).strip()


def identity_from_draft(project_path: str | Path, post_code: str, draft_path: str | Path) -> PublisherIdentity:
    project = Path(project_path)
    draft = Path(draft_path)
    if not draft.is_absolute():
        draft = project / draft
    title, slug = _extract_draft_title_slug(draft, post_code)
    try:
        plan = load_content_plan_post(project, post_code)
    except ContentPlanError as exc:
        raise PublisherIdentityError(str(exc)) from exc
    return PublisherIdentity(
        post_code=post_code,
        post_id=None,
        focus_keyword=plan.focus_keyword,
        title=title,
        slug=slug,
        status="draft",
        source=str(draft),
    )


def _report_verification(report_path: Path) -> dict[str, Any]:
    text = report_path.read_text(encoding="utf-8")
    match = re.search(r"^- Verification:\s*`(.+)`\s*$", text, re.MULTILINE)
    if not match:
        raise PublisherIdentityError("Publisher report is missing the verification object")
    try:
        value = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        raise PublisherIdentityError("Publisher report verification is not valid JSON") from exc
    if not isinstance(value, dict):
        raise PublisherIdentityError("Publisher report verification must be an object")
    return value


def identity_from_verified_report(
    project_path: str | Path,
    post_code: str,
    draft_path: str | Path,
    report_path: str | Path,
    *,
    expected_post_id: int,
) -> PublisherIdentity:
    """Load an existing Draft handoff and require a prior full verification."""
    identity = identity_from_draft(project_path, post_code, draft_path)
    report = Path(report_path)
    if not report.is_absolute():
        report = Path(project_path) / report
    data = _report_verification(report)
    post = data.get("post") if isinstance(data.get("post"), dict) else {}
    checks = data.get("checks") if isinstance(data.get("checks"), dict) else {}
    if data.get("all_checks_passed") is not True or not all(checks.values()):
        raise PublisherIdentityError("Publisher report does not contain a fully verified Draft")
    if post.get("id") != int(expected_post_id):
        raise PublisherIdentityError("Publisher handoff Post ID does not match requested Post ID")
    if post.get("status") != "draft":
        raise PublisherIdentityError("Publisher handoff is not a Draft")
    if post.get("slug") != identity.slug:
        raise PublisherIdentityError("Publisher handoff slug does not match the approved draft")
    report_title = str(data.get("post_title", "")).strip()
    if report_title and report_title != identity.title:
        raise PublisherIdentityError("Publisher handoff title does not match the approved draft")
    return PublisherIdentity(
        post_code=identity.post_code,
        post_id=int(expected_post_id),
        focus_keyword=identity.focus_keyword,
        title=identity.title,
        slug=identity.slug,
        status="draft",
        source=str(report),
    )


def verify_wordpress_identity(identity: PublisherIdentity, post: dict[str, Any]) -> dict[str, Any]:
    """Require WordPress response identity to match the Publisher handoff."""
    title_data = post.get("title") if isinstance(post.get("title"), dict) else {}
    raw_title = str(title_data.get("raw", "")).strip()
    rendered_title = html.unescape(str(title_data.get("rendered", "")).strip())
    checks = {
        "post_id": post.get("id") == identity.post_id if identity.post_id is not None else True,
        "post_type": post.get("type") == "post",
        "status": post.get("status") == identity.status,
        "slug": post.get("slug") == identity.slug,
        "title": raw_title == identity.title or rendered_title == identity.title,
    }
    if not all(checks.values()):
        raise PublisherIdentityError(f"WordPress Post identity mismatch: {checks}")
    return checks
