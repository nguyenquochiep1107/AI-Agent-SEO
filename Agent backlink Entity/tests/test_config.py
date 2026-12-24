import json
from pathlib import Path
import unittest

from core.config import validate_config_dir
from core.models import ModelValidationError


ROOT = Path(__file__).resolve().parents[1]


class ConfigTests(unittest.TestCase):
    def test_default_config_is_deny_by_default_for_all_six(self):
        configs = validate_config_dir(ROOT / "config")
        self.assertEqual(len(configs["accounts.yaml"]["accounts"]), 6)
        self.assertTrue(all(not item["enabled"] for item in configs["accounts.yaml"]["accounts"]))
        self.assertEqual(configs["platforms.yaml"]["defaults"]["quota"], 0)

    def test_config_rejects_secret_like_keys(self):
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temp:
            path = Path(temp) / "bad.yaml"
            path.write_text(json.dumps({"access_token": "never"}), encoding="utf-8")
            with self.assertRaises(ModelValidationError):
                from core.config import load_config
                load_config(path)
