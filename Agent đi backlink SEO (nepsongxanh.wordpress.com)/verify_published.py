"""Confirm that scheduled backlinks from earlier days are now public.

Daily mode helper: for every instance with status SCHEDULED_VERIFIED whose
planned_date is before --date (default: today, +07:00), do one authenticated
GET readback expecting status=publish.  Verified posts are written back to the
monthly allocation and workbook (public permalink + real publish time).  Posts
still not public are only listed; nothing is written to WordPress.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

from run_campaign_instance import _readback_for_workbook
from schedule_missing_campaign import LOCAL_TZ, _package_index, default_workbook, month_dir
from sync_backlink_workbook import sync_workbook
from wordpress_campaign_publisher import ArticlePackage, _readback


def due_instances(allocation: dict[str, Any], run_date: date) -> list[dict[str, Any]]:
    return [
        item
        for item in allocation.get("instances", [])
        if item.get("status") == "SCHEDULED_VERIFIED"
        and item.get("wp_post_id")
        and str(item.get("planned_date") or "") < run_date.isoformat()
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify earlier scheduled backlinks are public and sync the workbook")
    parser.add_argument("--date", type=date.fromisoformat)
    parser.add_argument("--allocation", type=Path)
    parser.add_argument("--workbook", type=Path)
    args = parser.parse_args(argv)

    run_date = args.date or datetime.now(tz=LOCAL_TZ).date()
    allocation_path = (args.allocation or month_dir(run_date) / "MONTHLY_ALLOCATION.json").resolve()
    workbook_path = (args.workbook or default_workbook(run_date)).resolve()
    allocation = json.loads(allocation_path.read_text(encoding="utf-8"))
    index = _package_index(allocation_path.parent / "packages")

    readbacks: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    for item in due_instances(allocation, run_date):
        instance_id = str(item["instance_id"])
        package_path = index.get(instance_id)
        if package_path is None:
            pending.append({"instance_id": instance_id, "reason": "package not found"})
            continue
        package = ArticlePackage.from_dict(json.loads(package_path.read_text(encoding="utf-8")))
        try:
            result = _readback(package, post_id=int(item["wp_post_id"]), expected_status="publish")
        except Exception as exc:  # readback errors are reported, never retried as writes
            pending.append({"instance_id": instance_id, "wp_post_id": item["wp_post_id"], "reason": str(exc)[:200]})
            continue
        result["operation"] = "PUBLIC_READBACK"
        readbacks.append(_readback_for_workbook(package, result))

    output = allocation_path.with_name(f"PUBLIC_READBACK_{run_date:%Y%m%d}.json")
    output.write_text(json.dumps({"readbacks": readbacks, "pending": pending}, ensure_ascii=False, indent=2), encoding="utf-8")
    sync = sync_workbook(workbook_path, allocation_path, output) if readbacks else None
    print(
        json.dumps(
            {"verified_public": len(readbacks), "not_yet_public": pending, "readback_file": str(output), "workbook_synced": bool(sync)},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
