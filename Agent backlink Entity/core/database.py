"""SQLite authority and minimal migration runner for Phase 1."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator


SCHEMA_VERSION = 3


def connect(path: str | Path = ":memory:") -> sqlite3.Connection:
    """Open a connection with the safety pragmas required by the design."""

    connection = sqlite3.connect(str(path), isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    if str(path) != ":memory:":
        connection.execute("PRAGMA journal_mode = WAL")
    return connection


@contextmanager
def transaction(connection: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield connection
    except Exception:
        connection.rollback()
        raise
    else:
        connection.commit()


def initialize(connection: sqlite3.Connection) -> None:
    """Apply migrations exactly once and validate the resulting schema."""

    connection.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
    )
    current = connection.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()[0]
    if current > SCHEMA_VERSION:
        raise RuntimeError(f"database schema {current} is newer than supported {SCHEMA_VERSION}")
    if current < 1:
        with transaction(connection):
            _migration_1(connection)
            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at) "
                "VALUES (1, strftime('%Y-%m-%dT%H:%M:%SZ','now'))"
            )
        current = 1
    if current < 2:
        with transaction(connection):
            _migration_2(connection)
            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at) "
                "VALUES (2, strftime('%Y-%m-%dT%H:%M:%SZ','now'))"
            )
        current = 2
    if current < 3:
        with transaction(connection):
            _migration_3(connection)
            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at) "
                "VALUES (3, strftime('%Y-%m-%dT%H:%M:%SZ','now'))"
            )
    final = connection.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
    if final != SCHEMA_VERSION:
        raise RuntimeError(f"database migration incomplete: expected {SCHEMA_VERSION}, got {final}")


def _migration_1(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE brand_entities (
            entity_id TEXT PRIMARY KEY,
            brand TEXT NOT NULL,
            official_url TEXT NOT NULL,
            language TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE source_evidence (
            evidence_id TEXT PRIMARY KEY,
            source_url TEXT NOT NULL,
            title TEXT NOT NULL DEFAULT '',
            evidence_type TEXT NOT NULL,
            excerpt_hash TEXT,
            verified_at TEXT
        );
        CREATE TABLE campaigns (
            campaign_id TEXT PRIMARY KEY,
            entity_id TEXT NOT NULL REFERENCES brand_entities(entity_id),
            objective TEXT NOT NULL,
            timezone TEXT NOT NULL,
            start_date TEXT,
            end_date TEXT,
            enabled INTEGER NOT NULL DEFAULT 0 CHECK (enabled IN (0,1)),
            quota_id TEXT,
            budget_minor INTEGER NOT NULL DEFAULT 0 CHECK (budget_minor >= 0)
        );
        CREATE TABLE targets (
            target_id TEXT PRIMARY KEY,
            input_url TEXT NOT NULL,
            canonical_url TEXT,
            final_url TEXT,
            topic TEXT NOT NULL DEFAULT '',
            link_policy TEXT NOT NULL,
            status TEXT NOT NULL,
            checked_at TEXT
        );
        CREATE TABLE accounts (
            account_id TEXT PRIMARY KEY,
            platform TEXT NOT NULL CHECK (platform IN ('pinterest','linkedin','threads','x','tumblr','band')),
            account_ref TEXT NOT NULL,
            owner TEXT NOT NULL,
            auth_ref TEXT,
            owner_supplied_url TEXT,
            remote_account_id TEXT,
            enabled INTEGER NOT NULL DEFAULT 0 CHECK (enabled IN (0,1)),
            permission_status TEXT NOT NULL DEFAULT 'NEEDS_REVIEW',
            policy_status TEXT NOT NULL DEFAULT 'NEEDS_REVIEW',
            UNIQUE(platform, account_ref)
        );
        CREATE TABLE placements (
            placement_id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL REFERENCES accounts(account_id),
            platform TEXT NOT NULL CHECK (platform IN ('pinterest','linkedin','threads','x','tumblr','band')),
            placement_type TEXT NOT NULL,
            owner_supplied_url TEXT,
            remote_id TEXT,
            visibility TEXT NOT NULL DEFAULT 'UNKNOWN',
            approval TEXT NOT NULL DEFAULT 'NEEDS_REVIEW',
            rules_url TEXT,
            UNIQUE(account_id, placement_type, remote_id)
        );
        CREATE TABLE angles (
            angle_id TEXT PRIMARY KEY,
            target_id TEXT NOT NULL REFERENCES targets(target_id),
            audience TEXT NOT NULL,
            purpose TEXT NOT NULL,
            format TEXT NOT NULL,
            evidence_id TEXT REFERENCES source_evidence(evidence_id)
        );
        CREATE TABLE post_plans (
            instance_id TEXT PRIMARY KEY,
            campaign_id TEXT NOT NULL REFERENCES campaigns(campaign_id),
            platform TEXT NOT NULL CHECK (platform IN ('pinterest','linkedin','threads','x','tumblr','band')),
            account_id TEXT NOT NULL REFERENCES accounts(account_id),
            placement_id TEXT NOT NULL REFERENCES placements(placement_id),
            angle_id TEXT NOT NULL REFERENCES angles(angle_id),
            target_id TEXT REFERENCES targets(target_id),
            link_mode TEXT NOT NULL,
            due_at TEXT,
            revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
            state TEXT NOT NULL DEFAULT 'INPUT',
            UNIQUE(campaign_id, platform, account_id, placement_id, angle_id, target_id)
        );
        CREATE TABLE content_revisions (
            revision_id TEXT PRIMARY KEY,
            instance_id TEXT NOT NULL REFERENCES post_plans(instance_id),
            revision INTEGER NOT NULL CHECK (revision >= 1),
            payload_json TEXT NOT NULL,
            payload_hash TEXT NOT NULL,
            qa_status TEXT NOT NULL DEFAULT 'NOT_RUN',
            created_at TEXT NOT NULL,
            UNIQUE(instance_id, revision),
            UNIQUE(instance_id, payload_hash)
        );
        CREATE TABLE media_assets (
            asset_id TEXT PRIMARY KEY,
            path TEXT NOT NULL,
            sha256 TEXT NOT NULL UNIQUE,
            mime_type TEXT NOT NULL,
            license_status TEXT NOT NULL,
            provenance TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE approvals (
            approval_id TEXT PRIMARY KEY,
            instance_id TEXT NOT NULL REFERENCES post_plans(instance_id),
            revision INTEGER NOT NULL,
            decision TEXT NOT NULL,
            reviewer TEXT NOT NULL,
            approved_at TEXT,
            expires_at TEXT,
            payload_hash TEXT NOT NULL,
            scope TEXT NOT NULL,
            revoked_at TEXT,
            UNIQUE(instance_id, revision, payload_hash)
        );
        CREATE TABLE publish_attempts (
            attempt_id TEXT PRIMARY KEY,
            instance_id TEXT NOT NULL REFERENCES post_plans(instance_id),
            idempotency_key TEXT NOT NULL UNIQUE,
            request_intent_hash TEXT NOT NULL,
            remote_write_status TEXT NOT NULL DEFAULT 'NOT_SENT',
            verification_status TEXT NOT NULL DEFAULT 'NOT_CHECKED',
            writeback_status TEXT NOT NULL DEFAULT 'NOT_REQUIRED',
            correlation_id TEXT,
            error_kind TEXT
        );
        CREATE TABLE remote_objects (
            remote_object_id TEXT NOT NULL,
            platform TEXT NOT NULL CHECK (platform IN ('pinterest','linkedin','threads','x','tumblr','band')),
            object_type TEXT NOT NULL,
            account_id TEXT NOT NULL REFERENCES accounts(account_id),
            placement_id TEXT REFERENCES placements(placement_id),
            public_url TEXT,
            visibility TEXT NOT NULL DEFAULT 'UNKNOWN',
            PRIMARY KEY(platform, remote_object_id)
        );
        CREATE TABLE readbacks (
            readback_id TEXT PRIMARY KEY,
            attempt_id TEXT NOT NULL REFERENCES publish_attempts(attempt_id),
            remote_object_id TEXT,
            verification_status TEXT NOT NULL,
            visibility_status TEXT NOT NULL,
            normalized_payload_hash TEXT,
            public_url TEXT,
            limitation TEXT
        );
        CREATE TABLE audit_events (
            event_id TEXT PRIMARY KEY,
            correlation_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            state_from TEXT,
            state_to TEXT,
            reason TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            redacted_metadata_json TEXT NOT NULL DEFAULT '{}'
        );
        CREATE TABLE quota_reservations (
            reservation_id TEXT PRIMARY KEY,
            quota_id TEXT NOT NULL,
            instance_id TEXT NOT NULL REFERENCES post_plans(instance_id),
            units INTEGER NOT NULL CHECK (units >= 1),
            status TEXT NOT NULL DEFAULT 'RESERVED',
            UNIQUE(quota_id, instance_id)
        );
        CREATE TABLE monitoring_checks (
            check_id TEXT PRIMARY KEY,
            remote_object_id TEXT NOT NULL,
            visibility_status TEXT NOT NULL,
            verification_status TEXT NOT NULL,
            link_health TEXT NOT NULL DEFAULT 'UNKNOWN',
            checked_at TEXT NOT NULL,
            next_check_at TEXT
        );
        CREATE TABLE sync_revisions (
            sync_id TEXT PRIMARY KEY,
            object_type TEXT NOT NULL,
            object_id TEXT NOT NULL,
            row_revision INTEGER NOT NULL,
            content_hash TEXT NOT NULL,
            direction TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'SYNCED'
        );
        CREATE INDEX idx_post_plans_state ON post_plans(state);
        CREATE INDEX idx_publish_attempts_instance ON publish_attempts(instance_id);
        CREATE INDEX idx_audit_events_correlation ON audit_events(correlation_id);
        """
    )


