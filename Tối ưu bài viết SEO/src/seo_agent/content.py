"""Conservative Phase 2 candidate patcher and diff generator."""

from __future__ import annotations

import difflib
import hashlib
import re
from html import escape, unescape

from .models import Candidate, CandidateChange, OptimizationPlan, PageSnapshot, Provenance, RulePack


def _protected_fragments(html: str) -> list[str]:
    patterns = [
        r"<[^>]*class=[\"'][^\"']*cta[^\"']*[\"'][^>]*>.*?</[^>]+>",
        r"<img\b[^>]*>",
        r"<!--\s*wp:.*?-->",
        r"\[[a-zA-Z][^\]]*\]",
    ]
    fragments: list[str] = []
    for pattern in patterns:
        fragments.extend(re.findall(pattern, html, flags=re.IGNORECASE | re.DOTALL))
    return list(dict.fromkeys(fragments))


def _insert_before_article_end(html: str, addition: str) -> str:
    match = re.search(r"</article>\s*", html, flags=re.IGNORECASE)
    if match:
        return html[: match.start()] + addition + "\n" + html[match.start() :]
    body_match = re.search(r"</body>\s*", html, flags=re.IGNORECASE)
    if body_match:
        return html[: body_match.start()] + addition + "\n" + html[body_match.start() :]
    return html + "\n" + addition


def _proposal_html(topic: str, evidence_ids: list[str], action: str, *, provenance: Provenance, primary_keyword: str | None = None) -> str:
    evidence_attr = escape(",".join(evidence_ids), quote=True)
    visible_topic = escape(topic, quote=False)
    query = escape(str(primary_keyword or topic).strip(), quote=False)
    normalized = re.sub(r"\s+", " ", topic.casefold()).strip()
    if "máy rửa chén" in normalized or "may rua chen" in normalized:
        paragraphs = (
            f"Khi tìm hiểu {query}, hãy phân biệt sản phẩm dùng cho rửa bằng tay với sản phẩm được ghi rõ là dùng cho máy rửa chén.",
            "Trước khi sử dụng, đối chiếu nhãn sản phẩm và hướng dẫn của đúng model máy; không suy rộng khả năng tương thích từ một sản phẩm sang toàn bộ nhóm sản phẩm.",
        )
    elif "so sánh" in normalized or "so sanh" in normalized:
        paragraphs = (
            f"Để trả lời truy vấn {query}, phần so sánh nên đặt cùng một tiêu chí: mục đích sử dụng, thành phần được công bố, cách dùng và giới hạn của từng sản phẩm.",
            "Không nên biến thông tin của một sản phẩm thành kết luận cho toàn bộ nhóm; người đọc cần kiểm tra nhãn và hướng dẫn của nhà sản xuất trước khi chọn.",
        )
    elif "hướng dẫn" in normalized or "huong dan" in normalized or "cách" in normalized or "cach" in normalized:
        paragraphs = (
            f"Với truy vấn {query}, hãy trình bày các bước theo thứ tự dễ kiểm tra và nêu rõ điều kiện áp dụng của từng bước.",
            "Nếu thông tin phụ thuộc vào sản phẩm hoặc thiết bị cụ thể, cần dẫn người đọc về nhãn và hướng dẫn chính thức thay vì suy đoán một công thức chung.",
        )
    else:
        paragraphs = (
            f"Nội dung này bổ sung góc nhìn cho truy vấn {query} và giúp người đọc xác định đúng mục đích trước khi lựa chọn.",
            "Thông tin về thành phần, cách dùng và giới hạn sử dụng cần được đối chiếu với nguồn chính thức của sản phẩm đang được nhắc tới.",
        )
    body = "\n".join(f"  <p>{escape(paragraph, quote=False)}</p>" for paragraph in paragraphs)
    return (
        f'<section data-seo-agent-action="{escape(action, quote=True)}" '
        f'data-seo-agent-evidence="{evidence_attr}">\n'
        f"  <h2>{visible_topic}</h2>\n"
        f"{body}\n"
        "</section>"
    )


def _normalize_heading(value: str) -> str:
    text = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", unescape(text)).strip().casefold()


def paragraph_texts(html: str) -> set[str]:
    """Normalized visible text of each <p>, ignoring very short ones."""
    texts = set()
    for match in re.findall(r"<p\b[^>]*>(.*?)</p\s*>", html, flags=re.IGNORECASE | re.DOTALL):
        text = _normalize_heading(match)
        if len(text) >= 40:
            texts.add(text)
    return texts


def duplicate_paragraphs(html: str) -> list[str]:
    """Paragraphs (≥40 chars) that occur more than once in the HTML."""
    counts: dict[str, int] = {}
    for match in re.findall(r"<p\b[^>]*>(.*?)</p\s*>", html, flags=re.IGNORECASE | re.DOTALL):
        text = _normalize_heading(match)
        if len(text) >= 40:
            counts[text] = counts.get(text, 0) + 1
    return [text for text, count in counts.items() if count > 1]


