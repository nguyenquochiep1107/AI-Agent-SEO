import tempfile
import unittest
from pathlib import Path

from seo_agent.budget import BudgetExceeded, BudgetLedger
from seo_agent.models import JobState
from seo_agent.storage import JobStore, TransitionError


class StorageBudgetTests(unittest.TestCase):
    def test_budget_blocks_before_paid_call(self):
        ledger = BudgetLedger(max_cost_usd=0, max_requests=1)
        ledger.reserve(requests=1)
        with self.assertRaises(BudgetExceeded):
            ledger.reserve(requests=1)
        with self.assertRaises(BudgetExceeded):
            BudgetLedger(max_cost_usd=0, max_requests=2).reserve(estimated_cost_usd=0.01)

    def test_state_transition_guard_and_expected_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = JobStore(Path(tmp) / "state.sqlite3")
            store.create_job(job_id="job_1", job_key="key_1", input_data={"url": "https://example.com"}, config_hash="hash")
            store.transition("job_1", JobState.QUEUED.value, JobState.VALIDATED.value)
            with self.assertRaises(TransitionError):
                store.transition("job_1", JobState.QUEUED.value, JobState.GAP_READY.value)
            store.transition("job_1", JobState.VALIDATED.value, JobState.SNAPSHOTTED.value)

