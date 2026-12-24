"""Kiểm tra kết nối API bằng GET (chỉ đọc) cho 1 hoặc nhiều nền tảng.

    python scripts/check_connections.py            # tất cả nền tảng
    python scripts/check_connections.py tumblr x   # chỉ vài nền tảng

Không đăng, không sửa, không xóa gì trên nền tảng. Token đọc từ biến môi trường
SB_<NỀN TẢNG>_TOKEN; báo cáo không chứa token. Kết quả ghi vào
outputs/connection_checks/<thời điểm>.json.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from typing import Any, Callable
from urllib.parse import urlencode, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))

from core.models import CapabilityStatus  # noqa: E402
from core.read_only_http import ReadOnlyHttpClient, ReadOnlyTransport, UrllibReadOnlyTransport  # noqa: E402
from oauth_platforms import PLATFORMS, OAuthError, redact, refresh_token, store_token  # noqa: E402

HOSTS = {"api.tumblr.com", "graph.threads.com", "api.pinterest.com", "api.linkedin.com", "api.x.com", "openapi.band.us",
         "www.googleapis.com", "bsky.social", "public.api.bsky.app"}
ORDER = ["tumblr", "threads", "pinterest", "linkedin", "x", "band", "blogger", "bluesky", "mastodon"]
BLUESKY_MAX_GRAPHEMES = 300  # app.bsky.feed.post lexicon


def dynamic_hosts(env: dict[str, str]) -> set[str]:
    """Hosts that depend on the owner's account: Mastodon server, Bluesky PDS."""
    hosts: set[str] = set()
    inst = env.get("SB_MASTODON_INSTANCE", "").strip().lower()
    if inst and "/" not in inst and "." in inst:
        hosts.add(inst)
    pds = urlparse(env.get("SB_BLUESKY_PDS", ""))
    if pds.scheme == "https" and (pds.hostname or "").endswith(".bsky.network"):
        hosts.add(pds.hostname)
    return hosts


def expected_accounts() -> dict[str, str]:
    try:
        data = json.loads((ROOT / "config" / "accounts.yaml").read_text(encoding="utf-8"))
        return {a["platform"]: a["account_ref"] for a in data.get("accounts", [])}
    except Exception:  # noqa: BLE001 - report still useful without it
        return {}


