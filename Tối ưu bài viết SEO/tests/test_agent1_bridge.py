import json
import tempfile
import unittest
from pathlib import Path

from seo_agent.agent1_bridge import Agent1ImportError, write_agent1_rule_pack
from seo_agent.knowledge import load_rule_pack


class Agent1BridgeTests(unittest.TestCase):
    def _source(self, root: Path) -> Path:
        agent1 = root / "Agent 1"
        agent1.mkdir()
        (agent1 / "AGENT.md").write_text("agent identity", encoding="utf-8")
        (agent1 / "README.md").write_text("FUWA3E", encoding="utf-8")
        (agent1 / "QUY_TRINH_VA_QUY_TAC.md").write_text("rules", encoding="utf-8")
        (agent1 / ".env").write_text("SECRET=must-not-be-read", encoding="utf-8")
        return agent1

    def test_import_creates_draft_pack_and_manifest_without_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            agent1 = self._source(root)
            out = root / "knowledge"
            result = write_agent1_rule_pack(agent1, out)
            self.assertEqual(result["status"], "DRAFT")
            pack = load_rule_pack(out)
            self.assertEqual(pack.brand_name, "FUWA3E")
            self.assertEqual(pack.status, "DRAFT")
            manifest = json.loads((out / "agent1_source_manifest.json").read_text(encoding="utf-8"))
            paths = [item["path"] for item in manifest["sources"]]
            self.assertFalse(any(path.endswith(".env") for path in paths))
            self.assertEqual(manifest["agent_role"], "OPTIMIZE_EXISTING_ARTICLES")
            self.assertEqual(manifest["url_scope"], "https://fuwa.com.vn/")
            self.assertIn("Agent 1 Content Plan", manifest["excluded_from_import"])
            self.assertIn("https://fuwa.com.vn", (out / "seo_policy.yaml").read_text(encoding="utf-8"))

    def test_import_fails_closed_when_required_source_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            agent1 = root / "Agent 1"
            agent1.mkdir()
            (agent1 / "AGENT.md").write_text("agent", encoding="utf-8")
            with self.assertRaises(Agent1ImportError):
                write_agent1_rule_pack(agent1, root / "knowledge")