def _migration_2(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE quotas (
            quota_id TEXT PRIMARY KEY,
            scope TEXT NOT NULL,
            period TEXT NOT NULL,
            cap INTEGER NOT NULL CHECK (cap >= 0),
            reserved INTEGER NOT NULL DEFAULT 0 CHECK (reserved >= 0),
            consumed INTEGER NOT NULL DEFAULT 0 CHECK (consumed >= 0),
            budget_minor INTEGER NOT NULL DEFAULT 0 CHECK (budget_minor >= 0),
            revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1)
        );
        CREATE INDEX idx_quota_reservations_status ON quota_reservations(quota_id, status);
        """
    )


def _migration_3(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE draft_packages (
            package_id TEXT PRIMARY KEY,
            instance_id TEXT NOT NULL REFERENCES post_plans(instance_id),
            revision INTEGER NOT NULL CHECK (revision >= 1),
            package_json TEXT NOT NULL,
            package_hash TEXT NOT NULL,
            payload_hash TEXT NOT NULL,
            qa_status TEXT NOT NULL,
            review_notes TEXT NOT NULL DEFAULT '',
            row_revision INTEGER NOT NULL DEFAULT 1 CHECK (row_revision >= 1),
            created_at TEXT NOT NULL,
            UNIQUE(instance_id, revision),
            UNIQUE(instance_id, revision, package_hash)
        );
        CREATE TABLE approval_snapshots (
            approval_id TEXT PRIMARY KEY REFERENCES approvals(approval_id),
            instance_id TEXT NOT NULL REFERENCES post_plans(instance_id),
            revision INTEGER NOT NULL CHECK (revision >= 1),
            payload_hash TEXT NOT NULL,
            action TEXT NOT NULL,
            account_id TEXT NOT NULL,
            placement_id TEXT NOT NULL,
            policy_snapshot_hash TEXT,
            placement_snapshot_hash TEXT,
            media_manifest_hash TEXT,
            schedule_window_start TEXT,
            schedule_window_end TEXT,
            max_writes INTEGER NOT NULL CHECK (max_writes >= 0),
            reviewer TEXT NOT NULL,
            decision TEXT NOT NULL,
            approved_at TEXT,
            expires_at TEXT,
            revoked_at TEXT,
            snapshot_json TEXT NOT NULL,
            UNIQUE(instance_id, revision, payload_hash)
        );
        CREATE INDEX idx_draft_packages_instance ON draft_packages(instance_id, revision);
        CREATE INDEX idx_approval_snapshots_instance ON approval_snapshots(instance_id, revision);
        """
    )


def table_names(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    return {row[0] for row in rows}


def schema_version(connection: sqlite3.Connection) -> int:
    row = connection.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()
    return int(row[0]) if row else 0
