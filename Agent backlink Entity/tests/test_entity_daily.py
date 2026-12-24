"""Offline tests for the daily 09:00 runner (no network, no real workbook)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import entity_daily as ed  # noqa: E402

try:
    import openpyxl
except ImportError:  # pragma: no cover
    openpyxl = None


def workbook():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = ed.SHEET
    rows = [
        ("tumblr", "ENT-001", "Chờ viết", datetime(2026, 12, 16, 9), "A — Từ khóa"),
        ("threads", "ENT-002", "Chờ viết", datetime(2026, 12, 16, 9), "B — Thương hiệu"),
        ("tumblr", "ENT-003", "Chờ viết", datetime(2026, 12, 16, 9), "C — Tự nhiên"),
        ("linkedin", "ENT-004", "Chờ viết", datetime(2026, 12, 16, 9), "C — Tự nhiên"),
        ("threads", "ENT-005", "Chờ viết", datetime(2026, 12, 15, 9), "B — Thương hiệu"),
        ("tumblr", "ENT-001", "Đã đăng", datetime(2026, 12, 15, 9), "A — Từ khóa"),
        ("threads", "ENT-006", "Đã đăng", datetime(2026, 12, 16, 9), "B — Thương hiệu"),
    ]
    for i, (p, code, status, plan, atype) in enumerate(rows, start=2):
        ws.cell(i, ed.C_PLATFORM, p); ws.cell(i, ed.C_CODE, code); ws.cell(i, ed.C_STATUS, status)
        ws.cell(i, ed.C_PLAN, plan); ws.cell(i, ed.C_ATYPE, atype); ws.cell(i, ed.C_URL, f"https://fuwa.com.vn/{code}/")
    return wb


@unittest.skipIf(openpyxl is None, "openpyxl not installed")
class EntityDailyTests(unittest.TestCase):
    def test_plan_picks_today_and_alternates_platforms(self) -> None:
        plan = ed.build_plan(workbook(), "2026-12-16")
        self.assertEqual([(i["code"], i["platform"]) for i in plan["items"]],
                         [("ENT-001", "tumblr"), ("ENT-002", "threads"), ("ENT-004", "linkedin"), ("ENT-003", "tumblr")])
        self.assertEqual(plan["items"][0]["package"], "outputs/approved_posts/2026-12-16/ENT-001.json")
        self.assertEqual(len(plan["items"][0]["history"]), 1)

    def test_plan_reports_missed_rows_without_scheduling_them(self) -> None:
        plan = ed.build_plan(workbook(), "2026-12-16")
        self.assertEqual([m["code"] for m in plan["missed"]], ["ENT-005"])

    def test_public_tumblr_url(self) -> None:
        self.assertEqual(ed.public_url("tumblr", {"url": "https://www.tumblr.com/blog/view/b/1"}), "https://www.tumblr.com/b/1")
        self.assertEqual(ed.public_url("threads", {"url": "https://x/1"}), "https://x/1")

    def test_publish_needs_exact_date_and_spaces_posts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            day = "2026-12-16"
            items = []
            for code, platform in (("ENT-001", "tumblr"), ("ENT-002", "threads")):
                pkg = root / "outputs" / "approved_posts" / day / f"{code}.json"
                pkg.parent.mkdir(parents=True, exist_ok=True)
                pkg.write_text(json.dumps({"code": code, "lan": day, "posts": {platform: {}}}), encoding="utf-8")
                items.append({"code": code, "platform": platform, "package": str(pkg.relative_to(root))})
            (root / "runtime" / "entity-daily" / day).mkdir(parents=True)
            (root / "runtime" / "entity-daily" / day / "plan.json").write_text(json.dumps({"items": items, "missed": []}), encoding="utf-8")
            import publish_approved as pa
            calls, sleeps = [], []
            with mock.patch.object(ed, "ROOT", root), mock.patch.object(ed, "RUNTIME", root / "runtime" / "entity-daily"), \
                 mock.patch.object(pa, "RECEIPTS", root / "receipts"), \
                 mock.patch.object(pa, "main", side_effect=lambda a: calls.append(a) or 0):
                self.assertEqual(ed.cmd_publish(day, "", sleep=sleeps.append), 0)
                self.assertTrue(all("--confirm" not in c for c in calls))
                calls.clear()
                self.assertEqual(ed.cmd_publish(day, day, gap=300, sleep=sleeps.append), 0)
                self.assertTrue(all("--confirm" in c for c in calls))
                self.assertEqual(sleeps, [300])


if __name__ == "__main__":
    unittest.main()
