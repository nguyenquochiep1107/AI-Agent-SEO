"""Offline tests for the OAuth helper and read-only connection checker."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from core.read_only_http import HttpResponse, MockReadOnlyTransport  # noqa: E402
from check_connections import Checker  # noqa: E402
from oauth_platforms import PLATFORMS, OAuthError, extract_code, new_session, redact  # noqa: E402


def ok(payload: dict) -> HttpResponse:
    return HttpResponse(200, {}, json.dumps(payload).encode())


class OAuthHelperTests(unittest.TestCase):
    def test_x_uses_pkce_s256(self) -> None:
        s = new_session(PLATFORMS["x"], "cid")
        q = parse_qs(urlparse(s.authorize_url()).query)
        self.assertEqual(q["code_challenge_method"], ["S256"])
        self.assertIn("offline.access", q["scope"][0].split(" "))

    def test_comma_scopes_for_pinterest_and_threads(self) -> None:
        for name in ("pinterest", "threads"):
            q = parse_qs(urlparse(new_session(PLATFORMS[name], "cid").authorize_url()).query)
            self.assertIn(",", q["scope"][0])

    def test_extract_code_strips_fragment_and_checks_state(self) -> None:
        self.assertEqual(extract_code("https://localhost:8765/callback?code=abc&state=s1#_", "s1"), "abc")
        with self.assertRaises(OAuthError):
            extract_code("https://localhost:8765/callback?code=abc&state=zzz", "s1")
        with self.assertRaises(OAuthError):
            extract_code("https://localhost:8765/callback?error=access_denied", "s1")

    def test_redact_hides_tokens(self) -> None:
        text = redact('{"access_token": "SECRET1"} https://x?access_token=SECRET2&band_key=k Bearer SECRET3')
        for secret in ("SECRET1", "SECRET2", "SECRET3"):
            self.assertNotIn(secret, text)
        self.assertIn("band_key=k", text)


class CheckerTests(unittest.TestCase):
    def test_missing_token(self) -> None:
        row = Checker(MockReadOnlyTransport({}), {}, allow_refresh=False).check("tumblr")
        self.assertEqual(row["status"], "KHONG_CO_TOKEN")

    def test_tumblr_read_ok_and_expected_blog(self) -> None:
        t = MockReadOnlyTransport({"https://api.tumblr.com/v2/user/info": ok({"response": {"user": {"name": "u", "blogs": [{"name": "fuwa3e-ecoenzyme"}]}}})})
        row = Checker(t, {"SB_TUMBLR_TOKEN": "tok"}, allow_refresh=False).check("tumblr")
        self.assertEqual(row["status"], "DOC_DUOC")
        self.assertTrue(all(method == "GET" for method, *_ in t.requests))
        self.assertNotIn("tok", json.dumps(row))

    def test_wrong_account(self) -> None:
        t = MockReadOnlyTransport({"https://api.x.com/2/users/me": ok({"data": {"username": "someone_else"}})})
        row = Checker(t, {"SB_X_TOKEN": "tok"}, allow_refresh=False).check("x")
        self.assertEqual(row["status"], "SAI_TAI_KHOAN")

    def test_expired_token(self) -> None:
        t = MockReadOnlyTransport({"https://api.linkedin.com/v2/userinfo": HttpResponse(401, {}, b"{}")})
        row = Checker(t, {"SB_LINKEDIN_TOKEN": "tok"}, allow_refresh=False).check("linkedin")
        self.assertEqual(row["status"], "TOKEN_HET_HAN_HOAC_SAI")

    def test_band_permissions_without_leaking_token(self) -> None:
        base = "https://openapi.band.us"
        t = MockReadOnlyTransport({
            f"{base}/v2/profile?access_token=SECRETBAND": ok({"result_code": 1, "result_data": {"name": "Fuwa"}}),
            f"{base}/v2.1/bands?access_token=SECRETBAND": ok({"result_code": 1, "result_data": {"bands": [{"name": "G", "band_key": "BK1", "member_count": 3}]}}),
            f"{base}/v2/band/permissions?band_key=BK1&permissions=posting%2Ccommenting&access_token=SECRETBAND": ok({"result_code": 1, "result_data": {"permission": ["posting"]}}),
        })
        row = Checker(t, {"SB_BAND_TOKEN": "SECRETBAND"}, allow_refresh=False).check("band")
        self.assertEqual(row["status"], "DOC_DUOC")
        self.assertEqual(row["identity"]["permissions"], ["posting"])
        self.assertNotIn("SECRETBAND", json.dumps(row))


    def test_blogger_lists_blogs(self) -> None:
        t = MockReadOnlyTransport({"https://www.googleapis.com/blogger/v3/users/self/blogs": ok({"items": [{"id": "1", "name": "FUWA3E", "url": "http://fuwa3e.blogspot.com/"}]})})
        row = Checker(t, {"SB_BLOGGER_TOKEN": "SECRETG"}, allow_refresh=False).check("blogger")
        self.assertEqual(row["status"], "DOC_DUOC")
        self.assertEqual(row["identity"]["blogs"][0]["id"], "1")
        self.assertNotIn("SECRETG", json.dumps(row))

    def test_blogger_authorize_requests_offline_access(self) -> None:
        q = parse_qs(urlparse(new_session(PLATFORMS["blogger"], "cid", "http://localhost:8765/").authorize_url()).query)
        self.assertEqual(q["access_type"], ["offline"])
        self.assertEqual(q["scope"], ["https://www.googleapis.com/auth/blogger"])

    def test_bluesky_uses_pds_from_env_and_is_get_only(self) -> None:
        pds = "https://amanita.us-east.host.bsky.network"
        t = MockReadOnlyTransport({
            f"{pds}/xrpc/com.atproto.server.getSession": ok({"did": "did:plc:abc", "handle": "fuwa3e.bsky.social", "emailConfirmed": True}),
            "https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor=did%3Aplc%3Aabc": ok({"displayName": "FUWA3E", "postsCount": 0}),
        })
        row = Checker(t, {"SB_BLUESKY_TOKEN": "SECRETJWT", "SB_BLUESKY_PDS": pds}, allow_refresh=False).check("bluesky")
        self.assertEqual(row["status"], "DOC_DUOC")
        self.assertEqual(row["identity"]["username"], "fuwa3e.bsky.social")
        self.assertTrue(all(method == "GET" for method, *_ in t.requests))
        self.assertNotIn("SECRETJWT", json.dumps(row))

    def test_bluesky_rejects_foreign_pds_host(self) -> None:
        t = MockReadOnlyTransport({"https://bsky.social/xrpc/com.atproto.server.getSession": HttpResponse(401, {}, b"{}")})
        row = Checker(t, {"SB_BLUESKY_TOKEN": "tok", "SB_BLUESKY_PDS": "https://evil.example.com"}, allow_refresh=False).check("bluesky")
        self.assertEqual(row["status"], "TOKEN_HET_HAN_HOAC_SAI")
        self.assertTrue(all("evil" not in url for _, url, *_ in t.requests))

    def test_mastodon_reads_account_and_char_limit(self) -> None:
        t = MockReadOnlyTransport({
            "https://mastodon.social/api/v1/accounts/verify_credentials": ok({"acct": "fuwa3e", "url": "https://mastodon.social/@fuwa3e"}),
            "https://mastodon.social/api/v2/instance": ok({"configuration": {"statuses": {"max_characters": 500, "characters_reserved_per_url": 23}}}),
        })
        row = Checker(t, {"SB_MASTODON_TOKEN": "SECRETM", "SB_MASTODON_INSTANCE": "mastodon.social"}, allow_refresh=False).check("mastodon")
        self.assertEqual(row["status"], "DOC_DUOC")
        self.assertEqual(row["identity"]["max_characters"], 500)
        self.assertNotIn("SECRETM", json.dumps(row))

    def test_redact_hides_bluesky_jwts(self) -> None:
        text = redact('{"accessJwt": "J1", "refreshJwt": "J2", "password": "P1"}')
        for secret in ("J1", "J2", "P1"):
            self.assertNotIn(secret, text)


if __name__ == "__main__":
    unittest.main()
