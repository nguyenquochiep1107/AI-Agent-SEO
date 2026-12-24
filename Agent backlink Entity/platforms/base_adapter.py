"""Typed adapter boundary with no live HTTP implementation.

This module intentionally cannot publish. Phase 4 will add read-only adapters
after account, permission, policy and readback evidence is supplied.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping, Protocol

from core.models import ALLOWED_PLATFORMS, CapabilityStatus, VisibilityStatus


ALLOWED_PLATFORM_KEYS = frozenset(ALLOWED_PLATFORMS)


class Operation(str, Enum):
    VALIDATE_ACCOUNT = "validate_account"
    VALIDATE_PLACEMENT = "validate_placement"
    RENDER_CONTENT = "render_content"
    PREFLIGHT = "preflight"
    CREATE_DRAFT = "create_draft"
    PUBLISH = "publish"
    SCHEDULE = "schedule"
    READBACK = "readback"
    RECONCILE = "reconcile"
    DETECT_VISIBILITY = "detect_removed_or_hidden_post"


class ErrorKind(str, Enum):
    AUTH = "AUTH"
    PERMISSION = "PERMISSION"
    VALIDATION = "VALIDATION"
    POLICY = "POLICY"
    RATE_LIMIT = "RATE_LIMIT"
    TRANSPORT = "TRANSPORT"
    UNKNOWN_OUTCOME = "UNKNOWN_OUTCOME"
    READBACK_MISMATCH = "READBACK_MISMATCH"
    MODERATION = "MODERATION"


@dataclass(frozen=True)
class Capability:
    status: CapabilityStatus
    reason: str
    evidence_url: str | None = None
    checked_at: str | None = None


@dataclass(frozen=True)
class CapabilityManifest:
    platform: str
    object_model: str
    operations: Mapping[str, Capability]
    supports_public_verification: Capability
    supports_media: Capability
    supports_native_draft: Capability
    supports_native_schedule: Capability

    def __post_init__(self) -> None:
        if self.platform not in ALLOWED_PLATFORM_KEYS:
            raise ValueError(f"platform {self.platform!r} is outside the allowlist")

    def capability(self, operation: Operation | str) -> Capability:
        key = operation.value if isinstance(operation, Operation) else operation
        return self.operations.get(
            key,
            Capability(CapabilityStatus.NEEDS_REVIEW, "operation is not registered"),
        )


@dataclass(frozen=True)
class WriteContext:
    attempt_id: str
    instance_id: str
    revision: int
    payload_hash: str
    approval_id: str
    approval_scope: str
    idempotency_key: str
    correlation_id: str
    emergency_stop: bool = True


@dataclass(frozen=True)
class ValidationResult:
    status: CapabilityStatus
    reason: str
    details: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PreflightResult:
    status: CapabilityStatus
    reason: str
    errors: tuple[str, ...] = ()


@dataclass(frozen=True)
class WriteReceipt:
    status: CapabilityStatus
    remote_write_status: str
    reason: str
    attempt_id: str
    remote_object_id: str | None = None
    redacted_metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ReadbackResult:
    status: CapabilityStatus
    verification_status: str
    visibility_status: VisibilityStatus
    reason: str
    remote_object_id: str | None = None
    public_url: str | None = None
    limitation: str | None = None


@dataclass(frozen=True)
class ReconcileResult:
    status: CapabilityStatus
    outcome: str
    reason: str


class PlatformAdapter(Protocol):
    """Contract consumed by the orchestrator; implementations must be gated."""

    platform: str

    def capabilities(self) -> CapabilityManifest: ...

    def validate_account(self, account: Mapping[str, Any]) -> ValidationResult: ...

    def validate_placement(self, placement: Mapping[str, Any]) -> ValidationResult: ...

    def render_content(self, plan: Mapping[str, Any], draft: Mapping[str, Any]) -> Mapping[str, Any]: ...

    def preflight(self, payload: Mapping[str, Any], context: WriteContext | None) -> PreflightResult: ...

    def create_draft(self, payload: Mapping[str, Any], context: WriteContext) -> WriteReceipt: ...

    def publish(self, payload: Mapping[str, Any], context: WriteContext) -> WriteReceipt: ...

    def schedule(self, payload: Mapping[str, Any], context: WriteContext) -> WriteReceipt: ...

    def readback(self, remote_ref: Mapping[str, Any]) -> ReadbackResult: ...

    def reconcile(self, attempt: Mapping[str, Any]) -> ReconcileResult: ...

    def detect_removed_or_hidden_post(self, remote_ref: Mapping[str, Any]) -> ReadbackResult: ...


class ContractOnlyAdapter:
    """Safe Phase 1 adapter that returns explicit gates and performs no I/O."""

    def __init__(self, platform: str, object_model: str) -> None:
        if platform not in ALLOWED_PLATFORM_KEYS:
            raise ValueError(f"platform {platform!r} is outside the allowlist")
        self.platform = platform
        self.object_model = object_model

    def capabilities(self) -> CapabilityManifest:
        review = Capability(CapabilityStatus.NEEDS_REVIEW, "account, permission and readback evidence required in Phase 4")
        unsupported = Capability(CapabilityStatus.UNSUPPORTED, "live operation is not implemented in Phase 1")
        return CapabilityManifest(
            platform=self.platform,
            object_model=self.object_model,
            operations={
                Operation.VALIDATE_ACCOUNT.value: review,
                Operation.VALIDATE_PLACEMENT.value: review,
                Operation.RENDER_CONTENT.value: review,
                Operation.PREFLIGHT.value: review,
                Operation.CREATE_DRAFT.value: unsupported,
                Operation.PUBLISH.value: unsupported,
                Operation.SCHEDULE.value: unsupported,
                Operation.READBACK.value: review,
                Operation.RECONCILE.value: review,
                Operation.DETECT_VISIBILITY.value: review,
            },
            supports_public_verification=review,
            supports_media=review,
            supports_native_draft=unsupported,
            supports_native_schedule=unsupported,
        )

    def validate_account(self, account: Mapping[str, Any]) -> ValidationResult:
        return ValidationResult(CapabilityStatus.NEEDS_REVIEW, "account evidence is not verified")

    def validate_placement(self, placement: Mapping[str, Any]) -> ValidationResult:
        return ValidationResult(CapabilityStatus.NEEDS_REVIEW, "placement evidence is not verified")

    def render_content(self, plan: Mapping[str, Any], draft: Mapping[str, Any]) -> Mapping[str, Any]:
        raise NotImplementedError("platform renderers begin in Phase 3")

    def preflight(self, payload: Mapping[str, Any], context: WriteContext | None) -> PreflightResult:
        return PreflightResult(CapabilityStatus.NEEDS_REVIEW, "preflight is blocked until Phase 4 capability evidence")

    def _unsupported(self, context: WriteContext) -> WriteReceipt:
        return WriteReceipt(
            status=CapabilityStatus.UNSUPPORTED,
            remote_write_status="NOT_SENT",
            reason="No live adapter write is permitted in Phase 1",
            attempt_id=context.attempt_id,
        )

    def create_draft(self, payload: Mapping[str, Any], context: WriteContext) -> WriteReceipt:
        return self._unsupported(context)

    def publish(self, payload: Mapping[str, Any], context: WriteContext) -> WriteReceipt:
        return self._unsupported(context)

    def schedule(self, payload: Mapping[str, Any], context: WriteContext) -> WriteReceipt:
        return self._unsupported(context)

    def readback(self, remote_ref: Mapping[str, Any]) -> ReadbackResult:
        return ReadbackResult(
            status=CapabilityStatus.NEEDS_REVIEW,
            verification_status="UNKNOWN",
            visibility_status=VisibilityStatus.UNKNOWN,
            reason="readback contract requires Phase 4 account and API evidence",
            limitation="no network call made",
        )

    def reconcile(self, attempt: Mapping[str, Any]) -> ReconcileResult:
        return ReconcileResult(CapabilityStatus.NEEDS_REVIEW, "UNKNOWN", "no remote object contract is verified")

    def detect_removed_or_hidden_post(self, remote_ref: Mapping[str, Any]) -> ReadbackResult:
        return self.readback(remote_ref)


def build_contract_registry() -> dict[str, ContractOnlyAdapter]:
    models = {
        "pinterest": "board_pin",
        "linkedin": "member_or_organization_post",
        "threads": "container_published_thread",
        "x": "post",
        "tumblr": "blog_npf_post",
        "band": "band_post",
    }
    return {key: ContractOnlyAdapter(key, model) for key, model in models.items()}
