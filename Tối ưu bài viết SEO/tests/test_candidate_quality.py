"""Candidate quality regressions observed on 2026-12-11 (Posts 18990 and organic).

Competitor headings were copied with list numbering, other brands' product
names became section titles, an off-topic heading passed the relevance filter,
and every added section reused the same template paragraphs.
"""

import hashlib
import unittest

from seo_agent.audit import audit_candidate
from seo_agent.content import build_candidate, duplicate_paragraphs
from seo_agent.research import _clean_topic, _foreign_brand_tokens, _own_brand_from_url, _topic_is_relevant
from tests.test_resume_and_dedupe import _plan, _snapshot

DISH = ["nước rửa chén không hại da tay"]
LAUNDRY = ["nước giặt xả"]


class TopicCleaningTests(unittest.TestCase):
    def test_strips_competitor_list_numbering(self):
        self.assertEqual(_clean_topic("2So sánh giữa bột giặt và nước giặt"), "So sánh giữa bột giặt và nước giặt")
        self.assertEqual(_clean_topic("3 Hướng dẫn cách dùng nước xả vải đúng cách"), "Hướng dẫn cách dùng nước xả vải đúng cách")
        self.assertEqual(_clean_topic("2.1. Nước giặt dành cho máy giặt cửa trước"), "Nước giặt dành cho máy giặt cửa trước")
        self.assertEqual(_clean_topic("10. Nước giặt Tide"), "Nước giặt Tide")
        self.assertEqual(_clean_topic("Bước 2: Pha loãng"), "Pha loãng")
        self.assertEqual(_clean_topic("An toàn cho da tay"), "An toàn cho da tay")
        # A count is part of the heading, not list numbering.
        self.assertEqual(_clean_topic("8 sai lầm khi sử dụng nước rửa chén"), "8 sai lầm khi sử dụng nước rửa chén")
        self.assertEqual(_clean_topic("5 điều bạn nên tránh làm với nước rửa chén"), "5 điều bạn nên tránh làm với nước rửa chén")

    def test_rejects_paragraph_masquerading_as_heading(self):
        lead = (
            "Hàng ngày để tiết kiệm thời gian tẩy rửa làm sạch chén dĩa chúng ta vẫn thường sử dụng "
            "nước rửa chén. Vậy dùng nước rửa chén có hại không?"
        )
        self.assertFalse(_topic_is_relevant(lead, DISH))

    def test_detects_other_brands_but_allows_own_brand(self):
        for heading in ("10. Nước giặt Tide", "1. Nước giặt OMO", "11. Nước giặt xả Agi", "1. Nước giặt xả MaxKleen"):
            self.assertTrue(_foreign_brand_tokens(heading, "fuwa"), heading)
        self.assertEqual(_foreign_brand_tokens("Nước rửa chén Fuwa3e", "fuwa"), [])
        self.assertEqual(_foreign_brand_tokens("Top nước giặt xả cho bé", "fuwa"), [])
        self.assertEqual(_own_brand_from_url("https://fuwa.com.vn/nuoc-giat-xa-thai-lan/"), "fuwa")

    def test_relevance_rejects_brand_and_off_topic_headings(self):
        self.assertFalse(_topic_is_relevant("10. Nước giặt Tide", LAUNDRY, own_brand="fuwa"))
        self.assertFalse(_topic_is_relevant("Nước giặt xả MaxKleen", LAUNDRY, own_brand="fuwa"))
        self.assertFalse(_topic_is_relevant("Bình nước cá nhân lâu ngày không rửa có thể gây hại gì cho sức khỏe?", DISH))
        self.assertFalse(_topic_is_relevant("5Dùng rửa mặt", DISH))

    def test_relevance_keeps_on_topic_headings(self):
        self.assertTrue(_topic_is_relevant("An toàn cho da tay", DISH))
        self.assertTrue(_topic_is_relevant("8 sai lầm khi sử dụng nước rửa chén", DISH))
        self.assertTrue(_topic_is_relevant("2So sánh giữa bột giặt và nước giặt", LAUNDRY))
        self.assertTrue(_topic_is_relevant("3 Hướng dẫn cách dùng nước xả vải đúng cách", LAUNDRY))
        self.assertTrue(_topic_is_relevant("2.3. Nước giặt xả 2 trong 1", LAUNDRY))


class DuplicateProseTests(unittest.TestCase):
    def test_candidate_does_not_repeat_template_paragraphs(self):
        # These three topics all fall into the generic template branch.
        candidate = build_candidate(
            _snapshot("<p>Mở bài</p>"),
            _plan("Ưu điểm nước giặt xả", "Thành phần nước giặt xả", "Mùi hương nước giặt xả"),
            primary_keyword="nước giặt xả",
        )
        self.assertEqual(len(candidate.changes), 1)
        self.assertEqual(duplicate_paragraphs(candidate.candidate_html), [])
        self.assertTrue(any("đoạn văn trùng" in warning for warning in candidate.warnings))

    def test_rerun_does_not_add_template_already_in_post(self):
        first = build_candidate(_snapshot("<p>Mở bài</p>"), _plan("Ưu điểm nước giặt xả"), primary_keyword="nước giặt xả")
        second = build_candidate(_snapshot(first.candidate_html), _plan("Hạn chế của nước giặt xả"), primary_keyword="nước giặt xả")
        self.assertEqual(second.changes, [])

    def test_audit_blocks_new_section_that_repeats_a_paragraph(self):
        from dataclasses import replace

        candidate = build_candidate(_snapshot("<p>Mở bài</p>"), _plan("Ưu điểm nước giặt xả"), primary_keyword="nước giặt xả")
        doubled = candidate.candidate_html + candidate.changes[0].proposed_html
        forced = replace(candidate, candidate_html=doubled, candidate_hash=hashlib.sha256(doubled.encode("utf-8")).hexdigest())
        report = _minimal_report(candidate)
        audit = audit_candidate(report, _plan("Ưu điểm nước giặt xả"), forced)
        check = next(item for item in audit.checks if item.check_id == "no-duplicate-prose")
        self.assertFalse(check.passed)
        self.assertEqual(audit.verdict, "BLOCKED")


def _minimal_report(candidate):
    from types import SimpleNamespace

    snapshot = _snapshot(candidate.original_html)
    return SimpleNamespace(evidence=[], original=snapshot, intent=[], ai_overview=[], job_id="job_test")


if __name__ == "__main__":
    unittest.main()
