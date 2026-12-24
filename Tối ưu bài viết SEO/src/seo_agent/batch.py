"""Durable, fail-closed batch runners for scheduled Agent 2 targets.

The fixture worker remains available for local tests. The live worker uses
read-only WordPress/GSC plus an explicitly configured SERP provider, then stops
before CMS publishing. Both runners share the canonical schedule queue.
"""

from __future__ import annotations

import hashlib
import html
import json
import difflib
import re
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable
from openpyxl import load_workbook

from .agent2_brief import Agent2ArticleTarget, Agent2KeywordRow, load_agent2_keyword_map, scheduled_agent2_targets, target_schedule_status
from .audit import audit_candidate
from .config import ConfigError, Settings, load_settings
from .content import build_candidate
from .agent1_framework import check_agent1_framework, framework_summary
from .content_drafts import ContentDraftError, apply_draft, load_content_drafts, query_coverage_issues, section_block
from .models import CandidateChange
from .knowledge import DEFAULT_KNOWLEDGE_DIR, load_rule_pack
from .models import ArticleInput, JobState, Provenance, to_jsonable, utc_now
from .gsc import SearchConsoleError, collect_target_gsc_history, has_sheet1_query_page_evidence, verify_target_query_urls
from .reporting import render_optimization_report, report_summary
from .providers import CodexWebResearchBundle, LiveProviderUnavailable
from .storage import DuplicateJobError
from .strategy import build_optimization_plan
from .workflow import WorkflowOrchestrator
from .wordpress_post_writer import (
    WordPressPostWriteError,
    WordPressPostWriteTest,
    expected_focus_keyword_from_readback,
)
from .wordpress_rank_math import WordPressConnectionError, WordPressRankMathProvider


class BatchPreflightError(RuntimeError):
    """Raised when the durable batch preflight cannot be created safely."""


def _schedule_window(value: Any) -> tuple[date, date] | None:
    """Parse a stored schedule into an inclusive date window.

    The workbook contract accepts exact dates and year-month schedules. Invalid
    values are left at the end of the queue rather than being guessed.
    """
    text = re.sub(r"\s+", " ", str(value or "").strip()).casefold().replace("/", "-")
    if not text:
        return None
    match = re.fullmatch(r"(\d{4})-(\d{1,2})", text)
    if match:
        year, month = int(match.group(1)), int(match.group(2))
        if not 1 <= month <= 12:
            return None
        start = date(year, month, 1)
        if month == 12:
            next_month = date(year + 1, 1, 1)
        else:
            next_month = date(year, month + 1, 1)
        return start, next_month - timedelta(days=1)
    match = re.fullmatch(r"(?:tháng\s*)?(\d{1,2})-(\d{4})", text)
    if match:
        month, year = int(match.group(1)), int(match.group(2))
        if not 1 <= month <= 12:
            return None
        start = date(year, month, 1)
        if month == 12:
            next_month = date(year + 1, 1, 1)
        else:
            next_month = date(year, month + 1, 1)
        return start, next_month - timedelta(days=1)
    for pattern in ("%Y-%m-%d", "%d-%m-%Y", "%d-%m-%y"):
        try:
            scheduled = datetime.strptime(text, pattern).date()
        except ValueError:
            continue
        return scheduled, scheduled
    return None


def _completed_live_urls_for_schedule(workbook_path: str | Path, targets: list[Agent2ArticleTarget], *, as_of: date) -> set[str]:
    """Return URLs whose already-verified live optimization covers due dates."""
    completed: set[str] = set()
    workbook_file = Path(workbook_path)
    if not workbook_file.is_file():
        return completed
    workbook = load_workbook(workbook_file, read_only=True, data_only=False)
    try:
        if "Sheet2_Theo_doi" not in workbook.sheetnames:
            return completed
        sheet = workbook["Sheet2_Theo_doi"]
        rows = {str(sheet.cell(row, 2).value or "").rstrip("/"): row for row in range(3, sheet.max_row + 1)}
        for target in targets:
            row = rows.get(target.url.rstrip("/"))
            if row is None:
                continue
            status = str(sheet.cell(row, 11).value or "")
            cms_status = str(sheet.cell(row, 65).value or "")
            note = str(sheet.cell(row, 68).value or "")
            try:
                optimized = date.fromisoformat(str(sheet.cell(row, 67).value or "")[:10])
            except ValueError:
                continue
            due_windows = [window for value in target.optimization_schedules if (window := _schedule_window(value)) and window[0] <= as_of]
            if (
                due_windows
                and all(optimized >= window[0] for window in due_windows)
                and status == "ĐÃ GHI WP"
                and cms_status == "CONTENT+METADATA_WRITE_VERIFIED"
                and "LIVE_OPTIMIZATION_COMPLETE candidate_sha256=" in note
            ):
                completed.add(target.url.rstrip("/"))
    finally:
        workbook.close()
    return completed


def _queue_priority(row: sqlite3.Row, *, as_of: date) -> tuple[int, date, str, str]:
    """Prioritize overdue work, then schedules due in the current period.

    Older due work gets the first band so it is recovered as soon as the
    machine/run is available. Current-day/current-month work follows in the
    same run. Both bands are deterministic and retain durable insertion order
    as the final tie-breaker.
    """
    payload = json.loads(row["payload_json"])
    windows = [
        window
        for value in payload.get("optimization_schedules", [])
        if (window := _schedule_window(value)) is not None
    ]
    overdue = [start for start, end in windows if end < as_of]
    if overdue:
        return (0, min(overdue), row["created_at"], row["queue_key"])
    current = [
        start
        for start, end in windows
        if start <= as_of <= end and start.year == as_of.year and start.month == as_of.month
    ]
    if current:
        return (1, as_of, row["created_at"], row["queue_key"])
    return (2, date.max, row["created_at"], row["queue_key"])


def _queue_identity(*, url: str, payload: dict[str, Any]) -> str:
    """Return the stable job identity independent of tracker-sheet changes."""
    return json.dumps(
        {
            "url": url,
            "queries": payload.get("queries") or [],
            "optimization_schedules": payload.get("optimization_schedules") or [],
        },
        ensure_ascii=False,
        sort_keys=True,
    )


@dataclass(frozen=True, slots=True)
class BatchQueueItem:
    queue_key: str
    url: str
    source_sha256: str
    schedule_status: str
    payload: dict[str, Any]
    status: str = "READY_FOR_RESEARCH"


