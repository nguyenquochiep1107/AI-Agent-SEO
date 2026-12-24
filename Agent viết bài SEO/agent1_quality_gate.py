"""Actual Agent 1 pre-handoff Quality Gate entry point."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

from conclusion_quality import evaluate_draft_conclusion
from content_plan import ContentPlanError, load_content_plan_post
from image_pipeline import build_media_plan


ARTICLE_BODY_MARKER = re.compile(r"^##\s+Bản thảo nội dung\s*$", re.IGNORECASE | re.MULTILINE)
POST_CODE_HEADER = re.compile(r"^#\s+(POST-[0-9]{3,})\b", re.MULTILINE)
ARTICLE_HEADING = re.compile(r"^#{2,4}\s+(.+?)\s*#*\s*$", re.MULTILINE)
WORD = re.compile(r"[^\W_]+", re.UNICODE)
LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
URL = re.compile(r"https?://\S+", re.IGNORECASE)
HTML_TAG = re.compile(r"<[^>]+>")
BRAND_TOKEN = re.compile(r"\bfuwa3e\b", re.IGNORECASE)
REQUIRED_MAJOR_IMAGE_PLACEMENTS = ("h2.1", "h2.2", "h2.3", "h2.4")


class QualityGateError(RuntimeError):
    """Raised when a draft cannot be handed to Publisher."""


def run_agent1_quality_gate(draft_path: str | Path) -> dict[str, Any]:
    """Run the conclusion gate for every new Agent 1 draft.

    This function does not silently rewrite content. A semantic conclusion
    repair belongs to the Writer; the gate blocks handoff until the Writer
    supplies a corrected draft and this function returns PASS on re-run.
    """
    path = Path(draft_path)
    markdown = path.read_text(encoding="utf-8")
    conclusion = evaluate_draft_conclusion(markdown)
    body_match = ARTICLE_BODY_MARKER.search(markdown)
    article_body = markdown[body_match.end():] if body_match else ""
    paragraphs = evaluate_paragraphs(article_body)
    brand_capitalization = evaluate_brand_capitalization(article_body)
    image_coverage = evaluate_major_image_coverage(path.parent)
    post_code_match = POST_CODE_HEADER.search(markdown)
    if post_code_match:
        try:
            plan_post = load_content_plan_post(Path(__file__).resolve().parent, post_code_match.group(1))
            keyword = plan_post.focus_keyword
            matching_headings = [
                heading.strip()
                for heading in ARTICLE_HEADING.findall(article_body)
                if _normalize_heading(keyword) in _normalize_heading(heading)
            ]
            keyword_heading = {
                "status": "PASS" if matching_headings else "FAIL",
                "post_code": post_code_match.group(1),
                "focus_keyword": keyword,
                "matching_headings": matching_headings,
                "issues": [] if matching_headings else ["FOCUS_KEYWORD_MISSING_FROM_SUBHEADING"],
            }
        except ContentPlanError as exc:
            keyword_heading = {
                "status": "FAIL",
                "post_code": post_code_match.group(1),
                "focus_keyword": None,
                "matching_headings": [],
                "issues": ["CONTENT_PLAN_FOCUS_KEYWORD_NOT_FOUND", str(exc)],
            }
    else:
        keyword_heading = {
            "status": "FAIL",
            "post_code": None,
            "focus_keyword": None,
            "matching_headings": [],
            "issues": ["DRAFT_POST_CODE_NOT_FOUND"],
        }
    gate_passed = (
        conclusion.passed
        and paragraphs["status"] == "PASS"
        and keyword_heading["status"] == "PASS"
        and brand_capitalization["status"] == "PASS"
        and image_coverage["status"] == "PASS"
    )
    result = {
        "draft_path": str(path),
        "conclusion": conclusion.as_dict(),
        "paragraphs": paragraphs,
        "brand_capitalization": brand_capitalization,
        "major_image_coverage": image_coverage,
        "focus_keyword_heading": keyword_heading,
        "qa_status": "PASS" if gate_passed else "FAIL",
        "handoff_allowed": gate_passed,
    }
    return result


def _normalize_heading(value: str) -> str:
    value = unicodedata.normalize("NFC", value).casefold()
    value = re.sub(r"[`*_~]", "", value)
    return re.sub(r"\s+", " ", value).strip()


def _paragraph_text(block: str) -> str:
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    if not lines:
        return ""
    first = lines[0]
    if (
        re.match(r"^#{1,6}\s", first)
        or re.match(r"^(?:[-*+]\s|\d+[.)]\s|>\s|```)", first)
        or first.startswith("|")
        or re.fullmatch(r"[-*_]{3,}", first)
    ):
        return ""
    text = " ".join(lines)
    text = LINK.sub(r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = HTML_TAG.sub(" ", text)
    text = URL.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def evaluate_paragraphs(article_body: str) -> dict[str, Any]:
    """Check prose blocks against the 3-sentence / 100-word house limits."""
    failures: list[dict[str, int]] = []
    max_sentences = 0
    max_words = 0
    prose_count = 0
    for index, block in enumerate(re.split(r"\n\s*\n", article_body.strip()), start=1):
        text = _paragraph_text(block)
        if not text:
            continue
        prose_count += 1
        sentences = [item for item in re.split(r"(?<=[.!?。！？])\s+", text) if item.strip()]
        sentence_count = max(1, len(sentences))
        word_count = len(WORD.findall(text))
        max_sentences = max(max_sentences, sentence_count)
        max_words = max(max_words, word_count)
        if sentence_count > 3 or word_count > 100:
            failures.append({"paragraph": index, "sentences": sentence_count, "words": word_count})
    return {
        "status": "PASS" if prose_count and not failures else "FAIL",
        "prose_paragraph_count": prose_count,
        "max_sentences": max_sentences,
        "max_words": max_words,
        "paragraphs_to_revise": failures,
        "issues": [] if prose_count and not failures else [
            "NO_ARTICLE_PROSE_PARAGRAPHS" if not prose_count else "PARAGRAPH_TOO_LONG"
        ],
    }


def evaluate_brand_capitalization(article_body: str) -> dict[str, Any]:
    """Require FUWA3E in reader-visible prose while leaving URLs untouched."""
    visible = LINK.sub(r"\1", article_body)
    visible = URL.sub(" ", visible)
    invalid = [match.group(0) for match in BRAND_TOKEN.finditer(visible) if match.group(0) != "FUWA3E"]
    return {
        "status": "PASS" if not invalid else "FAIL",
        "invalid_visible_forms": invalid,
        "issues": [] if not invalid else ["BRAND_CAPITALIZATION_MUST_BE_FUWA3E"],
    }


def evaluate_major_image_coverage(draft_directory: str | Path) -> dict[str, Any]:
    """Require one verified, local, authorized image after every primary H2."""
    plan = build_media_plan(draft_directory)
    placements = tuple(asset.placement.strip().casefold() for asset in plan.assets)
    missing = [placement for placement in REQUIRED_MAJOR_IMAGE_PLACEMENTS if placement not in placements]
    duplicates = sorted({placement for placement in placements if placements.count(placement) > 1})
    ready = plan.status == "READY" and not missing and not duplicates and len(placements) == len(REQUIRED_MAJOR_IMAGE_PLACEMENTS)
    issues = list(plan.issues)
    if missing:
        issues.append("MAJOR_H2_IMAGE_MISSING")
    if duplicates or len(placements) != len(REQUIRED_MAJOR_IMAGE_PLACEMENTS):
        issues.append("MAJOR_H2_IMAGE_PLACEMENT_INVALID")
    return {
        "status": "PASS" if ready else "FAIL",
        "placements": list(placements),
        "missing_placements": missing,
        "duplicate_placements": duplicates,
        "issues": issues,
    }


def assert_agent1_quality_gate(draft_path: str | Path) -> dict[str, Any]:
    result = run_agent1_quality_gate(draft_path)
    if not result["handoff_allowed"]:
        issues = [
            *result["conclusion"].get("issues", []),
            *result["paragraphs"].get("issues", []),
            *result["brand_capitalization"].get("issues", []),
            *result["major_image_coverage"].get("issues", []),
            *result["focus_keyword_heading"].get("issues", []),
        ]
        raise QualityGateError("Agent 1 draft failed Quality Gate: " + ", ".join(issues))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft_path", type=Path)
    args = parser.parse_args(argv)
    try:
        result = run_agent1_quality_gate(args.draft_path)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["handoff_allowed"] else 2
    except (OSError, QualityGateError) as exc:
        print(f"QUALITY_GATE_FAIL: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
