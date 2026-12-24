"""Agent-written content drafts for live Agent 2 optimization.

The Python pipeline does not write prose. In LIVE mode the only content it may
add to a post is a section written by the agent of the run (Claude/Codex)
following the Agent 1 writer rules, stored in a draft artifact:

```json
{
  "schema_version": 2,
  "provenance": "AGENT_WRITTEN",
  "writer_rules": "FUWA3E_SEO_WRITER_SKILL.md",
  "source_workbook_sha256": "<sha256 of the Sheet1 workbook>",
  "targets": {
    "<Sheet1 URL>": {
      "queries": [
        {"query": "<Sheet1 query chính>", "role": "primary"},
        {"query": "<Sheet1 query phụ>", "role": "secondary"}
      ],
      "seo_title": "<tùy chọn: Title tự nhiên chứa từ khóa chính>",
      "meta_description": "<tùy chọn: Meta chứa từ khóa chính>",
      "remove_template_sections": true,
      "sections": [
        {"heading": "<H2 text>", "html": "<h2>…</h2><p>…</p>", "sources": ["https://…"]}
      ]
    }
  }
}
```

``schema_version`` 1 (single ``"query"``) is still read. Since 2026-12-14
every Sheet1 query of the URL other than the primary must appear in the text
of at least one draft section (``query_coverage_issues``), and a v2 query list
must equal the Sheet1 query set of the URL.

Everything here is validation; a draft that fails is rejected as a whole for
that URL (fail closed), never partially applied.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from html import escape, unescape
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

DRAFT_PROVENANCE = "AGENT_WRITTEN"

# Sentences of the retired generic template (content._proposal_html). Their
# presence means template prose, not an answer for the reader.
TEMPLATE_MARKERS = (
    "nội dung này bổ sung góc nhìn cho truy vấn",
    "hãy trình bày các bước theo thứ tự dễ kiểm tra",
    "để trả lời truy vấn",
    "phần so sánh nên đặt cùng một tiêu chí",
    "khi tìm hiểu",
    "thông tin về thành phần, cách dùng và giới hạn sử dụng cần được đối chiếu",
    "nếu thông tin phụ thuộc vào sản phẩm hoặc thiết bị cụ thể, cần dẫn người đọc",
    "không nên biến thông tin của một sản phẩm thành kết luận cho toàn bộ nhóm",
)
_STRICT_TEMPLATE_MARKERS = tuple(marker for marker in TEMPLATE_MARKERS if marker != "khi tìm hiểu")

ALLOWED_TAGS = {"h2", "h3", "h4", "p", "ul", "ol", "li", "strong", "em", "b", "i", "a", "table", "thead", "tbody", "tr", "th", "td", "br"}
MAX_PARAGRAPH_WORDS = 110
MAX_SECTIONS_PER_URL = 6
WRONG_BRAND_CASING = re.compile(r"\b(?!FUWA3E\b)[Ff][Uu][Ww][Aa]3[Ee]\b")
MODE_STANDARDIZE = "STANDARDIZE"
MODE_FULL_REWRITE = "FULL_REWRITE"
CONCLUSION_SECTION = re.compile(
    r"<h2\b[^>]*>\s*(?:<[^>]+>\s*)*(?:kết\s+luận|tổng\s+kết|lời\s+kết|tóm\s+lại)\b.*?(?=<h2\b|<section data-seo-agent-section=\"internal-links\"|</article>|\Z)",
    re.IGNORECASE | re.DOTALL,
)


class ContentDraftError(ValueError):
    """Draft artifact or a draft section is not acceptable."""


@dataclass(slots=True)
class DraftSection:
    heading: str
    html: str
    sources: list[str]


@dataclass(slots=True)
class UrlDraft:
    url: str
    query: str
    sections: list[DraftSection]
    remove_template_sections: bool = True
    issues: list[str] = field(default_factory=list)
    queries: list[str] = field(default_factory=list)
    primary_query: str = ""
    seo_title: str = ""
    meta_description: str = ""
    text_replacements: list["TextReplacement"] = field(default_factory=list)
    # DECISIONS 68: STANDARDIZE (sections + conclusion) or FULL_REWRITE.
    mode: str = MODE_STANDARDIZE
    article_html: str = ""
    conclusion_html: str = ""
    sources: list[str] = field(default_factory=list)


@dataclass(slots=True)
class TextReplacement:
    """Plain-text fix of one phrase already in the post (DECISIONS 67).

    Only text: neither side may contain HTML/markup, and ``find`` must occur
    exactly once in the current post content, otherwise the draft is invalid
    for that URL (fail closed). The audit still scans the whole candidate.
    """

    find: str
    replace: str
    reason: str


MAX_TEXT_REPLACEMENTS = 5
MAX_REPLACEMENT_CHARS = 300


def _replacement_issues(item: TextReplacement) -> list[str]:
    issues: list[str] = []
    for label, value in (("find", item.find), ("replace", item.replace)):
        if re.search(r"[<>\[\]]", value) or "&" in value:
            issues.append(f"text_replacements.{label} không được chứa HTML/shortcode/entity")
        if len(value) > MAX_REPLACEMENT_CHARS:
            issues.append(f"text_replacements.{label} dài quá {MAX_REPLACEMENT_CHARS} ký tự")
    if len(item.find.strip()) < 8:
        issues.append("text_replacements.find quá ngắn (< 8 ký tự)")
    if item.find == item.replace:
        issues.append("text_replacements.replace trùng find")
    if not item.reason.strip():
        issues.append("text_replacements thiếu reason")
    if WRONG_BRAND_CASING.search(item.replace):
        issues.append("text_replacements.replace: tên thương hiệu phải viết FUWA3E")
    return issues


def apply_text_replacements(html: str, replacements: list[TextReplacement]) -> tuple[str, list[str]]:
    """Apply each replacement once; return (html, issues). Any issue = reject all."""
    issues: list[str] = []
    updated = html
    for item in replacements:
        count = updated.count(item.find)
        if count != 1:
            issues.append(f"text_replacements.find phải xuất hiện đúng 1 lần trong bài (thấy {count}): {item.find[:60]}")
            continue
        updated = updated.replace(item.find, item.replace, 1)
    return (html, issues) if issues else (updated, [])


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", str(value or "")))).strip()


def has_template_prose(html: str, *, strict: bool = True) -> bool:
    text = _norm(html).casefold()
    markers = _STRICT_TEMPLATE_MARKERS if strict else TEMPLATE_MARKERS
    return any(marker in text for marker in markers)


def _public_https(url: str) -> bool:
    parsed = urlparse(str(url or ""))
    host = parsed.hostname or ""
    if parsed.scheme != "https" or not host or "." not in host:
        return False
    return not (host == "localhost" or host.endswith(".local") or re.fullmatch(r"[\d.]+", host))


def validate_section(section: DraftSection, *, own_brand: str = "") -> list[str]:
    """Return reasons the section breaks the Agent 1 / Agent 2 content rules."""
    from .research import _foreign_brand_tokens

    issues: list[str] = []
    html = section.html or ""
    heading = _norm(section.heading)
    if not heading:
        issues.append("thiếu heading")
    match = re.match(r"\s*<h2\b[^>]*>(.*?)</h2\s*>", html, flags=re.IGNORECASE | re.DOTALL)
    if not match or _norm(match.group(1)) != heading:
        issues.append("html phải bắt đầu bằng <h2> trùng heading")
    tags = {tag.lower() for tag in re.findall(r"</?\s*([a-zA-Z0-9]+)", html)}
    if tags - ALLOWED_TAGS:
        issues.append(f"thẻ HTML không cho phép: {sorted(tags - ALLOWED_TAGS)}")
    if re.search(r"\son\w+\s*=|javascript:|<\s*script|<\s*iframe|style\s*=", html, flags=re.IGNORECASE):
        issues.append("có script/event/style inline")
    if _foreign_brand_tokens(heading, own_brand):
        issues.append(f"heading chứa thương hiệu khác: {_foreign_brand_tokens(heading, own_brand)}")
    if re.match(r"^\s*\d", heading):
        issues.append("heading bắt đầu bằng số thứ tự")
    if has_template_prose(html):
        issues.append("dùng đoạn văn mẫu")
    if WRONG_BRAND_CASING.search(_norm(html)):
        issues.append("tên thương hiệu phải viết FUWA3E")
    paragraphs = [_norm(item) for item in re.findall(r"<p\b[^>]*>(.*?)</p\s*>", html, flags=re.IGNORECASE | re.DOTALL)]
    if not paragraphs:
        issues.append("không có đoạn văn")
    for paragraph in paragraphs:
        if len(paragraph.split()) > MAX_PARAGRAPH_WORDS:
            issues.append(f"đoạn văn dài {len(paragraph.split())} từ (> {MAX_PARAGRAPH_WORDS})")
    if len(set(paragraphs)) != len(paragraphs):
        issues.append("lặp đoạn văn trong section")
    if not section.sources:
        issues.append("thiếu nguồn")
    for source in section.sources:
        if not _public_https(source):
            issues.append(f"nguồn không phải HTTPS public: {source}")
    for href in re.findall(r"<a\b[^>]*href=[\"']([^\"']+)", html, flags=re.IGNORECASE):
        if not _public_https(href):
            issues.append(f"link không phải HTTPS public: {href}")
    from .agent1_framework import external_link_hosts

    if external_link_hosts(html):
        issues.append(f"không được link ra website khác (DECISIONS 70): {sorted(set(external_link_hosts(html)))}")
    return issues


def validate_conclusion(html: str) -> list[str]:
    """Agent 1 conclusion: <h2>Kết luận…</h2><p>70–110 từ, no link/CTA</p>."""
    from .agent1_framework import CONCLUSION_MAX_WORDS, CONCLUSION_MIN_WORDS, CTA_MARKERS

    issues: list[str] = []
    match = re.fullmatch(r"\s*<h2\b[^>]*>(.*?)</h2\s*>\s*<p>(.*?)</p>\s*", html or "", flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return ["conclusion_html phải đúng dạng <h2>Kết luận</h2><p>…</p> (một đoạn)"]
    if not re.match(r"\s*kết\s+luận\b", _norm(match.group(1)), flags=re.IGNORECASE):
        issues.append("conclusion_html: heading phải bắt đầu bằng 'Kết luận'")
    body = match.group(2)
    if re.search(r"<(?!/?(strong|em|b|i)\b)[^>]+>", body, flags=re.IGNORECASE):
        issues.append("conclusion_html: đoạn kết luận chỉ được có strong/em")
    words = len(_norm(body).split())
    if not CONCLUSION_MIN_WORDS <= words <= CONCLUSION_MAX_WORDS:
        issues.append(f"conclusion_html: {words} từ (cần {CONCLUSION_MIN_WORDS}–{CONCLUSION_MAX_WORDS})")
    if CTA_MARKERS.search(_norm(body)):
        issues.append("conclusion_html: không được chứa CTA")
    if WRONG_BRAND_CASING.search(_norm(body)):
        issues.append("conclusion_html: tên thương hiệu phải viết FUWA3E")
    return issues


def validate_article(html: str, *, own_brand: str = "") -> list[str]:
    """FULL_REWRITE body checks that do not need the original post.

    Protected fragments of the original (``[caption]``/``<img>``) are checked
    in ``apply_draft``; here media markup is removed before the tag allowlist.
    """
    from .research import _foreign_brand_tokens

    issues: list[str] = []
    text_only = re.sub(r"\[caption\b[^\]]*\].*?\[/caption\]", " ", html or "", flags=re.IGNORECASE | re.DOTALL)
    text_only = re.sub(r"<img\b[^>]*>", " ", text_only, flags=re.IGNORECASE)
    tags = {tag.lower() for tag in re.findall(r"</?\s*([a-zA-Z0-9]+)", text_only)}
    if tags - ALLOWED_TAGS:
        issues.append(f"article_html: thẻ HTML không cho phép: {sorted(tags - ALLOWED_TAGS)}")
    if re.search(r"\son\w+\s*=|javascript:|<\s*script|<\s*iframe|style\s*=", text_only, flags=re.IGNORECASE):
        issues.append("article_html: có script/event/style inline")
    if has_template_prose(text_only):
        issues.append("article_html: dùng đoạn văn mẫu")
    for heading in re.findall(r"<h[2-4]\b[^>]*>(.*?)</h[2-4]\s*>", text_only, flags=re.IGNORECASE | re.DOTALL):
        if _foreign_brand_tokens(_norm(heading), own_brand):
            issues.append(f"article_html: heading chứa thương hiệu khác: {_norm(heading)}")
    for href in re.findall(r"<a\b[^>]*href=[\"']([^\"']+)", text_only, flags=re.IGNORECASE):
        if not (href.startswith("#") or _public_https(href)):
            issues.append(f"article_html: link không phải HTTPS public hoặc #anchor: {href}")
    from .agent1_framework import external_link_hosts

    external = external_link_hosts(text_only)
    if external:
        issues.append(f"article_html: không được link ra website khác (DECISIONS 70): {sorted(set(external))}")
    paragraphs = [_norm(item) for item in re.findall(r"<p\b[^>]*>(.*?)</p\s*>", text_only, flags=re.IGNORECASE | re.DOTALL)]
    long_paragraphs = [p for p in paragraphs if len(p.split()) > MAX_PARAGRAPH_WORDS]
    if long_paragraphs:
        issues.append(f"article_html: {len(long_paragraphs)} đoạn > {MAX_PARAGRAPH_WORDS} từ")
    repeated = {p for p in paragraphs if len(p) >= 40 and paragraphs.count(p) > 1}
    if repeated:
        issues.append(f"article_html: lặp đoạn văn: {sorted(repeated)[0][:60]}")
    return issues


def load_content_drafts(path: str | Path, *, expected_source_sha256: str | None = None, own_brand: str = "") -> dict[str, UrlDraft]:
    """Load and validate a draft artifact. Raises on artifact-level errors.

    Per-URL section problems are recorded in ``UrlDraft.issues``; the caller
    must refuse to apply a draft with issues.
    """
    draft_path = Path(path)
    if not draft_path.is_file():
        raise ContentDraftError(f"Không tìm thấy content draft artifact: {draft_path}")
    try:
        payload = json.loads(draft_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContentDraftError(f"Content draft artifact không đọc được: {draft_path}") from exc
    if not isinstance(payload, dict) or payload.get("schema_version") not in (1, 2):
        raise ContentDraftError("Content draft sai schema_version")
    if payload.get("provenance") != DRAFT_PROVENANCE:
        raise ContentDraftError(f"Content draft phải có provenance={DRAFT_PROVENANCE}")
    if expected_source_sha256 and payload.get("source_workbook_sha256") != expected_source_sha256:
        raise ContentDraftError("Content draft không khớp hash workbook Sheet1")
    targets = payload.get("targets")
    if not isinstance(targets, dict) or not targets:
        raise ContentDraftError("Content draft thiếu targets")
    drafts: dict[str, UrlDraft] = {}
    for raw_url, target in targets.items():
        if not isinstance(target, dict):
            raise ContentDraftError(f"Content draft target không hợp lệ: {raw_url}")
        sections = []
        for item in target.get("sections") or []:
            if not isinstance(item, dict):
                raise ContentDraftError(f"Section không hợp lệ: {raw_url}")
            sections.append(DraftSection(
                heading=str(item.get("heading") or ""),
                html=str(item.get("html") or ""),
                sources=[str(source) for source in item.get("sources") or []],
            ))
        url = str(raw_url).rstrip("/")
        queries: list[str] = []
        primary_query = ""
        raw_queries = target.get("queries")
        if raw_queries is not None:
            if not isinstance(raw_queries, list):
                raise ContentDraftError(f"queries phải là danh sách: {raw_url}")
            for entry in raw_queries:
                if isinstance(entry, dict):
                    value = str(entry.get("query") or "").strip()
                    if str(entry.get("role") or "").strip().lower() == "primary" and value:
                        primary_query = primary_query or value
                else:
                    value = str(entry or "").strip()
                if value:
                    queries.append(value)
        legacy_query = str(target.get("query") or "").strip()
        if not queries and legacy_query:
            queries = [legacy_query]
        draft = UrlDraft(url=url, query=primary_query or legacy_query or (queries[0] if queries else ""),
                         sections=sections,
                         remove_template_sections=bool(target.get("remove_template_sections", True)),
                         queries=queries, primary_query=primary_query or legacy_query,
                         seo_title=re.sub(r"\s+", " ", str(target.get("seo_title") or "")).strip(),
                         meta_description=re.sub(r"\s+", " ", str(target.get("meta_description") or "")).strip())
        for label, value in (("seo_title", draft.seo_title), ("meta_description", draft.meta_description)):
            if value and WRONG_BRAND_CASING.search(value):
                draft.issues.append(f"{label}: tên thương hiệu phải viết FUWA3E")
            if value and re.search(r"<[^>]+>", value):
                draft.issues.append(f"{label}: không được chứa HTML")
        raw_replacements = target.get("text_replacements")
        if raw_replacements is not None:
            if not isinstance(raw_replacements, list):
                draft.issues.append("text_replacements phải là danh sách")
            else:
                if len(raw_replacements) > MAX_TEXT_REPLACEMENTS:
                    draft.issues.append(f"quá {MAX_TEXT_REPLACEMENTS} text_replacements")
                for entry in raw_replacements:
                    if not isinstance(entry, dict):
                        draft.issues.append("text_replacements phần tử không hợp lệ")
                        continue
                    item = TextReplacement(find=str(entry.get("find") or ""), replace=str(entry.get("replace") or ""),
                                           reason=str(entry.get("reason") or ""))
                    draft.issues.extend(_replacement_issues(item))
                    draft.text_replacements.append(item)
        from .research import _own_brand_from_url

        brand = own_brand or _own_brand_from_url(url)
        draft.mode = str(target.get("mode") or MODE_STANDARDIZE).strip().upper()
        draft.article_html = str(target.get("article_html") or "")
        draft.conclusion_html = str(target.get("conclusion_html") or "")
        draft.sources = [str(source) for source in target.get("sources") or []]
        if draft.mode not in {MODE_STANDARDIZE, MODE_FULL_REWRITE}:
            draft.issues.append(f"mode không hợp lệ: {draft.mode}")
        for source in draft.sources:
            if not _public_https(source):
                draft.issues.append(f"nguồn không phải HTTPS public: {source}")
        if draft.mode == MODE_FULL_REWRITE:
            if not draft.article_html.strip():
                draft.issues.append("FULL_REWRITE thiếu article_html")
            if sections or draft.conclusion_html:
                draft.issues.append("FULL_REWRITE chỉ dùng article_html (không kèm sections/conclusion_html)")
            if not draft.sources:
                draft.issues.append("FULL_REWRITE thiếu sources")
            draft.issues.extend(validate_article(draft.article_html, own_brand=brand))
        else:
            if draft.article_html:
                draft.issues.append("article_html chỉ dùng với mode=FULL_REWRITE")
            if not sections and not draft.conclusion_html:
                draft.issues.append("không có section")
            if draft.conclusion_html:
                draft.issues.extend(validate_conclusion(draft.conclusion_html))
        if len(sections) > MAX_SECTIONS_PER_URL:
            draft.issues.append(f"quá {MAX_SECTIONS_PER_URL} section")
        for section in sections:
            draft.issues.extend(f"{section.heading or '(trống)'}: {issue}" for issue in validate_section(section, own_brand=brand))
        drafts[url] = draft
    return drafts


def _phrase_key(value: str) -> str:
    return re.sub(r"\s+", " ", _norm(value)).strip().casefold()


def query_coverage_issues(draft: UrlDraft, sheet1_queries: list[str], primary: str) -> list[str]:
    """Rule 2026-12-14: every Sheet1 query of the URL is optimised.

    A v2 query list must equal the Sheet1 query set. Each Sheet1 query other
    than ``primary`` must appear (exact phrase, case-insensitive) in the
    heading or text of at least one draft section, i.e. it has its own section
    or a direct answer. The primary is carried by Title/Meta and the article.
    """
    issues: list[str] = []
    expected = {_phrase_key(query) for query in sheet1_queries if _phrase_key(query)}
    if draft.queries:
        declared = {_phrase_key(query) for query in draft.queries if _phrase_key(query)}
        if declared != expected:
            missing = sorted(expected - declared)
            extra = sorted(declared - expected)
            issues.append(
                "queries không khớp Sheet1"
                + (f"; thiếu: {missing}" if missing else "")
                + (f"; thừa: {extra}" if extra else "")
            )
    section_texts = [_phrase_key(section.heading + " " + section.html) for section in draft.sections]
    if draft.article_html:
        section_texts.append(_phrase_key(draft.article_html))
    primary_key = _phrase_key(primary)
    for query in sheet1_queries:
        key = _phrase_key(query)
        if not key or key == primary_key:
            continue
        if not any(key in text for text in section_texts):
            issues.append(f"query phụ '{query}' chưa có section hoặc ý trả lời trực tiếp trong draft")
    return issues


_AGENT_SECTION = re.compile(r"<section data-seo-agent-action=[^>]*>.*?</section\s*>\n?", re.IGNORECASE | re.DOTALL)


def strip_template_sections(html: str) -> tuple[str, list[str]]:
    """Remove agent sections that carry template prose; return removed headings."""
    removed: list[str] = []

    def _drop(match: re.Match[str]) -> str:
        block = match.group(0)
        if has_template_prose(block, strict=False):
            heading = re.search(r"<h2\b[^>]*>(.*?)</h2", block, flags=re.IGNORECASE | re.DOTALL)
            removed.append(_norm(heading.group(1)) if heading else "(không heading)")
            return ""
        return block

    return _AGENT_SECTION.sub(_drop, html), removed


def section_block(section: DraftSection) -> str:
    sources = escape(",".join(section.sources), quote=True)
    digest = hashlib.sha256(section.html.encode("utf-8")).hexdigest()[:12]
    return (
        f'<section data-seo-agent-action="ADD" data-seo-agent-source="agent-draft" '
        f'data-seo-agent-draft="{digest}" data-seo-agent-evidence="{sources}">\n{section.html.strip()}\n</section>'
    )


_CLOSING_HEADING = re.compile(r"(câu hỏi thường gặp|\bfaq\b|kết luận|tổng kết|lời kết|bài viết liên quan)", re.IGNORECASE)


def insert_before_closing(html: str, block: str) -> str:
    """Insert ``block`` before FAQ / conclusion / related-links, else at article end.

    New body sections belong in the body: never after the conclusion or the
    related-posts list.
    """
    from .content import _insert_before_article_end

    positions = []
    links = re.search(r'<section data-seo-agent-section="internal-links"', html)
    if links:
        positions.append(links.start())
    for match in re.finditer(r"<h2\b[^>]*>(.*?)</h2\s*>", html, flags=re.IGNORECASE | re.DOTALL):
        if _CLOSING_HEADING.search(_norm(match.group(1))):
            positions.append(match.start())
            break
    if not positions:
        return _insert_before_article_end(html, block)
    at = min(positions)
    return html[:at] + block + "\n" + html[at:]


def apply_draft(original_html: str, draft: UrlDraft) -> tuple[str, list[DraftSection], list[str], list[str]]:
    """Return (candidate_html, added_sections, removed_template_headings, skipped)."""
    from .content import _existing_headings, _normalize_heading, paragraph_texts

    if draft.issues:
        raise ContentDraftError("Content draft chưa đạt: " + "; ".join(draft.issues))
    if draft.mode == MODE_FULL_REWRITE:
        return _apply_full_rewrite(original_html, draft), [], [], []
    html = original_html
    if draft.text_replacements:
        html, replacement_issues = apply_text_replacements(html, draft.text_replacements)
        if replacement_issues:
            raise ContentDraftError("BLOCKED_CONTENT_DRAFT_INVALID: " + "; ".join(replacement_issues))
    removed: list[str] = []
    if draft.remove_template_sections:
        html, removed = strip_template_sections(html)
    headings = _existing_headings(html)
    added: list[DraftSection] = []
    skipped: list[str] = []
    for section in draft.sections:
        if _normalize_heading(escape(section.heading, quote=False)) in headings:
            skipped.append(f"{section.heading}: heading đã có trong bài")
            continue
        if paragraph_texts(section.html) & paragraph_texts(html):
            skipped.append(f"{section.heading}: đoạn văn trùng đoạn đã có")
            continue
        html = insert_before_closing(html, section_block(section))
        headings.add(_normalize_heading(escape(section.heading, quote=False)))
        added.append(section)
    if draft.conclusion_html:
        html = replace_conclusion(html, draft.conclusion_html)
    return html, added, removed, skipped


_CAPTION_BLOCK = re.compile(r"\[caption\b[^\]]*\].*?\[/caption\]", re.IGNORECASE | re.DOTALL)


def _protected_blocks(fragment: str) -> list[str]:
    """Whole protected units inside ``fragment`` (caption blocks kept intact)."""
    from .content import protected_fragments

    blocks = _CAPTION_BLOCK.findall(fragment)
    rest = _CAPTION_BLOCK.sub(" ", fragment)
    blocks.extend(item for item in protected_fragments(rest))
    return blocks


def replace_conclusion(html: str, conclusion_html: str) -> str:
    """Drop every old closing section (Kết luận/Tổng kết/Lời kết/Tóm lại) and
    append the new Agent 1 conclusion as the absolute last section.

    Protected media/CTA/shortcodes inside the removed section are moved into
    the body, just before the new conclusion (never after it).
    """
    from .content import _insert_before_article_end

    kept: list[str] = []

    def _drop(match: re.Match[str]) -> str:
        kept.extend(_protected_blocks(match.group(0)))
        return ""

    body = CONCLUSION_SECTION.sub(_drop, html)
    addition = "\n".join([*kept, conclusion_html.strip()])
    return _insert_before_article_end(body.rstrip(), "\n" + addition)


def _apply_full_rewrite(original_html: str, draft: UrlDraft) -> str:
    """Use the agent's whole article; every protected original unit must stay."""
    article = draft.article_html.strip()
    missing = []
    for block in dict.fromkeys(_protected_blocks(original_html)):
        if article.count(block) < original_html.count(block):
            missing.append(block[:80])
    if missing:
        raise ContentDraftError(
            "BLOCKED_CONTENT_DRAFT_INVALID: FULL_REWRITE làm mất ảnh/CTA/shortcode gốc (phải giữ nguyên văn): " + "; ".join(missing[:5])
        )
    return article + "\n"