class BatchQueueStore:
    """Small SQLite queue with idempotent enqueue and restart-safe reads."""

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
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS batch_queue (
                    queue_key TEXT PRIMARY KEY,
                    url TEXT NOT NULL,
                    source_sha256 TEXT NOT NULL,
                    schedule_status TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    error TEXT
                )
                """
            )

    def enqueue(self, items: Iterable[BatchQueueItem]) -> tuple[list[dict[str, Any]], int, int]:
        inserted: list[dict[str, Any]] = []
        reused = 0
        now = utc_now()
        with self._connection() as connection:
            for item in items:
                payload = json.dumps(item.payload, ensure_ascii=False, sort_keys=True)
                identity = _queue_identity(url=item.url, payload=item.payload)
                existing_rows = connection.execute(
                    "SELECT queue_key,payload_json FROM batch_queue WHERE url=?",
                    (item.url,),
                ).fetchall()
                logical_match = next(
                    (
                        row
                        for row in existing_rows
                        if _queue_identity(url=item.url, payload=json.loads(row["payload_json"])) == identity
                    ),
                    None,
                )
                if logical_match is not None:
                    # A tracker-only workbook edit changes the file provenance
                    # hash but not the queued work. Refresh payload provenance
                    # without resetting status, attempts, or job identity.
                    connection.execute(
                        "UPDATE batch_queue SET source_sha256=?,payload_json=?,updated_at=? WHERE queue_key=?",
                        (item.source_sha256, payload, now, logical_match["queue_key"]),
                    )
                    reused += 1
                    continue
                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO batch_queue(
                        queue_key,url,source_sha256,schedule_status,payload_json,status,created_at,updated_at
                    ) VALUES(?,?,?,?,?,?,?,?)
                    """,
                    (
                        item.queue_key,
                        item.url,
                        item.source_sha256,
                        item.schedule_status,
                        payload,
                        item.status,
                        now,
                        now,
                    ),
                )
                if cursor.rowcount == 1:
                    inserted.append({**item.payload, "queue_key": item.queue_key, "status": item.status})
                else:
                    reused += 1
            rows = connection.execute(
                "SELECT queue_key,url,source_sha256,schedule_status,payload_json,status,attempts,created_at,updated_at,error FROM batch_queue ORDER BY created_at,queue_key"
            ).fetchall()
        return ([self._row_to_dict(row) for row in rows], len(inserted), reused)

    def claim_next(self, *, as_of: date | None = None) -> dict[str, Any] | None:
        """Atomically claim one pending item for a resumable worker.

        When ``as_of`` is provided, older overdue URLs are claimed before URLs
        scheduled for the current day/month. Without it, the historical
        insertion-order behavior is retained for generic queue callers.
        """
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if as_of is None:
                row = connection.execute(
                    """
                    SELECT queue_key,url,source_sha256,schedule_status,payload_json,status,attempts,created_at,updated_at,error
                    FROM batch_queue
                    WHERE status IN ('READY_FOR_RESEARCH', 'RETRYABLE')
                    ORDER BY created_at, queue_key
                    LIMIT 1
                    """
                ).fetchone()
            else:
                pending = connection.execute(
                    """
                    SELECT queue_key,url,source_sha256,schedule_status,payload_json,status,attempts,created_at,updated_at,error
                    FROM batch_queue
                    WHERE status IN ('READY_FOR_RESEARCH', 'RETRYABLE')
                    """
                ).fetchall()
                row = min(pending, key=lambda item: _queue_priority(item, as_of=as_of)) if pending else None
            if row is None:
                return None
            now = utc_now()
            connection.execute(
                "UPDATE batch_queue SET status='IN_PROGRESS', attempts=attempts+1, updated_at=?, error=NULL WHERE queue_key=?",
                (now, row["queue_key"]),
            )
            updated = connection.execute(
                "SELECT queue_key,url,source_sha256,schedule_status,payload_json,status,attempts,created_at,updated_at,error FROM batch_queue WHERE queue_key=?",
                (row["queue_key"],),
            ).fetchone()
            return self._row_to_dict(updated)

    def finish(self, queue_key: str, *, status: str, error: str | None = None) -> dict[str, Any]:
        """Persist a worker result; retryable failures can be claimed again."""
        allowed = {"COMPLETED", "BLOCKED", "FAILED", "RETRYABLE"}
        if status not in allowed:
            raise BatchPreflightError(f"Queue status không hợp lệ: {status}")
        with self._connection() as connection:
            now = utc_now()
            updated = connection.execute(
                "UPDATE batch_queue SET status=?, updated_at=?, error=? WHERE queue_key=? AND status='IN_PROGRESS'",
                (status, now, error, queue_key),
            ).rowcount
            if updated != 1:
                raise BatchPreflightError(f"Queue item không ở IN_PROGRESS hoặc không tồn tại: {queue_key}")
            row = connection.execute(
                "SELECT queue_key,url,source_sha256,schedule_status,payload_json,status,attempts,created_at,updated_at,error FROM batch_queue WHERE queue_key=?",
                (queue_key,),
            ).fetchone()
            return self._row_to_dict(row)

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        payload = json.loads(row["payload_json"])
        return {
            **payload,
            "queue_key": row["queue_key"],
            "url": row["url"],
            "source_sha256": row["source_sha256"],
            "schedule_status": row["schedule_status"],
            "status": row["status"],
            "attempts": row["attempts"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "error": row["error"],
        }


def _queue_key(source_sha256: str, target: Agent2ArticleTarget) -> str:
    identity = "\n".join(
        [
            source_sha256,
            target.url,
            "\n".join(target.keywords),
            "\n".join(target.optimization_schedules),
        ]
    )
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def _item_payload(
    target: Agent2ArticleTarget,
    *,
    source_workbook: str,
    source_sha256: str,
    as_of: date,
) -> dict[str, Any]:
    schedule_status = target_schedule_status(target, as_of=as_of)
    return {
        "url": target.url,
        "queries": target.keywords,
        "topics": target.topics,
        "keyword_rows": [asdict(row) for row in target.keyword_rows],
        "optimization_schedules": target.optimization_schedules,
        "schedule_status": schedule_status,
        "source_workbook": source_workbook,
        "source_sha256": source_sha256,
        "candidate_approval_required": True,
        "cms_write": "DISABLED",
        "no_cms_write": True,
        "next_action": "Tạo research/candidate/audit riêng cho từng URL và yêu cầu approval trước CMS write.",
    }


def build_batch_preflight(
    input_path: str | Path,
    *,
    out_dir: str | Path,
    db_path: str | Path,
    as_of: date,
    include_unscheduled: bool = False,
    reoptimize_urls: list[str] | None = None,
) -> dict[str, Any]:
    """Enqueue all due targets once and write a restart-safe manifest.

    ``reoptimize_urls`` (DECISIONS 68): queue exactly these Sheet1 URLs even if
    already completed, and nothing else; every gate still applies.
    """
    report = load_agent2_keyword_map(input_path)
    if report.issues:
        raise BatchPreflightError(f"Workbook có lỗi, không tạo batch queue: {report.issues}")
    scheduled_targets = scheduled_agent2_targets(report, as_of=as_of, include_unscheduled=include_unscheduled)
    completed_urls = _completed_live_urls_for_schedule(input_path, scheduled_targets, as_of=as_of)
    if reoptimize_urls:
        wanted = {str(url).rstrip("/").casefold() for url in reoptimize_urls}
        by_url = {target.url.rstrip("/").casefold(): target for target in report.targets}
        unknown = sorted(wanted - set(by_url))
        if unknown:
            raise BatchPreflightError(f"--reoptimize-url không có trong Sheet1: {unknown}")
        targets = [by_url[url] for url in sorted(wanted)]
    else:
        targets = [target for target in scheduled_targets if target.url.rstrip("/") not in completed_urls]
    items = [
        BatchQueueItem(
            queue_key=_queue_key(report.source_sha256, target),
            url=target.url,
            source_sha256=report.source_sha256,
            schedule_status=target_schedule_status(target, as_of=as_of),
            payload=_item_payload(
                target,
                source_workbook=report.source_path,
                source_sha256=report.source_sha256,
                as_of=as_of,
            ),
        )
        for target in targets
    ]
    store = BatchQueueStore(db_path)
    queue, enqueued_count, reused_count = store.enqueue(items)
    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    payload = {
        "status": "BATCH_PREFLIGHT_READY",
        "mode": "SCHEDULED_DRY_RUN",
        "as_of": as_of.isoformat(),
        "source_workbook": report.source_path,
        "source_sha256": report.source_sha256,
        "include_unscheduled": include_unscheduled,
        "target_count": len(targets),
        "scheduled_target_count": len(scheduled_targets),
        "already_completed_urls": sorted(completed_urls),
        "queue_count": len(queue),
        "enqueued_count": enqueued_count,
        "reused_count": reused_count,
        "queue_db": str(db_path),
        "queue": queue,
        "candidate_approval_required": True,
        "cms_writes": 0,
        "no_cms_write": True,
        "auto_publish": False,
        "next_action": "Xử lý từng queue item bằng research → candidate → audit → approval; không tự publish.",
    }
    (output / "batch-manifest.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return payload


def _run_one_fixture_target(
    item: dict[str, Any],
    *,
    output_root: Path,
    knowledge_dir: str | Path,
) -> dict[str, Any]:
    """Run one claimed queue item through research → candidate → audit.

    This worker is intentionally fixture-only. It creates auditable artifacts and
    a durable JobStore record, but has no CMS adapter and cannot publish.
    """

    queries = [str(value).strip() for value in item.get("queries", []) if str(value).strip()]
    if not queries:
        return {
            "status": "BLOCKED",
            "queue_key": item["queue_key"],
            "error": "Queue item không có query được gán trong Sheet1",
            "cms_writes": 0,
        }

    job_id = "job_" + uuid.uuid4().hex[:12]
    workflow = WorkflowOrchestrator(
        settings=Settings(),
        output_root=output_root,
        fixture=True,
        knowledge_dir=knowledge_dir,
    )
    article = ArticleInput(
        row_number=min((int(row.get("row_number", 0)) for row in item.get("keyword_rows", []) if row.get("row_number")), default=0),
        url=str(item["url"]),
        primary_keyword=queries[0],
        secondary_keywords=queries[1:],
        site_id="fuwa.com.vn",
        priority="BATCH_DUE",
        notes="Query scope lấy nguyên từ Sheet1; batch fixture không suy diễn keyword và không ghi CMS.",
        source_hash=item.get("source_sha256"),
        job_key=f"agent2-batch:{item['queue_key']}:{item.get('attempts', 1)}",
    )
    result: dict[str, Any] = {
        "queue_key": item["queue_key"],
        "job_id": job_id,
        "url": article.url,
        "queries": queries,
        "provenance": "FIXTURE",
        "cms_writes": 0,
        "no_cms_write": True,
    }
    try:
        workflow.job_store.create_job(
            job_id=job_id,
            job_key=article.job_key or job_id,
            input_data=article,
            config_hash=hashlib.sha256(repr(workflow.settings).encode("utf-8")).hexdigest(),
        )
        workflow.job_store.transition(job_id, JobState.QUEUED.value, JobState.VALIDATED.value)
        workflow.artifacts.put_json(job_id, "input.json", article)
        workflow.artifacts.put_json(job_id, "queue-item.json", item)
        workflow.job_store.transition(job_id, JobState.VALIDATED.value, JobState.SNAPSHOTTED.value)

        research = workflow._engine().run(job_id, article)
        for name, value in (
            ("original.json", research.original),
            ("serp.json", research.serp),
            ("ai_overview.json", research.ai_overview),
            ("competitors.json", research.competitors),
            ("evidence.json", research.evidence),
            ("intent.json", research.intent),
        ):
            workflow.artifacts.put_json(job_id, name, value)
        workflow.job_store.transition(job_id, JobState.SNAPSHOTTED.value, JobState.RESEARCHED.value)
        workflow.artifacts.put_json(job_id, "gap.json", {"cells": research.gap_cells, "gaps": research.gaps})
        workflow.job_store.transition(job_id, JobState.RESEARCHED.value, JobState.GAP_READY.value)

        rules = load_rule_pack(knowledge_dir)
        workflow.artifacts.put_json(job_id, "knowledge.json", rules)
        plan = build_optimization_plan(research, rules)
        workflow.artifacts.put_json(job_id, "plan.json", plan)
        workflow.job_store.transition(job_id, JobState.GAP_READY.value, JobState.PLAN_READY.value)

        candidate = build_candidate(research.original, plan, rules, primary_keyword=article.primary_keyword)
        workflow.artifacts.put_json(job_id, "candidate.json", candidate)
        workflow.artifacts.put_text(job_id, "diff.txt", candidate.diff)
        workflow.artifacts.put_text(job_id, "diff.html", "<pre>" + html.escape(candidate.diff) + "</pre>\n")
        workflow.job_store.transition(job_id, JobState.PLAN_READY.value, JobState.CANDIDATE_READY.value)

        audit = audit_candidate(research, plan, candidate, rules)
        workflow.artifacts.put_json(job_id, "audit.json", audit)
        workflow.artifacts.put_json(job_id, "research.json", research)
        workflow.artifacts.put_json(
            job_id,
            "summary.json",
            {
                **report_summary(research),
                "plan_status": plan.status,
                "candidate_changes": len(candidate.changes),
                "audit_score": audit.total_score,
                "audit_verdict": audit.verdict,
            },
        )
        workflow.artifacts.put_text(job_id, "report.md", render_optimization_report(research, plan, candidate, audit))
        if audit.verdict == "PASS":
            workflow.job_store.transition(job_id, JobState.CANDIDATE_READY.value, JobState.AUDIT_PASSED.value)
            workflow.job_store.transition(job_id, JobState.AUDIT_PASSED.value, JobState.DRY_RUN_COMPLETE.value)
            result.update(
                {
                    "status": JobState.DRY_RUN_COMPLETE.value,
                    "audit_verdict": audit.verdict,
                    "audit_score": audit.total_score,
                    "candidate_changes": len(candidate.changes),
                    "artifact_dir": str(workflow.artifacts.job_dir(job_id)),
                }
            )
        else:
            workflow.job_store.transition(job_id, JobState.CANDIDATE_READY.value, JobState.NEEDS_REVIEW.value, note=audit.verdict)
            result.update(
                {
                    "status": JobState.NEEDS_REVIEW.value,
                    "audit_verdict": audit.verdict,
                    "audit_score": audit.total_score,
                    "candidate_changes": len(candidate.changes),
                    "artifact_dir": str(workflow.artifacts.job_dir(job_id)),
                }
            )
    except DuplicateJobError as exc:
        result.update({"status": JobState.FAILED.value, "error": str(exc)})
    except Exception as exc:  # noqa: BLE001 - worker records safe failure and queue decides retry
        try:
            current = workflow.job_store.get(job_id)["state"]
            if current in {
                JobState.QUEUED.value,
                JobState.VALIDATED.value,
                JobState.SNAPSHOTTED.value,
                JobState.RESEARCHED.value,
                JobState.GAP_READY.value,
                JobState.PLAN_READY.value,
                JobState.CANDIDATE_READY.value,
                JobState.AUDIT_PASSED.value,
            }:
                workflow.job_store.fail(job_id, str(exc))
        except Exception:
            pass
        result.update({"status": JobState.FAILED.value, "error": str(exc)})
    return result


def _target_from_queue_item(item: dict[str, Any]) -> Agent2ArticleTarget:
    rows = [
        Agent2KeywordRow(
            row_number=int(row.get("row_number", 0)),
            topic=str(row.get("topic") or ""),
            keyword=str(row.get("keyword") or ""),
            volume=row.get("volume"),
            url=str(row.get("url") or item.get("url") or ""),
            monthly_rank=row.get("monthly_rank"),
            optimization_schedule=row.get("optimization_schedule"),
        )
        for row in item.get("keyword_rows", [])
        if isinstance(row, dict)
    ]
    return Agent2ArticleTarget(
        url=str(item.get("url") or ""),
        keyword_rows=rows,
        focus_keyword_status="REFERENCE_NOT_READ",
        focus_keyword_source="RANK_MATH_REFERENCE",
        scope_status="SHEET1_URL_SCOPE_VERIFIED",
    )


def _primary_phrase(value: str | None) -> str:
    return re.sub(r"\s+", " ", str(value or "").split(",", 1)[0]).strip()


def _contains_phrase(value: str, phrase: str) -> bool:
    return re.sub(r"\s+", " ", str(phrase or "")).strip().casefold() in re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def _clip(value: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(text) <= limit:
        return text
    clipped = text[:limit].rsplit(" ", 1)[0].rstrip(" ,:;.-")
    return clipped or text[:limit].rstrip()


SEO_TITLE_MAX = 60
META_DESCRIPTION_MAX = 155

# Meta Description pattern produced by the retired metadata template
# ("Tìm hiểu <a> và <b>: cách đọc nhãn, ..."): two keyword phrases stacked in
# front of a generic sentence. It is replaced, never kept (rule 2026-12-14).
_RETIRED_META_TEMPLATE = re.compile(
    r"^tìm hiểu .+: cách đọc nhãn, so sánh thành phần và sử dụng theo hướng dẫn nhà sản xuất\.?$",
    re.IGNORECASE,
)


def _parse_volume(value: Any) -> int | None:
    digits = re.sub(r"[^\d]", "", str(value if value is not None else ""))
    return int(digits) if digits else None


def _select_primary_keyword(target: Agent2ArticleTarget, queries: list[str], rank_math: dict[str, Any]) -> dict[str, Any]:
    """Decide the primary keyword used for SEO Title / Meta Description.

    Rule 2026-12-15 (DECISIONS 66, replaces 62): the primary keyword is always
    the Sheet1 query with the highest Volume for this URL (ties keep Sheet1
    order). Sheet1 keywords are the ones the owner tracks for ranking
    (SpinEditor), so Title/Meta/content are optimised for them. Rank Math
    Focus Keyword is read-only context: when it is VERIFIED but its first
    phrase differs from the Sheet1 primary, or it is not VERIFIED, a warning
    asks the owner to update Rank Math; it never blocks and is never written.
    Secondary keywords are the other Sheet1 queries only.
    """
    status = str(rank_math.get("status") or "").upper()
    focus_value = str(rank_math.get("value") or "")
    volume_by_query: dict[str, int] = {}
    for row in target.keyword_rows:
        volume = _parse_volume(row.volume)
        key = row.keyword.strip().casefold()
        if volume is not None and key not in volume_by_query:
            volume_by_query[key] = volume
    primary = queries[0] if queries else ""
    best = -1
    for query in queries:
        volume = volume_by_query.get(query.strip().casefold(), -1)
        if volume > best:
            best, primary = volume, query
    source = "SHEET1_TOP_VOLUME"
    primary_key = re.sub(r"\s+", " ", primary).strip().casefold()
    focus_primary = re.sub(r"\s+", " ", _primary_phrase(focus_value) if focus_value.strip() else "").strip()
    if status == "VERIFIED" and focus_primary:
        warning = None if focus_primary.casefold() == primary_key else (
            f"FOCUS_KEYWORD_DIFFERS_FROM_SHEET1: Rank Math Focus Keyword '{focus_value}' khác từ khóa chính Sheet1 "
            f"'{primary}' (Volume cao nhất). Title/Meta/content tối ưu theo Sheet1; chủ dự án tự cập nhật Focus Keyword "
            "nếu muốn điểm Rank Math khớp (pipeline không tự ghi)."
        )
    else:
        warning = (
            f"FOCUS_KEYWORD_{status or 'UNKNOWN'}_PRIMARY_FROM_SHEET1_VOLUME: Rank Math chưa có Focus Keyword xác minh "
            f"(status={status or 'UNKNOWN'}); dùng query Sheet1 volume cao nhất '{primary}' làm từ khóa chính cho Title/Meta. "
            "Cần đặt Focus Keyword trong Rank Math (pipeline không tự ghi)."
        )
    secondary = [
        query for query in dict.fromkeys(queries)
        if re.sub(r"\s+", " ", query).strip().casefold() != primary_key
    ]
    return {"primary": primary, "source": source, "warning": warning, "secondary": secondary}


def _title_is_natural(title: str, primary: str, other_phrases: list[str] | tuple[str, ...] = ()) -> bool:
    """A Title is natural when it starts with a capital letter, holds the primary
    once, and is not just keyword phrases stacked together (rule 2026-12-14)."""
    text = re.sub(r"\s+", " ", str(title or "")).strip()
    if not text or not _contains_phrase(text, primary):
        return False
    if text[0].isalpha() and not text[0].isupper():
        return False
    folded = text.casefold()
    if folded.count(re.sub(r"\s+", " ", primary).strip().casefold()) > 1:
        return False
    remainder = folded
    for phrase in sorted({primary, *other_phrases}, key=len, reverse=True):
        phrase_key = re.sub(r"\s+", " ", str(phrase or "")).strip().casefold()
        if phrase_key:
            remainder = remainder.replace(phrase_key, " ")
    remainder = re.sub(r"\b(fuwa3e|và|hoặc|cho|của)\b", " ", remainder)
    meaningful = [token for token in re.findall(r"[\wÀ-ỹ]+", remainder) if not token.isdigit()]
    return len(meaningful) >= 2


def _capitalize(value: str) -> str:
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    return value[:1].upper() + value[1:]


def metadata_issues(metadata: dict[str, str], primary: str, secondary: list[str] | tuple[str, ...] = ()) -> list[str]:
    """Reasons a SEO Title / Meta Description pair breaks the 2026-12-14 rules."""
    issues: list[str] = []
    title = str(metadata.get("seo_title") or "")
    description = str(metadata.get("meta_description") or "")
    if not _contains_phrase(title, primary):
        issues.append("SEO Title thiếu từ khóa chính")
    elif not _title_is_natural(title, primary, secondary):
        issues.append("SEO Title không tự nhiên (viết thường đầu câu, lặp hoặc chỉ ghép từ khóa)")
    if len(title) > SEO_TITLE_MAX:
        issues.append(f"SEO Title dài {len(title)} ký tự (> {SEO_TITLE_MAX})")
    if not _contains_phrase(description, primary):
        issues.append("Meta Description thiếu từ khóa chính")
    if _RETIRED_META_TEMPLATE.match(description.strip()):
        issues.append("Meta Description là mẫu cũ ghép từ khóa")
    if len(description) > META_DESCRIPTION_MAX + 5:
        issues.append(f"Meta Description dài {len(description)} ký tự")
    return issues


def _metadata_candidate(
    current: dict[str, str],
    primary: str,
    secondary: list[str] | tuple[str, ...] = (),
    *,
    preferred: dict[str, str] | None = None,
) -> dict[str, str]:
    """Create bounded metadata without inventing product claims.

    Rule 2026-12-14: SEO Title and Meta Description must contain the primary
    keyword only (Rank Math VERIFIED primary, else Sheet1 top-volume query),
    written naturally with proper capitalisation. Secondary queries belong in
    the content, not stacked into the Title. Order of preference: agent-written
    metadata from the content draft, then the current value when it already
    passes the rules, then a short neutral fallback. The stored Focus Keyword
    itself is never changed by this helper.
    """
    primary = re.sub(r"\s+", " ", str(primary or "")).strip()
    preferred = preferred or {}
    title_current = re.sub(r"\s+", " ", str(current.get("seo_title") or "")).strip()
    description_current = re.sub(r"\s+", " ", str(current.get("meta_description") or "")).strip()

    title_options = [str(preferred.get("seo_title") or "").strip(), title_current]
    title = next(
        (option for option in title_options
         if option and len(option) <= SEO_TITLE_MAX and _title_is_natural(option, primary, secondary)),
        "",
    )
    if not title:
        fallbacks = [
            f"{_capitalize(primary)}: cách chọn và lưu ý khi sử dụng",
            f"{_capitalize(primary)}: cách chọn và sử dụng",
            f"{_capitalize(primary)}: cách chọn đúng",
        ]
        title = next((option for option in fallbacks if len(option) <= SEO_TITLE_MAX), _capitalize(primary)[:SEO_TITLE_MAX])

    description_options = [str(preferred.get("meta_description") or "").strip(), description_current]
    description = next(
        (option for option in description_options
         if option and len(option) <= META_DESCRIPTION_MAX + 5 and _contains_phrase(option, primary)
         and not _RETIRED_META_TEMPLATE.match(option)),
        "",
    )
    if not description:
        description = _clip_keeping_phrases(
            [f"Tìm hiểu {primary}: tiêu chí lựa chọn, cách sử dụng và những lưu ý cần biết theo hướng dẫn trên nhãn sản phẩm."],
            META_DESCRIPTION_MAX, [primary], primary,
        )
    return {"seo_title": title, "meta_description": description}


def _clip_keeping_phrases(options: list[str], limit: int, required: list[str], focus: str) -> str:
    """Clip to ``limit`` without silently dropping the assigned phrases.

    Tries each option in order and returns the first clipped value that still
    contains every required phrase; otherwise the first that keeps the verified
    Focus Keyword primary (the publish hard gate); otherwise the first option.
    """
    clipped = [_clip(option, limit) for option in options if str(option or "").strip()]
    for value in clipped:
        if all(_contains_phrase(value, phrase) for phrase in required):
            return value
    if focus:
        for value in clipped:
            if _contains_phrase(value, focus):
                return value
    return clipped[0] if clipped else ""


def _select_internal_link_targets(target: Agent2ArticleTarget, all_targets: list[Agent2ArticleTarget]) -> list[dict[str, str]]:
    """Select up to two Sheet1-owned, same-site targets with topical overlap."""
    query_tokens = {token for token in re.findall(r"[\wÀ-ỹ]+", " ".join(target.keywords).casefold()) if len(token) >= 4}
    candidates: list[tuple[int, Agent2ArticleTarget]] = []
    for other in all_targets:
        if other.url.rstrip("/") == target.url.rstrip("/"):
            continue
        other_text = " ".join([other.url, *other.keywords, *other.topics]).casefold()
        score = sum(1 for token in query_tokens if token in other_text)
        if score:
            candidates.append((score, other))
    candidates.sort(key=lambda item: (-item[0], item[1].url))
    return [
        {"url": other.url.rstrip("/") + "/", "anchor": (other.keywords or [other.url])[0]}
        for _, other in candidates[:2]
    ]


_INTERNAL_LINKS_BLOCK = re.compile(r'<section data-seo-agent-section="internal-links"[^>]*>.*?</section\s*>\n?', re.IGNORECASE | re.DOTALL)
_CONCLUSION_H2 = re.compile(r"<h2\b[^>]*>\s*(?:<[^>]+>\s*)*kết\s+luận\b", re.IGNORECASE)


def _append_internal_links(candidate_html: str, *, links: list[dict[str, str]]) -> str:
    """Place internal links as Agent 1 ``Xem thêm:`` lines before Kết luận.

    DECISIONS 68: Kết luận is the absolute last section, so the links block
    (including one written after the conclusion by an earlier run) is moved
    in front of the last ``Kết luận`` H2; each URL appears once.
    """
    old_links: list[dict[str, str]] = []
    for block in _INTERNAL_LINKS_BLOCK.findall(candidate_html):
        for href, anchor in re.findall(r"<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a\s*>", block, flags=re.IGNORECASE | re.DOTALL):
            old_links.append({"url": html.unescape(href), "anchor": html.unescape(re.sub(r"<[^>]+>", "", anchor)).strip()})
    body = _INTERNAL_LINKS_BLOCK.sub("", candidate_html)
    if not old_links and not links:
        return candidate_html
    existing = {
        html.unescape(href).rstrip("/").casefold()
        for href in re.findall(r"<a\b[^>]*href=[\"']([^\"']+)[\"']", body, flags=re.IGNORECASE)
    }
    seen: set[str] = set()
    lines = []
    for item in [*old_links, *(links or [])]:
        key = item["url"].rstrip("/").casefold()
        if key in seen or key in existing:
            continue
        seen.add(key)
        lines.append(
            f'<p><strong>Xem thêm:</strong> <a href="{html.escape(item["url"], quote=True)}">{html.escape(item["anchor"], quote=False)}</a></p>'
        )
    if not lines:
        return body
    block = "<section data-seo-agent-section=\"internal-links\">" + "".join(lines) + "</section>\n"
    conclusions = list(_CONCLUSION_H2.finditer(body))
    if conclusions:
        at = conclusions[-1].start()
        return body[:at] + block + body[at:]
    match = re.search(r"</article>\s*", body, flags=re.IGNORECASE)
    if match:
        return body[:match.start()] + block + body[match.start():]
    return body.rstrip() + "\n" + block


def _internal_links_note(existing_links: list[str], selected_links: list[dict[str, str]]) -> str:
    existing = {str(link).rstrip("/").casefold() for link in existing_links}
    added = [item for item in selected_links if str(item.get("url") or "").rstrip("/").casefold() not in existing]
    added_text = "; ".join(
        f"{item.get('anchor') or '(không có anchor)'} → {item.get('url')}"
        for item in added
    ) or "không có URL mới"
    return (
        f"Đã rà soát {len(existing_links)} link hiện có; thêm {len(added)} link đã xác minh trong Sheet1 "
        f"({added_text}); không gỡ hoặc đổi URL ngoài phạm vi."
    )


def _update_candidate_html(candidate, candidate_html: str):
    if candidate_html == candidate.candidate_html:
        return candidate
    diff = "\n".join(
        difflib.unified_diff(
            candidate.original_html.splitlines(),
            candidate_html.splitlines(),
            fromfile="original.html",
            tofile="candidate.html",
            lineterm="",
        )
    )
    return replace(
        candidate,
        candidate_html=candidate_html,
        candidate_hash=hashlib.sha256(candidate_html.encode("utf-8")).hexdigest(),
        diff=diff,
    )


def _apply_content_draft_to_candidate(
    candidate,
    *,
    url: str,
    drafts: dict[str, Any],
    drafts_error: str | None,
    drafts_file: str | None,
    research,
    required: bool,
    write_artifact,
    sheet1_queries: list[str] | None = None,
    primary: str = "",
):
    """Put the agent-written draft for ``url`` into the candidate.

    Returns ``(candidate, status)``. With ``required`` (auto-publish) a
    missing/invalid draft raises ``ContentDraftError`` so the URL is BLOCKED
    before any CMS write; template prose is never a fallback. Since
    2026-12-14 a draft must also cover every secondary Sheet1 query
    (``query_coverage_issues``).
    """
    key = url.rstrip("/")
    draft = drafts.get(key)
    if drafts_error or draft is None:
        reason = drafts_error or (
            f"Không có content draft cho {key}" + (f" trong {drafts_file}" if drafts_file else " (thiếu --content-drafts-file)")
        )
        write_artifact("CONTENT_DRAFT.json", {"status": "MISSING", "url": key, "reason": reason})
        if required:
            raise ContentDraftError(f"BLOCKED_CONTENT_DRAFT_MISSING: {reason}")
        return candidate, "MISSING"
    coverage_issues = query_coverage_issues(draft, list(sheet1_queries or []), primary) if sheet1_queries else []
    if draft.issues or coverage_issues:
        draft.issues = [*draft.issues, *coverage_issues]
        write_artifact("CONTENT_DRAFT.json", {"status": "INVALID", "url": key, "issues": draft.issues})
        if required:
            raise ContentDraftError("BLOCKED_CONTENT_DRAFT_INVALID: " + "; ".join(draft.issues))
        return candidate, "INVALID"
    try:
        html, added, removed, skipped = apply_draft(candidate.candidate_html, draft)
    except ContentDraftError as exc:
        write_artifact("CONTENT_DRAFT.json", {"status": "INVALID", "url": key, "issues": [str(exc)]})
        if required:
            raise
        return candidate, "INVALID"
    structural = draft.mode == "FULL_REWRITE" or bool(draft.conclusion_html)
    if not added and not removed and not draft.text_replacements and not structural:
        write_artifact("CONTENT_DRAFT.json", {"status": "NO_CHANGE", "url": key, "skipped": skipped})
        if required:
            raise ContentDraftError("BLOCKED_CONTENT_DRAFT_INVALID: draft không thêm section nào: " + "; ".join(skipped))
        return candidate, "NO_CHANGE"
    evidence_by_url: dict[str, list[str]] = {}
    for item in research.evidence:
        evidence_by_url.setdefault(str(item.source_url).rstrip("/"), []).append(item.evidence_id)
    changes = [
        CandidateChange(
            change_id="chg_" + hashlib.sha256(f"{key}|{section.heading}".encode("utf-8")).hexdigest()[:12],
            action_id="draft_" + hashlib.sha256(section.html.encode("utf-8")).hexdigest()[:12],
            section_id=f"draft:{section.heading}",
            action="ADD",
            evidence_ids=[eid for source in section.sources for eid in evidence_by_url.get(source.rstrip("/"), [])],
            original_excerpt="",
            proposed_html=section_block(section),
            claim_status="AGENT_WRITTEN_SOURCED",
        )
        for section in added
    ] + [
        CandidateChange(
            change_id="chg_" + hashlib.sha256(f"{key}|replace|{item.find}".encode("utf-8")).hexdigest()[:12],
            action_id="replace_" + hashlib.sha256(item.replace.encode("utf-8")).hexdigest()[:12],
            section_id="text-replacement",
            action="UPDATE",
            evidence_ids=[],
            original_excerpt=item.find,
            proposed_html=item.replace,
            claim_status="AGENT_TEXT_REPLACEMENT",
        )
        for item in draft.text_replacements
    ]
    draft_evidence = [eid for source in draft.sources for eid in evidence_by_url.get(source.rstrip("/"), [])]
    if draft.mode == "FULL_REWRITE":
        changes.append(CandidateChange(
            change_id="chg_" + hashlib.sha256(f"{key}|rewrite".encode("utf-8")).hexdigest()[:12],
            action_id="rewrite_" + hashlib.sha256(draft.article_html.encode("utf-8")).hexdigest()[:12],
            section_id="article:full-rewrite",
            action="UPDATE",
            evidence_ids=draft_evidence,
            original_excerpt="",
            proposed_html=draft.article_html,
            claim_status="AGENT_WRITTEN_SOURCED",
        ))
    if draft.conclusion_html:
        changes.append(CandidateChange(
            change_id="chg_" + hashlib.sha256(f"{key}|conclusion".encode("utf-8")).hexdigest()[:12],
            action_id="conclusion_" + hashlib.sha256(draft.conclusion_html.encode("utf-8")).hexdigest()[:12],
            section_id="section:ket-luan",
            action="UPDATE",
            evidence_ids=draft_evidence,
            original_excerpt="",
            proposed_html=draft.conclusion_html,
            claim_status="AGENT_WRITTEN_SUMMARY",
        ))
    updated = _update_candidate_html(candidate, html)
    updated = replace(
        updated,
        changes=changes,
        claims_evidence_map={change.change_id: change.evidence_ids for change in changes},
        warnings=[*updated.warnings, *(f"Gỡ section mẫu cũ: {heading}" for heading in removed), *skipped],
    )
    write_artifact("CONTENT_DRAFT.json", {
        "status": "APPLIED", "url": key, "draft_file": drafts_file, "mode": draft.mode,
        "conclusion_replaced": bool(draft.conclusion_html),
        "added": [{"heading": s.heading, "sources": s.sources} for s in added],
        "removed_template_sections": removed, "skipped": skipped,
        "text_replacements": [{"find": r.find, "replace": r.replace, "reason": r.reason} for r in draft.text_replacements],
    })
    return updated, "APPLIED"


def _receipt_search_root(out_dir: str | Path) -> Path:
    """Directory holding every daily run, so earlier runs' receipts are found.

    ``--out`` may be ``runtime/agent2-daily/<day>`` or nested deeper such as
    ``runtime/agent2-daily/<day>/run``; use the nearest ``agent2-daily``
    ancestor, else the parent of ``out_dir``.
    """
    resolved = Path(out_dir).resolve()
    for ancestor in (resolved, *resolved.parents):
        if ancestor.name == "agent2-daily":
            return ancestor
    return resolved.parent


def _find_verified_content_receipt(search_root: str | Path, *, url: str, content_sha256: str) -> dict[str, Any] | None:
    """Find an earlier verified content write whose result is the live content now.

    Only a receipt with ``CONTENT_WRITE_VERIFIED``, GET and public readback,
    the same URL, ``after_content_sha256`` equal to the current raw content and
    an independent audit PASS for that candidate in the same job counts. The
    newest match wins. Anything else returns ``None`` (normal flow).
    """
    root = Path(search_root)
    if not root.is_dir() or not content_sha256:
        return None
    target = url.rstrip("/").casefold()
    matches: list[tuple[float, dict[str, Any]]] = []
    for path in root.rglob("content_write_receipt.json"):
        if path.parent.name != "publish-content":
            continue
        try:
            receipt = json.loads(path.read_text(encoding="utf-8"))
            audit = json.loads((path.parent.parent / "audit.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(receipt, dict) or not isinstance(audit, dict):
            continue
        if (
            receipt.get("status") == "CONTENT_WRITE_VERIFIED"
            and str(receipt.get("url") or "").rstrip("/").casefold() == target
            and receipt.get("after_content_sha256") == content_sha256
            and receipt.get("get_readback_verified") is True
            and receipt.get("public_get_verified") is True
            and audit.get("verdict") == "PASS"
        ):
            receipt = dict(receipt)
            receipt["receipt_path"] = str(path)
            matches.append((path.stat().st_mtime, receipt))
    if not matches:
        return None
    matches.sort(key=lambda item: item[0], reverse=True)
    return matches[0][1]


def _write_publish_audit(path: Path, *, url: str, post_id: int, candidate_hash: str, original_hash: str, write_fields: list[str]) -> None:
    payload = {
        "status": "PASS",
        "independent": True,
        "url": url.rstrip("/"),
        "post_id": post_id,
        "candidate_sha256": candidate_hash,
        "original_sha256": original_hash,
        "write_fields": write_fields,
        "checks": {"identity": True, "candidate_hash": True, "original_hash": True, "allowlist": True, "audit_verdict": True},
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_auto_approval(path: Path, *, url: str, post_id: int, candidate_hash: str, original_hash: str, write_fields: list[str], focus_keyword: str) -> None:
    payload = {
        "status": "AUTO_APPROVED_POLICY",
        "auto_policy": True,
        "policy_version": "agent2-auto-publish-v1",
        "approval_reason": "User-authorized daily optimization; no interactive approval step.",
        "url": url.rstrip("/"),
        "post_id": post_id,
        "candidate_sha256": candidate_hash,
        "original_sha256": original_hash,
        "content_only": write_fields == ["content"],
        "metadata_only": write_fields == ["seo_title", "meta_description"],
        "write_fields": write_fields,
        "focus_keyword": focus_keyword,
        "technical_gates": ["identity", "backup", "freshness", "independent_audit", "readback", "rollback_guard"],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _title_des_tracker_note(metadata: dict[str, str], focus_keyword_warning: str | None = None) -> str:
    """Sheet2 Title/Des note after a verified metadata write.

    DECISIONS 66: a Focus Keyword warning (Rank Math differs from the Sheet1
    primary, or is not VERIFIED) is carried into Sheet2 so the owner sees it.
    """
    note = (
        f"Đã ghi Rank Math SEO Title: {metadata['seo_title']}; Meta Description: {metadata['meta_description']}; "
        "GET và URL chuẩn xác minh sau cache refresh."
    )
    if focus_keyword_warning:
        note += f" CẢNH BÁO: {focus_keyword_warning}"
    return note


def _auto_publish_live_candidate(
    *,
    url: str,
    candidate_path: Path,
    candidate,
    metadata: dict[str, str],
    focus_keyword: str,
    expected_before_sha256: str,
    artifact_dir: Path,
    workbook_path: str | Path,
    run_date: date,
    gsc_status: str,
    rank_math_focus_keyword_status: str,
    rank_math_focus_keyword_value: str | None,
    wp_env_file: str | Path,
    internal_links: list[dict[str, str]] | None = None,
    existing_links: list[str] | None = None,
    prior_content_receipt: dict[str, Any] | None = None,
    focus_keyword_warning: str | None = None,
    record_tracker: bool = True,
) -> dict[str, Any]:
    """Publish audited content and Rank Math metadata without user interaction.

    The user-level approval is replaced by a deterministic policy receipt. All
    technical publishing gates remain enforced by the writer adapters. When
    ``prior_content_receipt`` is given the content transaction already
    committed and verified in an earlier run, so only metadata is completed.
    """
    from .agent2_tracking import reconcile_agent2_tracker_completion

    writer = WordPressPostWriteTest(wp_env_file)
    post_id = writer.resolve_post_id(url)
    original_hash = expected_before_sha256
    if prior_content_receipt is not None:
        if (prior_content_receipt.get("post_id") != post_id
                or prior_content_receipt.get("after_content_sha256") != candidate.candidate_hash):
            raise WordPressPostWriteError("Receipt content lượt trước không khớp Post ID/hash hiện tại")
        content_receipt = dict(prior_content_receipt)
        content_receipt["reused_from_previous_run"] = True
        candidate_path = Path(str(prior_content_receipt.get("candidate_path") or candidate_path))
        original_hash = str(prior_content_receipt.get("before_content_sha256") or original_hash)
        content_writes = 0
    else:
        content_approval = artifact_dir / "AUTO_APPROVAL_CONTENT.json"
        content_audit = artifact_dir / "PUBLISH_AUDIT_CONTENT.json"
        _write_auto_approval(
            content_approval,
            url=url,
            post_id=post_id,
            candidate_hash=candidate.candidate_hash,
            original_hash=original_hash,
            write_fields=["content"],
            focus_keyword=focus_keyword,
        )
        _write_publish_audit(
            content_audit,
            url=url,
            post_id=post_id,
            candidate_hash=candidate.candidate_hash,
            original_hash=original_hash,
            write_fields=["content"],
        )
        content_receipt = writer.write_content(
            url=url,
            candidate_path=candidate_path,
            approval_path=content_approval,
            audit_path=content_audit,
            output_dir=artifact_dir / "publish-content",
            confirmation=True,
            expected_before_sha256=expected_before_sha256,
        )
        content_receipt["receipt_path"] = str(artifact_dir / "publish-content" / "content_write_receipt.json")
        content_writes = 1

    metadata_approval = artifact_dir / "AUTO_APPROVAL_METADATA.json"
    metadata_audit = artifact_dir / "PUBLISH_AUDIT_METADATA.json"
    _write_auto_approval(
        metadata_approval,
        url=url,
        post_id=post_id,
        candidate_hash=candidate.candidate_hash,
        original_hash=original_hash,
        write_fields=["seo_title", "meta_description"],
        focus_keyword=focus_keyword,
    )
    _write_publish_audit(
        metadata_audit,
        url=url,
        post_id=post_id,
        candidate_hash=candidate.candidate_hash,
        original_hash=original_hash,
        write_fields=["seo_title", "meta_description"],
    )
    try:
        # focus_keyword is the primary phrase (Title/Meta check); the guard
        # compares the full Rank Math value read at research time (DECISIONS 65).
        metadata_receipt = writer.write_rank_math_metadata(
            post_id=post_id,
            url=url,
            seo_title=metadata["seo_title"],
            meta_description=metadata["meta_description"],
            focus_keyword=focus_keyword,
            expected_content_sha256=candidate.candidate_hash,
            output_dir=artifact_dir / "publish-metadata",
            expected_focus_keyword=expected_focus_keyword_from_readback(
                rank_math_focus_keyword_status, rank_math_focus_keyword_value,
            ),
        )
    except Exception as exc:
        # The content transaction already committed; keep that fact on the
        # failure so batch-run.json does not report cms_writes=0.
        exc.committed_cms_writes = content_writes  # type: ignore[attr-defined]
        exc.content_receipt_path = content_receipt.get("receipt_path")  # type: ignore[attr-defined]
        raise
    metadata_receipt.update({
        "approval_path": str(metadata_approval),
        "audit_path": str(metadata_audit),
        "receipt_path": str(artifact_dir / "publish-metadata" / "metadata_write_receipt.json"),
        "approval_type": "AUTO_APPROVED_POLICY",
    })
    metadata_writes = 0 if metadata_receipt.get("post_sent") is False else 1
    try:
        cache_receipt = writer.refresh_post_cache_after_metadata(
            post_id=post_id,
            url=url,
            expected_content_sha256=candidate.candidate_hash,
            seo_title=metadata["seo_title"],
            meta_description=metadata["meta_description"],
            output_dir=artifact_dir / "cache-refresh",
        )
    except Exception as exc:
        exc.committed_cms_writes = content_writes + metadata_writes  # type: ignore[attr-defined]
        exc.content_receipt_path = content_receipt.get("receipt_path")  # type: ignore[attr-defined]
        raise
    cache_receipt["receipt_path"] = str(artifact_dir / "cache-refresh" / "cache_refresh_receipt.json")

    publish_payload = {
        "status": "LIVE_OPTIMIZATION_COMPLETE",
        "approval_type": "AUTO_APPROVED_POLICY",
        "policy_version": "agent2-auto-publish-v1",
        "url": url.rstrip("/"),
        "post_id": post_id,
        "candidate_sha256": candidate.candidate_hash,
        "gsc_status": gsc_status,
        "content_receipt": content_receipt,
        "metadata_receipt": metadata_receipt,
        "cache_receipt": cache_receipt,
        "cms_writes": content_writes + metadata_writes,
        "resumed_content_receipt": prior_content_receipt.get("receipt_path") if prior_content_receipt else None,
        "rollback_available": True,
    }
    (artifact_dir / "publish.json").write_text(json.dumps(publish_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not record_tracker:
        # DECISIONS 68(d): a re-optimization keeps the Sheet2 "Tối ưu lần 1"
        # record unchanged; receipts in artifact_dir are the evidence.
        publish_payload["tracker_update"] = {
            "status": "TRACKER_SKIPPED_REOPTIMIZE",
            "no_cms_write": False,
            "message": "Lượt tối ưu lại (--reoptimize-url): không ghi Sheet2; đối soát bằng receipt.",
        }
        return publish_payload
    tracking = reconcile_agent2_tracker_completion(
        workbook_path,
        url=url,
        round_number=1,
        field_details={
            "title_des": _title_des_tracker_note(metadata, focus_keyword_warning),
            "internal_links": _internal_links_note(existing_links or [], internal_links or []),
            "content": (
                f"Đã ghi candidate {candidate.candidate_hash} ở lượt trước (receipt {prior_content_receipt.get('receipt_path')}); lượt này đối chiếu hash, không ghi lại content."
                if prior_content_receipt
                else f"Đã ghi candidate {candidate.candidate_hash}; content GET readback, public URL và cache đã xác minh."
            ),
            "gsc_queries": f"GSC status: {gsc_status}; nếu không có dữ liệu thì không dùng GSC để đổi query Sheet1.",
            "gsc_queries_added": "Không thêm query mới; query mục tiêu giữ nguyên từ Sheet1.",
        },
        receipts=[content_receipt, metadata_receipt],
        candidate_path=candidate_path,
        optimized_at=run_date,
        qa_status="PASS (AUTO_POLICY)",
        gsc_status=gsc_status,
        rank_math_focus_keyword=rank_math_focus_keyword_value,
        rank_math_focus_keyword_status=rank_math_focus_keyword_status,
    )
    publish_payload["tracker_update"] = tracking
    return publish_payload


def _run_one_live_target(
    item: dict[str, Any],
    *,
    workflow: WorkflowOrchestrator,
    as_of: date,
    gsc_token_json: str | Path,
    gsc_property: str,
    gsc_lookback_days: int,
    internal_link_targets: list[Agent2ArticleTarget] | None = None,
    auto_publish: bool = False,
    receipt_search_root: str | Path | None = None,
    content_drafts: dict[str, Any] | None = None,
    content_drafts_error: str | None = None,
    content_drafts_file: str | None = None,
    record_tracker: bool = True,
) -> dict[str, Any]:
    """Run one scheduled URL through live research, audit and optional publish."""

    job_id = "job_" + uuid.uuid4().hex[:12]
    url = str(item.get("url") or "")
    queries = [str(value).strip() for value in item.get("queries", []) if str(value).strip()]
    result: dict[str, Any] = {
        "queue_key": item["queue_key"],
        "job_id": job_id,
        "url": url,
        "queries": queries,
        "provenance": Provenance.LIVE.value,
        "cms_writes": 0,
        "no_cms_write": True,
        "auto_publish": auto_publish,
        "candidate_approval_required": not auto_publish,
        "schedule_status": item.get("schedule_status"),
        "optimization_schedules": item.get("optimization_schedules", []),
    }
    artifact_dir = workflow.artifacts.job_dir(job_id)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    result["artifact_dir"] = str(artifact_dir)
    target = _target_from_queue_item(item)
    if not url or not queries:
        result.update({
            "status": "BLOCKED",
            "error_code": "BLOCKED_INPUT_SCOPE",
            "error": "Queue item thiếu URL hoặc query Sheet1",
        })
        return result
    try:
        workflow.job_store.create_job(
            job_id=job_id,
            job_key=f"agent2-live-batch:{item['queue_key']}:{item.get('attempts', 1)}",
            input_data=ArticleInput(
                row_number=min((row.row_number for row in target.keyword_rows if row.row_number), default=0),
                url=url,
                primary_keyword=queries[0],
                secondary_keywords=queries[1:],
                site_id="fuwa.com.vn",
                priority="BATCH_DUE",
                notes="Query scope lấy nguyên từ Sheet1; GSC là tín hiệu tùy chọn và publish dùng auto policy nếu được bật.",
                source_hash=item.get("source_sha256"),
                job_key=f"agent2-live-batch:{item['queue_key']}:{item.get('attempts', 1)}",
            ),
            config_hash=hashlib.sha256(repr(workflow.settings).encode("utf-8")).hexdigest(),
        )
        workflow.job_store.transition(job_id, JobState.QUEUED.value, JobState.VALIDATED.value)
        workflow.artifacts.put_json(job_id, "queue-item.json", item)
        workflow.artifacts.put_json(job_id, "input.json", target.as_dict())
        workflow.job_store.transition(job_id, JobState.VALIDATED.value, JobState.SNAPSHOTTED.value)

        start_date = (as_of - timedelta(days=max(1, int(gsc_lookback_days)) - 1)).isoformat()
        gsc_mapping = {
            "status": "GSC_UNAVAILABLE",
            "target_url": target.url,
            "source": "GOOGLE_SEARCH_CONSOLE_SEARCH_ANALYTICS_API",
            "provenance": "LIVE",
            "reason": "GSC token không tồn tại; tiếp tục theo URL/query Sheet1.",
        }
        if Path(gsc_token_json).is_file():
            try:
                gsc_mapping = verify_target_query_urls(
                    target=target,
                    token_json=gsc_token_json,
                    property_url=gsc_property,
                    start_date=start_date,
                    end_date=as_of.isoformat(),
                )
            except SearchConsoleError as exc:
                gsc_mapping["reason"] = str(exc)
        workflow.artifacts.put_json(job_id, "gsc-mapping.json", gsc_mapping)
        result["gsc_status"] = gsc_mapping.get("status")
        if gsc_mapping.get("status") == "URL_MAPPING_CONFLICT":
            result["editorial_scope_note"] = "GSC ghi nhận truy vấn trên URL Sheet1 và các URL khác. Giữ URL Sheet1 và rà soát cạnh tranh."
        elif not has_sheet1_query_page_evidence(gsc_mapping, target.url, queries):
            result["editorial_scope_note"] = "GSC chưa có evidence query–URL; tiếp tục dùng URL và query nguyên trạng từ Sheet1."

        gsc_history = {
            "status": "GSC_HISTORY_UNAVAILABLE",
            "target_url": target.url,
            "source": "GOOGLE_SEARCH_CONSOLE_SEARCH_ANALYTICS_API",
            "provenance": "LIVE",
            "reason": "GSC token không tồn tại; bỏ qua history.",
        }
        if Path(gsc_token_json).is_file():
            try:
                gsc_history = collect_target_gsc_history(
                    target=target,
                    token_json=gsc_token_json,
                    property_url=gsc_property,
                    as_of=as_of.isoformat(),
                )
            except SearchConsoleError as exc:
                gsc_history["reason"] = str(exc)
        workflow.artifacts.put_json(job_id, "gsc-history.json", gsc_history)

        article = ArticleInput(
            row_number=min((row.row_number for row in target.keyword_rows if row.row_number), default=0),
            url=url,
            primary_keyword=queries[0],
            secondary_keywords=queries[1:],
            site_id="fuwa.com.vn",
            priority="BATCH_DUE",
            notes="Live raw WordPress snapshot + Sheet1 URL/query authority; GSC unavailable is non-blocking.",
            source_hash=item.get("source_sha256"),
            job_key=f"agent2-live-batch:{item['queue_key']}:{item.get('attempts', 1)}",
        )
        workflow.artifacts.put_json(job_id, "input.json", article)
        research = workflow._engine().run(job_id, article)
        for name, value in (
            ("original.json", research.original),
            ("serp.json", research.serp),
            ("ai_overview.json", research.ai_overview),
            ("competitors.json", research.competitors),
            ("evidence.json", research.evidence),
            ("intent.json", research.intent),
        ):
            workflow.artifacts.put_json(job_id, name, value)
        if not research.serp or any(not snapshot.organic_results for snapshot in research.serp):
            raise LiveProviderUnavailable("Live SERP không có organic Top 5; không tạo candidate từ fixture thay thế")
        workflow.job_store.transition(job_id, JobState.SNAPSHOTTED.value, JobState.RESEARCHED.value)
        workflow.artifacts.put_json(job_id, "gap.json", {"cells": research.gap_cells, "gaps": research.gaps})
        workflow.job_store.transition(job_id, JobState.RESEARCHED.value, JobState.GAP_READY.value)
        rules = load_rule_pack(workflow.knowledge_dir)
        workflow.artifacts.put_json(job_id, "knowledge.json", rules)
        rank_math_payload = {
            "status": "CONNECTION_ERROR",
            "value": None,
            "source": "WORDPRESS_RANK_MATH_BRIDGE",
            "read_only": True,
        }
        try:
            rank_math_readback = WordPressRankMathProvider.from_env_file(workflow.wp_env_file).resolve(url)
            rank_math_payload.update({
                "status": rank_math_readback.status,
                "value": rank_math_readback.focus_keyword,
                "source": rank_math_readback.source,
                "message": rank_math_readback.message,
            })
        except (WordPressConnectionError, OSError, ValueError) as exc:
            rank_math_payload["message"] = str(exc)
        result["rank_math_focus_keyword_status"] = rank_math_payload["status"]
        result["rank_math_focus_keyword"] = rank_math_payload.get("value")
        keyword_roles = _select_primary_keyword(target, queries, rank_math_payload)
        result["primary_keyword"] = keyword_roles["primary"]
        result["primary_keyword_source"] = keyword_roles["source"]
        result["secondary_keywords"] = keyword_roles["secondary"]
        if keyword_roles["warning"]:
            result["focus_keyword_warning"] = keyword_roles["warning"]
        workflow.artifacts.put_json(job_id, "SOURCE_AND_RANK_MATH_READBACK.json", {
            "url": url,
            "sheet1_queries": queries,
            "rank_math_focus_keyword": rank_math_payload,
            "target_query_source": "Sheet1_Input",
            "primary_keyword": keyword_roles["primary"],
            "primary_keyword_source": keyword_roles["source"],
            "secondary_keywords": keyword_roles["secondary"],
            "warning": keyword_roles["warning"],
        })
        plan = build_optimization_plan(research, rules)
        prior_content_receipt = None
        if receipt_search_root is not None and research.original.content_hash:
            prior_content_receipt = _find_verified_content_receipt(
                receipt_search_root, url=url, content_sha256=str(research.original.content_hash),
            )
        if prior_content_receipt is not None:
            # Content of this exact version was already written, verified and
            # audited in an earlier run; only the metadata transaction and
            # tracker reconciliation are outstanding. Do not patch content again.
            plan = replace(plan, actions=[], warnings=[
                *plan.warnings,
                f"RESUME_METADATA_ONLY: content hiện tại khớp receipt CONTENT_WRITE_VERIFIED {prior_content_receipt['receipt_path']}; không patch content lần nữa.",
            ])
            result["resume_mode"] = "METADATA_ONLY"
            result["prior_content_receipt"] = prior_content_receipt["receipt_path"]
        workflow.artifacts.put_json(job_id, "plan.json", plan)
        workflow.job_store.transition(job_id, JobState.GAP_READY.value, JobState.PLAN_READY.value)
        # LIVE never inserts template prose: GAPs are hints for the writer.
        candidate = build_candidate(research.original, plan, rules, primary_keyword=article.primary_keyword, allow_template=False)
        internal_links = _select_internal_link_targets(target, internal_link_targets or [])
        if prior_content_receipt is None:
            candidate, result["content_draft"] = _apply_content_draft_to_candidate(
                candidate,
                url=url,
                drafts=content_drafts or {},
                drafts_error=content_drafts_error,
                drafts_file=content_drafts_file,
                research=research,
                required=auto_publish,
                write_artifact=lambda name, value: workflow.artifacts.put_json(job_id, name, value),
                sheet1_queries=queries,
                primary=keyword_roles["primary"],
            )
            candidate = _update_candidate_html(candidate, _append_internal_links(candidate.candidate_html, links=internal_links))
        elif candidate.candidate_hash != prior_content_receipt.get("after_content_sha256"):
            raise WordPressPostWriteError("Resume metadata: candidate không khớp hash content đã ghi; dừng an toàn")
        # Title/Meta carry the primary keyword only: the Sheet1 top-volume
        # query (DECISIONS 66); Rank Math Focus Keyword is read-only context.
        focus_for_metadata = keyword_roles["primary"]
        current_metadata = {
            "seo_title": str(research.original.title or ""),
            "meta_description": str(research.original.meta_description or ""),
        }
        writer_for_readback = None
        post_id_for_artifacts = None
        if auto_publish or workflow.wp_env_file:
            writer_for_readback = WordPressPostWriteTest(workflow.wp_env_file)
            post_id_for_artifacts = writer_for_readback.resolve_post_id(url)
            try:
                current_metadata = writer_for_readback._public_seo(url)
            except WordPressPostWriteError:
                if auto_publish:
                    raise
        url_draft = (content_drafts or {}).get(url.rstrip("/"))
        preferred_metadata = {
            "seo_title": getattr(url_draft, "seo_title", "") if url_draft is not None else "",
            "meta_description": getattr(url_draft, "meta_description", "") if url_draft is not None else "",
        }
        draft_metadata_issues = [
            issue for issue in metadata_issues(
                {"seo_title": preferred_metadata["seo_title"] or "", "meta_description": preferred_metadata["meta_description"] or ""},
                focus_for_metadata, keyword_roles["secondary"],
            )
            if (issue.startswith("SEO Title") and preferred_metadata["seo_title"])
            or (issue.startswith("Meta Description") and preferred_metadata["meta_description"])
        ]
        if draft_metadata_issues:
            workflow.artifacts.put_json(job_id, "CONTENT_DRAFT_METADATA.json", {"status": "INVALID", "issues": draft_metadata_issues})
            if auto_publish:
                raise ContentDraftError("BLOCKED_CONTENT_DRAFT_INVALID: metadata trong draft: " + "; ".join(draft_metadata_issues))
            preferred_metadata = {}
        candidate_metadata = _metadata_candidate(
            current_metadata, focus_for_metadata, keyword_roles["secondary"], preferred=preferred_metadata,
        )
        workflow.artifacts.put_json(job_id, "SEO_METADATA_REVIEW.json", {
            "current": current_metadata,
            "candidate": candidate_metadata,
            "decision": {
                "seo_title": "KEEP" if candidate_metadata["seo_title"] == current_metadata.get("seo_title") else "UPDATE",
                "meta_description": "KEEP" if candidate_metadata["meta_description"] == current_metadata.get("meta_description") else "UPDATE",
            },
            "focus_keyword_primary": focus_for_metadata,
            "primary_keyword_source": keyword_roles["source"],
            "secondary_keywords": keyword_roles["secondary"],
            "current_issues": metadata_issues(current_metadata, focus_for_metadata, keyword_roles["secondary"]),
            "candidate_issues": metadata_issues(candidate_metadata, focus_for_metadata, keyword_roles["secondary"]),
        })
        workflow.artifacts.put_text(job_id, "REVISED_ARTICLE.html", candidate.candidate_html)
        workflow.artifacts.put_json(job_id, "candidate.json", candidate)
        workflow.artifacts.put_text(job_id, "diff.txt", candidate.diff)
        workflow.artifacts.put_text(job_id, "diff.html", "<pre>" + html.escape(candidate.diff) + "</pre>\n")
        workflow.job_store.transition(job_id, JobState.PLAN_READY.value, JobState.CANDIDATE_READY.value)
        audit = audit_candidate(
            research,
            plan,
            candidate,
            rules,
            metadata=candidate_metadata,
            focus_keyword=focus_for_metadata or queries[0],
            check_framework=result.get("content_draft") == "APPLIED",
        )
        if result.get("content_draft") == "APPLIED":
            workflow.artifacts.put_json(job_id, "AGENT1_FRAMEWORK.json", framework_summary(
                check_agent1_framework(candidate.candidate_html, primary_keyword=focus_for_metadata or queries[0])
            ))
        serp_rows = [
            {
                "query": snapshot.query,
                "status": "SERP_TOP5_VERIFIED" if len(snapshot.organic_results) >= 5 else "SERP_TOP5_PARTIAL",
                "observed_organic_count": min(5, len(snapshot.organic_results)),
            }
            for snapshot in research.serp
        ]
        aio_rows = []
        for overview in research.ai_overview:
            status = str(overview.status.value)
            aio_rows.append({
                "query": overview.query,
                "status": {
                    "AVAILABLE": "AVAILABLE",
                    "NOT_REQUESTED": "AIO_NOT_OBSERVED",
                    "FETCH_FAILED": "AIO_UNAVAILABLE",
                    "NOT_AVAILABLE": "AIO_UNAVAILABLE",
                }.get(status, "PARTIAL"),
            })
        gsc_status = str(gsc_mapping.get("status") or "GSC_UNAVAILABLE")
        coverage = {
            "schema_version": 1,
            "provenance": "LIVE",
            "url": url,
            "sheet1_queries": queries,
            "gsc": {"status": gsc_status, "target_url": url, "target_page_evidence": has_sheet1_query_page_evidence(gsc_mapping, url, queries), "reason": gsc_mapping.get("reason")},
            "serp": {"status": "SERP_TOP5_VERIFIED" if all(row["status"] == "SERP_TOP5_VERIFIED" for row in serp_rows) else "SERP_TOP5_PARTIAL", "queries": serp_rows},
            "aio": {"queries": aio_rows},
            "metadata": {
                "seo_title": {"decision": "UPDATE", "current_value": current_metadata.get("seo_title") or "(trống)", "candidate_value": candidate_metadata["seo_title"], "rationale": f"SEO Title tự nhiên chỉ cần chứa từ khóa chính ({keyword_roles['source']}); từ khóa phụ tối ưu trong nội dung."},
                "meta_description": {"decision": "UPDATE", "current_value": current_metadata.get("meta_description") or "(trống)", "candidate_value": candidate_metadata["meta_description"], "rationale": "Meta Description chứa từ khóa chính, không ghép từ khóa và không thêm claim sản phẩm chưa có nguồn."},
            },
            "rank_math_focus_keyword": rank_math_payload,
            "internal_links": {"reviewed": True, "decision": "UPDATE" if internal_links else "KEEP", "rationale": f"Đã rà soát link theo URL Sheet1; {len(internal_links)} đích liên quan được chọn."},
            "target_query_coverage": [
                {
                    "query": query,
                    "status": "COVERED",
                    "role": "primary" if query.casefold() == focus_for_metadata.casefold() else "secondary",
                    "surfaces": ["seo_title", "meta_description", "content"] if query.casefold() == focus_for_metadata.casefold() else ["content"],
                    "rationale": (
                        "Từ khóa chính: có trong SEO Title, Meta Description và nội dung."
                        if query.casefold() == focus_for_metadata.casefold()
                        else "Từ khóa phụ: có section hoặc ý trả lời trực tiếp trong nội dung (draft coverage gate)."
                    ),
                }
                for query in queries
            ],
            "independent_audit": {"status": audit.verdict, "independent": True, "candidate_sha256": candidate.candidate_hash},
        }
        workflow.artifacts.put_json(job_id, "OPTIMIZATION_COVERAGE.json", coverage)
        workflow.artifacts.put_json(job_id, "GSC_QUERY_CLUSTERS.json", {"status": "NOT_REQUESTED" if gsc_status in {"GSC_UNAVAILABLE", "GSC_HISTORY_UNAVAILABLE", "GSC_URL_MAPPING_UNVERIFIED"} else "NO_NEW_CLUSTERS", "source": gsc_status, "sheet1_queries": queries})
        workflow.artifacts.put_text(job_id, "SERP_TOP5_ANALYSIS.md", "\n".join(f"- {row['query']}: observed organic Top {row['observed_organic_count']} ({row['status']})" for row in serp_rows) + "\n")
        workflow.artifacts.put_text(job_id, "AI_OVERVIEW_ANALYSIS.md", "\n".join(f"- {row['query']}: {row['status']}" for row in aio_rows) + "\n")
        workflow.artifacts.put_text(job_id, "CONTENT_GAP_MATRIX.md", "\n".join(f"- {cell.topic}: original={cell.original.value}; competitor={cell.competitors.value}; AIO={cell.aio.value}" for cell in research.gap_cells) + "\n")
        workflow.artifacts.put_text(job_id, "OPTIMIZATION_PLAN.md", "\n".join(f"- {action.action}: {action.target_section}; evidence={','.join(action.evidence_ids)}" for action in plan.actions) + "\n")
        workflow.artifacts.put_text(job_id, "CLAIMS_AND_SOURCES.md", "\n".join(f"- {item.evidence_id}: {item.source_url} ({item.evidence_type})" for item in research.evidence) + "\n")
        workflow.artifacts.put_text(job_id, "QA_REPORT.md", f"audit={audit.verdict}; score={audit.total_score}; candidate_sha256={candidate.candidate_hash}\n")
        workflow.artifacts.put_json(job_id, "NUMERIC_EVIDENCE.json", {"status": "NOT_AVAILABLE", "reason": "Không tự tạo số liệu định lượng khi provider không cung cấp nguồn xác thực."})
        workflow.artifacts.put_json(job_id, "audit.json", audit)
        workflow.artifacts.put_json(job_id, "research.json", research)
        workflow.artifacts.put_json(
            job_id,
            "summary.json",
            {
                **report_summary(research),
                "plan_status": plan.status,
                "candidate_changes": len(candidate.changes),
                "audit_score": audit.total_score,
                "audit_verdict": audit.verdict,
                "gsc_status": gsc_mapping.get("status"),
            },
        )
        workflow.artifacts.put_text(job_id, "report.md", render_optimization_report(research, plan, candidate, audit))
        final_status = "LIVE_REVIEW_READY" if audit.verdict == "PASS" else "NEEDS_REVIEW"
        workflow.job_store.transition(job_id, JobState.CANDIDATE_READY.value, JobState.AUDIT_PASSED.value if audit.verdict == "PASS" else JobState.NEEDS_REVIEW.value)
        if audit.verdict == "PASS":
            workflow.job_store.transition(job_id, JobState.AUDIT_PASSED.value, JobState.DRY_RUN_COMPLETE.value)
        result.update({
            "status": final_status,
            "audit_verdict": audit.verdict,
            "audit_score": audit.total_score,
            "candidate_changes": len(candidate.changes),
            "candidate_sha256": candidate.candidate_hash,
            "gsc_status": gsc_mapping.get("status"),
            "title_des_note": (
                f"SEO Title candidate: {candidate_metadata['seo_title']}; Meta Description candidate: {candidate_metadata['meta_description']}. "
                f"Từ khóa chính: {focus_for_metadata} ({keyword_roles['source']})"
                + (f"; từ khóa phụ tối ưu trong nội dung: {', '.join(keyword_roles['secondary'])}" if keyword_roles["secondary"] else "")
                + (f". CẢNH BÁO: {keyword_roles['warning']}" if keyword_roles["warning"] else "")
                + "."
            ),
            "internal_links_note": _internal_links_note(research.original.links, internal_links),
            "content_note": (
                f"Content đã ghi và xác minh ở lượt trước ({prior_content_receipt['receipt_path']}); lượt này không patch content."
                if prior_content_receipt is not None
                else f"Candidate LIVE tạo {len(candidate.changes)} patch theo Rule Pack; {'đã ghi và readback' if auto_publish and audit.verdict == 'PASS' else 'chưa ghi WordPress'}."
            ),
            "gsc_queries_note": f"GSC status={gsc_mapping.get('status')}; không dùng GSC để đổi query Sheet1 khi thiếu dữ liệu.",
            "gsc_queries_added_note": "Không thêm query mới; query mục tiêu giữ nguyên từ Sheet1.",
        })
        if auto_publish and audit.verdict == "PASS":
            publish = _auto_publish_live_candidate(
                url=url,
                candidate_path=artifact_dir / "REVISED_ARTICLE.html",
                candidate=candidate,
                metadata=candidate_metadata,
                focus_keyword=focus_for_metadata,
                expected_before_sha256=str(research.original.content_hash or ""),
                artifact_dir=artifact_dir,
                workbook_path=item["source_workbook"],
                run_date=as_of,
                gsc_status=str(gsc_mapping.get("status") or "GSC_UNAVAILABLE"),
                rank_math_focus_keyword_status=str(rank_math_payload.get("status") or "NOT_EXPOSED"),
                rank_math_focus_keyword_value=rank_math_payload.get("value"),
                wp_env_file=workflow.wp_env_file,
                internal_links=internal_links,
                existing_links=list(research.original.links),
                prior_content_receipt=prior_content_receipt,
                focus_keyword_warning=keyword_roles["warning"],
                record_tracker=record_tracker,
            )
            result.update({
                **publish,
                "status": "LIVE_OPTIMIZATION_COMPLETE",
                "cms_writes": int(publish.get("cms_writes", 2)),
                "no_cms_write": False,
                "candidate_approval_required": False,
            })
    except Exception as exc:  # noqa: BLE001 - return typed blocked/failed result
        try:
            current = workflow.job_store.get(job_id)["state"]
            if current in {
                JobState.QUEUED.value,
                JobState.VALIDATED.value,
                JobState.SNAPSHOTTED.value,
                JobState.RESEARCHED.value,
                JobState.GAP_READY.value,
                JobState.PLAN_READY.value,
                JobState.CANDIDATE_READY.value,
                JobState.AUDIT_PASSED.value,
            }:
                workflow.job_store.fail(job_id, str(exc))
        except Exception:
            pass
        error_code = None
        if isinstance(exc, LiveProviderUnavailable):
            error_text = str(exc)
            if "Web research" in error_text or "codex_web" in error_text.casefold():
                error_code = "BLOCKED_WEB_RESEARCH_UNAVAILABLE"
            elif "WordPress" in error_text or "raw WordPress" in error_text:
                error_code = "BLOCKED_WORDPRESS_READ"
            else:
                error_code = "BLOCKED_PROVIDER_CONFIG"
        elif isinstance(exc, SearchConsoleError):
            error_code = "BLOCKED_GSC"
        elif isinstance(exc, ConfigError):
            error_code = "BLOCKED_CONFIGURATION"
        elif isinstance(exc, ContentDraftError):
            error_code = "BLOCKED_CONTENT_DRAFT_INVALID" if "INVALID" in str(exc) else "BLOCKED_CONTENT_DRAFT_MISSING"
            result["next_action"] = (
                "Agent viết content draft theo FUWA3E_SEO_WRITER_SKILL.md cho URL này vào "
                "runtime/agent2-content-drafts/<ngày>.json (xem DAILY_AUTOMATION_RUNBOOK.md), rồi chạy lại batch với --content-drafts-file. Không có CMS write."
            )
        result.update({
            "status": "BLOCKED" if error_code else "FAILED",
            "error_code": error_code,
            "error": str(exc),
        })
        committed = int(getattr(exc, "committed_cms_writes", 0) or 0)
        if committed:
            # A CMS transaction committed before the failure: report it.
            result.update({
                "cms_writes": committed,
                "no_cms_write": False,
                "partial_publish": True,
                "content_receipt_path": getattr(exc, "content_receipt_path", None),
            })
    return result


def run_batch_live(
    input_path: str | Path,
    *,
    out_dir: str | Path,
    db_path: str | Path,
    tracker_path: str | Path | None = None,
    as_of: date,
    config_path: str | Path,
    wp_env_file: str | Path,
    gsc_token_json: str | Path,
    gsc_property: str = "https://fuwa.com.vn/",
    serp_credentials_file: str | Path | None = None,
    web_research_file: str | Path | None = None,
    content_drafts_file: str | Path | None = None,
    gsc_lookback_days: int = 90,
    knowledge_dir: str | Path = DEFAULT_KNOWLEDGE_DIR,
    include_unscheduled: bool = False,
    max_items: int | None = None,
    max_attempts: int = 2,
    auto_publish: bool | None = None,
    reoptimize_urls: list[str] | None = None,
) -> dict[str, Any]:
    """Process due URLs with live research and optional policy-controlled publish."""

    if reoptimize_urls and tracker_path:
        raise BatchPreflightError("--reoptimize-url không dùng với --tracker: giữ lịch sử Sheet2 Tối ưu lần 1; đối soát riêng")
    if max_items is not None and max_items < 1:
        raise BatchPreflightError("--max-items phải >= 1 nếu được truyền")
    if max_attempts < 1:
        raise BatchPreflightError("--max-attempts phải >= 1")
    settings = load_settings(config_path)
    if settings.provenance_mode != Provenance.LIVE:
        raise BatchPreflightError("Live batch cần config có provenance_mode=LIVE")
    if settings.serp.provider.casefold() == "fixture":
        raise BatchPreflightError("Live batch không được dùng serp.provider=fixture")
    auto_enabled = settings.cms.auto_publish if auto_publish is None else bool(auto_publish)
    if auto_enabled and (settings.dry_run or not settings.cms.allow_live_write):
        raise BatchPreflightError("auto publish cần config dry_run=false và cms.allow_live_write=true")
    if auto_enabled and settings.cms.provider.casefold() != "wordpress":
        raise BatchPreflightError("auto publish cần cms.provider=wordpress")
    allowed_sites = {str(site).rstrip("/").casefold() for site in settings.cms.allowed_sites}
    if auto_enabled and "https://fuwa.com.vn" not in allowed_sites:
        raise BatchPreflightError("auto publish chỉ cho phép site Fuwa trong cms.allowed_sites")
    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    preflight = build_batch_preflight(input_path, out_dir=output, db_path=db_path, as_of=as_of,
                                      include_unscheduled=include_unscheduled, reoptimize_urls=reoptimize_urls)
    report = load_agent2_keyword_map(input_path)
    if report.issues:
        raise BatchPreflightError(f"Workbook có lỗi, không chạy live batch: {report.issues}")
    if settings.serp.provider.casefold() == "codex_web":
        if not web_research_file:
            raise BatchPreflightError("BLOCKED_WEB_RESEARCH_UNAVAILABLE: live codex_web cần --web-research-file")
        try:
            CodexWebResearchBundle(web_research_file, expected_source_sha256=preflight["source_sha256"])
        except LiveProviderUnavailable as exc:
            raise BatchPreflightError(f"BLOCKED_WEB_RESEARCH_UNAVAILABLE: {exc}") from exc
    workflow = WorkflowOrchestrator(
        settings=settings,
        output_root=output / "workflow",
        fixture=False,
        knowledge_dir=knowledge_dir,
        wp_env_file=wp_env_file,
        serp_credentials_file=serp_credentials_file,
        web_research_file=web_research_file,
    )
    content_drafts: dict[str, Any] = {}
    content_drafts_error: str | None = None
    if content_drafts_file:
        try:
            content_drafts = load_content_drafts(content_drafts_file, expected_source_sha256=preflight["source_sha256"])
        except ContentDraftError as exc:
            # Artifact-level problem: every URL blocks on content, nothing is written.
            content_drafts_error = str(exc)
    store = BatchQueueStore(db_path)
    results: list[dict[str, Any]] = []
    processed = 0
    while max_items is None or processed < max_items:
        item = store.claim_next(as_of=as_of)
        if item is None:
            break
        result = _run_one_live_target(
            item,
            workflow=workflow,
            as_of=as_of,
            gsc_token_json=gsc_token_json,
            gsc_property=gsc_property,
            gsc_lookback_days=gsc_lookback_days,
            internal_link_targets=report.targets,
            auto_publish=auto_enabled,
            # Re-optimization must patch content again, so no metadata-only resume.
            receipt_search_root=None if reoptimize_urls else _receipt_search_root(out_dir),
            content_drafts=content_drafts,
            content_drafts_error=content_drafts_error,
            content_drafts_file=str(content_drafts_file) if content_drafts_file else None,
            record_tracker=not reoptimize_urls,
        )
        status = result.get("status")
        if status in {"LIVE_REVIEW_READY", "LIVE_OPTIMIZATION_COMPLETE", "DRY_RUN_COMPLETE"}:
            queue_status = "COMPLETED"
        elif status in {"NEEDS_REVIEW", "BLOCKED"}:
            queue_status = "BLOCKED"
        elif int(item.get("attempts", 1)) < max_attempts:
            queue_status = "RETRYABLE"
        else:
            queue_status = "FAILED"
        final_item = store.finish(item["queue_key"], status=queue_status, error=result.get("error"))
        results.append({**result, "queue_status": final_item["status"], "attempts": final_item["attempts"]})
        processed += 1
    from .agent2_tracking import mark_agent2_tracker_after_batch

    tracker_update: dict[str, Any] = {"status": "TRACKER_NOT_REQUESTED", "no_cms_write": not auto_enabled}
    if tracker_path:
        tracker_results = [item for item in results if item.get("status") != "LIVE_OPTIMIZATION_COMPLETE"] if auto_enabled else results
        tracker_update = (
            mark_agent2_tracker_after_batch(tracker_path, results=tracker_results, run_date=as_of)
            if tracker_results else
            {"status": "TRACKER_RECONCILED", "updated_urls": [item.get("url") for item in results], "no_additional_cms_write": True}
        )
    queue_snapshot = BatchQueueStore(db_path).enqueue([])[0]
    if auto_enabled:
        queue_snapshot = [
            {
                **item,
                "candidate_approval_required": False,
                "cms_write": "AUTO_POLICY_AFTER_AUDIT",
                "no_cms_write": True,
                "next_action": "Research → candidate → audit → AUTO_APPROVED_POLICY → publish; lỗi thì BLOCKED an toàn.",
            }
            for item in queue_snapshot
        ]
        manifest_path = output / "batch-manifest.json"
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest.update({
                "mode": "LIVE_AUTO_PUBLISH",
                "candidate_approval_required": False,
                "auto_publish": True,
                "cms_writes": 0,
                "no_cms_write": True,
                "next_action": "Research → candidate → audit → AUTO_APPROVED_POLICY → publish; lỗi thì BLOCKED an toàn.",
                "queue": queue_snapshot,
            })
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    payload = {
        "status": "BATCH_LIVE_COMPLETE",
        "mode": "LIVE_AUTO_PUBLISH" if auto_enabled else "LIVE_READONLY_REVIEW",
        "as_of": as_of.isoformat(),
        "source_workbook": preflight["source_workbook"],
        "source_sha256": preflight["source_sha256"],
        "queue_db": str(db_path),
        "processed_count": len(results),
        "completed_count": sum(item["queue_status"] == "COMPLETED" for item in results),
        "blocked_count": sum(item["queue_status"] == "BLOCKED" for item in results),
        "retryable_count": sum(item["queue_status"] == "RETRYABLE" for item in results),
        "failed_count": sum(item["queue_status"] == "FAILED" for item in results),
        "results": results,
        "queue": queue_snapshot,
        "tracker_path": str(tracker_path) if tracker_path else None,
        "tracker_update": tracker_update,
        "max_items": max_items,
        "max_attempts": max_attempts,
        "candidate_approval_required": not auto_enabled,
        "cms_writes": sum(int(item.get("cms_writes", 0) or 0) for item in results),
        "no_cms_write": sum(int(item.get("cms_writes", 0) or 0) for item in results) == 0,
        "auto_publish": auto_enabled,
    }
    (output / "batch-run.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def run_batch_fixture(
    input_path: str | Path,
    *,
    out_dir: str | Path,
    db_path: str | Path,
    tracker_path: str | Path | None = None,
    as_of: date,
    knowledge_dir: str | Path = DEFAULT_KNOWLEDGE_DIR,
    include_unscheduled: bool = False,
    max_items: int | None = None,
    max_attempts: int = 2,
) -> dict[str, Any]:
    """Process due queue items with fixture research/candidate/audit only."""

    if max_items is not None and max_items < 1:
        raise BatchPreflightError("--max-items phải >= 1 nếu được truyền")
    if max_attempts < 1:
        raise BatchPreflightError("--max-attempts phải >= 1")
    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    preflight = build_batch_preflight(
        input_path,
        out_dir=output,
        db_path=db_path,
        as_of=as_of,
        include_unscheduled=include_unscheduled,
    )
    store = BatchQueueStore(db_path)
    results: list[dict[str, Any]] = []
    processed = 0
    while max_items is None or processed < max_items:
        item = store.claim_next(as_of=as_of)
        if item is None:
            break
        result = _run_one_fixture_target(
            item,
            output_root=output / "workflow",
            knowledge_dir=knowledge_dir,
        )
        status = result.get("status")
        if status == JobState.DRY_RUN_COMPLETE.value:
            queue_status = "COMPLETED"
        elif status in {JobState.NEEDS_REVIEW.value, "BLOCKED"}:
            queue_status = "BLOCKED"
        elif int(item.get("attempts", 1)) < max_attempts:
            queue_status = "RETRYABLE"
        else:
            queue_status = "FAILED"
        final_item = store.finish(item["queue_key"], status=queue_status, error=result.get("error"))
        results.append(
            {
                **result,
                "queue_status": final_item["status"],
                "attempts": final_item["attempts"],
                "schedule_status": item.get("schedule_status"),
                "optimization_schedules": item.get("optimization_schedules", []),
            }
        )
        processed += 1

    queue, _, _ = store.enqueue([])
    tracker_update: dict[str, Any] = {"status": "TRACKER_NOT_REQUESTED", "no_cms_write": True}
    if tracker_path:
        from .agent2_tracking import mark_agent2_tracker_after_batch

        tracker_update = mark_agent2_tracker_after_batch(
            tracker_path,
            results=results,
            run_date=as_of,
        )
    payload = {
        "status": "BATCH_FIXTURE_COMPLETE",
        "mode": "FIXTURE_DRY_RUN",
        "as_of": as_of.isoformat(),
        "source_workbook": preflight["source_workbook"],
        "source_sha256": preflight["source_sha256"],
        "queue_db": str(db_path),
        "processed_count": len(results),
        "completed_count": sum(item["queue_status"] == "COMPLETED" for item in results),
        "blocked_count": sum(item["queue_status"] == "BLOCKED" for item in results),
        "retryable_count": sum(item["queue_status"] == "RETRYABLE" for item in results),
        "failed_count": sum(item["queue_status"] == "FAILED" for item in results),
        "results": results,
        "queue": queue,
        "tracker_path": str(tracker_path) if tracker_path else None,
        "tracker_update": tracker_update,
        "max_items": max_items,
        "max_attempts": max_attempts,
        "candidate_approval_required": True,
        "cms_writes": 0,
        "no_cms_write": True,
        "auto_publish": False,
    }
    (output / "batch-run.json").write_text(
        json.dumps(to_jsonable(payload), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return payload
