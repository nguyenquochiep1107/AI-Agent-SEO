import json
import tempfile
import unittest
from pathlib import Path

from seo_agent.config import load_settings
from seo_agent.excel import create_sample_workbook
from seo_agent.workflow import WorkflowOrchestrator


class Phase2Tests(unittest.TestCase):
    def test_optimize_fixture_produces_plan_candidate_diff_audit_without_write(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            workbook = work / "sample.xlsx"
            create_sample_workbook(root / "examples" / "input.example.csv", workbook)
            output = work / "runtime"
            summary = WorkflowOrchestrator(settings=load_settings(), output_root=output, fixture=True).run_optimize(workbook)
            self.assertEqual(summary["phase"], "2")
            self.assertEqual(summary["valid_rows"], 3)
            self.assertFalse(summary["network_used"])
            self.assertEqual(summary["cms_writes"], 0)
            self.assertTrue(all(item["status"] == "DRY_RUN_COMPLETE" for item in summary["results"]))
            job_dirs = list((output / "jobs").glob("job_*"))
            self.assertEqual(len(job_dirs), 3)
            for job in job_dirs:
                for filename in ("plan.json", "candidate.json", "diff.txt", "diff.html", "audit.json", "report.md"):
                    self.assertTrue((job / filename).exists(), filename)
                candidate = json.loads((job / "candidate.json").read_text(encoding="utf-8"))
                audit = json.loads((job / "audit.json").read_text(encoding="utf-8"))
                self.assertEqual(candidate["provenance"], "FIXTURE")
                self.assertFalse(candidate["publishable"])
                self.assertEqual(audit["verdict"], "PASS")
                self.assertFalse(audit["publish_ready"])
                self.assertIn("FIXTURE_NOT_PUBLISHABLE", audit["hard_gates"])
                self.assertTrue(any(check["name"] == "Protected CTA/media/shortcode giữ nguyên" and check["passed"] for check in audit["checks"]))

