"""Small offline dashboard artifact for the durable batch run.

The MVP dashboard is a JSON/Markdown/HTML report generated from local
artifacts. It does not expose credentials, call CMS, or turn fixture metrics
into live claims.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import Any


def _load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Không đọc được dashboard artifact: {path}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"Dashboard artifact phải là object JSON: {path}")
    return value


def build_batch_dashboard(input_dir: str | Path, *, out_dir: str | Path) -> dict[str, Any]:
    """Build a local dashboard from ``batch-run.json`` without network calls."""

    source_dir = Path(input_dir)
    run = _load_json(source_dir / "batch-run.json")
    results = [item for item in run.get("results", []) if isinstance(item, dict)]
    queue = [item for item in run.get("queue", []) if isinstance(item, dict)]
    queue_counts: dict[str, int] = {}
    for item in queue:
        status = str(item.get("status", "UNKNOWN"))
        queue_counts[status] = queue_counts.get(status, 0) + 1
    dashboard = {
        "status": "DASHBOARD_READY",
        "source": str(source_dir / "batch-run.json"),
        "mode": run.get("mode", "UNKNOWN"),
        "provenance": "FIXTURE" if run.get("mode") == "FIXTURE_DRY_RUN" else "UNKNOWN",
        "as_of": run.get("as_of"),
        "queue_counts": queue_counts,
        "processed_count": run.get("processed_count", 0),
        "completed_count": run.get("completed_count", 0),
        "blocked_count": run.get("blocked_count", 0),
        "retryable_count": run.get("retryable_count", 0),
        "failed_count": run.get("failed_count", 0),
        "audit_scores": [item.get("audit_score") for item in results if isinstance(item.get("audit_score"), (int, float))],
        "cms_writes": 0,
        "no_cms_write": True,
        "candidate_approval_required": True,
        "results": results,
        "note": "Dashboard local từ artifact; không phải monitoring liên tục và không suy ra uplift.",
    }
    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "dashboard.json").write_text(json.dumps(dashboard, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lines = [
        "# Agent 2 Batch Dashboard",
        "",
        f"- Status: `{dashboard['status']}`",
        f"- Mode/provenance: `{dashboard['mode']}` / `{dashboard['provenance']}`",
        f"- As of: `{dashboard.get('as_of')}`",
        f"- Processed: `{dashboard['processed_count']}`; completed: `{dashboard['completed_count']}`; blocked: `{dashboard['blocked_count']}`; failed: `{dashboard['failed_count']}`",
        f"- CMS writes: `{dashboard['cms_writes']}`; approval required: `{dashboard['candidate_approval_required']}`",
        "",
        "| Job | URL | Queue | Audit | Candidate changes |",
        "|---|---|---|---:|---:|",
    ]
    for item in results:
        lines.append(
            f"| `{item.get('job_id', '')}` | `{item.get('url', '')}` | `{item.get('queue_status', '')}` | {item.get('audit_score', '')} | {item.get('candidate_changes', '')} |"
        )
    lines.extend(["", "> Dashboard local từ artifact; không có network/CMS write và không phải cam kết ranking.", ""])
    (output / "dashboard.md").write_text("\n".join(lines), encoding="utf-8")
    html_rows = "".join(
        f"<tr><td>{escape(str(item.get('job_id', '')))}</td><td>{escape(str(item.get('url', '')))}</td><td>{escape(str(item.get('queue_status', '')))}</td><td>{escape(str(item.get('audit_score', '')))}</td></tr>"
        for item in results
    )
    (output / "dashboard.html").write_text(
        "<!doctype html><meta charset='utf-8'><title>Agent 2 Batch Dashboard</title>"
        "<h1>Agent 2 Batch Dashboard</h1>"
        f"<p>Status: <code>{escape(str(dashboard['status']))}</code>; mode: <code>{escape(str(dashboard['mode']))}</code>; CMS writes: <code>0</code></p>"
        "<table border='1' cellpadding='6'><tr><th>Job</th><th>URL</th><th>Queue</th><th>Audit</th></tr>"
        + html_rows
        + "</table><p>Local artifact only; no CMS write.</p>\n",
        encoding="utf-8",
    )
    return dashboard
