"""OAuth settings and token storage for the connected platforms.

Original six (pinterest, linkedin, threads, x, tumblr, band) plus blogger,
bluesky and mastodon added for connection checks by owner decision D-0040.

Used only by ``connect_platform.py`` and ``check_connections.py``. This module
talks to OAuth token endpoints (to obtain/refresh a token). It contains no
content-write endpoint: nothing here can create, schedule or publish a post.

Secrets live in Windows user environment variables (``setx``), never in project
files, Excel, logs or terminal output.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
import hashlib
import json
import os
import secrets
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

DEFAULT_REDIRECT = "https://localhost:8765/callback"


@dataclass(frozen=True)
class OAuthPlatform:
    name: str
    authorize_url: str
    token_url: str
    scopes: tuple[str, ...]
    scope_sep: str = " "
    client_auth: str = "body"          # "body" or "basic"
    token_method: str = "POST"         # BAND uses GET
    pkce: bool = False
    supports_refresh: bool = True
    developer_portal: str = ""
    extra_authorize: dict[str, str] = field(default_factory=dict)

    def env(self, suffix: str) -> str:
        return f"SB_{self.name.upper()}_{suffix}"


PLATFORMS: dict[str, OAuthPlatform] = {
    "tumblr": OAuthPlatform(
        "tumblr", "https://www.tumblr.com/oauth2/authorize", "https://api.tumblr.com/v2/oauth2/token",
        ("basic", "write", "offline_access"), developer_portal="https://www.tumblr.com/oauth/apps"),
    "threads": OAuthPlatform(
        "threads", "https://threads.com/oauth/authorize", "https://graph.threads.com/oauth/access_token",
        ("threads_basic", "threads_content_publish"), scope_sep=",", supports_refresh=False,
        developer_portal="https://developers.facebook.com/apps/"),
    "pinterest": OAuthPlatform(
        "pinterest", "https://www.pinterest.com/oauth/", "https://api.pinterest.com/v5/oauth/token",
        ("boards:read", "pins:read", "pins:write", "user_accounts:read"), scope_sep=",", client_auth="basic",
        developer_portal="https://developers.pinterest.com/apps/"),
    "linkedin": OAuthPlatform(
        "linkedin", "https://www.linkedin.com/oauth/v2/authorization", "https://www.linkedin.com/oauth/v2/accessToken",
        ("openid", "profile", "w_member_social"), supports_refresh=False,
        developer_portal="https://www.linkedin.com/developers/apps"),
    "x": OAuthPlatform(
        "x", "https://x.com/i/oauth2/authorize", "https://api.x.com/2/oauth2/token",
        ("tweet.read", "tweet.write", "users.read", "offline.access"), client_auth="basic", pkce=True,
        developer_portal="https://console.x.com"),
    "band": OAuthPlatform(
        "band", "https://auth.band.us/oauth2/authorize", "https://auth.band.us/oauth2/token",
        (), client_auth="basic", token_method="GET", supports_refresh=False,
        developer_portal="https://developers.band.us"),
    # D-0040: connection tooling only; the core ALLOWED_PLATFORMS is unchanged.
    "blogger": OAuthPlatform(
        "blogger", "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token",
        ("https://www.googleapis.com/auth/blogger",),
        developer_portal="https://console.cloud.google.com/auth/clients",
        extra_authorize={"access_type": "offline", "prompt": "consent"}),
    # Bluesky: app password -> session (createSession), not an OAuth redirect.
    "bluesky": OAuthPlatform(
        "bluesky", "", "https://bsky.social/xrpc/com.atproto.server.createSession", (),
        developer_portal="https://bsky.app/settings/app-passwords"),
    # Mastodon: access token copied from <instance>/settings/applications.
    "mastodon": OAuthPlatform(
        "mastodon", "", "", (), supports_refresh=False,
        developer_portal="https://mastodon.social/settings/applications"),
}

BLOGGER_REDIRECT = "http://localhost:8765/"
BLUESKY_ENTRYWAY = "https://bsky.social"

THREADS_LONG_LIVED_URL = "https://graph.threads.com/access_token"


# ---------------------------------------------------------------- authorize
@dataclass
class AuthSession:
    platform: OAuthPlatform
    client_id: str
    redirect_uri: str
    state: str
    code_verifier: str | None = None

    def authorize_url(self) -> str:
        params = {"client_id": self.client_id, "redirect_uri": self.redirect_uri, "response_type": "code", "state": self.state}
        if self.platform.scopes:
            params["scope"] = self.platform.scope_sep.join(self.platform.scopes)
        if self.platform.pkce and self.code_verifier:
            challenge = base64.urlsafe_b64encode(hashlib.sha256(self.code_verifier.encode()).digest()).rstrip(b"=").decode()
            params["code_challenge"] = challenge
            params["code_challenge_method"] = "S256"
        params.update(self.platform.extra_authorize)
        return f"{self.platform.authorize_url}?{urlencode(params)}"


def new_session(platform: OAuthPlatform, client_id: str, redirect_uri: str = DEFAULT_REDIRECT) -> AuthSession:
    verifier = secrets.token_urlsafe(64)[:96] if platform.pkce else None
    return AuthSession(platform, client_id, redirect_uri, secrets.token_urlsafe(24), verifier)


class OAuthError(RuntimeError):
    pass


def extract_code(pasted_url: str, expected_state: str | None) -> str:
    """Read ``code`` from the URL the browser landed on after approval."""
    text = pasted_url.strip().strip('"')
    query = parse_qs(urlparse(text).query)
    if "error" in query:
        raise OAuthError(f"nền tảng từ chối: {query.get('error', [''])[0]} {query.get('error_description', [''])[0]}")
    code = (query.get("code") or [""])[0].split("#")[0]
    if not code:
        raise OAuthError("không tìm thấy 'code' trong URL vừa dán")
    state = (query.get("state") or [None])[0]
    if expected_state and state is not None and state != expected_state:
        raise OAuthError("state không khớp — hãy chạy lại từ đầu")
    return code


# ---------------------------------------------------------------- token calls
def _basic(client_id: str, client_secret: str) -> str:
    return "Basic " + base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()


def _call(method: str, url: str, form: dict[str, str] | None, headers: dict[str, str]) -> dict:
    data = urlencode(form).encode() if (form and method == "POST") else None
    if form and method == "GET":
        url = f"{url}?{urlencode(form)}"
    hdrs = {"Accept": "application/json", **headers}
    if data is not None:
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    try:
        with urlopen(Request(url, data=data, headers=hdrs, method=method), timeout=20) as resp:  # noqa: S310 - fixed official hosts
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:300]
        raise OAuthError(f"HTTP {exc.code} từ {urlparse(url).netloc}: {redact(body)}") from None


def _call_json(url: str, body: dict | None, headers: dict[str, str]) -> dict:
    data = json.dumps(body).encode() if body is not None else b""
    hdrs = {"Accept": "application/json", "Content-Type": "application/json", **headers}
    try:
        with urlopen(Request(url, data=data, headers=hdrs, method="POST"), timeout=20) as resp:  # noqa: S310 - fixed official hosts
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        body_text = exc.read().decode("utf-8", "replace")[:300]
        raise OAuthError(f"HTTP {exc.code} từ {urlparse(url).netloc}: {redact(body_text)}") from None


def bluesky_pds(session: dict) -> str:
    """PDS address from the session's DID document (falls back to bsky.social)."""
    for svc in ((session.get("didDoc") or {}).get("service") or []):
        if svc.get("type") == "AtprotoPersonalDataServer" and str(svc.get("serviceEndpoint", "")).startswith("https://"):
            return str(svc["serviceEndpoint"]).rstrip("/")
    return BLUESKY_ENTRYWAY


