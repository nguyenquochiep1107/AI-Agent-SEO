"""Focus Keyword guard with a multi-phrase Rank Math value (DECISIONS 65).

Regression for the 2026-12-15 daily run (Post 3060): the batch passed the
primary phrase while the live Rank Math value was "a, b", so the metadata
transaction always raised "Focus Keyword/identity bridge đã thay đổi".
All network I/O is faked; no CMS is contacted.
"""

import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from seo_agent import batch, metadata_repair
from seo_agent.wordpress_post_writer import (
    WordPressPostWriteError,
    WordPressPostWriteTest,
    expected_focus_keyword_from_readback,
    focus_keyword_phrases,
)
from seo_agent.wordpress_rank_math import WordPressRankMathProvider

URL = "https://fuwa.com.vn/nuoc-giat-do-lot-noi-y-dang-dung-nhat"
POST_ID = 3060
FULL_FOCUS = "nước giặt đồ lót, nước giặt nội y"
PRIMARY = "nước giặt đồ lót"
CONTENT = "<p>Nội dung bài viết đã xác minh.</p>"
CONTENT_SHA = hashlib.sha256(CONTENT.encode("utf-8")).hexdigest()


class FakeBridge:
    bridge_base_url = "https://fuwa.com.vn/wp-json/seo-agent/v1/rank-math"

    def __init__(self, focus_value):
        self.focus_value = focus_value

    def _get_json(self, url):
        return {"status": "publish", "link": URL + "/",
                "meta": {"rank_math_focus_keyword": {"value": self.focus_value}}}

    def resolve(self, url):
        return SimpleNamespace(status="VERIFIED", focus_keyword=self.focus_value.strip())


class FakeWriter(WordPressPostWriteTest):
    """Real write_rank_math_metadata gates over an in-memory WordPress."""

    def __init__(self, env_file, seo=None):
        super().__init__(env_file)
        self.seo = dict(seo or {"seo_title": "Bài cũ", "meta_description": "Mô tả cũ"})
        self.posts = []

    def resolve_post_id(self, url):
        return POST_ID

    def get_post_for_edit(self, post_id):
        return {"id": POST_ID, "status": "publish", "link": URL + "/", "slug": URL.rsplit("/", 1)[-1],
                "type": "post", "content": {"raw": CONTENT}}

    def _public_seo(self, url, *, fresh=False):
        return dict(self.seo)

    def _write_verified_backup(self, output, before):
        path = Path(output) / "backup.json"
        path.write_text("{}", encoding="utf-8")
        return path

    def _json_request(self, method, url, payload=None):
        self.posts.append((method, url, payload))
        if url.endswith("/rankmath/v1/updateMeta"):
            self.seo = {"seo_title": payload["meta"]["rank_math_title"],
                        "meta_description": payload["meta"]["rank_math_description"]}
        return {}


class FocusKeywordGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.env = self.dir / ".env"
        self.env.write_text("WP_BASE_URL=https://fuwa.com.vn\nWP_USERNAME=u\nWP_APPLICATION_PASSWORD=x\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def patch_bridge(self, live_value):
        bridge = FakeBridge(live_value)
        patcher = mock.patch.object(WordPressRankMathProvider, "from_env_file", return_value=bridge)
        patcher.start()
        self.addCleanup(patcher.stop)
        return bridge

    def write(self, writer, *, expected):
        return writer.write_rank_math_metadata(
            post_id=POST_ID, url=URL,
            seo_title="Nước giặt đồ lót: cách chọn đúng",
            meta_description="Tìm hiểu nước giặt đồ lót và cách dùng đúng.",
            focus_keyword=PRIMARY, expected_content_sha256=CONTENT_SHA,
            output_dir=self.dir / "meta", expected_focus_keyword=expected,
        )

    def test_phrase_normalization(self):
        self.assertEqual(focus_keyword_phrases(" Nước giặt  đồ lót ,nước giặt nội y, "), ("nước giặt đồ lót", "nước giặt nội y"))
        self.assertEqual(expected_focus_keyword_from_readback("VERIFIED", FULL_FOCUS), FULL_FOCUS)
        self.assertEqual(expected_focus_keyword_from_readback("NOT_SET", ""), "")
        self.assertIsNone(expected_focus_keyword_from_readback("CONNECTION_ERROR", None))

    def test_batch_style_primary_with_full_expected_value_passes(self):
        self.patch_bridge(FULL_FOCUS + " ")  # live raw value may carry spacing
        writer = FakeWriter(self.env)
        receipt = self.write(writer, expected=expected_focus_keyword_from_readback("VERIFIED", FULL_FOCUS))
        self.assertEqual(receipt["status"], "METADATA_WRITE_VERIFIED")
        self.assertEqual(len([call for call in writer.posts if call[1].endswith("updateMeta")]), 1)

    def test_changed_secondary_phrase_still_blocks_without_post(self):
        self.patch_bridge("nước giặt đồ lót, nước xả vải")
        writer = FakeWriter(self.env)
        with self.assertRaisesRegex(WordPressPostWriteError, "Focus Keyword/identity bridge"):
            self.write(writer, expected=FULL_FOCUS)
        self.assertEqual(writer.posts, [])

    def test_set_after_not_set_blocks(self):
        self.patch_bridge(FULL_FOCUS)
        writer = FakeWriter(self.env)
        with self.assertRaisesRegex(WordPressPostWriteError, "Focus Keyword/identity bridge"):
            self.write(writer, expected="")
        self.assertEqual(writer.posts, [])

    def test_title_meta_primary_check_still_enforced(self):
        self.patch_bridge(FULL_FOCUS)
        writer = FakeWriter(self.env)
        with self.assertRaisesRegex(WordPressPostWriteError, "thiếu trong SEO Title"):
            writer.write_rank_math_metadata(
                post_id=POST_ID, url=URL, seo_title="Nước giặt nội y tốt nhất",
                meta_description="Mô tả không có từ khóa chính.", focus_keyword=PRIMARY,
                expected_content_sha256=CONTENT_SHA, output_dir=self.dir / "meta",
                expected_focus_keyword=FULL_FOCUS,
            )
        self.assertEqual(writer.posts, [])

    def _auto_publish(self, writer):
        candidate = SimpleNamespace(candidate_hash=CONTENT_SHA)
        artifact_dir = self.dir / "job"
        artifact_dir.mkdir()
        writer.write_content = mock.Mock(return_value={"status": "CONTENT_WRITE_VERIFIED", "post_id": POST_ID})
        with mock.patch.object(batch, "WordPressPostWriteTest", return_value=writer), \
                mock.patch("seo_agent.agent2_tracking.reconcile_agent2_tracker_completion", return_value={"status": "OK"}):
            return batch._auto_publish_live_candidate(
                url=URL, candidate_path=artifact_dir / "REVISED_ARTICLE.html", candidate=candidate,
                metadata={"seo_title": "Nước giặt đồ lót: cách chọn đúng",
                          "meta_description": "Tìm hiểu nước giặt đồ lót và cách dùng đúng."},
                focus_keyword=PRIMARY, expected_before_sha256="before", artifact_dir=artifact_dir,
                workbook_path=self.dir / "wb.xlsx", run_date=__import__("datetime").date(2026, 12, 15),
                gsc_status="GSC_UNAVAILABLE", rank_math_focus_keyword_status="VERIFIED",
                rank_math_focus_keyword_value=FULL_FOCUS, wp_env_file=self.env,
            )

    def test_batch_auto_publish_multi_phrase_focus_completes(self):
        self.patch_bridge(FULL_FOCUS)
        writer = FakeWriter(self.env)
        payload = self._auto_publish(writer)
        self.assertEqual(payload["status"], "LIVE_OPTIMIZATION_COMPLETE")
        self.assertEqual(payload["metadata_receipt"]["status"], "METADATA_WRITE_VERIFIED")
        self.assertEqual(payload["cms_writes"], 2)

    def test_batch_metadata_failure_after_content_reports_committed_write(self):
        self.patch_bridge("nước giặt đồ lót, nước xả vải")  # changed since research
        writer = FakeWriter(self.env)
        with self.assertRaises(WordPressPostWriteError) as ctx:
            self._auto_publish(writer)
        self.assertEqual(getattr(ctx.exception, "committed_cms_writes", None), 1)

    def test_repair_path_multi_phrase_focus_writes_metadata(self):
        self.patch_bridge(FULL_FOCUS)
        writer = FakeWriter(self.env)
        target = SimpleNamespace(url=URL, keywords=["nước giặt đồ lót", "nước giặt nội y"], keyword_rows=[])
        with mock.patch.object(metadata_repair, "load_agent2_keyword_map", return_value=SimpleNamespace(targets=[target])), \
                mock.patch.object(metadata_repair, "WordPressPostWriteTest", return_value=writer):
            summary = metadata_repair.repair_metadata(
                workbook=self.dir / "wb.xlsx", urls=[URL + "/"], wp_env_file=self.env,
                out_dir=self.dir / "repair", confirm=True,
            )
        item = summary["results"][0]
        self.assertEqual(item["status"], "METADATA_REPAIR_VERIFIED", item.get("error"))
        self.assertEqual(item["primary_keyword"], PRIMARY)
        self.assertEqual(item["cms_writes"], 1)


if __name__ == "__main__":
    unittest.main()