class Checker:
    def __init__(self, transport: ReadOnlyTransport, environ: dict[str, str] | None = None, allow_refresh: bool = True) -> None:
        self.env = environ if environ is not None else os.environ
        self.client = ReadOnlyHttpClient(HOSTS | dynamic_hosts(self.env), transport, timeout_seconds=15, max_requests=60, max_retries=1)
        self.allow_refresh = allow_refresh
        self.expected = expected_accounts()

    # -- helpers
    def token(self, platform: str) -> str:
        return self.env.get(f"SB_{platform.upper()}_TOKEN", "")

    def get(self, platform: str, url: str, query: dict[str, str] | None = None, bearer: bool = True) -> tuple[Any, dict]:
        token = self.token(platform)
        headers = {"Authorization": f"Bearer {token}"} if bearer else {}
        q = dict(query or {})
        if not bearer:
            q["access_token"] = token
        full = f"{url}?{urlencode(q)}" if q else url
        result, payload = self.client.get_json(full, headers)
        call = {"endpoint": url, "http_status": result.http_status, "reason": result.reason}
        return payload if result.status == CapabilityStatus.SUPPORTED else None, call

    def maybe_refresh(self, platform: str) -> str | None:
        p = PLATFORMS[platform]
        if not self.allow_refresh:
            return None
        refresh = self.env.get(p.env("TOKEN") if platform == "threads" else p.env("REFRESH_TOKEN"), "")
        if not refresh or (platform != "threads" and not p.supports_refresh):
            return None
        try:
            store_token(p, refresh_token(p, self.env.get(p.env("CLIENT_ID"), ""), self.env.get(p.env("CLIENT_SECRET"), ""), refresh))
            self.env = dict(os.environ)
            return "TOKEN_REFRESHED"
        except OAuthError as exc:
            return f"REFRESH_FAILED: {redact(str(exc))}"

    # -- per platform probes: return (identity dict, calls)
    def probe_tumblr(self):
        data, c1 = self.get("tumblr", "https://api.tumblr.com/v2/user/info")
        user = (data or {}).get("response", {}).get("user", {})
        return {"username": user.get("name"), "blogs": [b.get("name") for b in user.get("blogs", [])]}, [c1], bool(user)

    def probe_threads(self):
        me, c1 = self.get("threads", "https://graph.threads.com/v1.0/me", {"fields": "id,username"}, bearer=False)
        lim, c2 = self.get("threads", "https://graph.threads.com/v1.0/me/threads_publishing_limit", {"fields": "quota_usage,config"}, bearer=False)
        quota = ((lim or {}).get("data") or [{}])[0]
        return {"username": (me or {}).get("username"), "publishing_quota": quota}, [c1, c2], bool(me)

    def probe_pinterest(self):
        acc, c1 = self.get("pinterest", "https://api.pinterest.com/v5/user_account")
        boards, c2 = self.get("pinterest", "https://api.pinterest.com/v5/boards", {"page_size": "25"})
        items = (boards or {}).get("items", [])
        return {"username": (acc or {}).get("username"), "account_type": (acc or {}).get("account_type"),
                "boards": [{"id": b.get("id"), "name": b.get("name"), "privacy": b.get("privacy")} for b in items]}, [c1, c2], bool(acc)

    def probe_linkedin(self):
        info, c1 = self.get("linkedin", "https://api.linkedin.com/v2/userinfo")
        return {"name": (info or {}).get("name"), "member_sub": (info or {}).get("sub")}, [c1], bool(info)

    def probe_x(self):
        me, c1 = self.get("x", "https://api.x.com/2/users/me")
        d = (me or {}).get("data", {})
        return {"username": d.get("username"), "name": d.get("name")}, [c1], bool(d)

    def probe_band(self):
        prof, c1 = self.get("band", "https://openapi.band.us/v2/profile", bearer=False)
        bands, c2 = self.get("band", "https://openapi.band.us/v2.1/bands", bearer=False)
        blist = ((bands or {}).get("result_data") or {}).get("bands", [])
        identity: dict[str, Any] = {"name": ((prof or {}).get("result_data") or {}).get("name"),
                                    "bands": [{"name": b.get("name"), "band_key": b.get("band_key"), "member_count": b.get("member_count")} for b in blist]}
        calls = [c1, c2]
        key = self.env.get("SB_BAND_KEY") or (blist[0]["band_key"] if len(blist) == 1 else "")
        if key:
            perm, c3 = self.get("band", "https://openapi.band.us/v2/band/permissions", {"band_key": key, "permissions": "posting,commenting"}, bearer=False)
            rd = (perm or {}).get("result_data") or {}
            identity["checked_band_key"] = key
            identity["permissions"] = rd.get("permissions") or rd.get("permission")
            calls.append(c3)
        return identity, calls, bool(prof)

    def probe_blogger(self):
        data, c1 = self.get("blogger", "https://www.googleapis.com/blogger/v3/users/self/blogs")
        items = (data or {}).get("items", []) if data else []
        return {"blogs": [{"id": b.get("id"), "name": b.get("name"), "url": b.get("url")} for b in items],
                "name": ", ".join(b.get("url", "") for b in items) or None}, [c1], data is not None

    def probe_bluesky(self):
        pds = self.env.get("SB_BLUESKY_PDS", "https://bsky.social").rstrip("/")
        if urlparse(pds).hostname not in self.client.allowed_hosts:
            pds = "https://bsky.social"
        sess, c1 = self.get("bluesky", f"{pds}/xrpc/com.atproto.server.getSession")
        did = (sess or {}).get("did") or self.env.get("SB_BLUESKY_DID", "")
        identity: dict[str, Any] = {"username": (sess or {}).get("handle"), "did": did,
                                    "email_confirmed": (sess or {}).get("emailConfirmed"), "max_graphemes": BLUESKY_MAX_GRAPHEMES}
        calls = [c1]
        if sess and did:
            prof, c2 = self.client.get_json(f"https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?{urlencode({'actor': did})}", {})
            calls.append({"endpoint": "https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile", "http_status": prof.http_status, "reason": prof.reason})
            identity["display_name"] = (c2 or {}).get("displayName")
            identity["posts_count"] = (c2 or {}).get("postsCount")
        return identity, calls, bool(sess)

    def probe_mastodon(self):
        inst = self.env.get("SB_MASTODON_INSTANCE", "").strip().lower()
        if inst not in self.client.allowed_hosts:
            return {"reason": "chưa có SB_MASTODON_INSTANCE hợp lệ"}, [], False
        me, c1 = self.get("mastodon", f"https://{inst}/api/v1/accounts/verify_credentials")
        info, c2 = self.client.get_json(f"https://{inst}/api/v2/instance", {})
        st = (((c2 or {}).get("configuration") or {}).get("statuses") or {})
        return {"username": (me or {}).get("acct"), "url": (me or {}).get("url"), "instance": inst,
                "max_characters": st.get("max_characters"), "characters_reserved_per_url": st.get("characters_reserved_per_url")}, \
            [c1, {"endpoint": f"https://{inst}/api/v2/instance", "http_status": info.http_status, "reason": info.reason}], bool(me)

    def check(self, platform: str) -> dict[str, Any]:
        row: dict[str, Any] = {"platform": platform, "checked_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat()}
        if not self.token(platform):
            row.update(status="KHONG_CO_TOKEN", reason=f"chưa có biến SB_{platform.upper()}_TOKEN")
            return row
        probe: Callable = getattr(self, f"probe_{platform}")
        identity, calls, ok = probe()
        if not ok and any(c["http_status"] == 401 for c in calls):
            note = self.maybe_refresh(platform)
            if note == "TOKEN_REFRESHED":
                identity, calls, ok = probe()
            row["refresh"] = note
        row.update(identity=identity, calls=calls)
        if not ok:
            codes = {c["http_status"] for c in calls}
            row["status"] = "TOKEN_HET_HAN_HOAC_SAI" if 401 in codes else "THIEU_QUYEN" if 403 in codes else "LOI_KET_NOI"
            return row
        exp = self.expected.get(platform, "")
        seen = json.dumps(identity, ensure_ascii=False).lower()
        if platform in ("tumblr", "threads", "pinterest", "x") and exp and exp.lower() not in seen:
            row["status"] = "SAI_TAI_KHOAN"
            row["reason"] = f"không thấy '{exp}' trong tài khoản đã kết nối"
        else:
            row["status"] = "DOC_DUOC"
        return row


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kiểm tra kết nối API chỉ đọc")
    parser.add_argument("platforms", nargs="*", default=[], help=" ".join(ORDER))
    parser.add_argument("--no-refresh", action="store_true")
    args = parser.parse_args(argv)
    chosen = args.platforms or ORDER
    bad = [p for p in chosen if p not in ORDER]
    if bad:
        parser.error(f"nền tảng không hợp lệ: {bad}")
    checker = Checker(UrllibReadOnlyTransport(), dict(os.environ), allow_refresh=not args.no_refresh)
    rows = [checker.check(p) for p in chosen]
    out_dir = ROOT / "outputs" / "connection_checks"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    text = redact(json.dumps(rows, ensure_ascii=False, indent=2))
    path.write_text(text, encoding="utf-8")
    print(f"{'NỀN TẢNG':<11}{'KẾT QUẢ':<24}CHI TIẾT")
    for r in rows:
        ident = r.get("identity") or {}
        who = ident.get("username") or ident.get("name") or r.get("reason", "")
        print(f"{r['platform']:<11}{r['status']:<24}{who}")
    print(f"\nBáo cáo: {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
