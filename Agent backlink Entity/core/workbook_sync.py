"""SQLite-authoritative workbook export/import with conflict and lock guards."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
from typing import Any, Callable

from .models import WritebackStatus, canonical_hash, iso_utc


class WorkbookSyncError(ValueError):
    """Raised when a workbook action lacks explicit confirmation or is unsafe."""


@dataclass(frozen=True)
class SyncResult:
    status: str
    direction: str
    path: str
    changed_rows: int = 0
    conflicts: tuple[str, ...] = ()
    backup_path: str | None = None
    reason: str = ""


class WorkbookSync:
    """Export system-owned fields and import only explicit editable fields."""

    def __init__(self, replace_func: Callable[[str, str], None] | None = None, copy_func: Callable[[str, str], str] | None = None) -> None:
        self.replace_func = replace_func or os.replace
        self.copy_func = copy_func or shutil.copy2

    def export(self, connection: sqlite3.Connection, destination: str | Path) -> SyncResult:
        try:
            from openpyxl import Workbook
        except ImportError as exc:
            return SyncResult("NEEDS_REVIEW", "EXPORT", str(destination), reason=f"OPENPYXL_UNAVAILABLE:{exc}")
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temp_name = None
        backup_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(prefix="social_backlink_", suffix=".xlsx", dir=destination.parent, delete=False) as handle:
                temp_name = handle.name
            workbook = Workbook()
            default = workbook.active
            workbook.remove(default)
            self._write_post_plan_sheet(workbook, connection)
            self._write_draft_sheet(workbook, connection)
            self._write_approval_sheet(workbook, connection)
            workbook.save(temp_name)
            workbook.close()
            if destination.exists():
                backup_path = Path(str(destination) + ".bak")
                self.copy_func(str(destination), str(backup_path))
            self.replace_func(temp_name, str(destination))
            temp_name = None
            return SyncResult("SYNCED", "EXPORT", str(destination), backup_path=str(backup_path) if backup_path else None, reason="SQLITE_SNAPSHOT_EXPORTED")
        except (OSError, PermissionError, WorkbookSyncError) as exc:
            return SyncResult("FAILED", "EXPORT", str(destination), backup_path=str(backup_path) if backup_path else None, reason=f"WRITEBACK_FAILED:{exc}")
        finally:
            if temp_name:
                try:
                    Path(temp_name).unlink(missing_ok=True)
                except OSError:
                    pass

    def import_workbook(self, connection: sqlite3.Connection, source: str | Path, confirm_import: bool = False) -> SyncResult:
        if not confirm_import:
            return SyncResult("DENIED", "IMPORT", str(source), reason="SYNC_CONFIRMATION_REQUIRED")
        try:
            from openpyxl import load_workbook
        except ImportError as exc:
            return SyncResult("NEEDS_REVIEW", "IMPORT", str(source), reason=f"OPENPYXL_UNAVAILABLE:{exc}")
        source = Path(source)
        if not source.is_file():
            return SyncResult("FAILED", "IMPORT", str(source), reason="WORKBOOK_MISSING")
        workbook = load_workbook(source, read_only=True, data_only=True)
        conflicts: list[str] = []
        changed = 0
        try:
            if "DRAFTS" in workbook.sheetnames:
                changed, draft_conflicts = self._import_drafts(connection, workbook["DRAFTS"])
                conflicts.extend(draft_conflicts)
            if "POST_PLAN" in workbook.sheetnames:
                plan_changed, plan_conflicts = self._import_post_plans(connection, workbook["POST_PLAN"])
                changed += plan_changed
                conflicts.extend(plan_conflicts)
        finally:
            workbook.close()
        status = "CONFLICT" if conflicts else "SYNCED"
        return SyncResult(status, "IMPORT", str(source), changed, tuple(conflicts), reason="CONFLICT_REQUIRES_REVIEW" if conflicts else "EDITABLE_FIELDS_IMPORTED")

    @staticmethod
    def _write_post_plan_sheet(workbook: Any, connection: sqlite3.Connection) -> None:
        sheet = workbook.create_sheet("POST_PLAN")
        headers = ("instance_id", "platform", "account_id", "placement_id", "revision", "state", "due_at", "requested_due_at")
        sheet.append(headers)
        for row in connection.execute("SELECT instance_id,platform,account_id,placement_id,revision,state,due_at,due_at FROM post_plans ORDER BY instance_id"):
            sheet.append(tuple(_safe_cell(value) for value in row))

    @staticmethod
    def _write_draft_sheet(workbook: Any, connection: sqlite3.Connection) -> None:
        sheet = workbook.create_sheet("DRAFTS")
        headers = ("package_id", "instance_id", "revision", "qa_status", "payload_hash", "package_hash", "row_revision", "review_notes")
        sheet.append(headers)
        for row in connection.execute("SELECT package_id,instance_id,revision,qa_status,payload_hash,package_hash,row_revision,review_notes FROM draft_packages ORDER BY instance_id,revision"):
            sheet.append(tuple(_safe_cell(value) for value in row))

    @staticmethod
    def _write_approval_sheet(workbook: Any, connection: sqlite3.Connection) -> None:
        sheet = workbook.create_sheet("APPROVALS")
        headers = ("approval_id", "instance_id", "revision", "decision", "reviewer", "expires_at", "payload_hash", "approval_scope")
        sheet.append(headers)
        for row in connection.execute("SELECT approval_id,instance_id,revision,decision,reviewer,expires_at,payload_hash,scope FROM approvals ORDER BY approved_at"):
            sheet.append(tuple(_safe_cell(value) for value in row))

    def _import_drafts(self, connection: sqlite3.Connection, sheet: Any) -> tuple[int, list[str]]:
        headers = _headers(sheet)
        required = {"package_id", "row_revision", "payload_hash", "review_notes"}
        if not required.issubset(headers):
            return 0, ["DRAFTS_HEADERS_INVALID"]
        changed = 0
        conflicts: list[str] = []
        for values in sheet.iter_rows(min_row=2, values_only=True):
            row = _row_dict(headers, values)
            package_id = str(row.get("package_id") or "").strip()
            if not package_id:
                continue
            current = connection.execute("SELECT row_revision,payload_hash,review_notes FROM draft_packages WHERE package_id=?", (package_id,)).fetchone()
            if not current:
                conflicts.append(f"DRAFT_NOT_FOUND:{package_id}")
                continue
            if int(row.get("row_revision") or 0) != current[0] or str(row.get("payload_hash") or "") != current[1]:
                self._record_conflict(connection, "draft_packages", package_id, int(row.get("row_revision") or 0), str(row.get("payload_hash") or ""))
                conflicts.append(f"DRAFT_CONFLICT:{package_id}")
                continue
            notes = str(row.get("review_notes") or "")
            if notes == current[2]:
                continue
            connection.execute("UPDATE draft_packages SET review_notes=?, row_revision=row_revision+1 WHERE package_id=?", (notes, package_id))
            changed += 1
        return changed, conflicts

    def _import_post_plans(self, connection: sqlite3.Connection, sheet: Any) -> tuple[int, list[str]]:
        headers = _headers(sheet)
        required = {"instance_id", "revision", "due_at", "requested_due_at"}
        if not required.issubset(headers):
            return 0, ["POST_PLAN_HEADERS_INVALID"]
        changed = 0
        conflicts: list[str] = []
        for values in sheet.iter_rows(min_row=2, values_only=True):
            row = _row_dict(headers, values)
            instance_id = str(row.get("instance_id") or "").strip()
            if not instance_id:
                continue
            current = connection.execute("SELECT revision,due_at FROM post_plans WHERE instance_id=?", (instance_id,)).fetchone()
            if not current:
                conflicts.append(f"POST_PLAN_NOT_FOUND:{instance_id}")
                continue
            requested_due_at = row.get("requested_due_at")
            if int(row.get("revision") or 0) != current[0]:
                conflicts.append(f"POST_PLAN_REVISION_CONFLICT:{instance_id}")
                continue
            if requested_due_at != current[1]:
                approved = connection.execute("SELECT approval_id FROM approvals WHERE instance_id=? AND decision='APPROVED' AND revoked_at IS NULL", (instance_id,)).fetchone()
                if approved:
                    self._record_conflict(connection, "post_plans", instance_id, current[0], canonical_hash({"requested_due_at": requested_due_at}))
                    conflicts.append(f"APPROVAL_REVIEW_REQUIRED:{instance_id}")
                    continue
                connection.execute("UPDATE post_plans SET due_at=? WHERE instance_id=?", (requested_due_at, instance_id))
                changed += 1
        return changed, conflicts

    @staticmethod
    def _record_conflict(connection: sqlite3.Connection, object_type: str, object_id: str, row_revision: int, content_hash: str) -> None:
        sync_id = f"sync_{canonical_hash({'object_type': object_type, 'object_id': object_id, 'row_revision': row_revision, 'content_hash': content_hash})[:24]}"
        connection.execute(
            "INSERT OR REPLACE INTO sync_revisions(sync_id,object_type,object_id,row_revision,content_hash,direction,status) VALUES (?,?,?,?,?,?,?)",
            (sync_id, object_type, object_id, row_revision, content_hash, "IMPORT", WritebackStatus.CONFLICT.value),
        )


def _headers(sheet: Any) -> dict[str, int]:
    values = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True), ())
    return {str(value).strip(): index for index, value in enumerate(values) if value is not None}


def _row_dict(headers: dict[str, int], values: tuple[Any, ...]) -> dict[str, Any]:
    return {name: values[index] if index < len(values) else None for name, index in headers.items()}


def _safe_cell(value: Any) -> Any:
    if isinstance(value, str) and value[:1] in {"=", "+", "-", "@"}:
        return "'" + value
    return value
