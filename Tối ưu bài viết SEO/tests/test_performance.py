import unittest
from datetime import date

from seo_agent.performance import (
    aggregate_gsc_rows,
    build_performance_windows,
    compare_performance,
    score_priority,
)


class PerformanceTests(unittest.TestCase):
    def test_windows_are_inclusive_and_deduplicated(self):
        windows = build_performance_windows(date(2026, 12, 7), periods=(28, 7, 28))
        self.assertEqual([item["label"] for item in windows], ["28d", "7d"])
        self.assertEqual(windows[0]["start"], "2026-11-10")
        self.assertEqual(windows[0]["end"], "2026-12-07")

    def test_missing_rows_are_not_zero(self):
        metrics = aggregate_gsc_rows([])
        self.assertEqual(metrics["status"], "NOT_AVAILABLE")
        self.assertIsNone(metrics["clicks"])
        self.assertEqual(score_priority(mapping_status="MAPPING_VERIFIED", performance=metrics, schedule_status="DUE")["status"], "NO_DATA")

    def test_metrics_are_aggregated_and_position_is_weighted(self):
        metrics = aggregate_gsc_rows(
            [
                {"clicks": 2, "impressions": 100, "ctr": 0.02, "position": 4},
                {"clicks": 1, "impressions": 10, "ctr": 0.1, "position": 14},
            ]
        )
        self.assertEqual(metrics["status"], "AVAILABLE")
        self.assertEqual(metrics["clicks"], 3)
        self.assertEqual(metrics["impressions"], 110)
        self.assertAlmostEqual(metrics["ctr"], 3 / 110)
        self.assertAlmostEqual(metrics["position"], (4 * 100 + 14 * 10) / 110)

    def test_compare_requires_two_available_windows(self):
        before = aggregate_gsc_rows([{"clicks": 1, "impressions": 10, "position": 12}])
        after = aggregate_gsc_rows([{"clicks": 3, "impressions": 20, "position": 8}])
        comparison = compare_performance(before, after)
        self.assertEqual(comparison["status"], "COMPARABLE")
        self.assertEqual(comparison["delta_clicks"], 2)
        self.assertEqual(comparison["delta_impressions"], 10)
        self.assertEqual(compare_performance(aggregate_gsc_rows([]), after)["status"], "BASELINE_UNAVAILABLE")

    def test_priority_blocks_mapping_conflict_and_scores_verified_data(self):
        metrics = aggregate_gsc_rows([{"clicks": 1, "impressions": 100, "position": 15}])
        blocked = score_priority(mapping_status="URL_MAPPING_CONFLICT", performance=metrics, schedule_status="DUE")
        self.assertEqual(blocked["status"], "BLOCKED")
        scored = score_priority(mapping_status="MAPPING_VERIFIED", performance=metrics, schedule_status="DUE")
        self.assertEqual(scored["status"], "SCORED")
        self.assertEqual(scored["priority"], "HIGH")
        self.assertLessEqual(scored["score"], 100)


if __name__ == "__main__":
    unittest.main()
