"""DECISIONS 68: optimized posts must match the Agent 1 article framework."""

import json
import tempfile
import unittest
from pathlib import Path

from seo_agent.agent1_framework import body_word_count, check_agent1_framework, count_sentences
from seo_agent.audit import audit_candidate
from seo_agent.batch import _append_internal_links
from seo_agent.content_drafts import ContentDraftError, apply_draft, load_content_drafts, replace_conclusion, validate_conclusion

URL = "https://fuwa.com.vn/nuoc-giat-em-be"
KW = "nước giặt em bé"
CAPTION = '[caption id="attachment_1" align="aligncenter" width="800"]<img src="https://fuwa.com.vn/a.jpg" alt="a" width="800" height="800" /> Ảnh FUWA3E[/caption]'


def _para(seed: str, words: int = 40) -> str:
    # Two sentences, ~words words, unique by seed.
    half = max(3, words // 2)
    first = " ".join([f"{seed}a{i}" for i in range(half - 1)])
    second = " ".join([f"{seed}b{i}" for i in range(words - half - 1)])
    return f"<p>Câu {first}. Câu {second}.</p>"


CONCLUSION = "<h2>Kết luận</h2><p>" + " ".join(["tóm"] * 30) + ". Bài viết đã " + " ".join(["ý"] * 50) + ".</p>"


def article(*, conclusion=CONCLUSION, toc=True, bold=True, lead=True, words_per_h3=8, extra_tail="") -> str:
    ids = [f"h2-{i}" for i in range(4)]
    parts = [f"<p>Sapo giới thiệu <strong>{KW}</strong> " + " ".join(["mở"] * 30) + ".</p>" if bold else
             f"<p>Sapo giới thiệu {KW} " + " ".join(["mở"] * 30) + ".</p>"]
    if toc:
        parts.append("<p><strong>Mục lục</strong></p><ul>" + "".join(f'<li><a href="#{i}">Mục {i}</a></li>' for i in ids) + "</ul>")
    for index, anchor in enumerate(ids):
        title = f"Cách chọn {KW} an toàn" if index == 0 else f"Phần {index}"
        parts.append(f'<h2 id="{anchor}">{title}</h2>')
        if index == 0:
            parts.append(CAPTION)
        if lead:
            parts.append(_para(f"l{index}", 40))
        for sub in range(2):
            parts.append(f"<h3>Ý {index}.{sub}</h3>")
            parts.extend(_para(f"s{index}{sub}{n}", 60) for n in range(words_per_h3))
    parts.append(conclusion)
    parts.append(extra_tail)
    return "\n".join(parts)


def codes(html: str) -> set[str]:
    return {issue.code for issue in check_agent1_framework(html, primary_keyword=KW) if issue.severity == "BLOCK"}


class FrameworkCheckTests(unittest.TestCase):
    def test_full_article_passes(self):
        html = article()
        self.assertGreaterEqual(body_word_count(html), 3000)
        self.assertEqual(codes(html), set())

    def test_missing_conclusion_toc_lead_bold_and_short(self):
        self.assertIn("CONCLUSION_MISSING", codes(article(conclusion="")))
        self.assertIn("TOC_MISSING", codes(article(toc=False)))
        self.assertIn("H2_LEAD_MISSING", codes(article(lead=False)))
        self.assertIn("FOCUS_KEYWORD_NOT_BOLD", codes(article(bold=False)))
        self.assertIn("WORD_COUNT_BELOW_MIN", codes(article(words_per_h3=2)))

    def test_conclusion_must_be_last_and_one_short_paragraph(self):
        self.assertIn("CONCLUSION_NOT_FINAL_SECTION", codes(article(extra_tail="<h2>Bài viết liên quan</h2><ul><li>x</li></ul>")))
        self.assertIn("CONCLUSION_NOT_FINAL_SECTION", codes(article(extra_tail='<p><a href="https://fuwa.com.vn/x">x</a></p>')))
        self.assertIn("CONCLUSION_FORMAT", codes(article(conclusion="<h2>Kết luận</h2><p>Ngắn quá.</p>")))
        self.assertIn("CONCLUSION_FORMAT", codes(article(conclusion=CONCLUSION.replace("</p>", " Liên hệ ngay hotline.</p>"))))

    def test_long_paragraph_and_brand_and_h1(self):
        long_html = article().replace("</h3>", "</h3><p>" + ". ".join(["Câu một hai ba"] * 5) + ".</p>", 1)
        self.assertIn("PARAGRAPH_TOO_LONG", codes(long_html))
        self.assertIn("BRAND_CAPITALIZATION_MUST_BE_FUWA3E", codes(article().replace("Sapo giới thiệu", "Fuwa3e giới thiệu")))
        self.assertIn("NO_H1_IN_CONTENT", codes("<h1>x</h1>" + article()))

    def test_external_links_block_but_own_site_and_anchors_pass(self):
        ext = article().replace("</h3>", '</h3><p>Theo <a href="https://www.dienmayxanh.com/x">nguồn</a> ít bọt.</p>', 1)
        self.assertIn("EXTERNAL_LINK_NOT_ALLOWED", codes(ext))
        self.assertIn("EXTERNAL_LINK_NOT_ALLOWED", codes(article().replace("</h3>", '</h3><p><a href="//vi.wikipedia.org/x">w</a></p>', 1)))
        own = article().replace("</h3>", '</h3><p><a href="https://fuwa.com.vn/a/">a</a> <a href="/b/">b</a> <a href="mailto:x@fuwa.com.vn">m</a></p>', 1)
        self.assertNotIn("EXTERNAL_LINK_NOT_ALLOWED", codes(own))
        media = article().replace(CAPTION, CAPTION.replace("<img", '<a href="https://other.vn/a.jpg"><img').replace(" Ảnh", "</a> Ảnh"))
        issues = check_agent1_framework(media, primary_keyword=KW)
        self.assertNotIn("EXTERNAL_LINK_NOT_ALLOWED", {i.code for i in issues if i.severity == "BLOCK"})
        self.assertIn("EXTERNAL_LINK_IN_PROTECTED_MEDIA", {i.code for i in issues})

    def test_sentence_count(self):
        self.assertEqual(count_sentences("Một câu. Hai câu! Ba câu?"), 3)
        self.assertEqual(count_sentences("Giá 1.5 lít dùng được."), 1)


class DraftModesTests(unittest.TestCase):
    def _load(self, target: dict):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "d.json"
            path.write_text(json.dumps({"schema_version": 2, "provenance": "AGENT_WRITTEN", "source_workbook_sha256": "h",
                                        "targets": {URL: target}}, ensure_ascii=False), encoding="utf-8")
            return load_content_drafts(path)[URL]

    def test_conclusion_validation(self):
        self.assertEqual(validate_conclusion(CONCLUSION), [])
        self.assertTrue(validate_conclusion("<h2>Tổng kết</h2><p>x</p>"))
        self.assertTrue(validate_conclusion(CONCLUSION.replace("</p>", "</p><p>Thêm.</p>")))

    def test_replace_conclusion_moves_media_and_lands_last(self):
        old = "<p>Sapo</p><h2>A</h2><p>a</p><h2>Tổng kết</h2><p>cũ</p>" + CAPTION + "<h2>Câu hỏi thường gặp</h2><p>faq</p>"
        html = replace_conclusion(old, CONCLUSION)
        self.assertNotIn("cũ", html)
        self.assertIn(CAPTION, html)
        self.assertTrue(html.rstrip().endswith(CONCLUSION))
        self.assertLess(html.index("Câu hỏi thường gặp"), html.index("Kết luận"))

    def test_full_rewrite_must_keep_protected_media(self):
        original = "<p>cũ</p>" + CAPTION
        good = self._load({"mode": "FULL_REWRITE", "article_html": article(), "sources": ["https://www.vinmec.com/x"]})
        self.assertEqual(good.issues, [])
        html, *_ = apply_draft(original, good)
        self.assertIn(CAPTION, html)
        bad = self._load({"mode": "FULL_REWRITE", "article_html": article().replace(CAPTION, ""), "sources": ["https://www.vinmec.com/x"]})
        with self.assertRaises(ContentDraftError):
            apply_draft(original, bad)

    def test_draft_rejects_external_links(self):
        html = article().replace("</h3>", '</h3><p>Theo <a href="https://shopee.vn/blog/x">blog</a> ít bọt.</p>', 1)
        draft = self._load({"mode": "FULL_REWRITE", "article_html": html, "sources": ["https://www.vinmec.com/x"]})
        self.assertTrue(any("DECISIONS 70" in issue for issue in draft.issues))

    def test_full_rewrite_rejects_mixed_fields_and_missing_sources(self):
        draft = self._load({"mode": "FULL_REWRITE", "article_html": article(), "conclusion_html": CONCLUSION})
        self.assertTrue(any("FULL_REWRITE" in issue for issue in draft.issues))


class InternalLinksPlacementTests(unittest.TestCase):
    def test_links_move_before_conclusion_as_xem_them(self):
        old = article() + '\n<section data-seo-agent-section="internal-links"><h2>Bài viết liên quan</h2><ul><li><a href="https://fuwa.com.vn/a/">A</a></li></ul></section>'
        html = _append_internal_links(old, links=[{"url": "https://fuwa.com.vn/b/", "anchor": "B"}, {"url": "https://fuwa.com.vn/a/", "anchor": "A"}])
        self.assertNotIn("Bài viết liên quan", html)
        self.assertEqual(html.count("Xem thêm:"), 2)
        self.assertLess(html.index("Xem thêm:"), html.index("<h2>Kết luận"))
        self.assertEqual(codes(html), set())


class AuditFrameworkGateTests(unittest.TestCase):
    def test_audit_blocks_when_framework_fails(self):
        from dataclasses import replace
        from types import SimpleNamespace

        from seo_agent.content import build_candidate
        from tests.test_resume_and_dedupe import _plan, _snapshot

        snapshot = _snapshot("<p>cũ</p>")
        plan = _plan()
        report = SimpleNamespace(job_id="j", evidence=[], original=snapshot, intent=["x"], ai_overview=[])
        candidate = build_candidate(snapshot, plan, allow_template=False)
        bad = replace(candidate, candidate_html="<p>cũ</p><h2>A</h2><p>a</p>")
        self.assertIn("agent1-framework", audit_candidate(report, plan, bad, check_framework=True, focus_keyword=KW).hard_gates)
        good = replace(candidate, candidate_html=article())
        self.assertNotIn("agent1-framework", audit_candidate(report, plan, good, check_framework=True, focus_keyword=KW).hard_gates)
        self.assertNotIn("agent1-framework", audit_candidate(report, plan, bad, focus_keyword=KW).hard_gates)

    def test_brand_casing_ignores_protected_caption_but_not_prose(self):
        from dataclasses import replace
        from types import SimpleNamespace

        from seo_agent.content import build_candidate
        from seo_agent.models import CandidateChange
        from tests.test_resume_and_dedupe import _plan, _snapshot

        snapshot = _snapshot("<p>cũ</p>")
        plan = _plan()
        report = SimpleNamespace(job_id="j", evidence=[], original=snapshot, intent=["x"], ai_overview=[])
        candidate = build_candidate(snapshot, plan, allow_template=False)
        old_caption = CAPTION.replace("FUWA3E", "Fuwa3e")

        def with_change(html: str):
            change = CandidateChange(change_id="c", action_id="r", section_id="article:full-rewrite", action="UPDATE", evidence_ids=[],
                                     original_excerpt="", proposed_html=html, claim_status="AGENT_WRITTEN_SOURCED")
            return replace(candidate, candidate_html=html, changes=[change])

        self.assertNotIn("brand-casing", audit_candidate(report, plan, with_change(f"<p>FUWA3E</p>{old_caption}")).hard_gates)
        self.assertIn("brand-casing", audit_candidate(report, plan, with_change("<p>Fuwa3e</p>")).hard_gates)


if __name__ == "__main__":
    unittest.main()
