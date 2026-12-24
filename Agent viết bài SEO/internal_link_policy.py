"""Agent 1 internal-link policy and deterministic repair helpers."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from urllib.parse import urlparse


SITE_HOST = "fuwa.com.vn"
HREF_RE = re.compile(r"(?P<prefix>href\s*=\s*[\"'])(?P<url>[^\"']+)(?P<suffix>[\"'])", re.IGNORECASE)
ANCHOR_RE = re.compile(
    r"<a\b(?P<attrs>[^>]*?\bhref\s*=\s*[\"'](?P<url>[^\"']+)[\"'][^>]*)>(?P<label>.*?)</a>",
    re.IGNORECASE | re.DOTALL,
)
MANAGED_MORE_RE = re.compile(
    r"<p\b[^>]*>\s*<strong>\s*Xem thêm:\s*</strong>.*?</p>",
    re.IGNORECASE | re.DOTALL,
)


# The mapping is an editorial relationship map, not a list of URLs. URLs and
# titles are always read from the verified WordPress Posts at runtime.
RELATED_POST_CODES: dict[str, tuple[str, ...]] = {
    "POST-001": (),
    "POST-002": ("POST-003", "POST-005", "POST-006"),
    "POST-003": ("POST-002", "POST-005", "POST-006"),
    "POST-004": ("POST-005", "POST-006", "POST-007"),
    "POST-005": ("POST-004", "POST-006", "POST-007"),
    "POST-006": ("POST-004", "POST-005", "POST-008"),
    "POST-007": ("POST-004", "POST-005", "POST-008"),
    "POST-008": ("POST-004", "POST-005", "POST-007"),
    "POST-009": (),
    "POST-010": ("POST-011",),
    "POST-011": ("POST-010",),
}


@dataclass(frozen=True)
class LinkIssue:
    code: str
    url: str
    issue: str


def _is_site_internal(url: str) -> bool:
    parsed = urlparse(url)
    if url.startswith("/") and not url.startswith("//"):
        return True
    return parsed.scheme in {"http", "https"} and parsed.netloc.lower() == SITE_HOST


def _path_slug(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path.strip("/")
    return path.split("/")[-1] if path else ""


def extract_internal_urls(content: str) -> list[str]:
    return [
        match.group("url")
        for match in ANCHOR_RE.finditer(content)
        if _is_site_internal(match.group("url")) and not match.group("url").startswith("#")
    ]


def audit_internal_links(
    content: str,
    *,
    source_code: str,
    code_to_category: dict[str, int],
    slug_to_code: dict[str, str],
) -> list[LinkIssue]:
    issues: list[LinkIssue] = []
    urls = extract_internal_urls(content)
    counts: dict[str, int] = {}
    for url in urls:
        canonical = url.rstrip("/")
        counts[canonical] = counts.get(canonical, 0) + 1
        target_code = slug_to_code.get(_path_slug(url))
        if target_code is None:
            issues.append(LinkIssue(source_code, url, "INTERNAL_LINK_NOT_AGENT1_POST"))
            continue
        if target_code == source_code:
            issues.append(LinkIssue(source_code, url, "INTERNAL_LINK_SELF"))
        elif code_to_category.get(target_code) != code_to_category.get(source_code):
            issues.append(LinkIssue(source_code, url, "INTERNAL_LINK_WRONG_CATEGORY"))
        elif target_code not in RELATED_POST_CODES.get(source_code, ()):
            issues.append(LinkIssue(source_code, url, "INTERNAL_LINK_NOT_RELATED"))
    for url, count in counts.items():
        if count > 1:
            issues.append(LinkIssue(source_code, url, "INTERNAL_LINK_DUPLICATED_IN_ARTICLE"))
    return issues


def remove_site_internal_anchors(content: str) -> str:
    """Remove same-site navigation links but preserve their visible label."""
    def replace(match: re.Match[str]) -> str:
        url = match.group("url")
        if _is_site_internal(url) and not url.startswith("#"):
            return html.unescape(match.group("label"))
        return match.group(0)

    return ANCHOR_RE.sub(replace, content)


def insert_related_post_links(
    content: str,
    *,
    source_code: str,
    code_to_post: dict[str, dict[str, object]],
) -> str:
    related = RELATED_POST_CODES.get(source_code, ())
    if not related:
        return remove_site_internal_anchors(content)
    missing = [code for code in related if code not in code_to_post]
    if missing:
        raise ValueError(f"related Agent 1 Post mapping is incomplete for {source_code}: {missing}")
    # Remove the policy-owned link rows as a unit so a second audit/repair is
    # byte-stable instead of accumulating or reformatting Xem thêm blocks.
    cleaned = remove_site_internal_anchors(MANAGED_MORE_RE.sub("", content))
    cleaned = re.sub(r"\n{2,}", "\n\n", cleaned)
    cleaned = re.sub(r"\n+(?=<h2\b[^>]*>\s*Kết luận\s*</h2>)", "", cleaned, flags=re.IGNORECASE)
    blocks = []
    for code in related:
        post = code_to_post[code]
        slug = str(post["slug"]).strip("/")
        title = html.escape(str(post["title"]), quote=False)
        blocks.append(
            f'<p><strong>Xem thêm:</strong> <a href="https://{SITE_HOST}/{slug}/">{title}</a></p>'
        )
    link_block = "\n".join(blocks) + "\n"
    conclusion = re.search(r"(?=<h2\b[^>]*>\s*Kết luận\s*</h2>)", cleaned, re.IGNORECASE)
    if not conclusion:
        raise ValueError(f"conclusion heading not found for {source_code}")
    return cleaned[: conclusion.start()] + link_block + cleaned[conclusion.start() :]
