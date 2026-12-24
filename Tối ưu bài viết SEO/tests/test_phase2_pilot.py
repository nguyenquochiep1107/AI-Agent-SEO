import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from seo_agent.phase2_pilot import build_dau_mo_candidate, qa_candidate


class Phase2PilotTests(unittest.TestCase):
    def test_candidate_preserves_media_and_links_and_passes_qa(self):
        original = (
            '[caption id="attachment_19565" align="aligncenter" width="1000"]'
            '<img class="wp-image-19565" src="https://example.test/a.jpg" /> old[/caption]'
            '[caption id="attachment_19567" align="aligncenter" width="1000"]'
            '<img class="wp-image-19567" src="https://example.test/b.jpg" /> old[/caption]'
            '[caption id="attachment_19557" align="aligncenter" width="1000"]'
            '<img class="wp-image-19557" src="https://example.test/c.jpg" /> old[/caption]'
            '[caption id="attachment_19411" align="aligncenter" width="1000"]'
            '<img class="wp-image-19411" src="https://example.test/d.jpg" /> old[/caption]'
            '<a href="https://fuwa.com.vn/">home</a>'
            '<a href="https://fuwa.com.vn/cua-hang/">shop</a>'
        )
        candidate = build_dau_mo_candidate(original)
        report = qa_candidate(original, candidate)
        self.assertEqual(report["status"], "QA_PASS", report)
        self.assertNotIn("SEO_AGENT2_WRITE_TEST", candidate)
        self.assertEqual(candidate.count("wp-image-19565"), 1)


if __name__ == "__main__":
    unittest.main()

