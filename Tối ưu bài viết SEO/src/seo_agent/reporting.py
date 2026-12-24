"""Vietnamese, fixture-labelled report generation."""

from __future__ import annotations

from .models import Audit, Candidate, OptimizationPlan, ResearchReport, to_jsonable


def render_report(report: ResearchReport) -> str:
    input_item = report.input
    lines = [
        "# Báo cáo nghiên cứu SEO Content Optimization Agent",
        "",
        "> **FIXTURE / DRY-RUN:** Các SERP, AIO, competitor và GAP dưới đây là dữ liệu tổng hợp để kiểm thử. Không phải dữ liệu Google/website thật; không dùng để tuyên bố ranking hoặc traffic.",
        "",
        f"- Job: `{report.job_id}`",
        f"- URL: `{input_item.url}`",
        f"- Keyword chính: `{input_item.primary_keyword}`",
        f"- Keyword phụ: {', '.join(input_item.secondary_keywords) or 'không có'}",
        f"- Mode/provenance: `{report.mode}` / `{report.provenance.value}`",
        f"- Generated: `{report.generated_at}`",
        f"- Original extraction: `{report.original.extraction_status.value}`; content hash `{report.original.content_hash or 'missing'}`",
        "",
        "## Validation / scope",
        "",
        "Pipeline giữ URL hiện tại, chỉ nghiên cứu và không tạo URL/bài mới. Keyword lệch intent cần review; không tự publish.",
        "",
        "## SERP organic fixture",
        "",
    ]
    if not report.serp:
        lines.append("- Không có SERP snapshot; provider lỗi hoặc bị block. Không fallback ngầm.")
    for snapshot in report.serp:
        lines.append(f"### `{snapshot.query}` — {snapshot.locale}/{snapshot.country}/{snapshot.device}")
        lines.append("")
        for result in snapshot.organic_results:
            owner = " **OWN URL**" if result.is_own_url else ""
            lines.append(f"- Organic {result.position}: {result.url}{owner} — {result.title}")
        lines.append(f"- Excluded features: {', '.join(snapshot.excluded_features)}")
        lines.append("")
    lines.extend(["## AI Overview status", ""])
    for overview in report.ai_overview:
        citation_text = ", ".join(item.url for item in overview.citations) or "không có citation"
        lines.append(f"- `{overview.query}`: `{overview.status.value}`; citations: {citation_text}; own URL cited: `{overview.own_url_cited}`")
    lines.extend(["", "## Intent và keyword scope", ""])
    for item in report.intent:
        scope = "IN_SCOPE" if item.in_scope else "OUT_OF_SCOPE_REVIEW"
        lines.append(f"- `{item.keyword}` → `{item.dominant_intent}` ({scope}, confidence {item.confidence:.2f}); {item.rationale}")
    lines.extend(["", "## Content GAP matrix", "", "| Topic | Original | Competitors | AIO | Evidence |", "|---|---|---|---|---|"])
    for cell in report.gap_cells:
        lines.append(f"| {cell.topic} | {cell.original.value} | {cell.competitors.value} | {cell.aio.value} | {', '.join(cell.evidence_ids) or 'none'} |")
    lines.extend(["", "## Ưu tiên GAP", ""])
    if not report.gaps:
        lines.append("- Không phát hiện GAP có đủ evidence trong fixture.")
    for gap in report.gaps:
        review = "; cần review" if gap.needs_review else ""
        lines.append(f"- `{gap.priority}` `{gap.gap_type}` **{gap.topic}** ({gap.status.value}, score {gap.priority_score:.2f}{review}) — {gap.recommended_action}. Evidence: {', '.join(gap.evidence_ids) or 'none'}.")
    lines.extend(["", "## Competitor coverage", ""])
    for competitor in report.competitors:
        lines.append(f"- `{competitor.url}`: `{competitor.fetch_status.value}`; ranks={competitor.rank_by_keyword}; topics={', '.join(competitor.topics) or 'unknown'}.")
    lines.extend(["", "## Budget và giới hạn", ""])
    lines.append(f"- Budget ledger: `{report.budget}`; fixture cost expected = 0 USD.")
    for limitation in report.limitations:
        lines.append(f"- {limitation}")
    for warning in report.warnings:
        lines.append(f"- Warning: {warning}")
    lines.extend(["", "## Next action", "", "Chỉ sau khi có provider live đã được xác minh, credentials/budget và quyền phù hợp mới thực hiện live smoke test. Candidate/audit/CMS publish không được suy ra từ report này.", ""])
    return "\n".join(lines)


def report_summary(report: ResearchReport) -> dict[str, object]:
    payload = to_jsonable(report)
    return {
        "job_id": report.job_id,
        "status": report.status,
        "provenance": report.provenance.value,
        "url": report.input.url,
        "primary_keyword": report.input.primary_keyword,
        "serp_count": len(report.serp),
        "aio_statuses": [item.status.value for item in report.ai_overview],
        "competitor_count": len(report.competitors),
        "gap_count": len(report.gaps),
        "evidence_count": len(report.evidence),
        "full_report": payload,
    }


def render_optimization_report(report: ResearchReport, plan: OptimizationPlan, candidate: Candidate, audit: Audit) -> str:
    """Append Phase 2 decisions to the research report without claiming publish."""

    lines = [render_report(report).rstrip(), "", "## Phase 2 — Optimization plan", ""]
    lines.append(f"- Plan status: `{plan.status}`; actions: `{len(plan.actions)}`; protected blocks: `{', '.join(plan.protected_blocks)}`")
    for action in plan.actions:
        lines.append(f"- `{action.action}` `{action.target_section}` — {action.rationale} Evidence: {', '.join(action.evidence_ids) or 'none'}. Risk: {action.risk}")
    lines.extend(["", "## Candidate và diff", "", f"- Candidate hash: `{candidate.candidate_hash}`", f"- Changes: `{len(candidate.changes)}`", f"- Publishable: `{candidate.publishable}`", "- Candidate patch chỉ thêm section fixture, không sửa URL/metadata/protected blocks.", ""])
    lines.extend(["## Independent audit", "", f"- Rubric: `{audit.rubric_version}`", f"- Score: `{audit.total_score:.1f}/100`", f"- Verdict: `{audit.verdict}`", f"- Publish ready: `{audit.publish_ready}`", f"- Hard gates: `{', '.join(audit.hard_gates) or 'none'}`"])
    for check in audit.checks:
        lines.append(f"- {'PASS' if check.passed else 'FAIL'} `{check.name}` ({check.severity}): {check.details}")
    lines.extend(["", "Phase 2 dừng ở candidate/audit. Không có CMS write; fixture provenance không đủ điều kiện publish.", ""])
    return "\n".join(lines)

