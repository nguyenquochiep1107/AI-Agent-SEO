import tempfile
import unittest
from pathlib import Path

from seo_agent.agent2_brief import Agent2ArticleTarget, Agent2KeywordRow
from seo_agent.batch import (
    _internal_links_note,
    _metadata_candidate,
    _select_primary_keyword,
    _title_des_tracker_note,
    _title_is_natural,
    metadata_issues,
)
from seo_agent.research import _topic_is_relevant
from seo_agent.storage import ArtifactStore, JobStore


class LiveHardeningTests(unittest.TestCase):
    def test_live_topic_filter_rejects_navigation_and_cross_sell_headings(self):
        keywords = ["nước rửa chén dùng cho máy rửa chén"]
        self.assertTrue(_topic_is_relevant("Nước rửa chén cho máy rửa chén", keywords))
        self.assertFalse(_topic_is_relevant("Thông tin chi tiết", keywords))
        self.assertFalse(_topic_is_relevant("Hộp quà Tết Nhật Haruka H01 (6 món)", keywords))

    def test_internal_link_note_records_added_url_and_anchor(self):
        note = _internal_links_note(
            ["https://fuwa.com.vn/bai-cu/"],
            [{"url": "https://fuwa.com.vn/bai-moi/", "anchor": "bài mới"}],
        )
        self.assertIn("thêm 1 link", note)
        self.assertIn("bài mới → https://fuwa.com.vn/bai-moi/", note)

    def test_metadata_keeps_natural_title_that_holds_primary(self):
        # Rule 2026-12-14: only the primary keyword is required in the Title.
        current = {
            "seo_title": "Nước rửa chén không hại da tay: Cách chọn nước rửa chén organic",
            "meta_description": "Tìm nước rửa chén không hại da tay và nước rửa chén organic? Xem cách đọc nhãn, so sánh thành phần, liều dùng và cách tráng khi rửa bằng tay.",
        }
        result = _metadata_candidate(current, "nước rửa chén organic", ["nước rửa chén không hại da tay"])
        self.assertLessEqual(len(result["seo_title"]), 60)
        self.assertIn("nước rửa chén organic", result["seo_title"].casefold())
        self.assertEqual(result["meta_description"], current["meta_description"])

    def test_metadata_keeps_valid_title_within_limit(self):
        current = {
            "seo_title": "Nước Giặt Xả Thái Lan Có Thực Sự Tốt Như Lời Đồn?",
            "meta_description": "Nước Giặt Xả Thái Lan Có Thực Sự Đáng Mua? Tìm Hiểu Ưu Điểm, Hạn Chế Và Tiêu Chí Chọn Sản Phẩm Phù Hợp Cho Gia Đình Bạn.",
        }
        result = _metadata_candidate(current, "nước giặt xả thái lan", ["nước giặt xả"])
        self.assertEqual(result, current)

    def test_metadata_replaces_stuffed_lowercase_title_and_template_meta(self):
        # Regression 2026-12-14 (Post 6033): stacked keywords, lowercase start.
        current = {
            "seo_title": "nước giặt cho trẻ sơ sinh: nước giặt quần áo cho trẻ sơ sinh",
            "meta_description": "Tìm hiểu nước giặt cho trẻ sơ sinh và nước giặt quần áo cho trẻ sơ sinh: cách đọc nhãn, so sánh thành phần và sử dụng theo hướng dẫn nhà sản xuất.",
        }
        secondary = ["nước giặt cho trẻ sơ sinh", "nước giặt quần áo trẻ em"]
        result = _metadata_candidate(current, "nước giặt quần áo cho trẻ sơ sinh", secondary)
        self.assertNotEqual(result["seo_title"], current["seo_title"])
        self.assertTrue(result["seo_title"][0].isupper())
        self.assertIn("nước giặt quần áo cho trẻ sơ sinh", result["seo_title"].casefold())
        self.assertEqual(metadata_issues(result, "nước giặt quần áo cho trẻ sơ sinh", secondary), [])
        self.assertTrue(metadata_issues(current, "nước giặt quần áo cho trẻ sơ sinh", secondary))

    def test_metadata_prefers_agent_written_values(self):
        preferred = {
            "seo_title": "Nước giặt cho trẻ sơ sinh: tiêu chí chọn và cách dùng",
            "meta_description": "Cách chọn nước giặt cho trẻ sơ sinh dịu nhẹ, dùng đúng liều, xả kỹ và nhận biết dấu hiệu kích ứng da để chăm sóc quần áo của bé an toàn hơn.",
        }
        result = _metadata_candidate({}, "nước giặt cho trẻ sơ sinh", [], preferred=preferred)
        self.assertEqual(result, preferred)

    def test_title_naturalness_rules(self):
        self.assertFalse(_title_is_natural("nước giặt đồ lót: cách chọn", "nước giặt đồ lót"))
        self.assertFalse(_title_is_natural("Nước giặt đồ lót: nước giặt đồ lót sinh học", "nước giặt đồ lót", ["nước giặt đồ lót sinh học"]))
        self.assertTrue(_title_is_natural("2 tiêu chí chọn nước giặt đồ lót an toàn", "nước giặt đồ lót"))

    def test_primary_keyword_falls_back_to_sheet1_top_volume(self):
        target = Agent2ArticleTarget(url="https://fuwa.com.vn/a/", keyword_rows=[
            Agent2KeywordRow(row_number=8, topic="t", keyword="nước giặt cho trẻ sơ sinh", volume="450", url="https://fuwa.com.vn/a/", monthly_rank=1),
            Agent2KeywordRow(row_number=10, topic="t", keyword="nước giặt quần áo trẻ em", volume="20", url="https://fuwa.com.vn/a/", monthly_rank=2),
        ])
        queries = ["nước giặt quần áo trẻ em", "nước giặt cho trẻ sơ sinh"]
        roles = _select_primary_keyword(target, queries, {"status": "NOT_SET", "value": None})
        self.assertEqual(roles["primary"], "nước giặt cho trẻ sơ sinh")
        self.assertEqual(roles["source"], "SHEET1_TOP_VOLUME")
        self.assertIn("NOT_SET", roles["warning"])
        self.assertEqual(roles["secondary"], ["nước giặt quần áo trẻ em"])
        # DECISIONS 66: Sheet1 top volume wins even when Rank Math is VERIFIED.
        verified = _select_primary_keyword(target, queries, {"status": "VERIFIED", "value": "nước giặt quần áo cho trẻ sơ sinh,nước giặt cho trẻ sơ sinh"})
        self.assertEqual(verified["primary"], "nước giặt cho trẻ sơ sinh")
        self.assertEqual(verified["source"], "SHEET1_TOP_VOLUME")
        self.assertIn("FOCUS_KEYWORD_DIFFERS_FROM_SHEET1", verified["warning"])
        self.assertEqual(verified["secondary"], ["nước giặt quần áo trẻ em"])
        same = _select_primary_keyword(target, queries, {"status": "VERIFIED", "value": "Nước giặt cho trẻ sơ sinh, nước giặt quần áo trẻ em"})
        self.assertEqual(same["primary"], "nước giặt cho trẻ sơ sinh")
        self.assertIsNone(same["warning"])

    def test_primary_keyword_is_sheet1_not_rank_math_for_post_3060_case(self):
        target = Agent2ArticleTarget(url="https://fuwa.com.vn/b/", keyword_rows=[
            Agent2KeywordRow(row_number=12, topic="t", keyword="nước giặt đồ lót sinh học", volume="10", url="https://fuwa.com.vn/b/", monthly_rank=22),
        ])
        roles = _select_primary_keyword(target, ["nước giặt đồ lót sinh học"], {"status": "VERIFIED", "value": "nước giặt đồ lót, nước giặt nội y"})
        self.assertEqual(roles["primary"], "nước giặt đồ lót sinh học")
        self.assertEqual(roles["secondary"], [])
        self.assertIn("FOCUS_KEYWORD_DIFFERS_FROM_SHEET1", roles["warning"])
        # The warning must reach the Sheet2 Title/Des note (DECISIONS 66).
        metadata = {"seo_title": "T", "meta_description": "M"}
        note = _title_des_tracker_note(metadata, roles["warning"])
        self.assertIn("Đã ghi Rank Math SEO Title: T", note)
        self.assertIn("CẢNH BÁO: FOCUS_KEYWORD_DIFFERS_FROM_SHEET1", note)
        self.assertNotIn("CẢNH BÁO", _title_des_tracker_note(metadata, None))

    def test_artifact_store_preserves_candidate_newline_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = JobStore(root / "jobs.sqlite3")
            artifacts = ArtifactStore(root / "artifacts", store)
            store.create_job(job_id="job_test", job_key="job_test", input_data={}, config_hash="test")
            value = "<p>dòng một\r\ndòng hai</p>\n"
            path = artifacts.put_text("job_test", "candidate.html", value)
            self.assertEqual(path.read_bytes(), value.encode("utf-8"))


if __name__ == "__main__":
    unittest.main()
