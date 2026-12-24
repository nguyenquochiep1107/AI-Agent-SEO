import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

import schedule_missing_campaign as daily


class DailyScheduleTests(unittest.TestCase):
    def test_only_todays_planned_rows_are_selected(self) -> None:
        allocation = {
            "instances": [
                {"instance_id": "a", "status": "PLANNED", "planned_date": "2026-12-12", "planned_schedule_at": "2026-12-12T09:10+07:00"},
                {"instance_id": "b", "status": "PLANNED", "planned_date": "2026-12-13", "planned_schedule_at": "2026-12-13T09:10+07:00"},
                {"instance_id": "c", "status": "SCHEDULED_VERIFIED", "planned_date": "2026-12-12", "wp_post_id": 9},
            ]
        }
        rows = daily._planned_instances(allocation, run_date=date(2026, 12, 12), limit=None)
        self.assertEqual([row["instance_id"] for row in rows], ["a"])

    def test_late_times_move_later_same_day_and_future_times_stay(self) -> None:
        now = datetime.fromisoformat("2026-12-12T14:00+07:00")
        times = daily.reslot_late_times(
            ["2026-12-12T09:10+07:00", "2026-12-12T10:40+07:00", "2026-12-12T19:30+07:00"],
            run_date=date(2026, 12, 12),
            now=now,
            instance_ids=["a", "b", "c"],
        )
        self.assertEqual(times[2], "2026-12-12T19:30+07:00")
        for value in times[:2]:
            moment = datetime.fromisoformat(value)
            self.assertGreater(moment, now)
            self.assertEqual(moment.date(), date(2026, 12, 12))
        self.assertLess(times[0], times[1])

    def test_dry_run_reads_month_allocation_without_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            allocation_path = Path(tmp) / "MONTHLY_ALLOCATION.json"
            allocation_path.write_text(
                json.dumps({"daily_quota": {"2026-12-12": 1}, "instances": [
                    {"instance_id": "x", "post_code": "POST-001", "status": "PLANNED", "planned_date": "2026-12-12", "planned_schedule_at": "2026-12-12T20:00+07:00"}
                ]}),
                encoding="utf-8",
            )
            code = daily.main(["--date", "2026-12-12", "--allocation", str(allocation_path), "--dry-run"])
            self.assertEqual(code, 0)

    def test_verify_published_only_checks_earlier_scheduled_days(self) -> None:
        from verify_published import due_instances

        allocation = {"instances": [
            {"instance_id": "old", "status": "SCHEDULED_VERIFIED", "wp_post_id": 1, "planned_date": "2026-12-11"},
            {"instance_id": "today", "status": "SCHEDULED_VERIFIED", "wp_post_id": 2, "planned_date": "2026-12-12"},
            {"instance_id": "done", "status": "PUBLISHED_VERIFIED", "wp_post_id": 3, "planned_date": "2026-12-10"},
        ]}
        self.assertEqual([i["instance_id"] for i in due_instances(allocation, date(2026, 12, 12))], ["old"])


if __name__ == "__main__":
    unittest.main()
