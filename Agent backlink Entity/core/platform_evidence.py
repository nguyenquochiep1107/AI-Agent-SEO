"""Capability evidence matrix for the six read-only platform adapters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .models import ALLOWED_PLATFORMS, CapabilityStatus, canonical_hash


@dataclass(frozen=True)
class CapabilityEvidence:
    evidence_id: str
    platform: str
    account_id: str
    placement_id: str
    account_identity: str | None
    scopes: tuple[str, ...]
    supported_actions: tuple[str, ...]
    observed_actions: tuple[str, ...]
    cost_status: str
    readback_status: str
    public_visibility: str
    status: CapabilityStatus
    checked_at: str
    evidence_refs: tuple[str, ...] = ()
    policy_hash: str | None = None
    reason_codes: tuple[str, ...] = ()
    evidence_hash: str = ""
    skill_id: str = "S18"
    skill_version: str = "0.1.0"

    def __post_init__(self) -> None:
        if self.platform not in ALLOWED_PLATFORMS:
            raise ValueError(f"platform {self.platform!r} is outside the six-platform allowlist")
        if not self.evidence_hash:
            object.__setattr__(self, "evidence_hash", canonical_hash(self.to_dict(include_hash=False)))

    def to_dict(self, include_hash: bool = True) -> dict[str, Any]:
        value = {
            "evidence_id": self.evidence_id,
            "platform": self.platform,
            "account_id": self.account_id,
            "placement_id": self.placement_id,
            "account_identity": self.account_identity,
            "scopes": self.scopes,
            "supported_actions": self.supported_actions,
            "observed_actions": self.observed_actions,
            "cost_status": self.cost_status,
            "readback_status": self.readback_status,
            "public_visibility": self.public_visibility,
            "status": self.status.value,
            "checked_at": self.checked_at,
            "evidence_refs": self.evidence_refs,
            "policy_hash": self.policy_hash,
            "reason_codes": self.reason_codes,
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
        }
        if include_hash:
            value["evidence_hash"] = self.evidence_hash
        return value


@dataclass
class EvidenceMatrix:
    entries: dict[str, CapabilityEvidence] = field(default_factory=dict)

    def record(self, evidence: CapabilityEvidence) -> None:
        if evidence.platform in self.entries:
            raise ValueError(f"duplicate platform evidence for {evidence.platform}")
        self.entries[evidence.platform] = evidence

    def status_map(self) -> dict[str, str]:
        return {platform: evidence.status.value for platform, evidence in sorted(self.entries.items())}

    def pilot_candidates(self) -> tuple[str, ...]:
        return tuple(
            platform
            for platform, evidence in sorted(self.entries.items())
            if evidence.status == CapabilityStatus.SUPPORTED
            and evidence.account_id
            and evidence.placement_id
            and evidence.readback_status == "VERIFIED"
        )

    def to_dict(self) -> dict[str, Any]:
        return {platform: evidence.to_dict() for platform, evidence in sorted(self.entries.items())}
