"""Independent deterministic audit for Phase 2 candidates."""

from __future__ import annotations

import re
from html.parser import HTMLParser

from .agent1_framework import check_agent1_framework
from .content import paragraph_texts, duplicate_paragraphs, protected_fragments
from .content_drafts import WRONG_BRAND_CASING, has_template_prose
from .models import Audit, AuditCheck, Candidate, OptimizationPlan, Provenance, ResearchReport, RulePack, utc_now


class _HtmlProbe(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.errors: list[str] = []
        self.open_tags: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        if tag.lower() not in {"meta", "img", "br", "hr", "input", "link"}:
            self.open_tags.append(tag.lower())

    def handle_startendtag(self, tag: str, attrs) -> None:  # noqa: ANN001
        return None

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self.open_tags:
            # HTML permits nested tags; remove the nearest matching item.
            index = len(self.open_tags) - 1 - self.open_tags[::-1].index(tag)
            del self.open_tags[index:]
        elif tag not in {"html", "head", "body"}:
            self.errors.append(f"closing tag không có opening tag: {tag}")


def audit_candidate(
    report: ResearchReport,
    plan: OptimizationPlan,
    candidate: Candidate,
    rules: RulePack | None = None,
    *,
    metadata: dict[str, str] | None = None,
    focus_keyword: str | None = None,
    check_framework: bool = False,
) -> Audit:
    evidence_ids = {item.evidence_id for item in report.evidence}
    checks: list[AuditCheck] = []

    hash_ok = not candidate.original_hash or candidate.original_hash == report.original.content_hash
    checks.append(AuditCheck("original-fingerprint", "Original fingerprint không đổi", hash_ok, "BLOCK", "Candidate original_hash phải khớp snapshot."))

    original_protected = protected_fragments(candidate.original_html)
    candidate_protected = protected_fragments(candidate.candidate_html)
    protected_ok = all(candidate_protected.count(fragment) >= original_protected.count(fragment) for fragment in original_protected)
    checks.append(AuditCheck("protected-blocks", "Protected CTA/media/shortcode giữ nguyên", protected_ok, "BLOCK", "So sánh fragment nguyên văn; candidate chỉ được append section mới."))

    refs_ok = all(reference in evidence_ids for change in candidate.changes for reference in change.evidence_ids)
    checks.append(AuditCheck("evidence-map", "Mọi thay đổi có evidence IDs", refs_ok, "BLOCK", "Evidence phải resolve trong evidence.json."))

    parser = _HtmlProbe()
    try:
        parser.feed(candidate.candidate_html)
        parser.close()
    except Exception as exc:  # noqa: BLE001
        parser.errors.append(str(exc))
    html_ok = not parser.errors and not parser.open_tags
    checks.append(AuditCheck("html-structure", "HTML parse/structure", html_ok, "BLOCK", "; ".join(parser.errors) or "HTML structure hợp lệ."))

    no_url_patch = not candidate.allowed_metadata_patch and candidate.original_html.count("canonical") == candidate.candidate_html.count("canonical")
    checks.append(AuditCheck("scope-preservation", "Không đổi metadata/URL ngoài scope", no_url_patch, "BLOCK", "Phase 2 chỉ patch section content, metadata allowlist rỗng."))

    candidate_text = re.sub(r"\s+", " ", candidate.candidate_html.casefold())
    copied_excerpts: list[str] = []
    for evidence in report.evidence:
        excerpt = re.sub(r"\s+", " ", str(evidence.excerpt or "").casefold()).strip()
        if evidence.evidence_type not in {"SERP_ORGANIC", "AIO_CITATION"} or len(excerpt.split()) < 10:
            continue
        if excerpt and excerpt in candidate_text:
            copied_excerpts.append(excerpt)
    no_copy = not copied_excerpts
    checks.append(AuditCheck(
        "originality-signal",
        "Không copy competitor prose",
        no_copy,
        "BLOCK",
        "Không phát hiện đoạn prose của nguồn được sao chép." if no_copy else "Candidate chứa excerpt trùng với evidence nguồn.",
    ))

    repeated = set(duplicate_paragraphs(candidate.candidate_html))
    new_paragraphs = {text for change in candidate.changes for text in paragraph_texts(change.proposed_html)}
    duplicated_new = sorted(repeated & new_paragraphs)
    checks.append(AuditCheck(
        "no-duplicate-prose",
        "Section mới không lặp đoạn văn",
        not duplicated_new,
        "BLOCK",
        "Không có đoạn văn mới bị lặp trong candidate." if not duplicated_new else f"{len(duplicated_new)} đoạn văn mới bị lặp: {duplicated_new[0][:80]}…",
    ))

    if candidate.provenance != Provenance.FIXTURE:
        templated = [change.section_id for change in candidate.changes if has_template_prose(change.proposed_html)]
        checks.append(AuditCheck(
            "no-template-prose",
            "Không dùng đoạn văn mẫu",
            not templated,
            "BLOCK",
            "Section mới không chứa câu mẫu." if not templated else f"Section dùng câu mẫu: {templated}",
        ))
        # Original [caption] blocks are protected (kept verbatim, DECISIONS 68);
        # their casing is an AGENT1_FRAMEWORK warning to fix in Media, not here.
        miscased = [
            change.section_id
            for change in candidate.changes
            if WRONG_BRAND_CASING.search(re.sub(r"<[^>]+>", " ", re.sub(r"\[caption\b.*?\[/caption\]", " ", change.proposed_html, flags=re.IGNORECASE | re.DOTALL)))
        ]
        checks.append(AuditCheck(
            "brand-casing",
            "Tên thương hiệu viết FUWA3E",
            not miscased,
            "BLOCK",
            "Đúng." if not miscased else f"Sai cách viết thương hiệu: {miscased}",
        ))

    focus = re.sub(r"\s+", " ", str(focus_keyword or "").split(",", 1)[0]).strip().casefold()
    if focus:
        values = metadata or {}
        metadata_ok = all(
            focus in re.sub(r"\s+", " ", str(values.get(field) or "")).casefold()
            for field in ("seo_title", "meta_description")
        )
        checks.append(AuditCheck(
            "focus-keyword-metadata",
            "Focus Keyword trong Title/Description",
            metadata_ok,
            "BLOCK",
            "Focus Keyword primary có trong cả SEO Title và Meta Description." if metadata_ok else "Focus Keyword primary thiếu trong SEO Title hoặc Meta Description.",
        ))

    framework_warnings: list[str] = []
    if check_framework:
        # DECISIONS 68: the whole optimized post must match the Agent 1 frame.
        issues = check_agent1_framework(candidate.candidate_html, primary_keyword=str(focus_keyword or "").split(",", 1)[0])
        blocking = [f"{issue.code}: {issue.message}" for issue in issues if issue.severity == "BLOCK"]
        framework_warnings = [f"AGENT1_FRAMEWORK {issue.code}: {issue.message}" for issue in issues if issue.severity != "BLOCK"]
        checks.append(AuditCheck(
            "agent1-framework",
            "Toàn bài đạt khung Agent 1 (Sapo, mục lục, đoạn dẫn H2, đoạn ngắn, từ khóa, Kết luận cuối bài, số từ)",
            not blocking,
            "BLOCK",
            "Đạt khung Agent 1." if not blocking else " | ".join(blocking),
        ))

    forbidden_hits = []
    if rules:
        candidate_text = candidate.candidate_html.casefold()
        forbidden_hits = [term for term in rules.forbidden_terms if term and not term.startswith("YOUR_") and term.casefold() in candidate_text]
    checks.append(AuditCheck("rule-forbidden-terms", "Không dùng forbidden terms/claims", not forbidden_hits, "BLOCK", f"Forbidden hits: {forbidden_hits}" if forbidden_hits else "Không phát hiện forbidden term trong candidate."))

    hard_failures = [check.check_id for check in checks if not check.passed and check.severity == "BLOCK"]
    scores = {
        "Search Intent": 20.0 if report.intent else 0.0,
        "Content GAP Coverage": 20.0 if not candidate.changes or refs_ok else 0.0,
        "Content Quality & Unique Value": 10.0 if candidate.changes else 15.0,
        "Factual accuracy & E-E-A-T": 15.0 if refs_ok else 0.0,
        "Semantic SEO": 10.0 if candidate.changes or not plan.actions else 0.0,
        "SEO On-page": 10.0 if no_url_patch else 0.0,
        "AI Overview readiness": 5.0 if any(item.status.value in {"AVAILABLE", "PARTIAL"} for item in report.ai_overview) else 0.0,
        "Internal Link": 5.0,
    }
    total = sum(scores.values())
    threshold = rules.min_audit_score if rules else 90
    verdict = "BLOCKED" if hard_failures else ("PASS" if total >= threshold else "REPAIR")
    warnings = [*candidate.warnings, *framework_warnings]
    publish_ready = verdict == "PASS" and candidate.provenance == Provenance.LIVE and not hard_failures and (rules is None or rules.status == "APPROVED")
    hard_gates = list(hard_failures)
    if candidate.provenance == Provenance.FIXTURE:
        hard_gates.append("FIXTURE_NOT_PUBLISHABLE")
        warnings.append("Audit chất lượng có thể PASS, nhưng candidate fixture không đủ điều kiện publish.")
    if rules and rules.status != "APPROVED":
        hard_gates.append("RULE_PACK_NOT_APPROVED")
        warnings.append("Rule Pack chưa ở trạng thái APPROVED; không đủ điều kiện publish.")
    if not publish_ready:
        warnings.append("Phase 2 không có quyền CMS write; publish_ready=false.")
    return Audit(
        job_id=report.job_id,
        rubric_version="phase2-rubric-v1",
        generated_at=utc_now(),
        provenance=candidate.provenance,
        scores=scores,
        total_score=total,
        checks=checks,
        hard_gates=hard_gates,
        verdict=verdict,
        publish_ready=publish_ready,
        required_repairs=[check.details for check in checks if not check.passed],
        warnings=warnings,
        status="AUDIT_PASSED" if verdict == "PASS" else verdict,
    )

