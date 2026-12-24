"""Durable, fail-closed Phase 5 monitoring and feedback loop.

The scheduler stores site-scoped monitoring jobs and never writes CMS content.
Metrics must come from an explicit GSC/live artifact or a clearly labelled
fixture snapshot. Learning output is a versioned proposal for review; this
module never edits the Rule Pack automatically.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlsplit

from .performance import compare_performance
from .security import validate_public_url


MONITORING_WINDOWS = (7, 14, 28, 56)
DEFAULT_SENSITIVE_TOPICS = {
    "health",
    "safety",
    "certification",
    "performance",
    "environmental_impact",
    "product_claims",
    "children",
}


class MonitoringError(ValueError):
    """Raised when monitoring input or scheduler state is unsafe."""


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _date(value: Any, field: str) -> date:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise MonitoringError(f"{field} phải có định dạng YYYY-MM-DD") from exc


def _site_host(site_url: str) -> str:
    normalized = validate_public_url(site_url)
    parsed = urlsplit(normalized)
    if parsed.path.rstrip("/") or parsed.query or parsed.fragment:
        raise MonitoringError("site_url phải là origin HTTPS, không có path/query")
    return parsed.hostname or ""


def _target_for_site(target_url: str, site_url: str) -> str:
    normalized = validate_public_url(target_url)
    target_host = urlsplit(normalized).hostname or ""
    if target_host != _site_host(site_url):
        raise MonitoringError("target_url khác host site; chặn cross-site monitoring")
    return normalized


def _queue_key(site_id: str, target_url: str, optimized_at: str, window_days: int) -> str:
    raw = "|".join((site_id, target_url, optimized_at, str(window_days)))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class MonitoringScheduleStore:
    """SQLite-backed site-isolated monitor queue and proposal store."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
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
                CREATE TABLE IF NOT EXISTS site_configs (
                    site_id TEXT PRIMARY KEY,
                    site_url TEXT NOT NULL UNIQUE,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    kill_switch INTEGER NOT NULL DEFAULT 0,
                    auto_low_risk_enabled INTEGER NOT NULL DEFAULT 0,
                    sensitive_topics_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS monitoring_queue (
                    queue_key TEXT PRIMARY KEY,
                    site_id TEXT NOT NULL REFERENCES site_configs(site_id),
                    target_url TEXT NOT NULL,
                    optimized_at TEXT NOT NULL,
                    window_days INTEGER NOT NULL,
                    due_date TEXT NOT NULL,
                    status TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    error TEXT,
                    UNIQUE(site_id, target_url, optimized_at, window_days)
                );
                CREATE TABLE IF NOT EXISTS learning_proposals (
                    proposal_id TEXT PRIMARY KEY,
                    site_id TEXT NOT NULL REFERENCES site_configs(site_id),
                    version TEXT NOT NULL,
                    status TEXT NOT NULL,
                    proposal_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def register_site(
        self,
        *,
        site_id: str,
        site_url: str,
        sensitive_topics: Iterable[str] = DEFAULT_SENSITIVE_TOPICS,
        enabled: bool | None = None,
        kill_switch: bool | None = None,
        auto_low_risk_enabled: bool | None = None,
    ) -> dict[str, Any]:
        site_id = str(site_id or "").strip()
        if not site_id or any(char in site_id for char in "\\/:\x00"):
            raise MonitoringError("site_id trống hoặc chứa ký tự không an toàn")
        normalized_url = validate_public_url(site_url)
        _site_host(normalized_url)
        topics = sorted({str(topic).strip().casefold() for topic in sensitive_topics if str(topic).strip()})
        now = _now()
        with self._connection() as connection:
            existing = connection.execute("SELECT * FROM site_configs WHERE site_id=?", (site_id,)).fetchone()
            if existing is not None and existing["site_url"] != normalized_url:
                raise MonitoringError("site_id đã đăng ký với site_url khác; chặn nhầm site")
            enabled_value = bool(existing["enabled"]) if existing is not None and enabled is None else (True if enabled is None else enabled)
            kill_switch_value = bool(existing["kill_switch"]) if existing is not None and kill_switch is None else (False if kill_switch is None else kill_switch)
            auto_value = bool(existing["auto_low_risk_enabled"]) if existing is not None and auto_low_risk_enabled is None else (False if auto_low_risk_enabled is None else auto_low_risk_enabled)
            try:
                connection.execute(
                    """
                    INSERT INTO site_configs(site_id,site_url,enabled,kill_switch,auto_low_risk_enabled,sensitive_topics_json,created_at,updated_at)
                    VALUES(?,?,?,?,?,?,?,?)
                    ON CONFLICT(site_id) DO UPDATE SET
                        enabled=excluded.enabled,
                        kill_switch=excluded.kill_switch,
                        auto_low_risk_enabled=excluded.auto_low_risk_enabled,
                        sensitive_topics_json=excluded.sensitive_topics_json,
                        updated_at=excluded.updated_at
                    """,
                    (site_id, normalized_url, int(enabled_value), int(kill_switch_value), int(auto_value), json.dumps(topics, ensure_ascii=False), now, now),
                )
            except sqlite3.IntegrityError as exc:
                raise MonitoringError("site_url đã gắn với site_id khác; chặn cross-site collision") from exc
        return self.get_site(site_id)

    def get_site(self, site_id: str) -> dict[str, Any]:
        with self._connection() as connection:
            row = connection.execute("SELECT * FROM site_configs WHERE site_id=?", (site_id,)).fetchone()
        if row is None:
            raise MonitoringError(f"Không tìm thấy site_id: {site_id}")
        return {
            "site_id": row["site_id"],
            "site_url": row["site_url"],
            "enabled": bool(row["enabled"]),
            "kill_switch": bool(row["kill_switch"]),
            "auto_low_risk_enabled": bool(row["auto_low_risk_enabled"]),
            "sensitive_topics": json.loads(row["sensitive_topics_json"]),
            "updated_at": row["updated_at"],
        }

    def set_kill_switch(self, site_id: str, enabled: bool) -> dict[str, Any]:
        with self._connection() as connection:
            changed = connection.execute(
                "UPDATE site_configs SET kill_switch=?,updated_at=? WHERE site_id=?",
                (int(enabled), _now(), site_id),
            ).rowcount
        if changed != 1:
            raise MonitoringError(f"Không tìm thấy site_id: {site_id}")
        return self.get_site(site_id)

    def set_auto_low_risk(self, site_id: str, enabled: bool) -> dict[str, Any]:
        """Set an explicit opt-in flag; this does not grant CMS write access."""
        with self._connection() as connection:
            changed = connection.execute(
                "UPDATE site_configs SET auto_low_risk_enabled=?,updated_at=? WHERE site_id=?",
                (int(enabled), _now(), site_id),
            ).rowcount
        if changed != 1:
            raise MonitoringError(f"Không tìm thấy site_id: {site_id}")
        return self.get_site(site_id)

    def enqueue_schedule(
        self,
        *,
        site_id: str,
        target_url: str,
        optimized_at: str,
        as_of: str,
        windows: Iterable[int] = MONITORING_WINDOWS,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        site = self.get_site(site_id)
        target = _target_for_site(target_url, site["site_url"])
        optimized = _date(optimized_at, "optimized_at")
        _date(as_of, "as_of")
        values = sorted({int(item) for item in windows})
        if not values or any(item < 1 for item in values):
            raise MonitoringError("monitoring window phải là số ngày dương")
        payloads: list[dict[str, Any]] = []
        now = _now()
        with self._connection() as connection:
            for days in values:
                due = optimized + timedelta(days=days)
                queue_key = _queue_key(site_id, target, optimized.isoformat(), days)
                payload = {
                    "site_id": site_id,
                    "site_url": site["site_url"],
                    "target_url": target,
                    "optimized_at": optimized.isoformat(),
                    "window_days": days,
                    "due_date": due.isoformat(),
                    "provenance": (metadata or {}).get("provenance", "UNKNOWN"),
                    "metadata": metadata or {},
                    "no_cms_write": True,
                    "auto_publish": False,
                }
                connection.execute(
                    """
                    INSERT OR IGNORE INTO monitoring_queue(queue_key,site_id,target_url,optimized_at,window_days,due_date,status,attempts,payload_json,created_at,updated_at)
                    VALUES(?,?,?,?,?,?,'READY',0,?,?,?)
                    """,
                    (queue_key, site_id, target, optimized.isoformat(), days, due.isoformat(), json.dumps(payload, ensure_ascii=False, sort_keys=True), now, now),
                )
                payloads.append({**payload, "queue_key": queue_key})
        return {"site": site, "items": payloads, "idempotent": True}

    def claim_next(self, *, site_id: str, as_of: str) -> dict[str, Any] | None:
        _date(as_of, "as_of")
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT q.* FROM monitoring_queue q
                JOIN site_configs s ON s.site_id=q.site_id
                WHERE q.site_id=? AND q.status IN ('READY','RETRYABLE')
                  AND q.due_date<=? AND s.enabled=1 AND s.kill_switch=0
                ORDER BY q.due_date,q.window_days,q.queue_key LIMIT 1
                """,
                (site_id, as_of),
            ).fetchone()
            if row is None:
                return None
            connection.execute(
                "UPDATE monitoring_queue SET status='IN_PROGRESS',attempts=attempts+1,updated_at=?,error=NULL WHERE queue_key=?",
                (_now(), row["queue_key"]),
            )
            return self._row_to_dict(connection.execute("SELECT * FROM monitoring_queue WHERE queue_key=?", (row["queue_key"],)).fetchone())

    def finish(self, queue_key: str, *, status: str, result: dict[str, Any] | None = None, error: str | None = None) -> dict[str, Any]:
        if status not in {"COMPLETED", "BLOCKED", "FAILED", "RETRYABLE"}:
            raise MonitoringError(f"Monitoring queue status không hợp lệ: {status}")
        with self._connection() as connection:
            row = connection.execute("SELECT payload_json FROM monitoring_queue WHERE queue_key=? AND status='IN_PROGRESS'", (queue_key,)).fetchone()
            if row is None:
                raise MonitoringError(f"Queue item không ở IN_PROGRESS hoặc không tồn tại: {queue_key}")
            payload = json.loads(row["payload_json"])
            if result is not None:
                payload["result"] = result
            connection.execute(
                "UPDATE monitoring_queue SET status=?,payload_json=?,updated_at=?,error=? WHERE queue_key=? AND status='IN_PROGRESS'",
                (status, json.dumps(payload, ensure_ascii=False, sort_keys=True), _now(), error, queue_key),
            )
            return self._row_to_dict(connection.execute("SELECT * FROM monitoring_queue WHERE queue_key=?", (queue_key,)).fetchone())

    def save_learning_proposal(self, proposal: dict[str, Any]) -> dict[str, Any]:
        proposal_id = str(proposal.get("proposal_id") or "").strip()
        site_id = str(proposal.get("site_id") or "").strip()
        if not proposal_id or not site_id:
            raise MonitoringError("Learning proposal thiếu proposal_id/site_id")
        self.get_site(site_id)
        with self._connection() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO learning_proposals(proposal_id,site_id,version,status,proposal_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                (proposal_id, site_id, str(proposal.get("version", "feedback-v1")), str(proposal.get("status", "PROPOSED_REVIEW_REQUIRED")), json.dumps(proposal, ensure_ascii=False, sort_keys=True), _now(), _now()),
            )
        return proposal

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        payload = json.loads(row["payload_json"])
        return {
            **payload,
            "queue_key": row["queue_key"],
            "status": row["status"],
            "attempts": row["attempts"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "error": row["error"],
        }


def compare_monitoring_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Compare two explicitly scoped windows and emit decay signals."""

    required = {"site_id", "site_url", "target_url", "query", "baseline", "current"}
    missing = sorted(required - set(snapshot))
    if missing:
        raise MonitoringError(f"Monitoring snapshot thiếu: {', '.join(missing)}")
    identity_fields = ("site_id", "target_url", "query", "device", "country", "search_type")
    identity_mismatches: list[str] = []
    baseline_scope = snapshot["baseline"] if isinstance(snapshot["baseline"], dict) else {}
    current_scope = snapshot["current"] if isinstance(snapshot["current"], dict) else {}
    for field in identity_fields:
        baseline_value = baseline_scope.get(field, snapshot.get(field))
        current_value = current_scope.get(field, snapshot.get(f"{field}_current", snapshot.get(field)))
        if baseline_value is not None and current_value is not None and baseline_value != current_value:
            identity_mismatches.append(field)
    baseline = snapshot["baseline"]
    current = snapshot["current"]
    if not isinstance(baseline, dict) or not isinstance(current, dict):
        raise MonitoringError("baseline/current phải là object")
    baseline_metrics = baseline.get("metrics") if isinstance(baseline.get("metrics"), dict) else baseline
    current_metrics = current.get("metrics") if isinstance(current.get("metrics"), dict) else current
    if identity_mismatches:
        comparison = {"status": "NOT_COMPARABLE", "delta_clicks": None, "delta_impressions": None, "delta_ctr": None, "delta_position": None, "note": "Identity/device/country/search type khác nhau.", "mismatches": identity_mismatches}
    else:
        comparison = compare_performance(baseline_metrics, current_metrics)
    if comparison["status"] != "COMPARABLE":
        decay = {"status": "INSUFFICIENT_DATA", "reasons": [comparison["note"]], "causal_claim": False}
    else:
        old_position, new_position = baseline_metrics.get("position"), current_metrics.get("position")
        old_impressions, new_impressions = baseline_metrics.get("impressions"), current_metrics.get("impressions")
        old_clicks, new_clicks = baseline_metrics.get("clicks"), current_metrics.get("clicks")
        reasons: list[str] = []
        if isinstance(old_position, (int, float)) and isinstance(new_position, (int, float)) and new_position >= old_position + 3:
            reasons.append(f"average position xấu đi {old_position:.2f} → {new_position:.2f}")
        if isinstance(old_impressions, (int, float)) and isinstance(new_impressions, (int, float)) and old_impressions > 0 and new_impressions <= old_impressions * 0.7:
            reasons.append(f"impressions giảm từ {old_impressions:g} xuống {new_impressions:g}")
        if isinstance(old_clicks, (int, float)) and isinstance(new_clicks, (int, float)) and old_clicks > 0 and new_clicks <= old_clicks * 0.7:
            reasons.append(f"clicks giảm từ {old_clicks:g} xuống {new_clicks:g}")
        decay = {
            "status": "DECAY_SIGNAL" if len(reasons) >= 2 else "NO_DECAY_SIGNAL",
            "reasons": reasons,
            "causal_claim": False,
            "note": "Tín hiệu cần kiểm tra thêm mùa vụ, thuật toán, thay đổi query và index; không kết luận nguyên nhân.",
        }
    return {
        "status": "MONITORING_COMPARABLE" if comparison["status"] == "COMPARABLE" else comparison["status"],
        "site_id": snapshot["site_id"],
        "site_url": snapshot["site_url"],
        "target_url": snapshot["target_url"],
        "query": snapshot["query"],
        "baseline": baseline,
        "current": current,
        "comparison": comparison,
        "decay": decay,
        "confounders": list(snapshot.get("confounders", [])),
        "provenance": snapshot.get("provenance", "UNKNOWN"),
        "no_cms_write": True,
    }


def build_learning_proposal(observation: dict[str, Any], *, sensitive: bool = False) -> dict[str, Any] | None:
    decay = observation.get("decay", {})
    if decay.get("status") != "DECAY_SIGNAL":
        return None
    raw_id = "|".join((str(observation.get("site_id")), str(observation.get("target_url")), str(observation.get("query")), json.dumps(decay.get("reasons", []), ensure_ascii=False, sort_keys=True)))
    proposal_id = "proposal_" + hashlib.sha256(raw_id.encode("utf-8")).hexdigest()[:16]
    return {
        "proposal_id": proposal_id,
        "site_id": observation["site_id"],
        "version": "feedback-v1",
        "status": "MANUAL_REVIEW_REQUIRED" if sensitive else "PROPOSED_REVIEW_REQUIRED",
        "target_url": observation["target_url"],
        "query": observation["query"],
        "proposal": "Review freshness, evidence, intent fit and competitor coverage before proposing a new candidate.",
        "evidence": {"decay_reasons": decay.get("reasons", []), "comparison": observation.get("comparison"), "confounders": observation.get("confounders", [])},
        "auto_apply": False,
        "policy_mutation": False,
        "cms_write": False,
        "provenance": observation.get("provenance", "UNKNOWN"),
    }


def _load_snapshot_file(path: str | Path) -> tuple[str, list[dict[str, Any]], str | None]:
    source = Path(path)
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MonitoringError(f"Không đọc được monitoring snapshot: {source}") from exc
    if isinstance(payload, dict):
        provenance = str(payload.get("provenance", "UNKNOWN"))
        snapshots = payload.get("snapshots", [payload])
        root_optimized_at = str(payload.get("optimized_at", "")) or None
    else:
        provenance = "UNKNOWN"
        snapshots = payload
        root_optimized_at = None
    if not isinstance(snapshots, list) or not all(isinstance(item, dict) for item in snapshots):
        raise MonitoringError("Monitoring snapshot phải là object hoặc list object")
    return provenance, snapshots, root_optimized_at


def run_monitoring_fixture(
    snapshot_path: str | Path,
    *,
    site_id: str,
    site_url: str,
    as_of: str,
    out_dir: str | Path,
    db_path: str | Path,
    optimized_at: str | None = None,
    max_items: int = 20,
) -> dict[str, Any]:
    """Run scheduled monitoring against explicit fixture snapshots."""

    if max_items < 1:
        raise MonitoringError("max_items phải >= 1")
    as_of_date = _date(as_of, "as_of")
    provenance, snapshots, root_optimized_at = _load_snapshot_file(snapshot_path)
    if provenance != "FIXTURE":
        raise MonitoringError("agent2-monitor-fixture chỉ nhận snapshot có provenance=FIXTURE")
    store = MonitoringScheduleStore(db_path)
    site = store.register_site(site_id=site_id, site_url=site_url)
    first_optimized = optimized_at or root_optimized_at or (str(snapshots[0].get("optimized_at", "")) if snapshots else "")
    if not first_optimized:
        raise MonitoringError("Cần optimized_at trong snapshot hoặc truyền --optimized-at")
    for snapshot in snapshots:
        if snapshot.get("site_id", site_id) != site_id:
            raise MonitoringError("Snapshot site_id khác site_id đang chạy; chặn cross-site mixing")
        if snapshot.get("site_url", site_url) != site_url:
            raise MonitoringError("Snapshot site_url khác site_url đang chạy; chặn cross-site mixing")
        _target_for_site(str(snapshot.get("target_url", "")), site_url)
        try:
            snapshot_window = int(snapshot["window_days"])
        except (KeyError, TypeError, ValueError) as exc:
            raise MonitoringError("Mỗi fixture snapshot cần window_days là số nguyên") from exc
        store.enqueue_schedule(
            site_id=site_id,
            target_url=str(snapshot["target_url"]),
            optimized_at=first_optimized,
            as_of=as_of,
            windows=(snapshot_window,),
            metadata={"provenance": provenance},
        )

    by_target_window = {
        (str(item.get("target_url")), int(item.get("window_days"))): item
        for item in snapshots
        if item.get("target_url") and item.get("window_days") is not None
    }
    results: list[dict[str, Any]] = []
    while len(results) < max_items:
        item = store.claim_next(site_id=site_id, as_of=as_of)
        if item is None:
            break
        if site["kill_switch"]:
            final = store.finish(item["queue_key"], status="BLOCKED", error="KILL_SWITCH_ACTIVE")
            results.append({"queue_key": item["queue_key"], "status": final["status"], "reason": "KILL_SWITCH_ACTIVE"})
            continue
        snapshot = by_target_window.get((str(item["target_url"]), int(item["window_days"])))
        if snapshot is None:
            final = store.finish(item["queue_key"], status="BLOCKED", error="MISSING_WINDOW_SNAPSHOT")
            results.append({"queue_key": item["queue_key"], "status": final["status"], "reason": "MISSING_WINDOW_SNAPSHOT"})
            continue
        categories = {str(value).casefold() for value in snapshot.get("topic_categories", [])}
        sensitive = bool(categories & set(site["sensitive_topics"]))
        observation = compare_monitoring_snapshot({**snapshot, "site_id": site_id, "site_url": site_url, "provenance": provenance})
        if sensitive:
            observation["manual_gate"] = "SENSITIVE_TOPIC_MANUAL_REQUIRED"
            final_status = "BLOCKED"
            proposal = build_learning_proposal(observation, sensitive=True)
        else:
            final_status = "COMPLETED"
            proposal = build_learning_proposal(observation)
        if proposal:
            store.save_learning_proposal(proposal)
        final = store.finish(item["queue_key"], status=final_status, result={"observation": observation, "proposal": proposal})
        results.append({"queue_key": item["queue_key"], "status": final["status"], "window_days": item["window_days"], "observation": observation, "proposal": proposal})

    payload = {
        "status": "MONITORING_FIXTURE_COMPLETE" if not site["kill_switch"] else "KILL_SWITCH_ACTIVE",
        "mode": "FIXTURE_DRY_RUN",
        "provenance": provenance,
        "site": site,
        "as_of": as_of_date.isoformat(),
        "optimized_at": first_optimized,
        "processed_count": len(results),
        "completed_count": sum(item["status"] == "COMPLETED" for item in results),
        "blocked_count": sum(item["status"] == "BLOCKED" for item in results),
        "results": results,
        "db_path": str(db_path),
        "auto_publish": False,
        "auto_policy_rewrite": False,
        "cms_writes": 0,
        "no_cms_write": True,
        "next_action": "Review decay/proposals manually; không tự sửa Rule Pack hoặc publish.",
    }
    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "monitoring-run.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload
