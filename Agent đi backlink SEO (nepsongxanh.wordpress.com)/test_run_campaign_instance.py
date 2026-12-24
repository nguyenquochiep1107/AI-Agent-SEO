import unittest
from pathlib import Path
from unittest.mock import patch

from run_campaign_instance import main


class CampaignRunnerTests(unittest.TestCase):
    def test_runner_rejects_wrong_instance_confirmation(self):
        package = Path(__file__).parent / "outputs" / "agent-2" / "monthly" / "202611" / "packages" / "POST-001" / "20261114T1130" / "article_package.json"
        with patch("run_campaign_instance.ArticlePackage.from_dict") as load:
            load.return_value.instance_id = "2026-11-wp-200:POST-001:001"
            self.assertEqual(main(["--package", str(package), "--mode", "schedule", "--confirm-instance", "wrong"]), 1)


if __name__ == "__main__":
    unittest.main()
