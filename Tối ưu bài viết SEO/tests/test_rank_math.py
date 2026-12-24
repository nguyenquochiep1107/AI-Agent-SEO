import json
import tempfile
import unittest
from pathlib import Path

from seo_agent.agent2_brief import Agent2ArticleTarget
from seo_agent.rank_math import RankMathExportProvider, UnconfiguredRankMathProvider, resolve_target_focus_keyword


class RankMathTests(unittest.TestCase):
    def test_unconfigured_provider_never_guesses(self):
        target = Agent2ArticleTarget("https://fuwa.com.vn/bai-viet/")
        result = resolve_target_focus_keyword(target, UnconfiguredRankMathProvider())
        self.assertEqual(result.status, "NOT_CONFIGURED")
        self.assertIsNone(target.focus_keyword)

    def test_explicit_rank_math_export_resolves_focus_keyword(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rank-math.json"
            path.write_text(json.dumps({"https://fuwa.com.vn/bai-viet/": "keyword chính"}, ensure_ascii=False), encoding="utf-8")
            provider = RankMathExportProvider(path)
            target = Agent2ArticleTarget("https://fuwa.com.vn/bai-viet/")
            result = resolve_target_focus_keyword(target, provider)
            self.assertEqual(result.status, "VERIFIED")
            self.assertEqual(target.focus_keyword, "keyword chính")
            self.assertEqual(target.focus_keyword_status, "VERIFIED")

    def test_multiple_rank_math_focus_keywords_require_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rank-math.json"
            path.write_text(json.dumps({"https://fuwa.com.vn/bai-viet/": "keyword một, keyword hai"}, ensure_ascii=False), encoding="utf-8")
            provider = RankMathExportProvider(path)
            target = Agent2ArticleTarget("https://fuwa.com.vn/bai-viet/")
            result = resolve_target_focus_keyword(target, provider)
            self.assertEqual(result.status, "VERIFIED")
            self.assertEqual(target.focus_keyword_status, "VERIFIED_MULTIPLE_REVIEW")

