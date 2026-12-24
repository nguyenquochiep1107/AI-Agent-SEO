import unittest

from core.models import CapabilityStatus, VisibilityStatus
from platforms.base_adapter import Operation, WriteContext, build_contract_registry


class AdapterContractTests(unittest.TestCase):
    def test_all_six_platforms_have_contracts(self):
        registry = build_contract_registry()
        self.assertEqual(set(registry), {"pinterest", "linkedin", "threads", "x", "tumblr", "band"})
        for adapter in registry.values():
            self.assertEqual(adapter.capabilities().capability(Operation.PUBLISH).status, CapabilityStatus.UNSUPPORTED)
            self.assertEqual(adapter.capabilities().capability(Operation.READBACK).status, CapabilityStatus.NEEDS_REVIEW)

    def test_publish_contract_never_sends_a_request(self):
        adapter = build_contract_registry()["pinterest"]
        receipt = adapter.publish(
            {"text": "fixture"},
            WriteContext("a1", "i1", 1, "hash", "approval", "scope", "idem", "corr"),
        )
        self.assertEqual(receipt.status, CapabilityStatus.UNSUPPORTED)
        self.assertEqual(receipt.remote_write_status, "NOT_SENT")

    def test_readback_is_explicitly_unknown(self):
        result = build_contract_registry()["band"].readback({"remote_id": "fake"})
        self.assertEqual(result.status, CapabilityStatus.NEEDS_REVIEW)
        self.assertEqual(result.visibility_status, VisibilityStatus.UNKNOWN)
