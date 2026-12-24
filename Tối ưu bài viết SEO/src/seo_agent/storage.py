"""SQLite state store and filesystem artifact store."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .models import JobState, to_jsonable, utc_now


class StorageError(RuntimeError):
    pass


class DuplicateJobError(StorageError):
    pass


class TransitionError(StorageError):
    pass


ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    JobState.QUEUED.value: {JobState.VALIDATED.value, JobState.INVALID_INPUT.value, JobState.CANCELLED.value},
    JobState.VALIDATED.value: {JobState.SNAPSHOTTED.value, JobState.BLOCKED.value, JobState.FAILED.value},
    JobState.SNAPSHOTTED.value: {JobState.RESEARCHED.value, JobState.NEEDS_REVIEW.value, JobState.FAILED.value},
    JobState.RESEARCHED.value: {JobState.GAP_READY.value, JobState.NEEDS_REVIEW.value, JobState.FAILED.value},
    JobState.GAP_READY.value: {JobState.PLAN_READY.value, JobState.DRY_RUN_COMPLETE.value, JobState.NEEDS_REVIEW.value, JobState.FAILED.value},
    JobState.PLAN_READY.value: {JobState.CANDIDATE_READY.value, JobState.NEEDS_REVIEW.value, JobState.FAILED.value},
    JobState.CANDIDATE_READY.value: {JobState.AUDIT_PASSED.value, JobState.NEEDS_REVIEW.value, JobState.FAILED.value},
    JobState.AUDIT_PASSED.value: {JobState.DRY_RUN_COMPLETE.value, JobState.NEEDS_REVIEW.value, JobState.FAILED.value},
    JobState.DRY_RUN_COMPLETE.value: set(),
    JobState.INVALID_INPUT.value: set(),
    JobState.NEEDS_REVIEW.value: set(),
    JobState.BLOCKED.value: set(),
    JobState.FAILED.value: set(),
    JobState.CANCELLED.value: set(),
}


class JobStore:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS schema_version (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    job_key TEXT NOT NULL UNIQUE,
                    state TEXT NOT NULL,
                    input_json TEXT NOT NULL,
                    config_hash TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    error TEXT
                );
                CREATE TABLE IF NOT EXISTS transitions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL REFERENCES jobs(job_id),
                    from_state TEXT NOT NULL,
                    to_state TEXT NOT NULL,
                    changed_at TEXT NOT NULL,
                    note TEXT
                );
                CREATE TABLE IF NOT EXISTS artifacts (
                    job_id TEXT NOT NULL REFERENCES jobs(job_id),
                    name TEXT NOT NULL,
                    path TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(job_id, name)
                );
                CREATE TABLE IF NOT EXISTS budget_ledger (
                    job_id TEXT PRIMARY KEY REFERENCES jobs(job_id),
                    reserved_usd REAL NOT NULL DEFAULT 0,
                    spent_usd REAL NOT NULL DEFAULT 0,
                    requests INTEGER NOT NULL DEFAULT 0,
                    max_requests INTEGER NOT NULL,
                    max_cost_usd REAL NOT NULL
                );
                INSERT OR IGNORE INTO schema_version(version, applied_at) VALUES (1, datetime('now'));
                """
            )

    def create_job(self, *, job_id: str, job_key: str, input_data: Any, config_hash: str) -> None:
        now = utc_now()
        payload = json.dumps(to_jsonable(input_data), ensure_ascii=False, sort_keys=True)
        try:
            with self._connection() as connection:
                connection.execute(
                    "INSERT INTO jobs(job_id,job_key,state,input_json,config_hash,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                    (job_id, job_key, JobState.QUEUED.value, payload, config_hash, now, now),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateJobError(f"Job key đã tồn tại: {job_key}") from exc

    def get(self, job_id: str) -> sqlite3.Row:
        with self._connection() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        if row is None:
            raise StorageError(f"Không tìm thấy job: {job_id}")
        return row

    def get_by_key(self, job_key: str) -> sqlite3.Row | None:
        with self._connection() as connection:
            return connection.execute("SELECT * FROM jobs WHERE job_key=?", (job_key,)).fetchone()

    def transition(self, job_id: str, expected_state: str, new_state: str, note: str | None = None) -> None:
        if new_state not in ALLOWED_TRANSITIONS.get(expected_state, set()):
            raise TransitionError(f"Transition không hợp lệ: {expected_state} -> {new_state}")
        now = utc_now()
        with self._connection() as connection:
            row = connection.execute("SELECT state FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            if row is None:
                raise StorageError(f"Không tìm thấy job: {job_id}")
            if row["state"] != expected_state:
                raise TransitionError(f"Expected {expected_state}, actual {row['state']}")
            updated = connection.execute(
                "UPDATE jobs SET state=?,updated_at=? WHERE job_id=? AND state=?",
                (new_state, now, job_id, expected_state),
            ).rowcount
            if updated != 1:
                raise TransitionError("State changed concurrently")
            connection.execute(
                "INSERT INTO transitions(job_id,from_state,to_state,changed_at,note) VALUES(?,?,?,?,?)",
                (job_id, expected_state, new_state, now, note),
            )

    def fail(self, job_id: str, error: str, *, expected_state: str | None = None) -> None:
        row = self.get(job_id)
        current = str(row["state"])
        if expected_state is not None and current != expected_state:
            raise TransitionError(f"Expected {expected_state}, actual {current}")
        if JobState.FAILED.value not in ALLOWED_TRANSITIONS.get(current, set()):
            raise TransitionError(f"Không thể FAILED từ {current}")
        now = utc_now()
        with self._connection() as connection:
            connection.execute("UPDATE jobs SET state=?,updated_at=?,error=? WHERE job_id=?", (JobState.FAILED.value, now, error, job_id))
            connection.execute(
                "INSERT INTO transitions(job_id,from_state,to_state,changed_at,note) VALUES(?,?,?,?,?)",
                (job_id, current, JobState.FAILED.value, now, error),
            )

    def add_artifact(self, job_id: str, name: str, path: str, sha256: str) -> None:
        with self._connection() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO artifacts(job_id,name,path,sha256,created_at) VALUES(?,?,?,?,?)",
                (job_id, name, path, sha256, utc_now()),
            )

    def transitions(self, job_id: str) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return list(connection.execute("SELECT * FROM transitions WHERE job_id=? ORDER BY id", (job_id,)))


class ArtifactStore:
    def __init__(self, root: str | Path, job_store: JobStore):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.job_store = job_store

    def job_dir(self, job_id: str) -> Path:
        path = self.root / "jobs" / job_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def put_json(self, job_id: str, name: str, value: Any) -> Path:
        import hashlib

        path = self.job_dir(job_id) / name
        path.write_text(json.dumps(to_jsonable(value), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self.job_store.add_artifact(job_id, name, str(path), hashlib.sha256(path.read_bytes()).hexdigest())
        return path

    def put_text(self, job_id: str, name: str, value: str) -> Path:
        import hashlib

        path = self.job_dir(job_id) / name
        # Preserve the candidate's exact newline bytes. On Windows,
        # Path.write_text() can translate existing CRLF content into CRCRLF;
        # that changes the candidate hash between the audit and CMS writer.
        with path.open("w", encoding="utf-8", newline="") as stream:
            stream.write(value)
        self.job_store.add_artifact(job_id, name, str(path), hashlib.sha256(path.read_bytes()).hexdigest())
        return path