def bluesky_login(identifier: str, app_password: str) -> dict:
    """Open a session with an app password. Auth only: creates no content."""
    return _call_json(f"{BLUESKY_ENTRYWAY}/xrpc/com.atproto.server.createSession",
                      {"identifier": identifier, "password": app_password}, {})


def store_bluesky_session(session: dict) -> list[str]:
    p = PLATFORMS["bluesky"]
    saved = store_token(p, {"access_token": session.get("accessJwt"), "refresh_token": session.get("refreshJwt")})
    for key, value in (("DID", session.get("did")), ("HANDLE", session.get("handle")), ("PDS", bluesky_pds(session))):
        if value:
            save_env(p.env(key), value); saved.append(p.env(key))
    return saved


def exchange_code(session: AuthSession, client_secret: str, code: str) -> dict:
    p = session.platform
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": session.redirect_uri}
    headers: dict[str, str] = {}
    if p.client_auth == "basic":
        headers["Authorization"] = _basic(session.client_id, client_secret)
    else:
        form.update(client_id=session.client_id, client_secret=client_secret)
    if p.pkce and session.code_verifier:
        form["code_verifier"] = session.code_verifier
        form.setdefault("client_id", session.client_id)
    if p.name == "band":
        form = {"grant_type": "authorization_code", "code": code}
    token = _call(p.token_method, p.token_url, form, headers)
    if p.name == "threads" and token.get("access_token"):
        long = _call("GET", THREADS_LONG_LIVED_URL, {"grant_type": "th_exchange_token", "client_secret": client_secret, "access_token": token["access_token"]}, {})
        token = {**token, **long}
    return token


