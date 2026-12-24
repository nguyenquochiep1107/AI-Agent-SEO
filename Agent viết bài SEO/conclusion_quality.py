"""Quality checks for the Agent 1 conclusion section.

The checks are intentionally conservative: an article cannot receive a
conclusion QA pass when the section is missing, cannot be isolated, contains a
CTA, falls outside the word range, or contains terms not found in the article
context supplied to the checker.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass
from typing import Any


CONCLUSION_HEADING = re.compile(r"^##\s+Kết luận\s*$", re.IGNORECASE | re.MULTILINE)
NEXT_H2 = re.compile(r"^##\s+", re.MULTILINE)
NEXT_SECTION_HEADING = re.compile(r"^#{1,6}\s+", re.MULTILINE)
CTA_LINE = re.compile(r"\bCTA\s*:", re.IGNORECASE)
CTA_PHRASES = re.compile(
    r"\b(?:mua ngay|đăng ký ngay|gọi ngay|liên hệ ngay|hãy liên hệ|hãy mua|xem thêm)\b",
    re.IGNORECASE,
)
WORD = re.compile(r"[^\W_]+", re.UNICODE)

STOPWORDS = {
    "bài", "các", "cho", "có", "của", "để", "được", "gì", "giúp", "hay", "khi", "không",
    "là", "một", "những", "này", "nên", "người", "qua", "rằng", "rất", "sản", "sẽ", "theo",
    "thành", "từ", "và", "vào", "với", "trong", "trên", "về", "việc", "vẫn", "xem", "như",
    "eco", "enzyme", "fuwa3e",
}


@dataclass(frozen=True)
class ConclusionQuality:
    status: str
    paragraph_count: int
    word_count: int
    has_cta: bool
    has_cta_marker: bool
    out_of_scope_terms: tuple[str, ...]
    issues: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return self.status == "PASS"

    def as_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["passed"] = self.passed
        return result


def extract_conclusion(markdown: str) -> tuple[str, str]:
    """Return ``(conclusion, context_before_conclusion)`` from a Markdown draft."""
    match = CONCLUSION_HEADING.search(markdown)
    if not match:
        raise ValueError("missing ## Kết luận section")
    remainder = markdown[match.end() :]
    next_heading = NEXT_H2.search(remainder)
    conclusion = remainder[: next_heading.start()] if next_heading else remainder
    return conclusion.strip(), markdown[: match.start()]


def _normalize_token(value: str) -> str:
    return unicodedata.normalize("NFC", value).casefold()


def _content_terms(value: str) -> set[str]:
    return {
        _normalize_token(token)
        for token in WORD.findall(value)
        if len(token) >= 3 and _normalize_token(token) not in STOPWORDS
    }


def evaluate_conclusion(conclusion: str, *, article_context: str | None) -> ConclusionQuality:
    """Evaluate the conclusion policy without attempting a semantic rewrite."""
    blocks = [block.strip() for block in re.split(r"\n\s*\n", conclusion.strip()) if block.strip()]
    word_count = len(WORD.findall(conclusion))
    has_cta_marker = bool(CTA_LINE.search(conclusion))
    has_cta = has_cta_marker or bool(CTA_PHRASES.search(conclusion))
    out_of_scope: tuple[str, ...] = ()
    issues: list[str] = []

    if len(blocks) != 1:
        issues.append("CONCLUSION_MUST_BE_ONE_PARAGRAPH")
    if not 70 <= word_count <= 110:
        issues.append("CONCLUSION_WORD_COUNT_OUT_OF_RANGE")
    if has_cta_marker:
        issues.append("CONCLUSION_CONTAINS_CTA_MARKER")
    elif has_cta:
        issues.append("CONCLUSION_CONTAINS_CTA")
    if article_context is None:
        issues.append("CONCLUSION_SCOPE_NOT_VERIFIED")
        status = "NOT_VERIFIED"
    else:
        article_terms = _content_terms(article_context)
        candidates = sorted(
            term for term in _content_terms(conclusion)
            if term not in article_terms
        )
        out_of_scope = tuple(candidates)
        if candidates:
            issues.append("CONCLUSION_CONTAINS_UNVERIFIED_NEW_TERMS")
        status = "PASS" if not issues else "FAIL"

    if article_context is None and any(issue != "CONCLUSION_SCOPE_NOT_VERIFIED" for issue in issues):
        status = "NOT_VERIFIED"
    return ConclusionQuality(
        status=status,
        paragraph_count=len(blocks),
        word_count=word_count,
        has_cta=has_cta,
        has_cta_marker=has_cta_marker,
        out_of_scope_terms=out_of_scope,
        issues=tuple(issues),
    )


def evaluate_draft_conclusion(markdown: str) -> ConclusionQuality:
    """Run the full conclusion gate and reject any document-level ``CTA:`` line."""
    try:
        conclusion, context = extract_conclusion(markdown)
    except ValueError as exc:
        return ConclusionQuality(
            status="FAIL",
            paragraph_count=0,
            word_count=0,
            has_cta=False,
            has_cta_marker=False,
            out_of_scope_terms=(),
            issues=(str(exc),),
        )
    result = evaluate_conclusion(conclusion, article_context=context)
    conclusion_match = CONCLUSION_HEADING.search(markdown)
    remainder = markdown[conclusion_match.end() :] if conclusion_match else ""
    following_section = NEXT_SECTION_HEADING.search(remainder)
    if following_section:
        return ConclusionQuality(
            status="FAIL",
            paragraph_count=result.paragraph_count,
            word_count=result.word_count,
            has_cta=result.has_cta,
            has_cta_marker=result.has_cta_marker,
            out_of_scope_terms=result.out_of_scope_terms,
            issues=result.issues + ("CONCLUSION_NOT_FINAL_SECTION",),
        )
    if CTA_LINE.search(markdown) and "CONCLUSION_CONTAINS_CTA_MARKER" not in result.issues:
        return ConclusionQuality(
            status="FAIL",
            paragraph_count=result.paragraph_count,
            word_count=result.word_count,
            has_cta=True,
            has_cta_marker=True,
            out_of_scope_terms=result.out_of_scope_terms,
            issues=result.issues + ("DOCUMENT_CONTAINS_CTA_MARKER",),
        )
    return result
