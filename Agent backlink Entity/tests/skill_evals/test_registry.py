from pathlib import Path
import unittest

from core.skill_registry import parse_skill_front_matter, validate_registry


ROOT = Path(__file__).resolve().parents[2]


class SkillRegistryEvalTests(unittest.TestCase):
    def test_registry_has_all_twenty_three_ids_and_no_cycles(self):
        report = validate_registry(ROOT / "Skills" / "skill_registry.yaml", ROOT)
        self.assertEqual(report["skill_count"], 23)
        self.assertEqual(sum(report["statuses"].values()), 23)

    def test_canonical_skill_bundles_have_required_front_matter_and_sections(self):
        slugs = (
            "social-backlink-entity",
            "brand-entity-knowledge",
            "platform-policy",
            "universal-audit",
            "campaign-planning",
            "target-url-verification",
            "content-angle-planning",
            "duplicate-detection",
            "pinterest-content",
            "linkedin-content",
            "threads-content",
            "x-content",
            "tumblr-content",
            "band-content",
            "media-production",
            "content-qa",
            "backlink-entity-qa",
            "api-capability-verification",
            "human-approval",
            "publish-readback",
            "error-reconciliation",
        )
        for slug in slugs:
            path = ROOT / ".agents" / "skills" / slug / "SKILL.md"
            metadata = parse_skill_front_matter(path)
            self.assertEqual(metadata["name"], slug)
            text = path.read_text(encoding="utf-8")
            self.assertIn("# Required inputs and prerequisite checks", text)
            self.assertIn("# Output schema and status codes", text)
            self.assertIn("# Acceptance criteria and evidence", text)

