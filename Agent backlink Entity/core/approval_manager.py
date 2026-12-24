"""Exact-revision human approval and mock-only dry-run guards."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import sqlite3
from typing import Any, Iterable, Mapping

from .database import transaction
from .draft_package import DraftPackage, DraftStore
from .models import canonical_hash, iso_utc


class ApprovalError(ValueError):
    """Raised when an approval would violate an explicit review guard."""


@dataclass(frozen=True)
class ReviewResult:
    status: str
    reason: str
    instance_id: str
    revision: int
    payload_hash: str
    exact_text: str
    target_url: str | None
    account_id: str
    placement_id: str
    media_manifest: tuple[Mapping[str, Any], ...]
    qa_status: str
    preview_hash: str


@dataclass(frozen=True)
class ApprovalCheck:
    status: str
    reason: str
    approval_id: str | None = None
    instance_id: str | None = None
    revision: int | None = None
    payload_hash: str | None = None
    expires_at: str | None = None


@dataclass(frozen=True)
class DryRunResult:
    status: str
    remote_write_status: str
    reason: str
    approval_id: str | None
    instance_id: str
    revision: int
    payload_hash: str


class ApprovalManager:
    """Persist approval snapshots bound to an exact local draft revision."""

    def review(self, package: DraftPackage) -> ReviewResult:
        exact_text = str(package.payload.get("text", ""))
        if package.qa_status != "PASS":
            return ReviewResult("NEEDS_REVIEW", "QA_NOT_PASS", package.instance_id, package.revision, package.payload_hash, exact_text, package.target_url, package.account_id, package.placement_id, package.media_manifest, package.qa_status, package.payload_hash)
        if not exact_text.strip():
            return ReviewResult("FAIL", "TEXT_MISSING", package.instance_id, package.revision, package.payload_hash, exact_text, package.target_url, package.account_id, package.placement_id, package.media_manifest, package.qa_status, package.payload_hash)
        return ReviewResult("PASS", "READY_FOR_HUMAN_REVIEW", package.instance_id, package.revision, package.payload_hash, exact_text, package.target_url, package.account_id, package.placement_id, package.media_manifest, package.qa_status, package.payload_hash)

    def approve(
        self,
        connection: sqlite3.Connection,
        package: DraftPackage,
        reviewer: str,
        scope: str,
        expires_at: str,
        action: str = "DRY_RUN_PUBLISH",
        max_writes: int = 0,
        policy_snapshot_hash: str | None = None,
        placement_snapshot_hash: str | None = None,
        schedule_window_start: str | None = None,
        schedule_window_end: str | None = None,
    ) -> ApprovalCheck:
        if not reviewer.strip() or not scope.strip():
            raise ApprovalError("reviewer and approval scope are required")
        if reviewer.strip() == package.owner.strip():
            raise ApprovalError("SELF_APPROVAL_FORBIDDEN")
        if action not in {"LOCAL_REVIEW", "DRY_RUN_PUBLISH"}:
            raise ApprovalError("Phase 5 approval action must remain local or dry-run")
        if max_writes != 0:
            raise ApprovalError("Phase 5 cannot authorize remote writes")
        if _is_expired(expires_at):
            raise ApprovalError("APPROVAL_EXPIRY_INVALID")
        review = self.review(package)
        if review.status != "PASS":
            raise ApprovalError(review.reason)
        snapshot = {
            "instance_id": package.instance_id,
            "revision": package.revision,
            "payload_hash": package.payload_hash,
            "package_hash": package.package_hash,
            "action": action,
            "account_id": package.account_id,
            "placement_id": package.placement_id,
            "policy_snapshot_hash": policy_snapshot_hash,
            "placement_snapshot_hash": placement_snapshot_hash,
            "media_manifest_hash": canonical_hash(package.media_manifest),
            "schedule_window_start": schedule_window_start,
            "schedule_window_end": schedule_window_end,
            "max_writes": max_writes,
            "reviewer": reviewer.strip(),
            "scope": scope.strip(),
            "expires_at": expires_at,
        }
        approved_at = iso_utc()
        snapshot["approved_at"] = approved_at
        snapshot_hash = canonical_hash(snapshot)
        approval_id = f"approval_{snapshot_hash[:24]}"
        with transaction(connection):
            DraftStore().save(connection, package)
            try:
                connection.execute(
                    "INSERT INTO approvals(approval_id,instance_id,revision,decision,reviewer,approved_at,expires_at,payload_hash,scope) VALUES (?,?,?,?,?,?,?,?,?)",
                    (approval_id, package.instance_id, package.revision, "APPROVED", reviewer.strip(), approved_at, expires_at, package.payload_hash, scope.strip()),
                )
                connection.execute(
                    "INSERT INTO approval_snapshots(approval_id,instance_id,revision,payload_hash,action,account_id,placement_id,policy_snapshot_hash,placement_snapshot_hash,media_manifest_hash,schedule_window_start,schedule_window_end,max_writes,reviewer,decision,approved_at,expires_at,snapshot_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (approval_id, package.instance_id, package.revision, package.payload_hash, action, package.account_id, package.placement_id, policy_snapshot_hash, placement_snapshot_hash, snapshot["media_manifest_hash"], schedule_window_start, schedule_window_end, max_writes, reviewer.strip(), "APPROVED", approved_at, expires_at, json.dumps(snapshot, ensure_ascii=False, sort_keys=True)),
                )
            except sqlite3.IntegrityError as exc:
                raise ApprovalError("approval already exists for this exact instance/revision/payload") from exc
        return ApprovalCheck("APPROVED", "EXACT_REVISION_APPROVED", approval_id, package.instance_id, package.revision, package.payload_hash, expires_at)

    def bulk_approve(
        self,
        connection: sqlite3.Connection,
        packages: Iterable[DraftPackage],
        reviewer: str,
        scope: str,
        expires_at: str,
    ) -> tuple[ApprovalCheck, ...]:
        selected = tuple(packages)
        if not selected:
            raise ApprovalError("BULK_APPROVAL_REQUIRES_EXACT_NONEMPTY_LIST")
        if any(not package.instance_id or package.revision < 1 or not package.payload_hash for package in selected):
            raise ApprovalError("BULK_APPROVAL_ITEM_NOT_EXACT")
        return tuple(self.approve(connection, package, reviewer, scope, expires_at) for package in selected)

    def revoke(self, connection: sqlite3.Connection, approval_id: str, reviewer: str) -> ApprovalCheck:
        if not reviewer.strip():
            raise ApprovalError("revocation reviewer is required")
        row = connection.execute("SELECT instance_id,revision,payload_hash,expires_at,decision,revoked_at FROM approvals WHERE approval_id=?", (approval_id,)).fetchone()
        if not row:
            raise ApprovalError("approval not found")
        if row[4] != "APPROVED" or row[5]:
            return ApprovalCheck("REVOKED", "ALREADY_REVOKED", approval_id, row[0], row[1], row[2], row[3])
        revoked_at = iso_utc()
        with transaction(connection):
            connection.execute("UPDATE approvals SET decision='REVOKED', revoked_at=? WHERE approval_id=?", (revoked_at, approval_id))
            connection.execute("UPDATE approval_snapshots SET decision='REVOKED', revoked_at=? WHERE approval_id=?", (revoked_at, approval_id))
        return ApprovalCheck("REVOKED", "OWNER_REVOKED", approval_id, row[0], row[1], row[2], row[3])

    def check(self, connection: sqlite3.Connection, instance_id: str, revision: int, payload_hash: str) -> ApprovalCheck:
        row = connection.execute(
            "SELECT approval_id,revision,payload_hash,decision,expires_at,revoked_at FROM approvals WHERE instance_id=? ORDER BY revision DESC, approved_at DESC LIMIT 1",
            (instance_id,),
        ).fetchone()
        if not row:
            return ApprovalCheck("DENIED", "APPROVAL_MISSING", instance_id=instance_id, revision=revision, payload_hash=payload_hash)
        if row[1] != revision or row[2] != payload_hash:
            return ApprovalCheck("DENIED", "APPROVAL_REVISION_OR_HASH_MISMATCH", row[0], instance_id, revision, payload_hash, row[4])
        if row[5] or row[3] == "REVOKED":
            return ApprovalCheck("DENIED", "APPROVAL_REVOKED", row[0], instance_id, revision, payload_hash, row[4])
        if _is_expired(row[4]):
            return ApprovalCheck("DENIED", "APPROVAL_EXPIRED", row[0], instance_id, revision, payload_hash, row[4])
        if row[3] != "APPROVED":
            return ApprovalCheck("DENIED", "APPROVAL_NOT_APPROVED", row[0], instance_id, revision, payload_hash, row[4])
        return ApprovalCheck("APPROVED", "APPROVAL_CURRENT", row[0], instance_id, revision, payload_hash, row[4])

    def dry_run_publish(self, connection: sqlite3.Connection, package: DraftPackage) -> DryRunResult:
        check = self.check(connection, package.instance_id, package.revision, package.payload_hash)
        if check.status != "APPROVED":
            return DryRunResult("DENIED", "NOT_SENT", check.reason, check.approval_id, package.instance_id, package.revision, package.payload_hash)
        return DryRunResult("READY_LOCAL_ONLY", "NOT_SENT", "DRY_RUN_NO_REMOTE_CALL", check.approval_id, package.instance_id, package.revision, package.payload_hash)


def _is_expired(value: str | None) -> bool:
    if not value:
        return True
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return True
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed <= datetime.now(timezone.utc)