def refresh_token(platform: OAuthPlatform, client_id: str, client_secret: str, refresh: str) -> dict:
    if platform.name == "bluesky":
        pds = os.environ.get(platform.env("PDS"), BLUESKY_ENTRYWAY)
        if not pds.startswith("https://"):
            pds = BLUESKY_ENTRYWAY
        s = _call_json(f"{pds}/xrpc/com.atproto.server.refreshSession", None, {"Authorization": f"Bearer {refresh}"})
        return {"access_token": s.get("accessJwt"), "refresh_token": s.get("refreshJwt")}
    if platform.name == "threads":
        return _call("GET", "https://graph.threads.com/refresh_access_token", {"grant_type": "th_refresh_token", "access_token": refresh}, {})
    if not platform.supports_refresh:
        raise OAuthError(f"{platform.name}: không hỗ trợ refresh — chạy lại bước kết nối")
    form = {"grant_type": "refresh_token", "refresh_token": refresh}
    headers: dict[str, str] = {}
    if platform.client_auth == "basic":
        headers["Authorization"] = _basic(client_id, client_secret)
        if platform.pkce:
            form["client_id"] = client_id
    else:
        form.update(client_id=client_id, client_secret=client_secret)
    return _call("POST", platform.token_url, form, headers)


# ---------------------------------------------------------------- storage
def save_env(name: str, value: str) -> None:
    """Persist to the Windows *user* environment and the current process."""
    os.environ[name] = value
    if sys.platform.startswith("win"):
        result = subprocess.run(["setx", name, value], capture_output=True, text=True)  # noqa: S603,S607
        if result.returncode != 0:
            raise OAuthError(f"setx {name} thất bại")
    # On other systems the value only lives in this process; nothing is printed.


def store_token(platform: OAuthPlatform, token: dict) -> list[str]:
    saved: list[str] = []
    access = token.get("access_token")
    if not access:
        raise OAuthError("phản hồi không có access_token")
    save_env(platform.env("TOKEN"), access); saved.append(platform.env("TOKEN"))
    if token.get("refresh_token"):
        save_env(platform.env("REFRESH_TOKEN"), token["refresh_token"]); saved.append(platform.env("REFRESH_TOKEN"))
    expires = token.get("expires_in")
    if isinstance(expires, (int, float)) or (isinstance(expires, str) and expires.isdigit()):
        at = (datetime.now(timezone.utc) + timedelta(seconds=int(expires))).replace(microsecond=0).isoformat()
        save_env(platform.env("TOKEN_EXPIRES_AT"), at); saved.append(platform.env("TOKEN_EXPIRES_AT"))
    return saved


SECRET_KEYS = ("access_token", "refresh_token", "client_secret", "code", "token")


def redact(text: str) -> str:
    """Hide token-like values in any string before it is shown or saved."""
    import re
    out = re.sub(r'("?(?:access_token|refresh_token|client_secret|code|token|accessJwt|refreshJwt|password)"?\s*[:=]\s*"?)[^"&\s,}]+', r"\1[REDACTED]", text)
    return re.sub(r"(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]+", r"\1 [REDACTED]", out)
