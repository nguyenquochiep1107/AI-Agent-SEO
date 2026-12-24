"""Validated, dependency-light Phase 1 domain models.

The models intentionally use the standard library so the deny-by-default
foundation can be tested before optional Phase 1 dependencies are installed.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
from typing import Any, ClassVar, Mapping


ALLOWED_PLATFORMS = (
    "pinterest",
    "linkedin",
    "threads",
    "x",
    "tumblr",
    "band",
)


class ModelValidationError(ValueError):
    """Raised when a model violates a domain invariant."""


class CapabilityStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class WorkflowState(str, Enum):
    INPUT = "INPUT"
    TARGET_VERIFIED = "TARGET_VERIFIED"
    PLACEMENT_APPROVED = "PLACEMENT_APPROVED"
    DRAFT_READY = "DRAFT_READY"
    HUMAN_REVIEW = "HUMAN_REVIEW"
    APPROVED = "APPROVED"
    SCHEDULED_LOCAL = "SCHEDULED_LOCAL"
    PUBLISHING = "PUBLISHING"
    PUBLISHED_VERIFIED = "PUBLISHED_VERIFIED"
    MONITORING = "MONITORING"
    BLOCKED_TARGET = "BLOCKED_TARGET"
    BLOCKED_ACCOUNT = "BLOCKED_ACCOUNT"
    BLOCKED_PLACEMENT = "BLOCKED_PLACEMENT"
    COMMUNITY_RULES_REVIEW = "COMMUNITY_RULES_REVIEW"
    DUPLICATE_CONTENT = "DUPLICATE_CONTENT"
    LINK_NEEDS_REVIEW = "LINK_NEEDS_REVIEW"
    RATE_LIMITED = "RATE_LIMITED"
    API_PERMISSION_REQUIRED = "API_PERMISSION_REQUIRED"
    MODERATION_PENDING = "MODERATION_PENDING"
    PUBLISH_FAILED = "PUBLISH_FAILED"
    READBACK_FAILED = "READBACK_FAILED"
    POST_REMOVED = "POST_REMOVED"
    WRITEBACK_PENDING = "WRITEBACK_PENDING"
    APPROVAL_EXPIRED = "APPROVAL_EXPIRED"
    APPROVAL_REVOKED = "APPROVAL_REVOKED"
    POLICY_NEEDS_REVIEW = "POLICY_NEEDS_REVIEW"
    PUBLISH_OUTCOME_UNKNOWN = "PUBLISH_OUTCOME_UNKNOWN"
    READBACK_MISMATCH = "READBACK_MISMATCH"
    CANCELLED = "CANCELLED"
    VISIBILITY_UNKNOWN = "VISIBILITY_UNKNOWN"


class RemoteWriteStatus(str, Enum):
    NOT_SENT = "NOT_SENT"
    INTENT_RECORDED = "INTENT_RECORDED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    UNKNOWN = "UNKNOWN"
    FAILED_CONFIRMED = "FAILED_CONFIRMED"


class VerificationStatus(str, Enum):
    NOT_CHECKED = "NOT_CHECKED"
    API_VERIFIED = "API_VERIFIED"
    PUBLIC_VERIFIED = "PUBLIC_VERIFIED"
    UNKNOWN = "UNKNOWN"
    MISMATCH = "MISMATCH"
    FAILED = "FAILED"


class VisibilityStatus(str, Enum):
    UNKNOWN = "UNKNOWN"
    PUBLIC = "PUBLIC"
    AUTHENTICATED_ONLY = "AUTHENTICATED_ONLY"
    PRIVATE = "PRIVATE"
    COMMUNITY_ONLY = "COMMUNITY_ONLY"
    PENDING_MODERATION = "PENDING_MODERATION"
    RESTRICTED = "RESTRICTED"
    REMOVED_CONFIRMED = "REMOVED_CONFIRMED"


class WritebackStatus(str, Enum):
    NOT_REQUIRED = "NOT_REQUIRED"
    PENDING = "PENDING"
    SYNCED = "SYNCED"
    CONFLICT = "CONFLICT"
    FAILED = "FAILED"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_utc(value: datetime | None = None) -> str:
    value = value or utc_now()
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def canonical_hash(value: Any) -> str:
    """Return a stable SHA-256 for a JSON-compatible payload."""

    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _required(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ModelValidationError(f"{field_name} must be a non-empty string")
    return value.strip()


def _platform(value: str) -> str:
    value = _required(value, "platform")
    if value not in ALLOWED_PLATFORMS:
        raise ModelValidationError(f"platform {value!r} is outside the six-platform allowlist")
    return value


@dataclass(frozen=True)
class BrandEntity:
    entity_id: str
    brand: str
    official_url: str
    language: str = "vi"
    description: str = ""
    created_at: str = field(default_factory=iso_utc)

    def __post_init__(self) -> None:
        _required(self.entity_id, "entity_id")
        _required(self.brand, "brand")
        _required(self.official_url, "official_url")


@dataclass(frozen=True)
class SourceEvidence:
    evidence_id: str
    source_url: str
    title: str = ""
    evidence_type: str = "URL"
    excerpt_hash: str | None = None
    verified_at: str | None = None

    def __post_init__(self) -> None:
        _required(self.evidence_id, "evidence_id")
        _required(self.source_url, "source_url")


@dataclass(frozen=True)
class Campaign:
    campaign_id: str
    entity_id: str
    objective: str
    timezone: str = "Asia/Ho_Chi_Minh"
    start_date: str | None = None
    end_date: str | None = None
    enabled: bool = False
    quota_id: str | None = None
    budget_minor: int = 0

    def __post_init__(self) -> None:
        _required(self.campaign_id, "campaign_id")
        _required(self.entity_id, "entity_id")
        _required(self.objective, "objective")
        if self.budget_minor < 0:
            raise ModelValidationError("budget_minor cannot be negative")


@dataclass(frozen=True)
class Target:
    target_id: str
    input_url: str
    topic: str = ""
    link_policy: str = "OPTIONAL"
    canonical_url: str | None = None
    final_url: str | None = None
    status: str = "UNVERIFIED"
    checked_at: str | None = None

    def __post_init__(self) -> None:
        _required(self.target_id, "target_id")
        _required(self.input_url, "input_url")


@dataclass(frozen=True)
class Account:
    account_id: str
    platform: str
    account_ref: str
    owner: str
    auth_ref: str | None = None
    owner_supplied_url: str | None = None
    remote_account_id: str | None = None
    enabled: bool = False
    permission_status: str = "NEEDS_REVIEW"
    policy_status: str = "NEEDS_REVIEW"

    def __post_init__(self) -> None:
        _required(self.account_id, "account_id")
        _platform(self.platform)
        _required(self.account_ref, "account_ref")
        _required(self.owner, "owner")
        if self.enabled and self.permission_status != "VERIFIED":
            raise ModelValidationError("an enabled account requires VERIFIED permission_status")


@dataclass(frozen=True)
class Placement:
    placement_id: str
    account_id: str
    platform: str
    placement_type: str
    owner_supplied_url: str | None = None
    remote_id: str | None = None
    visibility: VisibilityStatus = VisibilityStatus.UNKNOWN
    approval: str = "NEEDS_REVIEW"
    rules_url: str | None = None

    def __post_init__(self) -> None:
        _required(self.placement_id, "placement_id")
        _required(self.account_id, "account_id")
        _platform(self.platform)
        _required(self.placement_type, "placement_type")


@dataclass(frozen=True)
class Angle:
    angle_id: str
    target_id: str
    audience: str
    purpose: str
    format: str
    evidence_id: str | None = None

    def __post_init__(self) -> None:
        for name, value in (("angle_id", self.angle_id), ("target_id", self.target_id), ("audience", self.audience), ("purpose", self.purpose), ("format", self.format)):
            _required(value, name)


@dataclass(frozen=True)
class PostPlan:
    instance_id: str
    campaign_id: str
    platform: str
    account_id: str
    placement_id: str
    angle_id: str
    target_id: str | None = None
    link_mode: str = "NO_LINK"
    due_at: str | None = None
    revision: int = 1
    state: WorkflowState = WorkflowState.INPUT

    def __post_init__(self) -> None:
        _required(self.instance_id, "instance_id")
        _platform(self.platform)
        for name, value in (("campaign_id", self.campaign_id), ("account_id", self.account_id), ("placement_id", self.placement_id), ("angle_id", self.angle_id)):
            _required(value, name)
        if self.revision < 1:
            raise ModelValidationError("revision must be at least 1")


@dataclass(frozen=True)
class ContentRevision:
    revision_id: str
    instance_id: str
    revision: int
    payload: Mapping[str, Any]
    payload_hash: str
    qa_status: str = "NOT_RUN"
    created_at: str = field(default_factory=iso_utc)

    def __post_init__(self) -> None:
        _required(self.revision_id, "revision_id")
        _required(self.instance_id, "instance_id")
        expected = canonical_hash(dict(self.payload))
        if self.payload_hash != expected:
            raise ModelValidationError("payload_hash does not match canonical payload")


@dataclass(frozen=True)
class MediaAsset:
    asset_id: str
    path: str
    sha256: str
    mime_type: str
    license_status: str = "NEEDS_REVIEW"
    provenance: str = ""

    def __post_init__(self) -> None:
        for name, value in (("asset_id", self.asset_id), ("path", self.path), ("sha256", self.sha256), ("mime_type", self.mime_type)):
            _required(value, name)


@dataclass(frozen=True)
class Approval:
    approval_id: str
    instance_id: str
    revision: int
    decision: str
    reviewer: str
    approved_at: str | None
    expires_at: str | None
    payload_hash: str
    scope: str
    revoked_at: str | None = None

    def __post_init__(self) -> None:
        for name, value in (("approval_id", self.approval_id), ("instance_id", self.instance_id), ("decision", self.decision), ("reviewer", self.reviewer), ("payload_hash", self.payload_hash), ("scope", self.scope)):
            _required(value, name)


@dataclass(frozen=True)
class PublishAttempt:
    attempt_id: str
    instance_id: str
    idempotency_key: str
    request_intent_hash: str
    remote_write_status: RemoteWriteStatus = RemoteWriteStatus.NOT_SENT
    verification_status: VerificationStatus = VerificationStatus.NOT_CHECKED
    writeback_status: WritebackStatus = WritebackStatus.NOT_REQUIRED
    correlation_id: str | None = None
    error_kind: str | None = None

    def __post_init__(self) -> None:
        for name, value in (("attempt_id", self.attempt_id), ("instance_id", self.instance_id), ("idempotency_key", self.idempotency_key), ("request_intent_hash", self.request_intent_hash)):
            _required(value, name)


@dataclass(frozen=True)
class RemoteObject:
    remote_object_id: str
    platform: str
    object_type: str
    account_id: str
    placement_id: str | None = None
    public_url: str | None = None
    visibility: VisibilityStatus = VisibilityStatus.UNKNOWN

    def __post_init__(self) -> None:
        _required(self.remote_object_id, "remote_object_id")
        _platform(self.platform)
        _required(self.object_type, "object_type")
        _required(self.account_id, "account_id")


@dataclass(frozen=True)
class Readback:
    readback_id: str
    attempt_id: str
    remote_object_id: str | None
    verification_status: VerificationStatus
    visibility_status: VisibilityStatus
    normalized_payload_hash: str | None = None
    public_url: str | None = None
    limitation: str | None = None


@dataclass(frozen=True)
class AuditEvent:
    event_id: str
    correlation_id: str
    event_type: str
    state_from: str | None
    state_to: str | None
    reason: str
    occurred_at: str = field(default_factory=iso_utc)
    redacted_metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class QuotaReservation:
    reservation_id: str
    quota_id: str
    instance_id: str
    units: int = 1
    status: str = "RESERVED"

    def __post_init__(self) -> None:
        if self.units < 1:
            raise ModelValidationError("quota reservation units must be positive")


@dataclass(frozen=True)
class MonitoringCheck:
    check_id: str
    remote_object_id: str
    visibility_status: VisibilityStatus
    verification_status: VerificationStatus
    link_health: str = "UNKNOWN"
    checked_at: str = field(default_factory=iso_utc)
    next_check_at: str | None = None


@dataclass(frozen=True)
class SyncRevision:
    sync_id: str
    object_type: str
    object_id: str
    row_revision: int
    content_hash: str
    direction: str
    status: WritebackStatus = WritebackStatus.SYNCED


def model_to_dict(model: Any) -> dict[str, Any]:
    """Convert dataclasses and enums to JSON-safe values for audit/fixtures."""

    value = asdict(model)

    def normalize(item: Any) -> Any:
        if isinstance(item, Enum):
            return item.value
        if isinstance(item, dict):
            return {str(k): normalize(v) for k, v in item.items()}
        if isinstance(item, (list, tuple)):
            return [normalize(v) for v in item]
        return item

    return normalize(value)
