"""Offline tests for the owner-approved publisher (no network)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import publish_approved as pa  # noqa: E402

URL = "https://fuwa.com.vn/nuoc-giat-do-lot-500ml/"


def pkg(**over):
    base = {"code": "ENT-T", "target_url": URL, "posts": {
        "threads": {"text": "Mẹo giặt đồ lót " + URL, "link_url": URL},
        "linkedin": {"text": "Bài (thử) #FUWA3E " + URL},
        "tumblr": {"blog": "b", "anchor": "nước giặt đồ lót", "blocks": [{"text": "Tiêu đề"}, {"text": "Dùng nước giặt đồ lót dịu nhẹ.", "link_here": True}]},
    }}
    base.update(over)
    return base


class PublishApprovedTests(unittest.TestCase):
    def test_env_falls_back_to_process_env(self) -> None:
        with mock.patch.object(pa.sys, "platform", "linux"), mock.patch.dict(pa.os.environ, {"SB_X_TOKEN": "v"}):
            self.assertEqual(pa.env("SB_X_TOKEN"), "v")
            self.assertEqual(pa.env("SB_MISSING"), "")

    def test_receipt_name_includes_round(self) -> None:
        self.assertEqual(pa.receipt_path(pkg(), "tumblr").name, "ENT-T_tumblr.json")
        self.assertEqual(pa.receipt_path(pkg(lan="2026-12-15"), "tumblr").name, "ENT-T_2026-12-15_tumblr.json")
        self.assertEqual(pa.receipt_path(pkg(lan="../x"), "tumblr").name, "ENT-T_x_tumblr.json")

    def test_valid_package_passes(self) -> None:
        self.assertEqual(pa.check_package(pkg()), [])

    def test_rejects_foreign_target_and_extra_links(self) -> None:
        self.assertTrue(pa.check_package(pkg(target_url="https://example.com/x")))
        p = pkg(); p["posts"]["threads"]["text"] += " https://other.example/"
        self.assertTrue(any("link khác" in e for e in pa.check_package(p)))

    def test_rejects_over_limit(self) -> None:
        p = pkg(); p["posts"]["threads"]["text"] = "a" * 501
        self.assertTrue(any("threads" in e for e in pa.check_package(p)))

    def test_tumblr_link_offsets_cover_anchor(self) -> None:
        blocks = pa.tumblr_blocks(pkg()["posts"]["tumblr"], URL)
        b = blocks[1]; f = b["formatting"][0]
        self.assertEqual(b["text"][f["start"]:f["end"]], "nước giặt đồ lót")
        self.assertEqual(f["url"], URL)

    def test_linkedin_escapes_little_text(self) -> None:
        self.assertEqual(pa.linkedin_escape("a (b) #c"), "a \\(b\\) \\#c")

    def test_preview_does_not_call_network(self) -> None:
        path = ROOT / "outputs" / "approved_posts" / "_test_pkg.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(pkg(), ensure_ascii=False), encoding="utf-8")
        try:
            with mock.patch.object(pa, "http", side_effect=AssertionError("network")):
                self.assertEqual(pa.main([str(path)]), 0)
                self.assertEqual(pa.main([str(path), "--confirm", "WRONG"]), 0)
        finally:
            path.unlink()


if __name__ == "__main__":
    unittest.main()
