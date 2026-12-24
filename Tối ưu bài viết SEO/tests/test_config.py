import tempfile
import unittest
from pathlib import Path

from seo_agent.config import ConfigError, load_settings
from seo_agent.models import Provenance


class ConfigTests(unittest.TestCase):
    def test_example_yaml_is_validated_as_fixture(self):
        root = Path(__file__).resolve().parents[1]
        settings = load_settings(root / "config" / "settings.example.yaml")
        self.assertEqual(settings.provenance_mode, Provenance.FIXTURE)
        self.assertFalse(settings.cms.allow_live_write)
        self.assertEqual(settings.budget.max_cost_per_job_usd, 0)

    def test_live_auto_publish_config_keeps_technical_gates(self):
        root = Path(__file__).resolve().parents[1]
        settings = load_settings(root / "config" / "settings.live.yaml")
        self.assertTrue(settings.cms.auto_publish)
        self.assertTrue(settings.cms.allow_live_write)
        self.assertFalse(settings.cms.require_approval)
        self.assertTrue(settings.cms.require_backup)
        self.assertTrue({"content", "seo_title", "meta_description"}.issubset(settings.cms.allowed_fields))

    def test_missing_config_is_explicit_error(self):
        with self.assertRaises(ConfigError):
            load_settings("does-not-exist.yaml")

    def test_fixture_cli_flag_overrides_live_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "live.json"
            config.write_text('{"provenance_mode":"LIVE","dry_run":true,"serp":{"provider":"dataforseo"}}', encoding="utf-8")
            settings = load_settings(config)
            from seo_agent.workflow import WorkflowOrchestrator

            orchestrator = WorkflowOrchestrator(settings=settings, output_root=Path(tmp) / "runtime", fixture=True)
            self.assertTrue(orchestrator.fixture)
            self.assertEqual(orchestrator.settings.provenance_mode, Provenance.FIXTURE)

