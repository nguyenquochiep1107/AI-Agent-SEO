"""Schedule TODAY's QA-passed Agent 2 packages (daily mode) without duplicates.

Daily mode: only instances whose ``planned_date`` equals ``--date`` (default:
today in +07:00) are scheduled.  Instances planned for later days are never
pushed to WordPress early, so the blog receives a natural number of posts per
day instead of the whole month at once.  If an instance's planned time has
already passed (the run started late), it is moved to a new slot later the
same day before scheduling.

This is intentionally sequential. Each package is handed to the existing
single-instance runner, which performs the authenticated WordPress.com write,
readback verification, and workbook/allocation sync before the next package
starts. The script never uses publish mode and never prints child stdout, so
credentials cannot be copied into the batch report by accident.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import hashlib
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any


AGENT_DIR = Path(__file__).resolve().parent
LOCAL_TZ = timezone(timedelta(hours=7))
MONTHLY_ROOT = AGENT_DIR / "outputs" / "agent-2" / "monthly"
WORKBOOK_ROOT = AGENT_DIR / "Quản lý backlink" / "Quản lý backlink WP"
DEFAULT_RUNNER = AGENT_DIR / "run_campaign_instance.py"
LEGACY_PYTHON = Path(r"D:\Codex\Project\AI SEO Agent\Agent viết bài SEO\.venv\Scripts\python.exe")
DEFAULT_PYTHON = LEGACY_PYTHON if LEGACY_PYTHON.exists() else Path(sys.executable)
MIN_LEAD_MINUTES = 15
LATEST_RESLOT_HOUR = 23


def month_dir(run_date: date) -> Path:
    return MONTHLY_ROOT / f"{run_date:%Y%m}"


def default_workbook(run_date: date) -> Path:
    return WORKBOOK_ROOT / f"Tháng {run_date:%m-%Y}" / "Quản lý backlink WP.xlsx"


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _package_index(packages_root: Path) -> dict[str, Path]:
    index: dict[str, Path] = {}
    for package_path in packages_root.rglob("article_package.json"):
        payload = _load_json(package_path)
        instance_id = str(payload.get("instance_id", ""))
        if not instance_id:
            continue
        if instance_id in index:
            raise RuntimeError(f"duplicate package for instance {instance_id}")
        index[instance_id] = package_path
    return index


def _planned_instances(allocation: dict[str, Any], *, run_date: date, limit: int | None) -> list[dict[str, Any]]:
    day = run_date.isoformat()
    rows = [
        item
        for item in allocation.get("instances", [])
        if item.get("status") == "PLANNED"
        and not item.get("wp_post_id")
        and str(item.get("planned_date") or "") == day
    ]
    rows.sort(key=lambda item: (str(item.get("planned_schedule_at", "")), str(item.get("instance_id", ""))))
    return rows[:limit] if limit is not None else rows


def _parse_aware(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=LOCAL_TZ)
    return parsed


def reslot_late_times(
    schedule: list[str | None], *, run_date: date, now: datetime, instance_ids: list[str]
) -> list[str]:
    """Keep future times; move past/too-close times to fresh slots later today.

    Returned times are all > now + MIN_LEAD_MINUTES and keep the original
    order.  Late items are spread evenly up to LATEST_RESLOT_HOUR with stable
    jitter; if the day is almost over they are spaced 12 minutes apart.
    """

    earliest = now.astimezone(LOCAL_TZ) + timedelta(minutes=MIN_LEAD_MINUTES)
    late = [index for index, value in enumerate(schedule) if not value or _parse_aware(value) <= earliest]
    result = [str(value) if value else "" for value in schedule]
    if not late:
        return result
    day_end = datetime.combine(run_date, time(LATEST_RESLOT_HOUR, 0), tzinfo=LOCAL_TZ)
    span = (day_end - earliest).total_seconds() / 60
    slot = span / len(late) if span / len(late) >= 12 else 12
    for position, index in enumerate(late):
        digest = int(hashlib.sha256(instance_ids[index].encode("utf-8")).hexdigest()[:8], 16)
        jitter = 0.1 + (digest % 1001) / 1000 * 0.6
        moment = earliest + timedelta(minutes=int(position * slot + jitter * slot))
        result[index] = moment.replace(second=0, microsecond=0).isoformat(timespec="minutes")
    return result


def _parse_child_result(stdout: str) -> dict[str, Any]:
    # The runner emits one JSON object. Parse from the end to tolerate a
    # harmless interpreter warning without ever echoing the raw output.
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if not line:
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return {}


def _verified_readback(path: Path, instance_id: str) -> dict[str, Any]:
    payload = _load_json(path)
    readbacks = payload.get("readbacks")
    if not isinstance(readbacks, list) or len(readbacks) != 1 or not isinstance(readbacks[0], dict):
        raise RuntimeError("readback file does not contain exactly one row")
    row = readbacks[0]
    if row.get("instance_id") != instance_id:
        raise RuntimeError("readback instance does not match package instance")
    if row.get("status") != "future":
        raise RuntimeError(f"readback status is not future: {row.get('status')}")
    if not row.get("post_id"):
        raise RuntimeError("readback is missing the WordPress Post ID")
    if not row.get("permalink"):
        raise RuntimeError("readback is missing the WordPress permalink")
    return row


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Schedule today's Agent 2 WordPress.com packages (daily mode)")
    parser.add_argument("--date", type=date.fromisoformat, help="run date YYYY-MM-DD (default: today, +07:00)")
    parser.add_argument("--allocation", type=Path, help="default: outputs/agent-2/monthly/<YYYYMM>/MONTHLY_ALLOCATION.json")
    parser.add_argument("--packages", type=Path, help="default: <allocation folder>/packages")
    parser.add_argument("--workbook", type=Path, help="default: Quản lý backlink/Quản lý backlink WP/Tháng MM-YYYY/...xlsx")
    parser.add_argument("--runner", type=Path, default=DEFAULT_RUNNER)
    parser.add_argument("--python", dest="python_executable", type=Path, default=DEFAULT_PYTHON)
    parser.add_argument("--batch-size", type=int, default=25)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--timeout-seconds", type=int, default=240)
    parser.add_argument("--audit-output", type=Path)
    parser.add_argument("--dry-run", action="store_true", help="list today's instances and packages; no WordPress writes")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.batch_size < 1 or args.timeout_seconds < 1:
        raise SystemExit("batch-size and timeout-seconds must be positive")
    now = datetime.now(tz=LOCAL_TZ)
    run_date = args.date or now.date()
    if run_date > now.date() and not args.dry_run:
        raise SystemExit("daily mode never schedules a future day in advance")
    allocation_path = (args.allocation or month_dir(run_date) / "MONTHLY_ALLOCATION.json").resolve()
    packages_root = (args.packages or allocation_path.parent / "packages").resolve()
    workbook_path = (args.workbook or default_workbook(run_date)).resolve()
    runner_path = args.runner.resolve()
    python_executable = args.python_executable.resolve()
    audit_path = (args.audit_output or allocation_path.with_name(f"DAILY_SCHEDULE_AUDIT_{run_date:%Y%m%d}.json")).resolve()

    allocation = _load_json(allocation_path)
    index = _package_index(packages_root) if packages_root.exists() else {}
    planned = _planned_instances(allocation, run_date=run_date, limit=args.limit)
    if args.dry_run:
        print(
            json.dumps(
                {
                    "run_date": run_date.isoformat(),
                    "allocation": str(allocation_path),
                    "daily_quota": (allocation.get("daily_quota") or {}).get(run_date.isoformat()),
                    "planned_today": [
                        {
                            "instance_id": item.get("instance_id"),
                            "post_code": item.get("post_code"),
                            "planned_schedule_at": item.get("planned_schedule_at"),
                            "package": str(index[item["instance_id"]]) if item.get("instance_id") in index else None,
                        }
                        for item in planned
                    ],
                    "external_writes": False,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    new_times = reslot_late_times(
        [item.get("planned_schedule_at") for item in planned],
        run_date=run_date,
        now=now,
        instance_ids=[str(item.get("instance_id", "")) for item in planned],
    )
    reslotted = []
    for item, new_time in zip(planned, new_times):
        if item.get("planned_schedule_at") != new_time:
            reslotted.append({"instance_id": item.get("instance_id"), "from": item.get("planned_schedule_at"), "to": new_time})
            item["planned_schedule_at"] = new_time
    if reslotted:
        _write_json(allocation_path, allocation)
    audit: dict[str, Any] = {
        "campaign_id": allocation.get("campaign_id"),
        "site_id": allocation.get("site_id"),
        "site_url": allocation.get("site_url"),
        "mode": "daily_schedule_only",
        "run_date": run_date.isoformat(),
        "reslotted": reslotted,
        "started_at": datetime.now().astimezone().isoformat(),
        "requested": len(planned),
        "batch_size": args.batch_size,
        "verified": [],
        "failed": [],
        "stopped_after_failure": False,
        "token_or_secret_recorded": False,
    }
    _write_json(audit_path, audit)

    for offset, item in enumerate(planned):
        instance_id = str(item.get("instance_id", ""))
        package_path = index.get(instance_id)
        if package_path is None:
            audit["failed"].append({"instance_id": instance_id, "error": "package not found"})
            audit["stopped_after_failure"] = True
            break

        # Keep the package schedule in step with today's slot (it may have been
        # re-slotted above) and refuse anything not planned for today.
        package_payload = _load_json(package_path)
        if package_payload.get("schedule_at") != item.get("planned_schedule_at"):
            package_payload["schedule_at"] = item.get("planned_schedule_at")
            _write_json(package_path, package_payload)
        if _parse_aware(str(package_payload["schedule_at"])).astimezone(LOCAL_TZ).date() != run_date:
            audit["failed"].append({"instance_id": instance_id, "error": "package schedule_at is not on the run date"})
            audit["stopped_after_failure"] = True
            break

        readback_path = audit_path.parent / "schedule_readbacks" / f"{run_date:%Y%m%d}" / f"{offset + 1:03d}.json"
        command = [
            str(python_executable),
            str(runner_path),
            "--package",
            str(package_path),
            "--mode",
            "schedule",
            "--confirm-instance",
            instance_id,
            "--workbook",
            str(workbook_path),
            "--allocation",
            str(allocation_path),
            "--readback-output",
            str(readback_path),
        ]

        try:
            completed = subprocess.run(
                command,
                cwd=str(AGENT_DIR),
                capture_output=True,
                text=True,
                timeout=args.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            audit["failed"].append({"instance_id": instance_id, "error": "runner timeout; stopped to avoid duplicate writes"})
            audit["stopped_after_failure"] = True
            break
        except OSError as exc:
            audit["failed"].append({"instance_id": instance_id, "error": f"runner could not start: {exc}"})
            audit["stopped_after_failure"] = True
            break

        result = _parse_child_result(completed.stdout)
        if completed.returncode != 0 or not readback_path.exists():
            error = result.get("error") or "runner failed without a verified readback"
            audit["failed"].append({"instance_id": instance_id, "error": str(error)})
            audit["stopped_after_failure"] = True
            break

        try:
            row = _verified_readback(readback_path, instance_id)
        except (OSError, UnicodeError, ValueError, TypeError, RuntimeError) as exc:
            audit["failed"].append({"instance_id": instance_id, "error": str(exc)})
            audit["stopped_after_failure"] = True
            break

        # Keep only non-sensitive readback fields in the batch audit.
        audit["verified"].append(
            {
                "instance_id": instance_id,
                "post_code": item.get("post_code"),
                "wp_post_id": row.get("post_id"),
                "permalink": row.get("permalink"),
                "scheduled_at": row.get("scheduled_at"),
                "status": row.get("status"),
            }
        )
        audit["last_completed_instance"] = instance_id
        audit["last_completed_index"] = offset + 1
        _write_json(audit_path, audit)

    audit["finished_at"] = datetime.now().astimezone().isoformat()
    audit["completed"] = len(audit["verified"])
    audit["failed_count"] = len(audit["failed"])
    audit["complete"] = bool(
        audit["requested"] == audit["completed"]
        and audit["failed_count"] == 0
        and not audit["stopped_after_failure"]
    )
    _write_json(audit_path, audit)
    print(
        json.dumps(
            {
                "requested": audit["requested"],
                "verified_future": audit["completed"],
                "failed": audit["failed_count"],
                "complete": audit["complete"],
                "audit": str(audit_path),
                "token_or_secret_recorded": False,
            },
            ensure_ascii=False,
        )
    )
    return 0 if audit["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
