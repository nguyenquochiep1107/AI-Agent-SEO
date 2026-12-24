"""Typed, serialisable contracts shared by the Phase 0/1 workflow."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class StrEnum(str, Enum):
    pass


class Provenance(StrEnum):
    FIXTURE = "FIXTURE"
    LIVE = "LIVE"
    MANUAL = "MANUAL"
    CODEX_WEB = "CODEX_WEB"


class ObservationStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    NOT_AVAILABLE = "NOT_AVAILABLE"
    PARTIAL = "PARTIAL"
    FETCH_FAILED = "FETCH_FAILED"
    NOT_REQUESTED = "NOT_REQUESTED"
    UNKNOWN = "UNKNOWN"


class CoverageStatus(StrEnum):
    ABSENT = "ABSENT"
    PARTIAL = "PARTIAL"
    ADEQUATE = "ADEQUATE"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class JobState(StrEnum):
    QUEUED = "QUEUED"
    VALIDATED = "VALIDATED"
    SNAPSHOTTED = "SNAPSHOTTED"
    RESEARCHED = "RESEARCHED"
    GAP_READY = "GAP_READY"
    PLAN_READY = "PLAN_READY"
    CANDIDATE_READY = "CANDIDATE_READY"
    AUDIT_PASSED = "AUDIT_PASSED"
    DRY_RUN_COMPLETE = "DRY_RUN_COMPLETE"
    INVALID_INPUT = "INVALID_INPUT"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


@dataclass(slots=True)
class ValidationIssue:
    row: int | None
    code: str
    message: str
    severity: str = "ERROR"
    field: str | None = None


@dataclass(slots=True)
class ArticleInput:
    row_number: int
    url: str
    primary_keyword: str
    secondary_keywords: list[str] = field(default_factory=list)
    site_id: str = "default"
    category: str | None = None
    priority: str | None = None
    conversion_goal: str | None = None
    locale: str = "vi-VN"
    device: str = "mobile"
    notes: str | None = None
    source_hash: str | None = None
    job_key: str | None = None


@dataclass(slots=True)
class ValidationReport:
    source_path: str
    source_sha256: str
    sheet: str | None
    headers: list[str]
    rows_seen: int
    valid_rows: int
    issues: list[ValidationIssue] = field(default_factory=list)
    articles: list[ArticleInput] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.valid_rows > 0 and not any(i.severity == "ERROR" for i in self.issues)


@dataclass(slots=True)
class PageSection:
    section_id: str
    heading: str
    level: int
    text: str


@dataclass(slots=True)
class PageSnapshot:
    snapshot_id: str
    requested_url: str
    final_url: str
    fetched_at: str
    status_code: int | None
    provenance: Provenance
    extraction_status: ObservationStatus
    content_hash: str | None
    raw_html: str | None
    title: str | None = None
    meta_description: str | None = None
    headings: list[str] = field(default_factory=list)
    sections: list[PageSection] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    protected_blocks: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass(slots=True)
class SerpResult:
    position: int
    url: str
    title: str
    snippet: str
    result_type: str = "organic"
    is_own_url: bool = False


@dataclass(slots=True)
class SerpSnapshot:
    snapshot_id: str
    query: str
    locale: str
    country: str
    device: str
    provider: str
    captured_at: str
    provenance: Provenance
    organic_results: list[SerpResult] = field(default_factory=list)
    excluded_features: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass(slots=True)
class AiCitation:
    url: str
    title: str | None = None
    locator: str | None = None


@dataclass(slots=True)
class AiOverviewSnapshot:
    snapshot_id: str
    query: str
    locale: str
    country: str
    device: str
    provider: str
    captured_at: str
    provenance: Provenance
    status: ObservationStatus
    answer_blocks: list[str] = field(default_factory=list)
    citations: list[AiCitation] = field(default_factory=list)
    topics: list[str] = field(default_factory=list)
    own_url_cited: bool | None = None
    error: str | None = None


@dataclass(slots=True)
class CompetitorObservation:
    url: str
    source_snapshot_id: str | None
    fetch_status: ObservationStatus
    provenance: Provenance
    rank_by_keyword: dict[str, list[int]] = field(default_factory=dict)
    headings: list[str] = field(default_factory=list)
    topics: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    questions: list[str] = field(default_factory=list)
    evidence_ids: list[str] = field(default_factory=list)
    weakness_notes: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass(slots=True)
class Evidence:
    evidence_id: str
    source_url: str
    snapshot_id: str | None
    evidence_type: str
    locator: str | None
    excerpt: str | None
    confidence: float
    provenance: Provenance
    verified: bool = False
    note: str | None = None


@dataclass(slots=True)
class IntentResult:
    keyword: str
    dominant_intent: str
    secondary_intents: list[str]
    confidence: float
    page_types: list[str]
    task: str
    in_scope: bool
    evidence_ids: list[str]
    rationale: str


@dataclass(slots=True)
class GapCell:
    dimension: str
    topic: str
    original: CoverageStatus
    competitors: CoverageStatus
    aio: CoverageStatus
    evidence_ids: list[str]
    note: str | None = None


@dataclass(slots=True)
class Gap:
    gap_id: str
    gap_type: str
    topic: str
    status: CoverageStatus
    priority: str
    priority_score: float
    evidence_ids: list[str]
    rationale: str
    recommended_action: str
    needs_review: bool = False


@dataclass(slots=True)
class ResearchReport:
    job_id: str
    generated_at: str
    mode: str
    provenance: Provenance
    input: ArticleInput
    original: PageSnapshot
    serp: list[SerpSnapshot]
    ai_overview: list[AiOverviewSnapshot]
    competitors: list[CompetitorObservation]
    evidence: list[Evidence]
    intent: list[IntentResult]
    gap_cells: list[GapCell]
    gaps: list[Gap]
    limitations: list[str]
    budget: dict[str, Any]
    warnings: list[str] = field(default_factory=list)
    status: str = "RESEARCHED"


@dataclass(slots=True)
class PlanAction:
    action_id: str
    action: str
    target_section: str
    rationale: str
    evidence_ids: list[str]
    gap_ids: list[str]
    priority: str
    expected_benefit: str
    risk: str
    acceptance_checks: list[str]
    protected: bool = False


@dataclass(slots=True)
class OptimizationPlan:
    job_id: str
    original_hash: str | None
    generated_at: str
    provenance: Provenance
    actions: list[PlanAction]
    protected_blocks: list[str]
    allowed_metadata: list[str]
    warnings: list[str]
    status: str = "PLAN_READY"


@dataclass(slots=True)
class CandidateChange:
    change_id: str
    action_id: str
    section_id: str
    action: str
    evidence_ids: list[str]
    original_excerpt: str
    proposed_html: str
    claim_status: str = "NEEDS_VERIFICATION"


@dataclass(slots=True)
class Candidate:
    job_id: str
    original_hash: str | None
    candidate_hash: str
    provenance: Provenance
    original_html: str
    candidate_html: str
    changes: list[CandidateChange]
    diff: str
    protected_blocks: list[str]
    claims_evidence_map: dict[str, list[str]]
    allowed_metadata_patch: dict[str, str]
    publishable: bool
    warnings: list[str]
    status: str = "CANDIDATE_READY"


@dataclass(slots=True)
class AuditCheck:
    check_id: str
    name: str
    passed: bool
    severity: str
    details: str
    evidence_ids: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Audit:
    job_id: str
    rubric_version: str
    generated_at: str
    provenance: Provenance
    scores: dict[str, float]
    total_score: float
    checks: list[AuditCheck]
    hard_gates: list[str]
    verdict: str
    publish_ready: bool
    required_repairs: list[str]
    warnings: list[str]
    status: str = "AUDIT_PASSED"


@dataclass(slots=True)
class RulePack:
    pack_id: str
    status: str
    source_dir: str
    schema_version: str
    locale: str
    allowed_actions: list[str]
    protected_fields: list[str]
    allowed_metadata_fields: list[str]
    preserve_blocks: list[str]
    forbidden_terms: list[str]
    high_risk_categories: list[str]
    require_evidence_for_new_claims: bool
    require_primary_source_for_high_risk: bool
    allow_full_rewrite: bool
    allow_fixture_candidate: bool
    min_audit_score: int
    max_repairs: int
    brand_name: str
    voice: str
    audience: str
    cta_policy: str
    edit_mode: str = "MINIMAL_DIFF"
    min_numeric_evidence: int = 2
    require_numeric_evidence: bool = True
    require_external_numeric_evidence: bool = True
    min_external_numeric_sources: int = 2
    max_content_shrink_ratio_before_review: float = 0.25
    warnings: list[str] = field(default_factory=list)


def to_jsonable(value: Any) -> Any:
    """Convert contracts to stable JSON-compatible values."""

    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return {key: to_jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(item) for item in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value

