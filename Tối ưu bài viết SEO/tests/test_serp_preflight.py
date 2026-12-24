import json
import tempfile
import unittest
from pathlib import Path

from seo_agent.serp_preflight import run_serp_preflight


class SerpPreflightTests(unittest.TestCase):
    def test_disabled_paid_budget_blocks_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "settings.yaml"
            config.write_text(
                "\n".join([
                    "mode: LIVE_READONLY_REVIEW",
                    "dry_run: true",
                    "provenance_mode: LIVE",
                    "serp:",
                    "  provider: dataforseo",
                    "budget:",
                    "  allow_paid_calls: false",
                    "  max_cost_per_job_usd: 0",
                    "  max_cost_per_day_usd: 0",
                    "cms:",
                    "  provider: wordpress",
                    "  allow_live_write: false",
                    "  auto_publish: false",
                    "  allowed_sites: [https://fuwa.com.vn]",
                ]) + "\n",
                encoding="utf-8",
            )
            result = run_serp_preflight(config, serp_credentials_file=root / ".env.serp", out_dir=root / "out")
            self.assertEqual(result["status"], "SERP_PROVIDER_PREFLIGHT_BLOCKED")
            self.assertEqual(result["error_code"], "BLOCKED_PROVIDER_CONFIG")
            self.assertTrue(result["no_network"])
            saved = json.loads((root / "out" / "serp-preflight.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["error_code"], "BLOCKED_PROVIDER_CONFIG")


if __name__ == "__main__":
    unittest.main()
