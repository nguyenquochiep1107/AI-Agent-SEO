from datetime import date
from pathlib import Path
import tempfile
import unittest

from core.angle_planner import AnglePlan
from core.brand_knowledge import BrandKnowledgeError, build_brand_snapshot
from core.content_engine import ContentContractError, ContentRenderer, ContentRequest
from core.content_qa import ContentQA
from core.duplicate_checker import DuplicateResult
from core.media_production import MediaRequest, MediaValidator


ROOT = Path(__file__).resolve().parents[1]


def snapshot():
    return build_brand_snapshot({
        "entity_id": "entity_fuwa3e",
        "brand": "Fuwa3e",
        "official_url": "https://fuwa.com.vn",
        "language": "vi",
        "description": "Kiến thức vệ sinh và sống xanh.",
        "claims": [],
        "disclosure": "Nội dung do Fuwa3e cung cấp.",
    })


def angle(platform):
    return AnglePlan("angle_fixture", "target1", platform, "hộ gia đình", "vệ sinh", "checklist", None, True, "Hướng dẫn hữu ích không phụ thuộc liên kết.")


class Phase3ContentTests(unittest.TestCase):
    def test_brand_snapshot_blocks_unsupported_claim(self):
        with self.assertRaises(BrandKnowledgeError):
            build_brand_snapshot({
                "entity_id": "e", "brand": "Fuwa3e", "official_url": "https://fuwa.com.vn",
                "claims": [{"claim_id": "c1", "text": "certified", "evidence_ids": []}],
            })

    def test_all_six_platform_renderers_have_distinct_structured_shapes(self):
        renderer = ContentRenderer()
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "pin.png"
            image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"fixture")
            media = (MediaRequest(str(image), "Checklist vệ sinh nhà bếp", True, "owner fixture"),)
            packages = {}
            for platform in ("pinterest", "linkedin", "threads", "x", "tumblr", "band"):
                package = renderer.render(ContentRequest(
                    instance_id=f"i_{platform}", revision=1, platform=platform,
                    brand_snapshot=snapshot(), angle=angle(platform),
                    text="Hướng dẫn thực tế giúp gia đình duy trì không gian sạch hơn mỗi ngày.",
                    title="Checklist vệ sinh nhà bếp" if platform == "pinterest" else "",
                    alt_text="Checklist vệ sinh nhà bếp" if platform == "pinterest" else "",
                    media=media if platform == "pinterest" else (),
                    band_rules_approved=platform == "band",
                ))
                packages[platform] = package
                self.assertEqual(package.link_count, 0)
                self.assertTrue(package.skill_id)
                self.assertTrue(package.input_hash)
            self.assertNotEqual(packages["tumblr"].structured_payload, packages["x"].structured_payload)

    def test_optional_link_is_one_and_duplicate_structured_link_is_two(self):
        renderer = ContentRenderer()
        base = dict(
            instance_id="i1", revision=1, platform="x", brand_snapshot=snapshot(), angle=angle("x"),
            text="Hướng dẫn thực tế giúp gia đình duy trì không gian sạch hơn mỗi ngày.",
            target_url="https://fuwa.com.vn/guide", link_mode="OPTIONAL",
        )
        one = renderer.render(ContentRequest(**base))
        self.assertEqual(one.link_count, 1)
        self.assertIn("Hướng dẫn thực tế", one.markdown_preview())
        two = renderer.render(ContentRequest(**{**base, "text": base["text"] + " Xem https://fuwa.com.vn/guide để biết thêm."}))
        self.assertEqual(two.link_count, 2)

    def test_band_without_approved_rules_is_blocked(self):
        with self.assertRaises(ContentContractError):
            ContentRenderer().render(ContentRequest(
                "i_band", 1, "band", snapshot(), angle("band"),
                "Hướng dẫn hữu ích cho cộng đồng sống xanh mỗi ngày.",
            ))

    def test_pinterest_qa_passes_with_authorized_media_and_policy(self):
        renderer = ContentRenderer()
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "pin.png"
            image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"fixture")
            package = renderer.render(ContentRequest(
                "i_pin", 1, "pinterest", snapshot(), angle("pinterest"),
                "Hướng dẫn thực tế giúp gia đình duy trì không gian sạch hơn mỗi ngày.",
                title="Checklist vệ sinh nhà bếp", alt_text="Checklist vệ sinh nhà bếp",
                media=(MediaRequest(str(image), "Checklist vệ sinh nhà bếp", True, "owner fixture"),),
            ))
            report = ContentQA().evaluate(package, {"verdict": "PASS", "policy_hash": "p1"}, DuplicateResult("DISTINCT", package.content_hash))
            self.assertEqual(report.status, "PASS")
            self.assertFalse(report.hard_failures)

    def test_qa_blocks_two_links_and_unlicensed_media(self):
        renderer = ContentRenderer()
        package = renderer.render(ContentRequest(
            "i_x", 1, "x", snapshot(), angle("x"),
            "Hướng dẫn thực tế giúp gia đình duy trì không gian sạch hơn mỗi ngày. https://fuwa.com.vn/guide",
            target_url="https://fuwa.com.vn/guide", link_mode="OPTIONAL",
            media=(MediaRequest("missing.png", "alt", False),),
        ))
        report = ContentQA().evaluate(package, {"verdict": "PASS"}, DuplicateResult("DISTINCT", package.content_hash))
        self.assertEqual(report.status, "FAIL")
        self.assertIn("TARGET_LINK_COUNT_OVER_ONE", report.hard_failures)
        self.assertIn("MEDIA_MISSING", report.hard_failures)

    def test_policy_unknown_is_review_not_pass(self):
        package = ContentRenderer().render(ContentRequest(
            "i_x", 1, "x", snapshot(), angle("x"),
            "Hướng dẫn thực tế giúp gia đình duy trì không gian sạch hơn mỗi ngày.",
        ))
        report = ContentQA().evaluate(package, None, DuplicateResult("DISTINCT", package.content_hash))
        self.assertEqual(report.status, "NEEDS_REVIEW")
        self.assertIn("POLICY_NOT_PASS", report.review_items)

