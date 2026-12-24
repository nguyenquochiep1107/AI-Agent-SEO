import unittest
from datetime import date, datetime

from monthly_campaign import (
    BLOCKED_TARGET_STATUS,
    CampaignPlanError,
    PLAN_BLOCKED_STATUS,
    TargetPost,
    allocate_by_day,
    allocate_evenly,
    build_plan,
)


def target(code: str, status: str = "publish", publish_at: str | None = None) -> TargetPost:
    return TargetPost(
        post_code=code,
        focus_keyword=f"keyword {code}",
        category="Sản Phẩm Tẩy Rửa",
        target_url=f"https://fuwa.com.vn/{code.casefold()}/",
        target_post_id=1000 + int(code[-3:]),
        target_status=status,
        target_publish_at=publish_at,
        verification_source="test fixture",
    )


class MonthlyCampaignTests(unittest.TestCase):
    def test_two_hundred_by_eleven_is_19_and_18(self) -> None:
        self.assertEqual(
            allocate_evenly(200, [f"POST-{index:03d}" for index in range(1, 12)]),
            {
                "POST-001": 19,
                "POST-002": 19,
                "POST-003": 18,
                "POST-004": 18,
                "POST-005": 18,
                "POST-006": 18,
                "POST-007": 18,
                "POST-008": 18,
                "POST-009": 18,
                "POST-010": 18,
                "POST-011": 18,
            },
        )

    def test_two_hundred_by_sixteen_has_eight_13_days_and_eight_12_days(self) -> None:
        values = allocate_by_day(200, [date(2026, 11, day) for day in range(15, 31)])
        self.assertEqual(sum(values.values()), 200)
        self.assertEqual(sorted(set(values.values())), [12, 13])
        self.assertEqual(list(values.values()).count(13), 8)
        self.assertEqual(list(values.values()).count(12), 8)

    def test_future_target_blocks_external_work(self) -> None:
        targets = [target(f"POST-{index:03d}", "publish") for index in range(1, 5)]
        targets.append(target("POST-005", "future", "2026-11-17T09:00:00+07:00"))
        plan = build_plan(
            campaign_id="2026-11-wp-200",
            platform="wordpress.com",
            total=20,
            start=date(2026, 11, 15),
            end=date(2026, 11, 16),
            targets=targets,
        )
        blocked = [item for item in plan["instances"] if item["post_code"] == "POST-005"]
        self.assertEqual(len(blocked), 4)
        self.assertTrue(all(item["status"] == BLOCKED_TARGET_STATUS for item in blocked))
        self.assertTrue(all(item["planned_schedule_at"] is None for item in blocked))
        self.assertEqual(plan["plan_status"], PLAN_BLOCKED_STATUS)

    def test_verified_future_target_is_eligible_only_with_campaign_override(self) -> None:
        targets = [target("POST-001", "future", "2026-11-17T09:00:00+07:00")]
        plan = build_plan(
            campaign_id="scheduled-target",
            platform="wordpress.com",
            total=1,
            start=date(2026, 11, 15),
            end=date(2026, 11, 15),
            targets=targets,
            allow_scheduled_targets=True,
        )
        self.assertEqual(plan["plan_status"], "READY_FOR_ARTICLE_PACKAGES")
        self.assertEqual(plan["blocked_total"], 0)
        self.assertEqual(plan["instances"][0]["status"], "PLANNED")

    def test_all_public_targets_keep_daily_and_post_totals(self) -> None:
        targets = [target(f"POST-{index:03d}") for index in range(1, 12)]
        plan = build_plan(
            campaign_id="test",
            platform="wordpress.com",
            total=200,
            start=date(2026, 11, 15),
            end=date(2026, 11, 30),
            targets=targets,
        )
        self.assertEqual(plan["plan_status"], "READY_FOR_ARTICLE_PACKAGES")
        self.assertEqual(len(plan["instances"]), 200)
        self.assertEqual(sum(plan["post_quota"].values()), 200)
        self.assertEqual(sum(plan["daily_quota"].values()), 200)
        self.assertTrue(all(item["status"] == "PLANNED" for item in plan["instances"]))

    def test_daily_times_stay_inside_window_and_on_planned_day(self) -> None:
        targets = [target(f"POST-{index:03d}") for index in range(1, 4)]
        plan = build_plan(
            campaign_id="daily",
            platform="wordpress.com",
            total=21,
            start=date(2026, 12, 12),
            end=date(2026, 12, 18),
            targets=targets,
        )
        for item in plan["instances"]:
            moment = datetime.fromisoformat(item["planned_schedule_at"])
            self.assertEqual(moment.date().isoformat(), item["planned_date"])
            self.assertTrue(10 <= moment.hour < 21)
        times = [item["planned_schedule_at"] for item in plan["instances"]]
        self.assertEqual(len(times), len(set(times)))
        again = build_plan(
            campaign_id="daily",
            platform="wordpress.com",
            total=21,
            start=date(2026, 12, 12),
            end=date(2026, 12, 18),
            targets=targets,
        )
        self.assertEqual(times, [item["planned_schedule_at"] for item in again["instances"]])

    def test_max_per_day_refuses_bursty_plan(self) -> None:
        targets = [target(f"POST-{index:03d}") for index in range(1, 4)]
        with self.assertRaises(CampaignPlanError):
            build_plan(
                campaign_id="burst",
                platform="wordpress.com",
                total=30,
                start=date(2026, 12, 12),
                end=date(2026, 12, 13),
                targets=targets,
                max_per_day=10,
            )


if __name__ == "__main__":
    unittest.main()
