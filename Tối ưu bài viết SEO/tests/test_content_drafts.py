"""Live content comes only from agent-written drafts (2026-12-11 decision)."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from seo_agent.batch import _apply_content_draft_to_candidate
from seo_agent.content import build_candidate
from seo_agent.content_drafts import (
    ContentDraftError,
    DraftSection,
    apply_draft,
    load_content_drafts,
    query_coverage_issues,
    strip_template_sections,
    validate_section,
)
from tests.test_resume_and_dedupe import _plan, _snapshot

URL = "https://fuwa.com.vn/nuoc-giat-em-be"
GOOD_HTML = (
    "<h2>Nước giặt em bé nên chọn theo tiêu chí nào?</h2>"
    "<p>Da trẻ nhỏ mỏng hơn da người lớn nên dễ kích ứng với chất tẩy mạnh và hương liệu đậm.</p>"
    "<p>Hãy ưu tiên sản phẩm ghi rõ thành phần và hướng dẫn liều dùng trên nhãn.</p>"
)
TEMPLATE_SECTION = (
    '<section data-seo-agent-action="ADD" data-seo-agent-evidence="ev_1">\n  <h2>Ưu điểm</h2>\n'
    "  <p>Nội dung này bổ sung góc nhìn cho truy vấn nước giặt xả và giúp người đọc xác định đúng mục đích trước khi lựa chọn.</p>\n"
    "</section>"
)


def _good(heading="Nước giặt em bé nên chọn theo tiêu chí nào?", html=GOOD_HTML, sources=("https://www.vinmec.com/vie/bai-viet/x",)):
    return DraftSection(heading=heading, html=html, sources=list(sources))


def _artifact(tmp: Path, sections, sha="abc") -> Path:
    path = tmp / "drafts.json"
    path.write_text(json.dumps({
        "schema_version": 1, "provenance": "AGENT_WRITTEN", "source_workbook_sha256": sha,
        "targets": {URL + "/": {"query": "nước giặt em bé", "sections": sections}},
    }, ensure_ascii=False), encoding="utf-8")
    return path


class DraftValidationTests(unittest.TestCase):
    def test_good_section_passes(self):
        self.assertEqual(validate_section(_good(), own_brand="fuwa"), [])

    def test_rejects_template_brand_numbering_script_and_missing_source(self):
        cases = {
            "dùng đoạn văn mẫu": _good(html="<h2>Nước giặt em bé nên chọn theo tiêu chí nào?</h2><p>Nội dung này bổ sung góc nhìn cho truy vấn nước giặt em bé và giúp người đọc.</p>"),
            "thương hiệu khác": _good(heading="Nước giặt Dnee", html="<h2>Nước giặt Dnee</h2><p>Một đoạn văn bình thường về sản phẩm.</p>"),
            "số thứ tự": _good(heading="1. Cách chọn", html="<h2>1. Cách chọn</h2><p>Một đoạn văn bình thường về sản phẩm.</p>"),
            "script": _good(html=GOOD_HTML + "<script>x</script>"),
            "thiếu nguồn": _good(sources=()),
            "FUWA3E": _good(html=GOOD_HTML + "<p>Sản phẩm Fuwa3e dùng enzyme từ vỏ dứa.</p>"),
        }
        for label, section in cases.items():
            issues = " | ".join(validate_section(section, own_brand="fuwa"))
            self.assertTrue(issues, label)

    def test_artifact_hash_and_provenance_are_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _artifact(Path(tmp), [{"heading": _good().heading, "html": GOOD_HTML, "sources": ["https://a.vn/x"]}])
            drafts = load_content_drafts(path, expected_source_sha256="abc")
            self.assertEqual(drafts[URL].issues, [])
            with self.assertRaises(ContentDraftError):
                load_content_drafts(path, expected_source_sha256="other")


class ApplyDraftTests(unittest.TestCase):
    def test_strips_old_template_sections_and_adds_draft(self):
        original = "<p>Mở bài</p>\n" + TEMPLATE_SECTION + "\n<p>Kết</p>"
        cleaned, removed = strip_template_sections(original)
        self.assertEqual(removed, ["Ưu điểm"])
        self.assertNotIn("bổ sung góc nhìn", cleaned)
        with tempfile.TemporaryDirectory() as tmp:
            drafts = load_content_drafts(_artifact(Path(tmp), [{"heading": _good().heading, "html": GOOD_HTML, "sources": ["https://a.vn/x"]}]))
        html, added, removed, skipped = apply_draft(original, drafts[URL])
        self.assertEqual(len(added), 1)
        self.assertEqual(removed, ["Ưu điểm"])
        self.assertIn('data-seo-agent-source="agent-draft"', html)
        self.assertIn("<p>Kết</p>", html)

    def test_draft_goes_before_faq_conclusion_and_related_links(self):
        original = (
            "<h2>Thân bài</h2><p>A</p>\n<h2><b>Các Câu Hỏi Thường Gặp (FAQ)</b></h2><p>B</p>\n"
            "<h2><strong>Kết Luận</strong></h2><p>C</p>\n"
            '<section data-seo-agent-section="internal-links"><h2>Bài viết liên quan</h2></section>'
        )
        with tempfile.TemporaryDirectory() as tmp:
            drafts = load_content_drafts(_artifact(Path(tmp), [{"heading": _good().heading, "html": GOOD_HTML, "sources": ["https://a.vn/x"]}]))
        html, *_ = apply_draft(original, drafts[URL])
        self.assertLess(html.index(_good().heading), html.index("Các Câu Hỏi Thường Gặp"))
        self.assertLess(html.index("<p>A</p>"), html.index(_good().heading))
        # second section keeps reading order
        two = load_content_drafts(_artifact(Path(tempfile.mkdtemp()), [
            {"heading": _good().heading, "html": GOOD_HTML, "sources": ["https://a.vn/x"]},
            {"heading": "Cách dùng nước giặt em bé", "html": "<h2>Cách dùng nước giặt em bé</h2><p>Pha theo liều trên nhãn và xả kỹ bằng nước sạch sau khi giặt.</p>", "sources": ["https://a.vn/y"]},
        ]))
        html, *_ = apply_draft(original, two[URL])
        self.assertLess(html.index(_good().heading), html.index("Cách dùng nước giặt em bé"))
        self.assertLess(html.index("Cách dùng nước giặt em bé"), html.index("Các Câu Hỏi Thường Gặp"))

    def test_live_candidate_never_inserts_template(self):
        candidate = build_candidate(_snapshot("<p>Mở bài</p>"), _plan("Ưu điểm nước giặt xả"), allow_template=False)
        self.assertEqual(candidate.changes, [])
        self.assertEqual(candidate.candidate_html, "<p>Mở bài</p>")


class BatchDraftGateTests(unittest.TestCase):
    def _candidate(self):
        return build_candidate(_snapshot("<p>Mở bài</p>"), _plan("Ưu điểm"), allow_template=False)

    def test_auto_publish_without_draft_blocks_before_write(self):
        written = {}
        with self.assertRaises(ContentDraftError) as ctx:
            _apply_content_draft_to_candidate(
                self._candidate(), url=URL + "/", drafts={}, drafts_error=None, drafts_file=None,
                research=SimpleNamespace(evidence=[]), required=True,
                write_artifact=lambda name, value: written.update({name: value}),
            )
        self.assertIn("BLOCKED_CONTENT_DRAFT_MISSING", str(ctx.exception))
        self.assertEqual(written["CONTENT_DRAFT.json"]["status"], "MISSING")

    def test_valid_draft_becomes_candidate_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            drafts = load_content_drafts(_artifact(Path(tmp), [{"heading": _good().heading, "html": GOOD_HTML, "sources": ["https://a.vn/x"]}]))
        candidate, status = _apply_content_draft_to_candidate(
            self._candidate(), url=URL, drafts=drafts, drafts_error=None, drafts_file="d.json",
            research=SimpleNamespace(evidence=[]), required=True, write_artifact=lambda *_: None,
        )
        self.assertEqual(status, "APPLIED")
        self.assertEqual(len(candidate.changes), 1)
        self.assertIn(GOOD_HTML, candidate.candidate_html)


class QueryCoverageTests(unittest.TestCase):
    """Rule 2026-12-14: every secondary Sheet1 query gets a section/answer."""

    SECONDARY_HTML = (
        "<h2>Cách dùng nước giặt quần áo trẻ em đúng liều</h2>"
        "<p>Dùng nước giặt quần áo trẻ em theo liều in trên nhãn và xả kỹ đến khi hết bọt.</p>"
    )

    def _v2(self, tmp: Path, queries, sections, **extra) -> dict:
        path = tmp / "drafts.json"
        path.write_text(json.dumps({
            "schema_version": 2, "provenance": "AGENT_WRITTEN", "source_workbook_sha256": "abc",
            "targets": {URL + "/": {"queries": queries, "sections": sections, **extra}},
        }, ensure_ascii=False), encoding="utf-8")
        return load_content_drafts(path)

    def test_v2_queries_and_metadata_are_parsed(self):
        with tempfile.TemporaryDirectory() as tmp:
            drafts = self._v2(Path(tmp), [
                {"query": "nước giặt em bé", "role": "primary"},
                {"query": "nước giặt quần áo trẻ em", "role": "secondary"},
            ], [{"heading": "Cách dùng nước giặt quần áo trẻ em đúng liều", "html": self.SECONDARY_HTML, "sources": ["https://a.vn/x"]}],
                seo_title="Nước giặt em bé: cách chọn và dùng an toàn")
        draft = drafts[URL]
        self.assertEqual(draft.primary_query, "nước giặt em bé")
        self.assertEqual(draft.queries, ["nước giặt em bé", "nước giặt quần áo trẻ em"])
        self.assertEqual(draft.seo_title, "Nước giặt em bé: cách chọn và dùng an toàn")
        self.assertEqual(query_coverage_issues(draft, ["nước giặt em bé", "nước giặt quần áo trẻ em"], "nước giặt em bé"), [])

    def test_missing_secondary_coverage_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            drafts = self._v2(Path(tmp), ["nước giặt em bé", "nước giặt quần áo trẻ em"],
                              [{"heading": _good().heading, "html": GOOD_HTML, "sources": ["https://a.vn/x"]}])
        issues = query_coverage_issues(drafts[URL], ["nước giặt em bé", "nước giặt quần áo trẻ em"], "nước giặt em bé")
        self.assertTrue(any("nước giặt quần áo trẻ em" in issue for issue in issues))
        with self.assertRaises(ContentDraftError):
            _apply_content_draft_to_candidate(
                BatchDraftGateTests._candidate(self), url=URL, drafts=drafts, drafts_error=None, drafts_file="d.json",
                research=SimpleNamespace(evidence=[]), required=True, write_artifact=lambda *_: None,
                sheet1_queries=["nước giặt em bé", "nước giặt quần áo trẻ em"], primary="nước giặt em bé",
            )

    def test_declared_queries_must_match_sheet1(self):
        with tempfile.TemporaryDirectory() as tmp:
            drafts = self._v2(Path(tmp), ["nước giặt em bé"],
                              [{"heading": _good().heading, "html": GOOD_HTML, "sources": ["https://a.vn/x"]}])
        issues = query_coverage_issues(drafts[URL], ["nước giặt em bé", "nước giặt quần áo trẻ em"], "nước giặt em bé")
        self.assertTrue(any("không khớp Sheet1" in issue for issue in issues))


if __name__ == "__main__":
    unittest.main()


class TextReplacementTests(unittest.TestCase):
    """DECISIONS 67: plain-text fix of one phrase already in the post."""

    ORIGINAL = "<article><ul><li>Hãng A: hữu cơ, không hóa chất và không gây kích ứng da.</li></ul></article>"

    def _load(self, replacements):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "drafts.json"
            path.write_text(json.dumps({
                "schema_version": 1, "provenance": "AGENT_WRITTEN", "source_workbook_sha256": "abc",
                "targets": {URL + "/": {"query": "nước giặt em bé", "sections": [
                    {"heading": _good().heading, "html": GOOD_HTML, "sources": _good().sources}],
                    "text_replacements": replacements}},
            }, ensure_ascii=False), encoding="utf-8")
            return load_content_drafts(path)[URL]

    def test_replacement_applied_once_with_sections(self):
        draft = self._load([{"find": "không hóa chất và", "replace": "không chứa hóa chất độc hại và", "reason": "forbidden term"}])
        self.assertEqual(draft.issues, [])
        html, added, _, _ = apply_draft(self.ORIGINAL, draft)
        self.assertIn("không chứa hóa chất độc hại và", html)
        self.assertNotIn("không hóa chất", html)
        self.assertEqual(len(added), 1)

    def test_rejects_html_short_and_missing_reason(self):
        for item in (
            {"find": "<li>Hãng A", "replace": "x y z w", "reason": "r"},
            {"find": "abc", "replace": "abcd", "reason": "r"},
            {"find": "không hóa chất và", "replace": "khác hẳn", "reason": ""},
        ):
            self.assertTrue(self._load([item]).issues, item)

    def test_find_must_occur_exactly_once(self):
        draft = self._load([{"find": "không có trong bài này", "replace": "thay thế", "reason": "r"}])
        with self.assertRaises(ContentDraftError):
            apply_draft(self.ORIGINAL, draft)
        twice = self.ORIGINAL.replace("</ul>", "<li>không hóa chất và</li></ul>")
        draft = self._load([{"find": "không hóa chất và", "replace": "không chứa hóa chất độc hại và", "reason": "r"}])
        with self.assertRaises(ContentDraftError):
            apply_draft(twice, draft)
