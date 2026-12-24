import json
import tempfile
import unittest
from pathlib import Path

from seo_agent.models import ObservationStatus, Provenance
from seo_agent.providers import (
    CodexWebAiOverviewProvider,
    CodexWebResearchBundle,
    CodexWebSerpProvider,
    LiveProviderUnavailable,
)


class CodexWebProviderTests(unittest.TestCase):
    def make_artifact(self, root: Path) -> Path:
        path = root / "web-research.json"
        path.write_text(json.dumps({
            "schema_version": 1,
            "provenance": "CODEX_WEB",
            "source_workbook_sha256": "sheet1-hash",
            "captured_at": "2026-12-09T10:00:00+07:00",
            "targets": {
                "https://fuwa.com.vn/example/": {
                    "queries": {
                        "query chính": {
                            "captured_at": "2026-12-09T10:00:00+07:00",
                            "organic_results": [
                                {
                                    "position": 1,
                                    "url": "https://example.com/source/",
                                    "title": "Nguồn đã quan sát",
                                    "snippet": "Đoạn mô tả đã quan sát.",
                                }
                            ],
                            "ai_overview": {
                                "status": "AVAILABLE",
                                "answer_blocks": ["Tín hiệu AIO đã quan sát."],
                                "citations": [{"url": "https://example.com/source/", "title": "Nguồn AIO"}],
                                "topics": ["chủ đề"],
                                "own_url_cited": False,
                            },
                        }
                    }
                }
            }
        }, ensure_ascii=False), encoding="utf-8")
        return path

    def test_web_artifact_provides_serp_and_aio_with_web_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact = self.make_artifact(Path(tmp))
            bundle = CodexWebResearchBundle(artifact, expected_source_sha256="sheet1-hash")
            serp = CodexWebSerpProvider(artifact).search(
                "query chính", locale="vi-VN", country="VN", device="mobile", own_url="https://fuwa.com.vn/example/"
            )
            aio = CodexWebAiOverviewProvider(artifact).retrieve(serp, own_url="https://fuwa.com.vn/example/")
            self.assertEqual(len(bundle.targets), 1)
            self.assertEqual(serp.provenance, Provenance.CODEX_WEB)
            self.assertEqual(aio.provenance, Provenance.CODEX_WEB)
            self.assertEqual(aio.status, ObservationStatus.AVAILABLE)

    def test_web_artifact_scope_and_hash_are_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact = self.make_artifact(Path(tmp))
            with self.assertRaises(LiveProviderUnavailable):
                CodexWebResearchBundle(artifact, expected_source_sha256="different-hash")
            with self.assertRaises(LiveProviderUnavailable):
                CodexWebSerpProvider(artifact).search(
                    "query chính", locale="vi-VN", country="VN", device="mobile", own_url="https://fuwa.com.vn/other/"
                )


if __name__ == "__main__":
    unittest.main()