def _existing_headings(html: str) -> set[str]:
    """Return normalized H1–H6 texts already present in the post HTML."""
    return {
        _normalize_heading(match)
        for match in re.findall(r"<h[1-6]\b[^>]*>(.*?)</h[1-6]\s*>", html, flags=re.IGNORECASE | re.DOTALL)
        if _normalize_heading(match)
    }


def build_candidate(
    snapshot: PageSnapshot,
    plan: OptimizationPlan,
    rules: RulePack | None = None,
    *,
    primary_keyword: str | None = None,
    allow_template: bool = True,
) -> Candidate:
    """Patch the post per plan.

    ``allow_template=False`` (LIVE): never insert the generic template prose;
    the candidate stays equal to the original and content must come from an
    agent-written draft (``content_drafts.apply_draft``).
    """
    original_html = snapshot.raw_html or ""
    candidate_html = original_html
    changes: list[CandidateChange] = []
    warnings = list(plan.warnings)
    if not allow_template and plan.actions:
        warnings.append(
            f"TEMPLATE_DISABLED: {len(plan.actions)} GAP chỉ là gợi ý cho người viết; không chèn đoạn văn mẫu."
        )
        plan = OptimizationPlan(
            job_id=plan.job_id, original_hash=plan.original_hash, generated_at=plan.generated_at,
            provenance=plan.provenance, actions=[], protected_blocks=plan.protected_blocks,
            allowed_metadata=plan.allowed_metadata, warnings=plan.warnings, status=plan.status,
        )
    if rules:
        warnings.extend(rules.warnings)
        if not rules.allow_full_rewrite:
            warnings.append("Rule Pack cấm full rewrite; chỉ patch theo section.")
    if not original_html:
        warnings.append("Không có raw HTML; candidate chỉ là review artifact, không được write.")

    # A post optimized in an earlier run already carries the sections we would
    # append; re-running must not stack a second copy of the same heading.
    seen_headings = _existing_headings(original_html)
    skipped_existing: list[str] = []
    skipped_duplicate_prose: list[str] = []
    for action in plan.actions:
        if action.action not in {"ADD", "UPDATE"} or not original_html:
            continue
        topic = action.target_section.removeprefix("gap:")
        normalized_topic = _normalize_heading(escape(topic, quote=False))
        if normalized_topic in seen_headings:
            skipped_existing.append(topic)
            continue
        proposed_html = _proposal_html(topic, action.evidence_ids, action.action, provenance=plan.provenance, primary_keyword=primary_keyword)
        # The section bodies are template prose; a second section reusing a
        # paragraph already in the post is duplicate/thin content, not a gap fix.
        if paragraph_texts(proposed_html) & paragraph_texts(candidate_html):
            skipped_duplicate_prose.append(topic)
            continue
        seen_headings.add(normalized_topic)
        candidate_html = _insert_before_article_end(candidate_html, proposed_html)
        changes.append(
            CandidateChange(
                change_id="chg_" + hashlib.sha256(action.action_id.encode("utf-8")).hexdigest()[:12],
                action_id=action.action_id,
                section_id=action.target_section,
                action=action.action,
                evidence_ids=action.evidence_ids,
                original_excerpt="",
                proposed_html=proposed_html,
            )
        )

    original_lines = original_html.splitlines()
    candidate_lines = candidate_html.splitlines()
    diff = "\n".join(
        difflib.unified_diff(
            original_lines,
            candidate_lines,
            fromfile="original.html",
            tofile="candidate.html",
            lineterm="",
        )
    )
    if skipped_existing:
        warnings.append(f"Bỏ qua {len(skipped_existing)} section vì heading đã có trong bài: " + "; ".join(skipped_existing))
    if skipped_duplicate_prose:
        warnings.append(f"Bỏ qua {len(skipped_duplicate_prose)} section vì đoạn văn trùng đoạn đã có trong bài: " + "; ".join(skipped_duplicate_prose))
    if not changes:
        warnings.append("Candidate không thay đổi nội dung.")
    if plan.provenance == Provenance.FIXTURE:
        warnings.append("FIXTURE candidate chỉ dùng để kiểm thử; không publish.")
    else:
        warnings.append("Live candidate dùng các đoạn bổ sung có phạm vi thận trọng; mọi claim sản phẩm cụ thể phải bám evidence đã lưu.")
    if rules and rules.status != "APPROVED":
        warnings.append(f"Rule Pack status={rules.status}; cần owner review trước khi dùng candidate thật.")
    return Candidate(
        job_id=plan.job_id,
        original_hash=snapshot.content_hash,
        candidate_hash=hashlib.sha256(candidate_html.encode("utf-8")).hexdigest(),
        provenance=plan.provenance,
        original_html=original_html,
        candidate_html=candidate_html,
        changes=changes,
        diff=diff,
        protected_blocks=_protected_fragments(original_html),
        claims_evidence_map={change.change_id: change.evidence_ids for change in changes},
        allowed_metadata_patch={},
        publishable=plan.provenance == Provenance.LIVE and bool(original_html),
        warnings=warnings,
    )


def protected_fragments(html: str) -> list[str]:
    return _protected_fragments(html)

