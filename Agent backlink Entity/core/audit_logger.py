"""Append-only, redacted audit logging."""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Mapping

from .models import AuditEvent, iso_utc


_SECRET_MARKERS = ("token", "secret", "password", "authorization", "cookie", "api_key")


def redact(value: Any) -> Any:
    if isinstance(value, Mapping):
        output: dict[str, Any] = {}
        for key, child in value.items():
            key_text = str(key).lower()
            output[str(key)] = "[REDACTED]" if any(marker in key_text for marker in _SECRET_MARKERS) else redact(child)
        return output
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


class AuditLogger:
    def log(self, connection: sqlite3.Connection, event: AuditEvent) -> None:
        metadata = json.dumps(redact(event.redacted_metadata), ensure_ascii=False, sort_keys=True)
        connection.execute(
            "INSERT INTO audit_events(event_id, correlation_id, event_type, state_from, state_to, reason, occurred_at, redacted_metadata_json) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (event.event_id, event.correlation_id, event.event_type, event.state_from, event.state_to, event.reason, event.occurred_at or iso_utc(), metadata),
        )
