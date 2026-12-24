"""Atomic local quota reservations."""

from __future__ import annotations

from dataclasses import dataclass
import sqlite3

from .database import transaction


class QuotaExceeded(RuntimeError):
    """Raised when a reservation would exceed a configured cap."""


@dataclass(frozen=True)
class Reservation:
    reservation_id: str
    quota_id: str
    instance_id: str
    units: int
    status: str


class QuotaManager:
    ACTIVE_STATUSES = ("RESERVED", "PENDING", "UNKNOWN", "CONSUMED")

    def ensure_quota(self, connection: sqlite3.Connection, quota_id: str, scope: str, period: str, cap: int, budget_minor: int = 0) -> None:
        if cap < 0 or budget_minor < 0:
            raise ValueError("quota cap and budget must be non-negative")
        connection.execute(
            "INSERT INTO quotas(quota_id,scope,period,cap,budget_minor) VALUES (?,?,?,?,?) "
            "ON CONFLICT(quota_id) DO UPDATE SET scope=excluded.scope, period=excluded.period, cap=excluded.cap, budget_minor=excluded.budget_minor",
            (quota_id, scope, period, cap, budget_minor),
        )

    def reserve(self, connection: sqlite3.Connection, quota_id: str, instance_id: str, reservation_id: str, units: int = 1) -> Reservation:
        if units < 1:
            raise ValueError("units must be positive")
        with transaction(connection):
            existing = connection.execute(
                "SELECT reservation_id, quota_id, instance_id, units, status FROM quota_reservations WHERE quota_id=? AND instance_id=?",
                (quota_id, instance_id),
            ).fetchone()
            if existing:
                return Reservation(*existing)
            quota = connection.execute("SELECT cap FROM quotas WHERE quota_id=?", (quota_id,)).fetchone()
            if quota is None:
                raise KeyError(f"unknown quota: {quota_id}")
            placeholders = ",".join("?" for _ in self.ACTIVE_STATUSES)
            used = connection.execute(
                f"SELECT COALESCE(SUM(units),0) FROM quota_reservations WHERE quota_id=? AND status IN ({placeholders})",
                (quota_id, *self.ACTIVE_STATUSES),
            ).fetchone()[0]
            if used + units > quota[0]:
                raise QuotaExceeded(f"quota {quota_id} would exceed cap {quota[0]}")
            connection.execute(
                "INSERT INTO quota_reservations(reservation_id,quota_id,instance_id,units,status) VALUES (?,?,?,?, 'RESERVED')",
                (reservation_id, quota_id, instance_id, units),
            )
            connection.execute("UPDATE quotas SET reserved=reserved+? WHERE quota_id=?", (units, quota_id))
            return Reservation(reservation_id, quota_id, instance_id, units, "RESERVED")

    def mark_consumed(self, connection: sqlite3.Connection, quota_id: str, instance_id: str) -> None:
        with transaction(connection):
            row = connection.execute("SELECT units, status FROM quota_reservations WHERE quota_id=? AND instance_id=?", (quota_id, instance_id)).fetchone()
            if row is None:
                raise KeyError("reservation not found")
            if row[1] == "CONSUMED":
                return
            connection.execute("UPDATE quota_reservations SET status='CONSUMED' WHERE quota_id=? AND instance_id=?", (quota_id, instance_id))
            connection.execute("UPDATE quotas SET reserved=MAX(reserved-?,0), consumed=consumed+? WHERE quota_id=?", (row[0], row[0], quota_id))

    def release(self, connection: sqlite3.Connection, quota_id: str, instance_id: str) -> None:
        with transaction(connection):
            row = connection.execute("SELECT units, status FROM quota_reservations WHERE quota_id=? AND instance_id=?", (quota_id, instance_id)).fetchone()
            if row is None or row[1] not in ("RESERVED", "PENDING"):
                return
            connection.execute("UPDATE quota_reservations SET status='RELEASED' WHERE quota_id=? AND instance_id=?", (quota_id, instance_id))
            connection.execute("UPDATE quotas SET reserved=MAX(reserved-?,0) WHERE quota_id=?", (row[0], quota_id))
