import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from seo_agent.monitoring import (
    MonitoringError,
    MonitoringScheduleStore,
    build_learning_proposal,
    compare_monitoring_snapshot,
    run_monitoring_fixture,
)


class MonitoringTests(unittest.TestCase):
    def test_schedule_is_idempotent_and_site_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = MonitoringScheduleStore(Path(tmp) / "monitoring.sqlite3")
            store.register_site(site_id="fuwa", site_url="https://fuwa.com.vn/")
            store.register_site(site_id="other", site_url="https://example.com/")
            first = store.enqueue_schedule(
                site_id="fuwa",
                target_url="https://fuwa.com.vn/post/",
                optimized_at="2026-10-01",
                as_of="2026-12-07",
            )
            second = store.enqueue_schedule(
                site_id="fuwa",
                target_url="https://fuwa.com.vn/post/",
                optimized_at="2026-10-01",
                as_of="2026-12-07",
            )
            store.enqueue_schedule(
                site_id="other",
                target_url="https://example.com/post/",
                optimized_at="2026-10-01",
                as_of="2026-12-07",
            )
            self.assertEqual(first["items"], second["items"])
            claimed_fuwa = store.claim_next(site_id="fuwa", as_of="2026-12-07")
            self.assertEqual(claimed_fuwa["site_id"], "fuwa")
            retry = store.finish(claimed_fuwa["queue_key"], status="RETRYABLE", error="fixture retry")
            self.assertEqual(retry["status"], "RETRYABLE")
            resumed_fuwa = store.claim_next(site_id="fuwa", as_of="2026-12-07")
            self.assertEqual(resumed_fuwa["attempts"], 2)
            store.finish(resumed_fuwa["queue_key"], status="COMPLETED")
            claimed_other = store.claim_next(site_id="other", as_of="2026-12-07")
            self.assertEqual(claimed_other["site_id"], "other")

    def test_kill_switch_stops_claim_until_turned_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = MonitoringScheduleStore(Path(tmp) / "monitoring.sqlite3")
            store.register_site(site_id="fuwa", site_url="https://fuwa.com.vn/")
            store.enqueue_schedule(
                site_id="fuwa",
                target_url="https://fuwa.com.vn/post/",
                optimized_at="2026-10-01",
                as_of="2026-12-07",
            )
            store.set_kill_switch("fuwa", True)
            self.assertIsNone(store.claim_next(site_id="fuwa", as_of="2026-12-07"))
            store.set_kill_switch("fuwa", False)
            self.assertIsNotNone(store.claim_next(site_id="fuwa", as_of="2026-12-07"))

    def test_fixture_monitoring_detects_decay_and_requires_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = run_monitoring_fixture(
                Path(__file__).parents[1] / "examples" / "monitoring_snapshot.example.json",
                site_id="fuwa-fixture",
                site_url="https://fuwa.com.vn/",
                as_of="2026-12-07",
                out_dir=root / "out",
                db_path=root / "monitoring.sqlite3",
            )
            self.assertEqual(payload["status"], "MONITORING_FIXTURE_COMPLETE")
            self.assertEqual(payload["completed_count"], 4)
            self.assertEqual(payload["blocked_count"], 0)
            decay_results = [item for item in payload["results"] if item.get("observation", {}).get("decay", {}).get("status") == "DECAY_SIGNAL"]
            self.assertEqual(len(decay_results), 1)
            self.assertEqual(decay_results[0]["proposal"]["status"], "PROPOSED_REVIEW_REQUIRED")
            self.assertFalse(decay_results[0]["proposal"]["auto_apply"])
            self.assertTrue((root / "out" / "monitoring-run.json").is_file())

    def test_sensitive_topic_is_blocked_and_not_auto_proposed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = {
                "provenance": "FIXTURE",
                "site_id": "fuwa-sensitive",
                "site_url": "https://fuwa.com.vn/",
                "optimized_at": "2026-10-01",
                "snapshots": [
                    {
                        "target_url": "https://fuwa.com.vn/post/",
                        "query": "safety query",
                        "topic_categories": ["safety"],
                        "window_days": 7,
                        "baseline": {"metrics": {"status": "AVAILABLE", "clicks": 10, "impressions": 100, "ctr": 0.1, "position": 8}},
                        "current": {"metrics": {"status": "AVAILABLE", "clicks": 2, "impressions": 50, "ctr": 0.04, "position": 14}},
                    }
                ],
            }
            snapshot_path = root / "snapshot.json"
            snapshot_path.write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
            payload = run_monitoring_fixture(
                snapshot_path,
                site_id="fuwa-sensitive",
                site_url="https://fuwa.com.vn/",
                as_of="2026-12-07",
                out_dir=root / "out",
                db_path=root / "monitoring.sqlite3",
            )
            self.assertEqual(payload["blocked_count"], 1)
            result = payload["results"][0]
            self.assertEqual(result["observation"]["manual_gate"], "SENSITIVE_TOPIC_MANUAL_REQUIRED")
            self.assertEqual(result["proposal"]["status"], "MANUAL_REVIEW_REQUIRED")
            self.assertFalse(payload["auto_publish"])
            self.assertFalse(payload["auto_policy_rewrite"])

    def test_not_comparable_snapshot_never_makes_decay_claim(self):
        observation = compare_monitoring_snapshot(
            {
                "site_id": "fuwa",
                "site_url": "https://fuwa.com.vn/",
                "target_url": "https://fuwa.com.vn/post/",
                "query": "query",
                "device": "mobile",
                "country": "VN",
                "search_type": "web",
                "baseline": {"metrics": {"status": "AVAILABLE", "clicks": 10, "impressions": 100, "position": 8}},
                "current": {"metrics": {"status": "NOT_AVAILABLE"}},
                "confounders": ["different query window"],
            }
        )
        self.assertEqual(observation["decay"]["status"], "INSUFFICIENT_DATA")
        self.assertFalse(observation["decay"]["causal_claim"])
        self.assertIsNone(build_learning_proposal(observation))

    def test_fixture_runner_rejects_unlabelled_live_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "live.json"
            snapshot.write_text(json.dumps({"provenance": "LIVE", "snapshots": []}), encoding="utf-8")
            with self.assertRaises(MonitoringError):
                run_monitoring_fixture(
                    snapshot,
                    site_id="fuwa",
                    site_url="https://fuwa.com.vn/",
                    as_of="2026-12-07",
                    out_dir=root / "out",
                    db_path=root / "monitoring.sqlite3",
                )


if __name__ == "__main__":
    unittest.main()
