"""Contract checks for the distributable private Rank Math bridge plugin."""

from __future__ import annotations

import unittest
import zipfile
from pathlib import Path


PROJECT = Path(__file__).resolve().parent
SOURCE = PROJECT / "experimental" / "fuwa3e_agent1_rank_math_rest_bridge.php"
PACKAGE = PROJECT / "experimental" / "fuwa3e_agent1_rank_math_rest_bridge.zip"


class RankMathBridgePackageTests(unittest.TestCase):
    def test_zip_has_one_valid_plugin_php_file_matching_source(self) -> None:
        self.assertTrue(zipfile.is_zipfile(PACKAGE))
        with zipfile.ZipFile(PACKAGE) as archive:
            files = [item for item in archive.namelist() if not item.endswith("/")]
            self.assertEqual(["fuwa3e_agent1_rank_math_rest_bridge.php"], files)
            self.assertEqual(SOURCE.read_bytes(), archive.read(files[0]))

    def test_bridge_contract_is_authenticated_draft_only_and_code_bound(self) -> None:
        source = SOURCE.read_text(encoding="utf-8")
        required_contract = (
            "fuwa3e-agent1/v1",
            "/seo-meta/(?P<id>\\d+)",
            "current_user_can( 'edit_post', $post_id )",
            "'draft' === $post->post_status",
            "FUWA3E_AGENT1_POST_CODE_META_KEY",
            "post_code_binding_mismatch",
            "rank_math_focus_keyword",
            "array_keys( $updates ) !== array( FUWA3E_AGENT1_RANK_MATH_FOCUS_KEY )",
            "'post_code'     => fuwa3e_agent1_valid_post_code( $bound_code ) ? $bound_code : null",
        )
        for expected in required_contract:
            with self.subTest(expected=expected):
                self.assertIn(expected, source)
        self.assertNotIn("POST-001", source)
        self.assertNotIn("21115", source)
        self.assertNotIn("21117", source)


if __name__ == "__main__":
    unittest.main()
