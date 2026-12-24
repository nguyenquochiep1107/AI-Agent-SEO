import http.client
import unittest
from unittest.mock import patch

from seo_agent.models import ObservationStatus, Provenance
from seo_agent.providers import (
    FixtureAiOverviewProvider,
    FixtureContentFetcher,
    FixtureSerpProvider,
    LiveContentFetcher,
    LiveProviderUnavailable,
    LiveSerpProvider,
)


class ProviderTests(unittest.TestCase):
    def test_fixture_serp_is_explicit_and_preserves_organic_positions(self):
        snapshot = FixtureSerpProvider().search("eco enzyme là gì", locale="vi-VN", country="VN", device="mobile", own_url="https://example.com/eco-enzyme-la-gi")
        self.assertEqual(snapshot.provenance, Provenance.FIXTURE)
        self.assertEqual([item.position for item in snapshot.organic_results], [1, 2, 3, 4, 5])
        self.assertTrue(snapshot.organic_results[2].is_own_url)
        self.assertIn("ads", snapshot.excluded_features)

    def test_aio_statuses_are_not_collapsed(self):
        serp = FixtureSerpProvider().search("eco enzyme là gì", locale="vi-VN", country="VN", device="mobile")
        provider = FixtureAiOverviewProvider()
        self.assertEqual(provider.retrieve(serp).status, ObservationStatus.AVAILABLE)
        serp2 = FixtureSerpProvider().search("eco enzyme có tác dụng gì", locale="vi-VN", country="VN", device="mobile")
        self.assertEqual(provider.retrieve(serp2).status, ObservationStatus.NOT_AVAILABLE)
        serp3 = FixtureSerpProvider().search("cách làm eco enzyme", locale="vi-VN", country="VN", device="mobile")
        self.assertEqual(provider.retrieve(serp3).status, ObservationStatus.FETCH_FAILED)
        serp4 = FixtureSerpProvider().search("lối sống xanh", locale="vi-VN", country="VN", device="mobile")
        self.assertEqual(provider.retrieve(serp4).status, ObservationStatus.PARTIAL)

    def test_live_provider_does_not_fallback(self):
        with self.assertRaises(LiveProviderUnavailable):
            LiveSerpProvider().search("query", locale="vi-VN", country="VN", device="mobile")

    def test_live_serp_requires_explicit_paid_budget(self):
        with self.assertRaises(LiveProviderUnavailable):
            LiveSerpProvider(
                "dataforseo",
                credentials_file=None,
                allow_paid_calls=False,
            )

    def test_owned_live_snapshot_requires_wordpress_read_credentials(self):
        with self.assertRaises(LiveProviderUnavailable):
            LiveContentFetcher().fetch("https://fuwa.com.vn/bai-viet/")

    def test_competitor_incomplete_read_is_typed_unavailable(self):
        class TruncatedResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def getcode(self):
                return 200

            def geturl(self):
                return "https://example.com/bai-doi-thu"

            def read(self, *args):
                raise http.client.IncompleteRead(b"partial body")

        class TruncatingOpener:
            def open(self, request, timeout):
                return TruncatedResponse()

        fetcher = LiveContentFetcher()
        fetcher._opener = TruncatingOpener()
        with patch("seo_agent.providers.validate_public_url"):
            with self.assertRaises(LiveProviderUnavailable):
                fetcher.fetch("https://example.com/bai-doi-thu")

    def test_fixture_fetch_failure_is_unknown(self):
        page = FixtureContentFetcher().fetch("https://fixture.example/forbidden")
        self.assertEqual(page.extraction_status, ObservationStatus.UNKNOWN)
        self.assertEqual(page.provenance, Provenance.FIXTURE)

