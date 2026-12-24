import tempfile
import unittest
from pathlib import Path

from seo_agent.knowledge import DEFAULT_KNOWLEDGE_DIR, KnowledgeError, load_rule_pack


class KnowledgeTests(unittest.TestCase):
    def test_approved_agent2_rule_pack_loads_with_owner_scope(self):
        root = Path(__file__).resolve().parents[1]
        pack = load_rule_pack(root / DEFAULT_KNOWLEDGE_DIR)
        self.assertEqual(pack.status, "APPROVED")
        self.assertIn("url", {item.casefold() for item in pack.protected_fields})
        self.assertFalse(pack.warnings)
        self.assertFalse(pack.allow_fixture_candidate)

    def test_missing_rule_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for filename in ("seo_policy.yaml", "brand_profile.yaml", "claim_policy.yaml"):
                (root / filename).write_text("status: TEMPLATE\n", encoding="utf-8")
            with self.assertRaises(KnowledgeError):
                load_rule_pack(root)

