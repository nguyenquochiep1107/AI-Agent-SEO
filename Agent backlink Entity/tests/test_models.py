import unittest

from core.models import (
    ALLOWED_PLATFORMS,
    Account,
    ContentRevision,
    ModelValidationError,
    canonical_hash,
)


class ModelTests(unittest.TestCase):
    def test_allowlist_has_exactly_six_platforms(self):
        self.assertEqual(
            ALLOWED_PLATFORMS,
            ("pinterest", "linkedin", "threads", "x", "tumblr", "band"),
        )

    def test_enabled_account_requires_verified_permission(self):
        with self.assertRaises(ModelValidationError):
            Account("a", "x", "handle", "owner", enabled=True)

    def test_content_revision_hash_is_validated(self):
        payload = {"text": "fixture", "link": None}
        ContentRevision("r1", "i1", 1, payload, canonical_hash(payload))
        with self.assertRaises(ModelValidationError):
            ContentRevision("r2", "i1", 2, payload, "bad")
