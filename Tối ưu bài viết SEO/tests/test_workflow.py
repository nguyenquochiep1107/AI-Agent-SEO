import json
import hashlib
import tempfile
import unittest
from pathlib import Path

from seo_agent.config import load_settings
from seo_agent.excel import create_sample_workbook
from seo_agent.models import JobState
from seo_agent.workflow import WorkflowOrchestrator


class WorkflowTests(unittest.TestCase):
    def test_fixture_research_e2e_no_cms_write(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            workbook = work / "sample.xlsx"
            create_sample_workbook(root / "examples" / "input.example.csv", workbook)
            before_hash = hashlib.sha256(workbook.read_bytes()).hexdigest()
            out = work / "runtime"
            summary = WorkflowOrchestrator(settings=load_settings(), output_root=out, fixture=True).run_research(workbook)
            after_hash = hashlib.sha256(workbook.read_bytes()).hexdigest()
            self.assertEqual(before_hash, after_hash)
            self.assertTrue(summary["network_used"] is False)
            self.assertEqual(summary["cms_writes"], 0)
            self.assertEqual(summary["valid_rows"], 3)
            self.assertTrue(all(item["status"] == JobState.DRY_RUN_COMPLETE.value for item in summary["results"]))
            self.assertTrue((out / "results.xlsx").exists())
            job_dirs = list((out / "jobs").glob("job_*"))
            self.assertEqual(len(job_dirs), 3)
            report = (job_dirs[0] / "report.md").read_text(encoding="utf-8")
            self.assertIn("FIXTURE / DRY-RUN", report)
            self.assertIn("Không phải dữ liệu Google/website thật", report)
            research = json.loads((job_dirs[0] / "research.json").read_text(encoding="utf-8"))
            self.assertEqual(research["provenance"], "FIXTURE")
            self.assertTrue(research["evidence"])
            self.assertTrue(research["gap_cells"])

    def test_non_fixture_mode_fails_closed(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            workbook = work / "sample.xlsx"
            create_sample_workbook(root / "examples" / "input.example.csv", workbook)
            config = work / "live.json"
            config.write_text(json.dumps({"provenance_mode": "LIVE", "dry_run": True, "serp": {"provider": "dataforseo"}}), encoding="utf-8")
            summary = WorkflowOrchestrator(settings=load_settings(config), output_root=work / "runtime", fixture=False).run_research(workbook)
            self.assertTrue(all(item["status"] == JobState.FAILED.value for item in summary["results"]))

