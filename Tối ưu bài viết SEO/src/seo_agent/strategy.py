"""Phase 2 strategy: turn evidence-backed GAPs into a bounded plan."""

from __future__ import annotations

from .models import CoverageStatus, OptimizationPlan, PlanAction, ResearchReport, RulePack, utc_now
from .security import sha256_text


def build_optimization_plan(report: ResearchReport, rules: RulePack | None = None) -> OptimizationPlan:
    actions: list[PlanAction] = []
    warnings: list[str] = []
    protected = [*report.original.protected_blocks, "url", "canonical", "indexability", "identity", "cta", "media", "shortcode"]
    if rules:
        protected.extend(rules.protected_fields)
        protected.extend(rules.preserve_blocks)
        warnings.extend(rules.warnings)

    for gap in report.gaps:
        if gap.status not in {CoverageStatus.ABSENT, CoverageStatus.PARTIAL} or gap.needs_review:
            warnings.append(f"Bỏ qua GAP cần review: {gap.topic} ({gap.status.value})")
            continue
        action = "ADD" if gap.status == CoverageStatus.ABSENT else "UPDATE"
        if rules and action not in rules.allowed_actions:
            warnings.append(f"Rule Pack không cho phép action {action}; bỏ qua GAP: {gap.topic}")
            continue
        action_id = "act_" + sha256_text(f"{report.job_id}|{gap.gap_id}|{action}")[:12]
        actions.append(
            PlanAction(
                action_id=action_id,
                action=action,
                target_section=f"gap:{gap.topic}",
                rationale=gap.rationale,
                evidence_ids=list(dict.fromkeys(gap.evidence_ids)),
                gap_ids=[gap.gap_id],
                priority=gap.priority,
                expected_benefit="Giả thuyết: tăng độ bao phủ nhu cầu người đọc; chưa phải cam kết ranking/traffic.",
                risk="Nội dung fixture và nguồn chưa được xác minh; cần biên tập/đối chiếu trước khi publish.",
                acceptance_checks=[
                    "Không thay đổi URL, identity hoặc protected blocks",
                    "Mọi claim mới phải map evidence đã verify",
                    "Giữ cấu trúc HTML/CTA/media/shortcode hiện có",
                ],
            )
        )

    actions.sort(key=lambda item: (0 if item.priority == "HIGH" else 1, item.action_id))
    if not actions:
        warnings.append("Không có GAP đủ điều kiện để tạo patch tự động; giữ nguyên candidate.")
    return OptimizationPlan(
        job_id=report.job_id,
        original_hash=report.original.content_hash,
        generated_at=utc_now(),
        provenance=report.provenance,
        actions=actions,
        protected_blocks=list(dict.fromkeys(protected)),
        allowed_metadata=list(rules.allowed_metadata_fields) if rules else [],
        warnings=warnings,
        status="PLAN_READY" if actions else "NO_CHANGE_NEEDED",
    )

