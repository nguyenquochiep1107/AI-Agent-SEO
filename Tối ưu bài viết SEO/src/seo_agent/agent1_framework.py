"""Agent 1 article framework check for Agent 2 candidates (DECISIONS 68).

Owner decision 2026-12-16: an optimized post must end up matching the Agent 1
writer framework (``FUWA3E_SEO_WRITER_SKILL.md``) as a whole, not only the
sections added in the run. This module inspects the final candidate
``post_content`` and returns typed issues. ``BLOCK`` issues stop the CMS write.

Checks (Agent 1 rule in brackets):

* ``NO_H1_IN_CONTENT`` – WordPress title is the H1 [Bước D].
* ``SAPO_MISSING`` – an intro paragraph before the table of contents / first H2.
* ``TOC_MISSING`` / ``TOC_ANCHOR_BROKEN`` – a "Mục lục" list of ``#anchor``
  links before the first H2; every anchor resolves to a heading ``id`` and
  every body H2 is listed [Bước D: mục lục có anchor đúng]. The site has no
  TOC plugin (checked 2026-12-16), so the TOC lives in the content.
* ``BODY_H2_TOO_FEW`` – at least 3 body H2 (default 4 H2 × 2 H3 is a warning).
* ``H2_LEAD_MISSING`` – a lead paragraph (≥ 25 words) right after every body
  H2, before its first H3 [đoạn dẫn 40–100 từ sau H2].
* ``PARAGRAPH_TOO_LONG`` – a ``<p>`` over 100 words or over 3 sentences
  [phụ lục đoạn văn 2–3 câu].
* ``FOCUS_KEYWORD_NOT_IN_HEADING`` – primary keyword (exact phrase) in at least
  one H2/H3/H4 [phụ lục subheading].
* ``FOCUS_KEYWORD_NOT_BOLD`` – the first body occurrence is inside
  ``<strong>``/``<b>`` [Bước E.2].
* ``CONCLUSION_MISSING`` / ``CONCLUSION_NOT_FINAL_SECTION`` /
  ``CONCLUSION_FORMAT`` – the last H2 is "Kết luận"; after it exactly one
  paragraph of 70–110 words, no link, no CTA, nothing else [phụ lục Kết luận].
* ``BRAND_CAPITALIZATION_MUST_BE_FUWA3E`` – visible text.
* ``WORD_COUNT_BELOW_MIN`` – Sapo + body + conclusion ≥ 3,000 words
  [Bước D]. Above 4,000 is a warning only (valuable original content is kept).
* ``EXTERNAL_LINK_NOT_ALLOWED`` – owner decision 2026-12-17 (DECISIONS 70):
  no ``<a href>`` to any host other than fuwa.com.vn in the article. Evidence
  is written as concrete data in the prose; the source URLs stay in the
  draft's ``sources`` field (internal audit trail), never as a link. Links
  inside protected media shortcodes are reported as a warning only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from html import unescape
from urllib.parse import urlparse

CONCLUSION_HEADING = re.compile(r"^\s*kết\s+luận\b", re.IGNORECASE)
LEGACY_CLOSING_HEADING = re.compile(r"^\s*(kết\s+luận|tổng\s+kết|lời\s+kết|tóm\s+lại)\b", re.IGNORECASE)
NON_BODY_HEADING = re.compile(r"(câu hỏi thường gặp|\bfaq\b|bài viết liên quan|mục lục)", re.IGNORECASE)
TOC_LABEL = re.compile(r"mục\s+lục", re.IGNORECASE)
CTA_MARKERS = re.compile(r"(\bcta\s*:|liên hệ ngay|mua ngay|đặt hàng ngay|gọi ngay|hotline|inbox)", re.IGNORECASE)
WRONG_BRAND_CASING = re.compile(r"\b(?!FUWA3E\b)[Ff][Uu][Ww][Aa]3[Ee]\b")

MIN_WORDS = 3000
MAX_WORDS = 4000
CONCLUSION_MIN_WORDS = 70
CONCLUSION_MAX_WORDS = 110
MAX_PARAGRAPH_WORDS = 100
MAX_PARAGRAPH_SENTENCES = 3
MIN_LEAD_WORDS = 25
MIN_BODY_H2 = 3
INTERNAL_LINKS_SECTION = re.compile(r'<section data-seo-agent-section="internal-links"[^>]*>.*?</section\s*>', re.IGNORECASE | re.DOTALL)
SHORTCODE_BLOCK = re.compile(r"\[(caption|gallery|embed|video|audio)\b[^\]]*\].*?\[/\1\]", re.IGNORECASE | re.DOTALL)
SHORTCODE_TAG = re.compile(r"\[/?[a-zA-Z][^\]]*\]")
ANCHOR_HREF = re.compile(r"<a\b[^>]*\bhref\s*=\s*[\"']([^\"']*)[\"']", re.IGNORECASE)
OWN_HOST = "fuwa.com.vn"


def external_link_hosts(html: str) -> list[str]:
    """Hosts of ``<a href>`` links that point outside fuwa.com.vn (DECISIONS 70)."""
    hosts = []
    for href in ANCHOR_HREF.findall(html or ""):
        href = unescape(href).strip()
        if href.startswith("//"):
            href = "https:" + href
        parsed = urlparse(href)
        if parsed.scheme not in ("http", "https"):
            continue  # #anchor, relative path, mailto:, tel:
        host = (parsed.hostname or "").lower()
        if host and host != OWN_HOST and not host.endswith("." + OWN_HOST):
            hosts.append(host)
    return hosts


@dataclass(slots=True)
class FrameworkIssue:
    code: str
    severity: str  # BLOCK | WARNING
    message: str


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", str(html or "")))).strip()


def _words(text: str) -> int:
    return len(text.split())


def count_sentences(text: str) -> int:
    text = text.strip()
    if not text:
        return 0
    parts = re.split(r"(?<=[.!?…])[\"”’)]*\s+(?=[\"“(]?[A-ZÀ-ỸĐ0-9])", text)
    return len([part for part in parts if part.strip()])


@dataclass(slots=True)
class _Heading:
    level: int
    text: str
    attrs: str
    start: int
    end: int


def _headings(html: str) -> list[_Heading]:
    return [
        _Heading(int(m.group(1)), _text(m.group(3)), m.group(2) or "", m.start(), m.end())
        for m in re.finditer(r"<h([1-6])\b([^>]*)>(.*?)</h\1\s*>", html, flags=re.IGNORECASE | re.DOTALL)
    ]


def _heading_id(attrs: str) -> str:
    match = re.search(r"\bid\s*=\s*[\"']([^\"']+)[\"']", attrs, flags=re.IGNORECASE)
    return match.group(1).strip() if match else ""


def _paragraphs(html: str) -> list[str]:
    return [m.group(1) for m in re.finditer(r"<p\b[^>]*>(.*?)</p\s*>", html, flags=re.IGNORECASE | re.DOTALL)]


def _strip_media(html: str) -> str:
    html = SHORTCODE_BLOCK.sub(" ", html)
    html = SHORTCODE_TAG.sub(" ", html)
    html = re.sub(r"<figure\b.*?</figure\s*>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    return re.sub(r"<img\b[^>]*>", " ", html, flags=re.IGNORECASE)


def _phrase(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def body_word_count(html: str) -> int:
    """Sapo + body + conclusion words; no captions, TOC or internal-links block."""
    content = INTERNAL_LINKS_SECTION.sub(" ", html or "")
    content = _strip_media(content)
    content = _remove_toc(content)
    return _words(_text(content))


def _toc_span(html: str) -> tuple[int, int] | None:
    """Span of the TOC: a "Mục lục" label followed by a list of #anchors."""
    first_h2 = re.search(r"<h2\b", html, flags=re.IGNORECASE)
    limit = first_h2.start() if first_h2 else len(html)
    for label in re.finditer(r"<(p|div|strong|h[3-6])\b[^>]*>\s*(?:<[^>]+>\s*)*mục\s+lục", html[:limit], flags=re.IGNORECASE):
        lst = re.compile(r"<(ul|ol)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL).search(html, label.start(), limit)
        if lst and re.search(r"href=[\"']#", lst.group(0)):
            return label.start(), lst.end()
    return None


def _remove_toc(html: str) -> str:
    span = _toc_span(html)
    return html if span is None else html[:span[0]] + " " + html[span[1]:]


def check_agent1_framework(html: str, *, primary_keyword: str = "") -> list[FrameworkIssue]:
    issues: list[FrameworkIssue] = []
    content = html or ""

    def block(code: str, message: str) -> None:
        issues.append(FrameworkIssue(code, "BLOCK", message))

    def warn(code: str, message: str) -> None:
        issues.append(FrameworkIssue(code, "WARNING", message))

    headings = _headings(content)
    if any(h.level == 1 for h in headings):
        block("NO_H1_IN_CONTENT", "Nội dung không được có H1 (WordPress dùng Post Title làm H1).")

    h2s = [h for h in headings if h.level == 2]
    first_h2 = h2s[0].start if h2s else len(content)

    # Sapo
    intro = content[:first_h2]
    toc = _toc_span(content)
    sapo_zone = intro[:toc[0]] if toc else intro
    sapo_words = sum(_words(_text(p)) for p in _paragraphs(_strip_media(sapo_zone)))
    if sapo_words < 30:
        block("SAPO_MISSING", f"Thiếu Sapo trước mục lục/H2 đầu tiên ({sapo_words} từ, cần ≥ 30).")

    # Conclusion
    conclusion = h2s[-1] if h2s and CONCLUSION_HEADING.search(h2s[-1].text) else None
    body_h2 = [h for h in h2s if h is not conclusion and not NON_BODY_HEADING.search(h.text)]
    if conclusion is None:
        later = [h for h in h2s if CONCLUSION_HEADING.search(h.text)]
        if later:
            block("CONCLUSION_NOT_FINAL_SECTION", f"Có H2 sau Kết luận: {[h.text for h in h2s[h2s.index(later[-1]) + 1:]]}")
        else:
            block("CONCLUSION_MISSING", "Thiếu section `Kết luận` là H2 cuối bài.")
    else:
        tail = content[conclusion.end:]
        tail_clean = re.sub(r"</?(article|div|section|body|html)\b[^>]*>", " ", tail, flags=re.IGNORECASE)
        paragraphs = _paragraphs(tail_clean)
        leftover = re.sub(r"<p\b[^>]*>.*?</p\s*>", " ", tail_clean, flags=re.IGNORECASE | re.DOTALL)
        leftover = re.sub(r"<!--.*?-->", " ", leftover, flags=re.DOTALL)
        if re.search(r"<(h[2-6]|ul|ol|table|img|figure|a)\b", tail_clean, flags=re.IGNORECASE) or SHORTCODE_TAG.search(tail_clean) or _text(leftover):
            block("CONCLUSION_NOT_FINAL_SECTION", "Sau đoạn Kết luận còn heading/list/bảng/ảnh/link/nội dung khác.")
        if len(paragraphs) != 1:
            block("CONCLUSION_FORMAT", f"Kết luận phải đúng 1 đoạn (đang có {len(paragraphs)}).")
        if paragraphs:
            text = _text(" ".join(paragraphs))
            words = _words(text)
            if not CONCLUSION_MIN_WORDS <= words <= CONCLUSION_MAX_WORDS:
                block("CONCLUSION_FORMAT", f"Kết luận {words} từ (cần {CONCLUSION_MIN_WORDS}–{CONCLUSION_MAX_WORDS}).")
            if CTA_MARKERS.search(text):
                block("CONCLUSION_FORMAT", "Kết luận không được chứa CTA.")

    if len(body_h2) < MIN_BODY_H2:
        block("BODY_H2_TOO_FEW", f"Chỉ có {len(body_h2)} H2 thân bài (cần ≥ {MIN_BODY_H2}; mặc định 4 H2 × 2 H3).")
    elif len(body_h2) != 4:
        warn("H2_COUNT_NOT_DEFAULT", f"{len(body_h2)} H2 thân bài (khung mặc định 4 H2 × 2 H3).")

    # Lead paragraph after each body H2
    for index, heading in enumerate(body_h2):
        next_h2 = next((h.start for h in h2s if h.start > heading.start), len(content))
        segment = content[heading.end:next_h2]
        h3 = re.search(r"<h3\b", segment, flags=re.IGNORECASE)
        lead_zone = _strip_media(segment[:h3.start()] if h3 else segment)
        lead_words = sum(_words(_text(p)) for p in _paragraphs(lead_zone))
        if lead_words < MIN_LEAD_WORDS:
            block("H2_LEAD_MISSING", f"H2 '{heading.text}' thiếu đoạn dẫn trước H3 ({lead_words} từ, cần ≥ {MIN_LEAD_WORDS}).")
        if not h3:
            warn("H2_WITHOUT_H3", f"H2 '{heading.text}' không có H3.")

    # TOC
    if toc is None:
        block("TOC_MISSING", "Thiếu Mục lục có anchor (#id) trước H2 đầu tiên.")
    else:
        anchors = re.findall(r"href=[\"']#([^\"']+)[\"']", content[toc[0]:toc[1]])
        ids = {_heading_id(h.attrs) for h in headings if _heading_id(h.attrs)}
        broken = [a for a in anchors if a not in ids]
        if broken:
            block("TOC_ANCHOR_BROKEN", f"Anchor mục lục không trỏ tới heading id: {broken}")
        listed = set(anchors)
        unlisted = [h.text for h in body_h2 if _heading_id(h.attrs) not in listed]
        if unlisted:
            block("TOC_ANCHOR_BROKEN", f"H2 thân bài chưa có trong mục lục (cần id + anchor): {unlisted}")

    # Paragraph length
    long_paragraphs = []
    for paragraph in _paragraphs(_strip_media(INTERNAL_LINKS_SECTION.sub(" ", content))):
        text = _text(paragraph)
        words, sentences = _words(text), count_sentences(text)
        if words > MAX_PARAGRAPH_WORDS or sentences > MAX_PARAGRAPH_SENTENCES:
            long_paragraphs.append(f"{words} từ/{sentences} câu: {text[:60]}…")
    if long_paragraphs:
        block("PARAGRAPH_TOO_LONG", f"{len(long_paragraphs)} đoạn > {MAX_PARAGRAPH_WORDS} từ hoặc > {MAX_PARAGRAPH_SENTENCES} câu; ví dụ: {long_paragraphs[0]}")

    # Focus keyword
    focus = _phrase(primary_keyword)
    if focus:
        if not any(focus in _phrase(h.text) for h in headings if h.level in (2, 3, 4)):
            block("FOCUS_KEYWORD_NOT_IN_HEADING", f"Từ khóa chính '{primary_keyword}' chưa có trong H2/H3/H4 (đúng thứ tự từ).")
        body = _remove_toc(INTERNAL_LINKS_SECTION.sub(" ", content))
        first = None
        for match in re.finditer(r"<(p|li|td)\b[^>]*>(.*?)</\1\s*>", body, flags=re.IGNORECASE | re.DOTALL):
            if focus in _phrase(_text(match.group(2))):
                first = match.group(2)
                break
        if first is None:
            block("FOCUS_KEYWORD_NOT_BOLD", f"Từ khóa chính '{primary_keyword}' không xuất hiện trong đoạn thân bài.")
        elif not any(focus in _phrase(_text(m)) for m in re.findall(r"<(?:strong|b)\b[^>]*>(.*?)</(?:strong|b)\s*>", first, flags=re.IGNORECASE | re.DOTALL)):
            block("FOCUS_KEYWORD_NOT_BOLD", "Lần xuất hiện đầu tiên của từ khóa chính trong thân bài chưa được bôi đậm.")

    # Brand casing on visible text (attributes/URLs are stripped by _text)
    # Captions belong to protected media blocks (kept verbatim): warning only.
    visible = _text(_strip_media(content))
    if WRONG_BRAND_CASING.search(visible):
        block("BRAND_CAPITALIZATION_MUST_BE_FUWA3E", f"Sai cách viết thương hiệu: {sorted(set(WRONG_BRAND_CASING.findall(visible)))}")
    captions = " ".join(m.group(0) for m in SHORTCODE_BLOCK.finditer(content))
    if WRONG_BRAND_CASING.search(_text(SHORTCODE_TAG.sub(" ", captions))):
        warn("CAPTION_BRAND_CASING", "Caption ảnh (khối được bảo vệ) có cách viết thương hiệu khác FUWA3E; cần sửa tay trong Media/Caption.")

    # External links (DECISIONS 70): evidence is written as data, not linked.
    outside_media = SHORTCODE_BLOCK.sub(" ", content)
    external = external_link_hosts(outside_media)
    if external:
        block("EXTERNAL_LINK_NOT_ALLOWED", f"{len(external)} link ra website khác (không được dẫn link sang trang ngoài fuwa.com.vn; viết dẫn chứng bằng số liệu trong câu): {sorted(set(external))}")
    media_external = external_link_hosts(" ".join(m.group(0) for m in SHORTCODE_BLOCK.finditer(content)))
    if media_external:
        warn("EXTERNAL_LINK_IN_PROTECTED_MEDIA", f"Khối ảnh/shortcode được bảo vệ có link ngoài: {sorted(set(media_external))}; cần sửa tay.")

    words = body_word_count(content)
    if words < MIN_WORDS:
        block("WORD_COUNT_BELOW_MIN", f"Bài {words} từ (cần {MIN_WORDS}–{MAX_WORDS}).")
    elif words > MAX_WORDS:
        warn("WORD_COUNT_ABOVE_MAX", f"Bài {words} từ (khung {MIN_WORDS}–{MAX_WORDS}); giữ nội dung gốc có giá trị.")
    return issues


def framework_summary(issues: list[FrameworkIssue]) -> dict:
    return {
        "status": "FAIL" if any(i.severity == "BLOCK" for i in issues) else "PASS",
        "blocking": [f"{i.code}: {i.message}" for i in issues if i.severity == "BLOCK"],
        "warnings": [f"{i.code}: {i.message}" for i in issues if i.severity == "WARNING"],
    }
