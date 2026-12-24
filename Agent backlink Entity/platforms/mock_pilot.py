"""In-memory pilot adapter for Phase 6; it never contacts a platform."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from core.reconciliation import RemoteObservation
from core.models import VisibilityStatus


class MockTimeoutBeforeCreate(RuntimeError):
    pass


class MockUnknownAfterCreate(RuntimeError):
    def __init__(self, remote_object_id: str) -> None:
        super().__init__("mock timeout after create")
        self.remote_object_id = remote_object_id


class MockRateLimit(RuntimeError):
    pass


@dataclass(frozen=True)
class MockCreateReceipt:
    remote_object_id: str
    status: str = "ACKNOWLEDGED"


class MockPilotAdapter:
    """A deterministic local store used to exercise orchestrator guards."""

    def __init__(self, failure_mode: str | None = None, visibility: VisibilityStatus = VisibilityStatus.AUTHENTICATED_ONLY) -> None:
        self.failure_mode = failure_mode
        self.visibility = visibility
        self.create_calls = 0
        self.readback_calls = 0
        self._records: dict[str, dict[str, Any]] = {}

    def create(self, payload: Mapping[str, Any], context: Any) -> MockCreateReceipt:
        self.create_calls += 1
        if self.failure_mode == "timeout_before_create":
            raise MockTimeoutBeforeCreate("mock timeout before create")
        if self.failure_mode == "rate_limit":
            raise MockRateLimit("mock 429")
        remote_id = f"mock_{context.idempotency_key[-16:]}"
        self._records[remote_id] = {
            "account_id": payload["account_id"],
            "placement_id": payload["placement_id"],
            "payload_hash": payload["payload_hash"],
            "target_url": payload.get("target_url"),
            "visibility": self.visibility,
        }
        if self.failure_mode == "timeout_after_create":
            raise MockUnknownAfterCreate(remote_id)
        return MockCreateReceipt(remote_id)

    def readback(self, remote_object_id: str) -> RemoteObservation | None:
        self.readback_calls += 1
        if self.failure_mode == "readback_404":
            return None
        record = self._records.get(remote_object_id)
        if record is None:
            return None
        if self.failure_mode == "mismatch_readback":
            record = dict(record)
            record["payload_hash"] = "mismatch"
        return RemoteObservation(
            remote_object_id=remote_object_id,
            account_id=record["account_id"],
            placement_id=record["placement_id"],
            payload_hash=record["payload_hash"],
            target_url=record["target_url"],
            visibility=record["visibility"],
            public_url=f"https://mock.invalid/{remote_object_id}" if record["visibility"] == VisibilityStatus.PUBLIC else None,
            fields_available=("account_id", "placement_id", "payload_hash", "target_url", "visibility"),
        )
