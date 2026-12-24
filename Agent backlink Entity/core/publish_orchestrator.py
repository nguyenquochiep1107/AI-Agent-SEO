"""Controlled mock-pilot orchestrator with durable intent and no blind retry."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from typing import Any, Mapping
import sqlite3

from .approval_manager import ApprovalCheck, ApprovalManager
from .database import transaction
from .draft_package import DraftPackage
from .idempotency import make_idempotency_key
from .models import RemoteWriteStatus, VerificationStatus, VisibilityStatus, canonical_hash, iso_utc
from .reconciliation import ExpectedRemoteRecord, ReconciliationEngine
from platforms.base_adapter import WriteContext
from platforms.mock_pilot import MockRateLimit, MockTimeoutBeforeCreate, MockUnknownAfterCreate


@dataclass(frozen=True)
class PilotConfig:
    mode: str
    platform: str
    account_id: str
    placement_id: str
    target_verified: bool = False
    placement_approved: bool = False
    capability_verified: bool = False
    readback_verified: bool = False
    policy_pass: bool = False
    cost_confirmed: bool = False
    quota_reserved: bool = False
    emergency_stop: bool = True
    live_action_approved: bool = False
    max_writes: int = 0
    approval_scope: str = "DRY_RUN_PUBLISH"


@dataclass(frozen=True)
class PreflightReport:
    status: str
    reason: str
    errors: tuple[str, ...] = ()
    approval: ApprovalCheck | None = None


@dataclass(frozen=True)
class PublishResult:
    status: str
    reason: str
    attempt_id: str | None
    idempotency_key: str | None
    remote_object_id: str | None
    remote_write_status: str
    verification_status: str
    visibility_status: str
    stop_remainder: bool
    readback_limitation: str | None = None


class PublishOrchestrator:
    def __init__(self, approval_manager: ApprovalManager | None = None, reconciliation: ReconciliationEngine | None = None) -> None:
        self.approval_manager = approval_manager or ApprovalManager()
        self.reconciliation = reconciliation or ReconciliationEngine()
        self._lock = Lock()

    def preflight(self, connection: sqlite3.Connection, package: DraftPackage, config: PilotConfig) -> PreflightReport:
        approval = self.approval_manager.check(connection, package.instance_id, package.revision, package.payload_hash)
        errors: list[str] = []
        if config.mode != "MOCK":
            errors.append("LIVE_OR_SANDBOX_ADAPTER_NOT_ENABLED_IN_LOCAL_PHASE")
        if package.platform != config.platform:
            errors.append("PLATFORM_MISMATCH")
        if package.account_id != config.account_id:
            errors.append("ACCOUNT_MISMATCH")
        if package.placement_id != config.placement_id:
            errors.append("PLACEMENT_MISMATCH")
        if package.qa_status != "PASS":
            errors.append("QA_NOT_PASS")
        if not config.target_verified:
            errors.append("TARGET_NOT_VERIFIED")
        if not config.placement_approved:
            errors.append("PLACEMENT_NOT_APPROVED")
        if not config.capability_verified:
            errors.append("CAPABILITY_NOT_VERIFIED")
        if not config.readback_verified:
            errors.append("READBACK_NOT_VERIFIED")
        if not config.policy_pass:
            errors.append("POLICY_NOT_PASS")
        if not config.cost_confirmed:
            errors.append("COST_NOT_CONFIRMED")
        if not config.quota_reserved:
            errors.append("QUOTA_NOT_RESERVED")
        if config.emergency_stop:
            errors.append("EMERGENCY_STOP_ACTIVE")
        if not config.live_action_approved and config.mode == "LIVE":
            errors.append("LIVE_ACTION_APPROVAL_REQUIRED")
        if config.max_writes != 0:
            errors.append("MOCK_PILOT_MAX_WRITES_MUST_BE_ZERO")
        if approval.status != "APPROVED":
            errors.append(approval.reason)
        if errors:
            return PreflightReport("BLOCKED", "PREFLIGHT_BLOCKED", tuple(sorted(set(errors))), approval)
        return PreflightReport("PASS", "MOCK_PREFLIGHT_PASS", (), approval)

    def execute(self, connection: sqlite3.Connection, package: DraftPackage, config: PilotConfig, adapter: Any) -> PublishResult:
        preflight = self.preflight(connection, package, config)
        if preflight.status != "PASS":
            return PublishResult("BLOCKED", preflight.reason, None, None, None, RemoteWriteStatus.NOT_SENT.value, VerificationStatus.NOT_CHECKED.value, VisibilityStatus.UNKNOWN.value, True, ";".join(preflight.errors))
        idempotency_key = make_idempotency_key(package.instance_id, package.revision, package.payload_hash)
        with self._lock:
            existing = connection.execute(
                "SELECT attempt_id,remote_write_status,verification_status FROM publish_attempts WHERE idempotency_key=?",
                (idempotency_key,),
            ).fetchone()
            if existing:
                return PublishResult("DUPLICATE_BLOCKED", "IDEMPOTENCY_KEY_ALREADY_ATTEMPTED", existing[0], idempotency_key, None, existing[1], existing[2], VisibilityStatus.UNKNOWN.value, True)
            attempt_id = f"attempt_{canonical_hash({'instance_id': package.instance_id, 'revision': package.revision, 'payload_hash': package.payload_hash})[:24]}"
            intent_hash = canonical_hash({"package_hash": package.package_hash, "config": {"platform": config.platform, "account_id": config.account_id, "placement_id": config.placement_id, "mode": config.mode}})
            with transaction(connection):
                connection.execute(
                    "INSERT INTO publish_attempts(attempt_id,instance_id,idempotency_key,request_intent_hash,remote_write_status,verification_status,writeback_status,correlation_id,error_kind) VALUES (?,?,?,?,?,?,?,?,?)",
                    (attempt_id, package.instance_id, idempotency_key, intent_hash, RemoteWriteStatus.INTENT_RECORDED.value, VerificationStatus.NOT_CHECKED.value, "NOT_REQUIRED", attempt_id, None),
                )
            context = WriteContext(attempt_id, package.instance_id, package.revision, package.payload_hash, preflight.approval.approval_id or "", config.approval_scope, idempotency_key, attempt_id, config.emergency_stop)
            adapter_payload = {
                "platform": package.platform,
                "account_id": package.account_id,
                "placement_id": package.placement_id,
                "payload_hash": package.payload_hash,
                "target_url": package.target_url,
                "payload": package.payload,
            }
            expected = ExpectedRemoteRecord(package.platform, package.account_id, package.placement_id, package.payload_hash, package.target_url, package.link_mode)
            try:
                receipt = adapter.create(adapter_payload, context)
            except MockUnknownAfterCreate as exc:
                return self._handle_unknown(connection, package, config, adapter, attempt_id, idempotency_key, expected, exc.remote_object_id)
            except MockTimeoutBeforeCreate:
                self._update_attempt(connection, attempt_id, RemoteWriteStatus.UNKNOWN.value, VerificationStatus.UNKNOWN.value, "UNKNOWN_OUTCOME")
                return PublishResult("STOPPED", "UNKNOWN_OUTCOME_NO_BLIND_RETRY", attempt_id, idempotency_key, None, RemoteWriteStatus.UNKNOWN.value, VerificationStatus.UNKNOWN.value, VisibilityStatus.UNKNOWN.value, True)
            except MockRateLimit:
                self._update_attempt(connection, attempt_id, RemoteWriteStatus.NOT_SENT.value, VerificationStatus.NOT_CHECKED.value, "RATE_LIMIT")
                return PublishResult("STOPPED", "RATE_LIMIT_STOP", attempt_id, idempotency_key, None, RemoteWriteStatus.NOT_SENT.value, VerificationStatus.NOT_CHECKED.value, VisibilityStatus.UNKNOWN.value, True)
            except Exception as exc:
                self._update_attempt(connection, attempt_id, RemoteWriteStatus.UNKNOWN.value, VerificationStatus.UNKNOWN.value, "UNKNOWN_OUTCOME")
                return PublishResult("STOPPED", "UNEXPECTED_OUTCOME_NO_BLIND_RETRY", attempt_id, idempotency_key, None, RemoteWriteStatus.UNKNOWN.value, VerificationStatus.UNKNOWN.value, VisibilityStatus.UNKNOWN.value, True, type(exc).__name__)
            self._update_attempt(connection, attempt_id, RemoteWriteStatus.ACKNOWLEDGED.value, VerificationStatus.NOT_CHECKED.value, None)
            return self._readback_and_persist(connection, package, config, attempt_id, idempotency_key, expected, adapter, receipt.remote_object_id)

    def _handle_unknown(self, connection: sqlite3.Connection, package: DraftPackage, config: PilotConfig, adapter: Any, attempt_id: str, idempotency_key: str, expected: ExpectedRemoteRecord, remote_object_id: str | None) -> PublishResult:
        self._update_attempt(connection, attempt_id, RemoteWriteStatus.UNKNOWN.value, VerificationStatus.UNKNOWN.value, "UNKNOWN_OUTCOME")
        if not remote_object_id:
            return PublishResult("UNKNOWN", "UNKNOWN_OUTCOME_NO_KNOWN_ID", attempt_id, idempotency_key, None, RemoteWriteStatus.UNKNOWN.value, VerificationStatus.UNKNOWN.value, VisibilityStatus.UNKNOWN.value, True)
        reconciliation = self._mock_safe_reconciliation(config, self.reconciliation.reconcile_unknown(expected, adapter, remote_object_id))
        self._persist_readback(connection, package, attempt_id, reconciliation)
        if reconciliation.status in {"AUTHENTICATED_ONLY", "PUBLIC_CONFIRMED"}:
            self._update_attempt(connection, attempt_id, RemoteWriteStatus.ACKNOWLEDGED.value, reconciliation.verification_status.value, None)
            return PublishResult("RECONCILED_NO_RETRY", reconciliation.reason, attempt_id, idempotency_key, remote_object_id, RemoteWriteStatus.ACKNOWLEDGED.value, reconciliation.verification_status.value, reconciliation.visibility_status.value, True, reconciliation.limitation)
        return PublishResult("UNKNOWN", reconciliation.reason, attempt_id, idempotency_key, remote_object_id, RemoteWriteStatus.UNKNOWN.value, reconciliation.verification_status.value, reconciliation.visibility_status.value, True, reconciliation.limitation)

    def _readback_and_persist(self, connection: sqlite3.Connection, package: DraftPackage, config: PilotConfig, attempt_id: str, idempotency_key: str, expected: ExpectedRemoteRecord, adapter: Any, remote_object_id: str) -> PublishResult:
        reconciliation = self._mock_safe_reconciliation(config, self.reconciliation.compare(expected, adapter.readback(remote_object_id)))
        self._persist_readback(connection, package, attempt_id, reconciliation)
        if reconciliation.status in {"AUTHENTICATED_ONLY", "PUBLIC_CONFIRMED"}:
            self._update_attempt(connection, attempt_id, RemoteWriteStatus.ACKNOWLEDGED.value, reconciliation.verification_status.value, None)
            return PublishResult(reconciliation.status, reconciliation.reason, attempt_id, idempotency_key, remote_object_id, RemoteWriteStatus.ACKNOWLEDGED.value, reconciliation.verification_status.value, reconciliation.visibility_status.value, True, reconciliation.limitation)
        self._update_attempt(connection, attempt_id, RemoteWriteStatus.ACKNOWLEDGED.value, reconciliation.verification_status.value, "READBACK_MISMATCH" if reconciliation.status == "MISMATCH" else "READBACK_UNKNOWN")
        return PublishResult("STOPPED", reconciliation.reason, attempt_id, idempotency_key, remote_object_id, RemoteWriteStatus.ACKNOWLEDGED.value, reconciliation.verification_status.value, reconciliation.visibility_status.value, True, reconciliation.limitation)

    @staticmethod
    def _update_attempt(connection: sqlite3.Connection, attempt_id: str, remote_write_status: str, verification_status: str, error_kind: str | None) -> None:
        connection.execute("UPDATE publish_attempts SET remote_write_status=?, verification_status=?, error_kind=? WHERE attempt_id=?", (remote_write_status, verification_status, error_kind, attempt_id))

    @staticmethod
    def _mock_safe_reconciliation(config: PilotConfig, reconciliation: Any) -> Any:
        if config.mode == "MOCK" and reconciliation.status == "PUBLIC_CONFIRMED":
            from .reconciliation import ReconciliationResult
            return ReconciliationResult(
                "AUTHENTICATED_ONLY",
                VerificationStatus.API_VERIFIED,
                VisibilityStatus.AUTHENTICATED_ONLY,
                "MOCK_ONLY_PUBLIC_VISIBILITY_NOT_EVIDENCE",
                reconciliation.remote_object_id,
                None,
                retry_allowed=False,
                limitation="MOCK_RESULT_CANNOT_PROVE_PUBLIC_VISIBILITY",
            )
        return reconciliation

    @staticmethod
    def _persist_readback(connection: sqlite3.Connection, package: DraftPackage, attempt_id: str, reconciliation: Any) -> None:
        with transaction(connection):
            if reconciliation.remote_object_id:
                connection.execute(
                    "INSERT OR REPLACE INTO remote_objects(remote_object_id,platform,object_type,account_id,placement_id,public_url,visibility) VALUES (?,?,?,?,?,?,?)",
                    (reconciliation.remote_object_id, package.platform, "mock_post", package.account_id, package.placement_id, reconciliation.public_url, reconciliation.visibility_status.value),
                )
            connection.execute(
                "INSERT INTO readbacks(readback_id,attempt_id,remote_object_id,verification_status,visibility_status,normalized_payload_hash,public_url,limitation) VALUES (?,?,?,?,?,?,?,?)",
                (f"readback_{attempt_id}", attempt_id, reconciliation.remote_object_id, reconciliation.verification_status.value, reconciliation.visibility_status.value, package.payload_hash, reconciliation.public_url, reconciliation.limitation),
            )
