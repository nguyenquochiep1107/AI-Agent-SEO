"""Readback comparison and unknown-outcome reconciliation for Phase 6."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .models import VerificationStatus, VisibilityStatus


@dataclass(frozen=True)
class ExpectedRemoteRecord:
    platform: str
    account_id: str
    placement_id: str
    payload_hash: str
    target_url: str | None
    link_mode: str


@dataclass(frozen=True)
class RemoteObservation:
    remote_object_id: str
    account_id: str | None
    placement_id: str | None
    payload_hash: str | None
    target_url: str | None
    visibility: VisibilityStatus
    public_url: str | None = None
    observed_at: str | None = None
    fields_available: tuple[str, ...] = ()


@dataclass(frozen=True)
class ReconciliationResult:
    status: str
    verification_status: VerificationStatus
    visibility_status: VisibilityStatus
    reason: str
    remote_object_id: str | None = None
    public_url: str | None = None
    retry_allowed: bool = False
    limitation: str | None = None


class ReconciliationEngine:
    def compare(self, expected: ExpectedRemoteRecord, observed: RemoteObservation | None) -> ReconciliationResult:
        if observed is None:
            return ReconciliationResult("UNKNOWN", VerificationStatus.UNKNOWN, VisibilityStatus.UNKNOWN, "READBACK_NOT_FOUND_OR_NOT_YET_VISIBLE", retry_allowed=False)
        if observed.remote_object_id.strip() == "":
            return ReconciliationResult("UNKNOWN", VerificationStatus.UNKNOWN, observed.visibility, "READBACK_ID_MISSING", retry_allowed=False)
        required = {
            "account_id": observed.account_id,
            "placement_id": observed.placement_id,
            "payload_hash": observed.payload_hash,
        }
        missing = tuple(sorted(name for name, value in required.items() if not value))
        if missing:
            return ReconciliationResult(
                "UNKNOWN",
                VerificationStatus.UNKNOWN,
                observed.visibility,
                "READBACK_FIELDS_UNAVAILABLE",
                observed.remote_object_id,
                observed.public_url,
                retry_allowed=False,
                limitation=",".join(missing),
            )
        mismatches = []
        if observed.account_id != expected.account_id:
            mismatches.append("ACCOUNT_MISMATCH")
        if observed.placement_id != expected.placement_id:
            mismatches.append("PLACEMENT_MISMATCH")
        if observed.payload_hash != expected.payload_hash:
            mismatches.append("PAYLOAD_HASH_MISMATCH")
        if expected.link_mode == "NO_LINK" and observed.target_url:
            mismatches.append("UNEXPECTED_TARGET_LINK")
        if expected.link_mode == "OPTIONAL" and observed.target_url not in {None, expected.target_url}:
            mismatches.append("TARGET_LINK_MISMATCH")
        if mismatches:
            return ReconciliationResult(
                "MISMATCH",
                VerificationStatus.MISMATCH,
                observed.visibility,
                ";".join(sorted(mismatches)),
                observed.remote_object_id,
                observed.public_url,
                retry_allowed=False,
            )
        if observed.visibility == VisibilityStatus.PUBLIC and observed.public_url:
            verification = VerificationStatus.PUBLIC_VERIFIED
            status = "PUBLIC_CONFIRMED"
        else:
            verification = VerificationStatus.API_VERIFIED
            status = "AUTHENTICATED_ONLY"
        return ReconciliationResult(
            status,
            verification,
            observed.visibility,
            "READBACK_MATCHED_EXPECTED_RECORD",
            observed.remote_object_id,
            observed.public_url,
            retry_allowed=False,
            limitation=None if status == "PUBLIC_CONFIRMED" else "PUBLIC_VISIBILITY_NOT_CONFIRMED",
        )

    def reconcile_unknown(self, expected: ExpectedRemoteRecord, adapter: Any, remote_object_id: str | None) -> ReconciliationResult:
        """Perform one bounded readback; never issue a second create request."""
        if not remote_object_id:
            return ReconciliationResult("UNKNOWN", VerificationStatus.UNKNOWN, VisibilityStatus.UNKNOWN, "NO_KNOWN_REMOTE_ID_NO_RETRY", retry_allowed=False)
        observation = adapter.readback(remote_object_id)
        return self.compare(expected, observation)
