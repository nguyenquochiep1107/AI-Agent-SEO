"""Regression tests for re-running a post whose content was already written.

2026-12-11: Post 18990 had a verified content write but no metadata receipt.
Re-running the batch must neither stack duplicate sections nor rewrite content.
"""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from seo_agent.batch import _find_verified_content_receipt, _receipt_search_root
from seo_agent.content import build_candidate
from seo_agent.models import ObservationStatus, OptimizationPlan, PageSnapshot, PlanAction, Provenance

URL = "https://fuwa.com.vn/nuoc-giat-xa-thai-lan"


def _snapshot(html: str) -> PageSnapshot:
    return PageSnapshot(
        snapshot_id="snap_test",
        requested_url=URL,
        final_url=URL,
        fetched_at="2026-12-11T00:00:00+00:00",
        status_code=200,
        provenance=Provenance.LIVE,
        extraction_status=ObservationStatus.AVAILABLE,
        content_hash=hashlib.sha256(html.encode("utf-8")).hexdigest(),
        raw_html=html,
    )


def _action(topic: str) -> PlanAction:
    return PlanAction(
        action_id="act_" + hashlib.sha256(topic.encode("utf-8")).hexdigest()[:8],
        action="ADD",
        target_section="gap:" + topic,
        rationale="test",
        evidence_ids=["ev_1"],
        gap_ids=["gap_1"],
        priority="HIGH",
        expected_benefit="test",
        risk="LOW",
        acceptance_checks=[],
    )


def _plan(*topics: str) -> OptimizationPlan:
    return OptimizationPlan(
        job_id="job_test",
        original_hash=None,
        generated_at="2026-12-11T00:00:00+00:00",
        provenance=Provenance.LIVE,
        actions=[_action(topic) for topic in topics],
        protected_blocks=[],
        allowed_metadata=[],
        warnings=[],
    )


class CandidateDedupeTests(unittest.TestCase):
    def test_rerun_on_optimized_post_does_not_stack_existing_sections(self):
        original = "<p>Mở bài</p>"
        first = build_candidate(_snapshot(original), _plan("Ưu điểm nước giặt xả", "Cách chọn sản phẩm"))
        self.assertEqual(len(first.changes), 2)

        second = build_candidate(_snapshot(first.candidate_html), _plan("Ưu điểm nước giặt xả", "cách chọn  SẢN PHẨM"))
        self.assertEqual(second.changes, [])
        self.assertEqual(second.candidate_html, first.candidate_html)
        self.assertEqual(second.candidate_hash, hashlib.sha256(first.candidate_html.encode("utf-8")).hexdigest())
        self.assertTrue(any("Bỏ qua 2 section" in warning for warning in second.warnings))

    def test_new_topic_is_still_added_and_duplicate_topics_in_one_plan_once(self):
        original = "<h2>Ưu điểm nước giặt xả</h2><p>Nội dung</p>"
        candidate = build_candidate(_snapshot(original), _plan("Ưu điểm nước giặt xả", "Hạn chế", "Hạn chế"))
        self.assertEqual(len(candidate.changes), 1)
        self.assertEqual(candidate.candidate_html.count("<h2>Hạn chế</h2>"), 1)


class ResumeReceiptTests(unittest.TestCase):
    def _write_job(self, root: Path, name: str, *, after: str, verdict: str = "PASS", status: str = "CONTENT_WRITE_VERIFIED", url: str = URL) -> Path:
        job = root / name / "workflow" / "jobs" / "job_x"
        (job / "publish-content").mkdir(parents=True)
        (job / "audit.json").write_text(json.dumps({"verdict": verdict}), encoding="utf-8")
        receipt = {
            "status": status,
            "url": url,
            "post_id": 18990,
            "write_fields": ["content"],
            "before_content_sha256": "before",
            "after_content_sha256": after,
            "candidate_path": str(job / "REVISED_ARTICLE.html"),
            "get_readback_verified": True,
            "public_get_verified": True,
        }
        path = job / "publish-content" / "content_write_receipt.json"
        path.write_text(json.dumps(receipt), encoding="utf-8")
        return path

    def test_finds_receipt_matching_current_content_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = self._write_job(root, "2026-12-11-rerun", after="abc")
            found = _find_verified_content_receipt(root, url=URL + "/", content_sha256="abc")
            self.assertIsNotNone(found)
            self.assertEqual(found["receipt_path"], str(path))

    def test_ignores_receipt_with_other_hash_url_failed_audit_or_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_job(root, "a", after="other")
            self._write_job(root, "b", after="abc", verdict="BLOCKED")
            self._write_job(root, "c", after="abc", status="CONTENT_WRITE_FAILED")
            self._write_job(root, "d", after="abc", url="https://fuwa.com.vn/bai-khac")
            self.assertIsNone(_find_verified_content_receipt(root, url=URL, content_sha256="abc"))

    def test_search_root_is_agent2_daily_even_for_nested_out_dir(self):
        # Regression 2026-12-11: --out .../2026-12-11-fix/run made the root the
        # day folder, so the earlier run's receipt was not found.
        with tempfile.TemporaryDirectory() as tmp:
            daily = Path(tmp) / "runtime" / "agent2-daily"
            self.assertEqual(_receipt_search_root(daily / "2026-12-11-fix" / "run"), daily.resolve())
            self.assertEqual(_receipt_search_root(daily / "2026-12-11"), daily.resolve())
            other = Path(tmp) / "elsewhere" / "out"
            self.assertEqual(_receipt_search_root(other), other.resolve().parent)

    def test_missing_root_returns_none(self):
        self.assertIsNone(_find_verified_content_receipt(Path("does-not-exist-xyz"), url=URL, content_sha256="abc"))


if __name__ == "__main__":
    unittest.main()
