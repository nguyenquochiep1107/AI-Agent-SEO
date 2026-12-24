"""WordPress.com OAuth2 Authorization Code Flow for FUWA3E Agent 2.

This module is deliberately limited to authentication and read-only identity
verification. It does not contain post create, update, delete, draft, media,
or publish operations.

The module uses only Python's standard library. Client secrets and tokens are
protected with Windows DPAPI for the current Windows user and are never
written to URLs, terminal output, or reports.
"""

from __future__ import annotations

import argparse
import ctypes
import hmac
import json
import os
import secrets
import sys
import threading
import webbrowser
from ctypes import wintypes
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen


APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "agent2_wordpress_oauth.json"
SECRET_DIR = APP_DIR / ".secrets"
CLIENT_SECRET_PATH = SECRET_DIR / "wordpress_client_secret.dpapi"
TOKEN_PATH = SECRET_DIR / "wordpress_token.dpapi"

WORDPRESS_AUTHORIZE_ENDPOINT = "https://public-api.wordpress.com/oauth2/authorize"
WORDPRESS_TOKEN_ENDPOINT = "https://public-api.wordpress.com/oauth2/token"
WORDPRESS_SITE_ENDPOINT_TEMPLATE = "https://public-api.wordpress.com/rest/v1.1/sites/{site}"
WORDPRESS_DRAFT_POSTS_ENDPOINT_TEMPLATE = "https://public-api.wordpress.com/rest/v1.1/sites/{site}/posts/"

# Register this exact URI in WordPress.com Applications Manager.
REDIRECT_URI = "http://localhost:8765/oauth/wordpress/callback"
CALLBACK_HOST = "127.0.0.1"
CALLBACK_PORT = 8765
CALLBACK_PATH = "/oauth/wordpress/callback"

EXPECTED_SITE_ID = 259284117
EXPECTED_SITE_URL = "https://nepsongxanh.wordpress.com"
DEFAULT_SCOPES = ("sites", "posts", "media")
LEGACY_SCOPES = ("sites", "posts")
REQUEST_TIMEOUT_SECONDS = 20
CALLBACK_TIMEOUT_SECONDS = 300


class OAuthError(RuntimeError):
    """Safe error suitable for terminal output without secrets."""


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
    ]


def _dpapi_protect(data: bytes) -> bytes:
    """Protect data for the current Windows user using Windows DPAPI."""
    if os.name != "nt":
        raise OAuthError("Windows DPAPI storage is required for this Agent 2 connector")
    if not data:
        raise OAuthError("cannot protect empty secret data")

    crypt32 = ctypes.WinDLL("Crypt32.dll", use_last_error=True)
    kernel32 = ctypes.WinDLL("Kernel32.dll", use_last_error=True)
    crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(_DataBlob),
        wintypes.LPCWSTR,
        ctypes.POINTER(_DataBlob),
        wintypes.LPVOID,
        ctypes.POINTER(_DataBlob),
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    ]
    crypt32.CryptProtectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
    kernel32.LocalFree.restype = wintypes.HLOCAL

    input_buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    input_blob = _DataBlob(len(data), input_buffer)
    output_blob = _DataBlob()
    if not crypt32.CryptProtectData(
        ctypes.byref(input_blob),
        "FUWA3E Agent 2 WordPress.com OAuth",
        None,
        None,
        None,
        0,
        ctypes.byref(output_blob),
    ):
        raise OAuthError(f"Windows DPAPI encryption failed: {ctypes.get_last_error()}")
    try:
        return ctypes.string_at(output_blob.pbData, output_blob.cbData)
    finally:
        kernel32.LocalFree(output_blob.pbData)


def _dpapi_unprotect(data: bytes) -> bytes:
    """Unprotect data previously protected for the current Windows user."""
    if os.name != "nt":
        raise OAuthError("Windows DPAPI storage is required for this Agent 2 connector")
    if not data:
        raise OAuthError("protected secret file is empty")

    crypt32 = ctypes.WinDLL("Crypt32.dll", use_last_error=True)
    kernel32 = ctypes.WinDLL("Kernel32.dll", use_last_error=True)
    crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(_DataBlob),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(_DataBlob),
        wintypes.LPVOID,
        ctypes.POINTER(_DataBlob),
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    ]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
    kernel32.LocalFree.restype = wintypes.HLOCAL

    input_buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    input_blob = _DataBlob(len(data), input_buffer)
    output_blob = _DataBlob()
    description = wintypes.LPWSTR()
    if not crypt32.CryptUnprotectData(
        ctypes.byref(input_blob),
        ctypes.byref(description),
        None,
        None,
        None,
        0,
        ctypes.byref(output_blob),
    ):
        raise OAuthError(f"Windows DPAPI decryption failed: {ctypes.get_last_error()}")
    try:
        return ctypes.string_at(output_blob.pbData, output_blob.cbData)
    finally:
        if description:
            kernel32.LocalFree(description)
        kernel32.LocalFree(output_blob.pbData)


def _write_protected_json(path: Path, payload: dict[str, Any]) -> None:
    SECRET_DIR.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(payload, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    protected = _dpapi_protect(raw)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_bytes(protected)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _read_protected_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise OAuthError(f"missing protected local secret: {path.name}")
    try:
        payload = json.loads(_dpapi_unprotect(path.read_bytes()).decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        raise OAuthError(f"could not read protected local secret: {path.name}") from exc
    if not isinstance(payload, dict):
        raise OAuthError(f"protected local secret is not an object: {path.name}")
    return payload


def _write_config(config: dict[str, Any]) -> None:
    SECRET_DIR.mkdir(parents=True, exist_ok=True)
    temporary = CONFIG_PATH.with_name(CONFIG_PATH.name + ".tmp")
    try:
        temporary.write_text(json.dumps(config, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, CONFIG_PATH)
    finally:
        if temporary.exists():
            temporary.unlink()


def _load_config() -> dict[str, Any]:
    if not CONFIG_PATH.is_file():
        raise OAuthError("Agent 2 OAuth is not configured; run configure first")
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        raise OAuthError("Agent 2 OAuth configuration is unreadable") from exc
    if not isinstance(config, dict):
        raise OAuthError("Agent 2 OAuth configuration must be an object")
    forbidden = {"client_secret", "access_token", "refresh_token", "token"}
    if forbidden.intersection(config):
        raise OAuthError("OAuth configuration contains a secret; remove it and use configure")
    if str(config.get("redirect_uri", "")) != REDIRECT_URI:
        raise OAuthError("OAuth redirect_uri does not match the fixed local callback")
    if int(config.get("site_id", 0)) != EXPECTED_SITE_ID:
        raise OAuthError("OAuth configuration has an unexpected WordPress.com Site ID")
    if str(config.get("site_url", "")).rstrip("/") != EXPECTED_SITE_URL:
        raise OAuthError("OAuth configuration has an unexpected WordPress.com Site URL")
    client_id = str(config.get("client_id", "")).strip()
    if not client_id or client_id == "PASTE_CLIENT_ID_HERE":
        raise OAuthError("WordPress.com client_id is not configured")
    scopes = config.get("scopes")
    if scopes not in (list(DEFAULT_SCOPES), list(LEGACY_SCOPES)):
        raise OAuthError("OAuth scopes must be least-privilege: sites, posts, media")
    return config


def _load_client_secret() -> str:
    payload = _read_protected_json(CLIENT_SECRET_PATH)
    secret = str(payload.get("client_secret", "")).strip()
    if not secret:
        raise OAuthError("protected WordPress.com client secret is empty")
    return secret


def _load_token() -> dict[str, Any]:
    payload = _read_protected_json(TOKEN_PATH)
    token = str(payload.get("access_token", "")).strip()
    if not token:
        raise OAuthError("protected WordPress.com access token is missing")
    return payload


def _safe_error_payload(body: bytes, *, redactions: tuple[str, ...] = ()) -> str:
    """Extract only generic OAuth error fields; never print the raw body."""
    try:
        payload = json.loads(body.decode("utf-8", errors="replace"))
    except ValueError:
        return "non-JSON error response"
    if not isinstance(payload, dict):
        return "invalid OAuth error response"
    error = str(payload.get("error", "unknown_error"))[:80]
    description = str(payload.get("error_description", ""))[:200]
    for value in redactions:
        if value:
            description = description.replace(value, "[redacted]")
    return f"{error}: {description}" if description else error


def _safe_http_error(
    exc: HTTPError,
    context: str,
    *,
    redactions: tuple[str, ...] = (),
) -> OAuthError:
    try:
        body = exc.read(32_768)
    except OSError:
        body = b""
    return OAuthError(
        f"{context} returned HTTP {exc.code} ({_safe_error_payload(body, redactions=redactions)})"
    )


def _canonical_site_url(value: Any) -> str:
    """Normalize only the harmless URL differences allowed for site identity."""
    return str(value or "").strip().rstrip("/").lower()


def _token_blog_id_status(token: dict[str, Any], expected_id: int) -> str:
    if "blog_id" not in token or token.get("blog_id") in (None, ""):
        return "not-present"
    try:
        return "match" if int(token["blog_id"]) == expected_id else "mismatch"
    except (TypeError, ValueError):
        return "invalid"


def _site_matches_expected(site: dict[str, Any], config: dict[str, Any], token: dict[str, Any]) -> bool:
    """Require both the configured Site ID and canonical URL to match.

    WordPress.com may include ``blog_id`` in the token response. When it is
    present, it is an additional identity check and must match the configured
    site; a token scoped to another blog is never accepted.
    """
    try:
        observed_id = int(site.get("ID", 0))
        expected_id = int(config["site_id"])
    except (TypeError, ValueError, KeyError):
        return False

    observed_url = _canonical_site_url(site.get("URL"))
    expected_url = _canonical_site_url(config.get("site_url"))
    if observed_id != expected_id or observed_url != expected_url:
        return False

    return _token_blog_id_status(token, expected_id) in {"match", "not-present"}


def _site_capability_summary(site: dict[str, Any]) -> tuple[Any, Any, Any]:
    """Return only non-sensitive account permission indicators for reporting."""
    user_can_manage = site.get("user_can_manage", "unknown")
    capabilities = site.get("capabilities")
    if isinstance(capabilities, dict):
        edit_posts = capabilities.get("edit_posts", "unknown")
        publish_posts = capabilities.get("publish_posts", "unknown")
    elif isinstance(capabilities, list):
        edit_posts = "edit_posts" in capabilities
        publish_posts = "publish_posts" in capabilities
    else:
        edit_posts = "unknown"
        publish_posts = "unknown"
    return user_can_manage, edit_posts, publish_posts


def build_authorization_url(*, state: str, client_id: str) -> str:
    query = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": REDIRECT_URI,
            "response_type": "code",
            "scope": " ".join(DEFAULT_SCOPES),
            "blog": str(EXPECTED_SITE_ID),
            "state": state,
        }
    )
    return f"{WORDPRESS_AUTHORIZE_ENDPOINT}?{query}"


def _token_exchange(*, config: dict[str, Any], code: str) -> dict[str, Any]:
    form = urlencode(
        {
            "client_id": str(config["client_id"]),
            "client_secret": _load_client_secret(),
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": REDIRECT_URI,
        }
    ).encode("ascii")
    request = Request(
        WORDPRESS_TOKEN_ENDPOINT,
        data=form,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "FUWA3E-Agent2-WordPress-OAuth/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read(64_000).decode("utf-8"))
    except HTTPError as exc:
        raise _safe_http_error(exc, "WordPress.com token endpoint") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise OAuthError("WordPress.com token endpoint request failed") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise OAuthError("WordPress.com token endpoint returned invalid JSON") from exc

    if not isinstance(payload, dict) or not str(payload.get("access_token", "")).strip():
        raise OAuthError("WordPress.com token response did not contain an access token")
    stored = {
        key: payload[key]
        for key in ("access_token", "refresh_token", "token_type", "expires_in", "scope", "blog_id")
        if key in payload
    }
    stored["stored_at_utc"] = datetime.now(timezone.utc).isoformat()
    return stored


class _CallbackServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, expected_state: str) -> None:
        super().__init__((CALLBACK_HOST, CALLBACK_PORT), _CallbackHandler)
        self.expected_state = expected_state
        self.result_event = threading.Event()
        self.authorization_code: str | None = None
        self.callback_error: str | None = None


class _CallbackHandler(BaseHTTPRequestHandler):
    server: _CallbackServer

    def log_message(self, format: str, *args: Any) -> None:
        # Never log callback query strings, authorization codes, or errors.
        return

    def _respond(self, status: int, message: str) -> None:
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - stdlib handler contract
        parsed = urlsplit(self.path)
        if parsed.path != CALLBACK_PATH:
            self._respond(404, "Not found")
            return

        query = parse_qs(parsed.query, keep_blank_values=True)
        state = query.get("state", [""])[0]
        if not hmac.compare_digest(state, self.server.expected_state):
            self.server.callback_error = "OAuth state validation failed"
            self.server.result_event.set()
            self._respond(400, "OAuth state validation failed. You may close this window.")
            return

        provider_error = query.get("error", [""])[0]
        if provider_error:
            self.server.callback_error = provider_error[:80]
            self.server.result_event.set()
            self._respond(400, "WordPress.com authorization was not completed. You may close this window.")
            return

        code = query.get("code", [""])[0]
        if not code:
            self.server.callback_error = "authorization code was missing"
            self.server.result_event.set()
            self._respond(400, "Authorization code was missing. You may close this window.")
            return

        self.server.authorization_code = code
        self.server.result_event.set()
        self._respond(200, "Authorization received. You may close this window.")


def _run_authorization(*, print_url: bool = False) -> None:
    config = _load_config()
    state = secrets.token_urlsafe(32)
    authorization_url = build_authorization_url(state=state, client_id=str(config["client_id"]))

    if print_url:
        print(authorization_url)

    try:
        server = _CallbackServer(state)
    except OSError as exc:
        raise OAuthError(f"could not bind local callback at {CALLBACK_HOST}:{CALLBACK_PORT}") from exc

    thread = threading.Thread(target=server.serve_forever, name="wpcom-oauth-callback", daemon=True)
    thread.start()
    try:
        print(f"Callback listening on {CALLBACK_HOST}:{CALLBACK_PORT}{CALLBACK_PATH}")
        print("Opening WordPress.com authorization in the default browser...")
        if not webbrowser.open(authorization_url):
            print("Browser did not open. Re-run with --print-url to copy the authorization URL.")
        if not server.result_event.wait(CALLBACK_TIMEOUT_SECONDS):
            raise OAuthError("OAuth callback timed out; no token was exchanged")
        if server.callback_error:
            raise OAuthError(f"WordPress.com authorization failed: {server.callback_error}")
        if not server.authorization_code:
            raise OAuthError("OAuth callback did not contain a usable authorization code")

        stored = _token_exchange(config=config, code=server.authorization_code)
        _write_protected_json(TOKEN_PATH, stored)
        if config.get("scopes") != list(DEFAULT_SCOPES):
            upgraded_config = dict(config)
            upgraded_config["scopes"] = list(DEFAULT_SCOPES)
            _write_config(upgraded_config)
            print("OAuth configuration scopes updated locally to sites, posts, media.")
        print("OAuth authorization code exchanged and token stored with Windows DPAPI.")
        print("No WordPress.com content endpoint was called.")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _authenticated_get_json(
    *,
    endpoint: str,
    access_token: str,
    max_bytes: int,
) -> tuple[Any, int]:
    """GET JSON with the token in an Authorization header, never in the URL."""
    request = Request(
        endpoint,
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {access_token}",
            "User-Agent": "FUWA3E-Agent2-WordPress-OAuth/1.0",
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read(max_bytes).decode("utf-8"))
            status = response.status
    except HTTPError as exc:
        raise _safe_http_error(exc, f"GET {endpoint}", redactions=(access_token,)) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise OAuthError(f"GET {endpoint} failed") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise OAuthError(f"GET {endpoint} returned invalid JSON") from exc
    return payload, status


def _verify_read_only() -> int:
    config = _load_config()
    token = _load_token()
    access_token = str(token["access_token"])
    site_id = int(config["site_id"])
    site_endpoint = WORDPRESS_SITE_ENDPOINT_TEMPLATE.format(site=site_id)
    site_payload, site_status = _authenticated_get_json(
        endpoint=site_endpoint,
        access_token=access_token,
        max_bytes=128_000,
    )
    if not isinstance(site_payload, dict):
        raise OAuthError(f"GET {site_endpoint} returned an unexpected site response")

    if not _site_matches_expected(site_payload, config, token):
        site_identity_status = (
            "match"
            if _canonical_site_url(site_payload.get("URL"))
            == _canonical_site_url(config.get("site_url"))
            and str(site_payload.get("ID", "")) == str(site_id)
            else "mismatch"
        )
        print(
            f"GET {site_endpoint} HTTP {site_status}: FAIL; "
            f"site_id_url={site_identity_status}; "
            f"token_blog_id={_token_blog_id_status(token, site_id)}; "
            "CONNECTED_READ not assigned."
        )
        return 1

    user_can_manage, edit_posts, publish_posts = _site_capability_summary(site_payload)
    print(
        f"Site metadata GET HTTP {site_status}: PASS; this endpoint is public metadata "
        "and is not sufficient by itself to prove token access."
    )
    print(f"Site ID: {site_payload.get('ID', 'unknown')}")
    print(f"Site URL: {site_payload.get('URL', 'unknown')}")
    print(
        "Account permissions: "
        f"user_can_manage={user_can_manage}; edit_posts={edit_posts}; publish_posts={publish_posts}"
    )

    draft_endpoint = WORDPRESS_DRAFT_POSTS_ENDPOINT_TEMPLATE.format(site=site_id)
    draft_endpoint = f"{draft_endpoint}?{urlencode({'status': 'draft', 'context': 'edit', 'number': 1, 'fields': 'ID,site_ID,status'})}"
    draft_payload, draft_status = _authenticated_get_json(
        endpoint=draft_endpoint,
        access_token=access_token,
        max_bytes=128_000,
    )
    if not isinstance(draft_payload, dict) or not isinstance(draft_payload.get("posts"), list):
        raise OAuthError(f"GET {draft_endpoint} returned an unexpected posts response")

    draft_posts = draft_payload["posts"]
    for post in draft_posts:
        if not isinstance(post, dict):
            raise OAuthError(f"GET {draft_endpoint} returned an invalid post record")
        if str(post.get("status", "")) != "draft":
            raise OAuthError(f"GET {draft_endpoint} returned a non-draft record")
        if "site_ID" in post and str(post["site_ID"]) != str(site_id):
            raise OAuthError(f"GET {draft_endpoint} returned a post for another site")

    found = draft_payload.get("found", len(draft_posts))
    print(
        f"Authenticated draft Posts GET HTTP {draft_status}: PASS; "
        f"draft records read={len(draft_posts)}; found={found}."
    )
    print("WordPress.com CONNECTED_READ: PASS")
    print("Read-only verification completed; no content write was attempted.")
    return 0


def _prompt_client_secret() -> str | None:
    """Collect the client secret in a local masked Tkinter dialog.

    The secret is returned only to the caller in memory. The dialog never
    prints, logs, or writes the value; persistence remains the DPAPI path in
    ``_configure``.
    """
    try:
        import tkinter as tk
        from tkinter import messagebox
    except ImportError as exc:
        raise OAuthError("Tkinter is required for the Client Secret input window") from exc

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise OAuthError("could not open the Client Secret input window") from exc

    result: dict[str, str | None] = {"secret": None}
    dialog_closed = {"value": False}
    secret_var = tk.StringVar(root)

    def close_dialog() -> None:
        if dialog_closed["value"]:
            return
        dialog_closed["value"] = True
        try:
            root.destroy()
        except tk.TclError:
            # The window may already have been destroyed by the window manager.
            pass

    def cancel() -> None:
        result["secret"] = None
        close_dialog()

    def save() -> None:
        secret = secret_var.get().strip()
        if not secret:
            messagebox.showerror(
                "Client Secret",
                "Client Secret không được để trống.",
                parent=root,
            )
            secret_entry.focus_set()
            return
        result["secret"] = secret
        close_dialog()

    def paste() -> None:
        try:
            clipboard_value = root.clipboard_get()
        except tk.TclError:
            messagebox.showerror(
                "Dán Client Secret",
                "Không đọc được nội dung clipboard.",
                parent=root,
            )
            secret_entry.focus_set()
            return
        secret_var.set(clipboard_value)
        secret_entry.icursor(tk.END)
        secret_entry.focus_set()

    root.title("FUWA3E Agent 2 - WordPress.com OAuth2")
    root.resizable(False, False)
    root.protocol("WM_DELETE_WINDOW", cancel)
    root.bind("<Escape>", lambda _event: cancel())

    frame = tk.Frame(root, padx=18, pady=16)
    frame.pack(fill="both", expand=True)
    tk.Label(frame, text="Nhập WordPress.com Client Secret").pack(anchor="w")
    tk.Label(
        frame,
        text="Giá trị được che bằng dấu *; hỗ trợ Ctrl+V hoặc nút Dán.",
        fg="#555555",
    ).pack(anchor="w", pady=(4, 10))

    secret_entry = tk.Entry(frame, textvariable=secret_var, show="*", width=52)
    secret_entry.pack(fill="x")
    secret_entry.focus_set()

    buttons = tk.Frame(frame)
    buttons.pack(fill="x", pady=(14, 0))
    tk.Button(buttons, text="Dán", width=10, command=paste).pack(side="left")
    tk.Button(buttons, text="Hủy", width=10, command=cancel).pack(side="right")
    tk.Button(buttons, text="Lưu", width=10, command=save).pack(side="right", padx=(0, 8))

    root.update_idletasks()
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    window_width = root.winfo_width()
    window_height = root.winfo_height()
    root.geometry(
        f"{window_width}x{window_height}+"
        f"{max((screen_width - window_width) // 2, 0)}+"
        f"{max((screen_height - window_height) // 2, 0)}"
    )
    root.grab_set()
    try:
        root.mainloop()
    finally:
        if not dialog_closed["value"]:
            dialog_closed["value"] = True
            try:
                root.destroy()
            except tk.TclError:
                # Do not query a Tk application after it has been destroyed.
                pass
    return result["secret"]


def _configure(client_id: str) -> None:
    client_id = client_id.strip()
    if not client_id or any(character.isspace() for character in client_id):
        raise OAuthError("client_id must be a non-empty single value")
    client_secret = _prompt_client_secret()
    if client_secret is None:
        print("Configuration cancelled; no client secret was saved.")
        return
    config = {
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "site_id": EXPECTED_SITE_ID,
        "site_url": EXPECTED_SITE_URL,
        "scopes": list(DEFAULT_SCOPES),
        "authorize_endpoint": WORDPRESS_AUTHORIZE_ENDPOINT,
        "token_endpoint": WORDPRESS_TOKEN_ENDPOINT,
        "read_verification_endpoint": WORDPRESS_SITE_ENDPOINT_TEMPLATE.format(site=EXPECTED_SITE_ID),
        "draft_read_verification_endpoint": WORDPRESS_DRAFT_POSTS_ENDPOINT_TEMPLATE.format(site=EXPECTED_SITE_ID),
        "token_storage": str(TOKEN_PATH.relative_to(APP_DIR)),
    }
    _write_protected_json(CLIENT_SECRET_PATH, {"client_secret": client_secret})
    _write_config(config)
    print("Agent 2 WordPress.com OAuth configuration saved locally.")
    print(f"Redirect URI: {REDIRECT_URI}")
    print("Client secret was stored with Windows DPAPI; its value was not printed.")


def _status() -> int:
    config_exists = CONFIG_PATH.is_file()
    secret_exists = CLIENT_SECRET_PATH.is_file()
    token_exists = TOKEN_PATH.is_file()
    print(f"Config present: {'yes' if config_exists else 'no'}")
    print(f"Client secret protected file present: {'yes' if secret_exists else 'no'}")
    print(f"Access token protected file present: {'yes' if token_exists else 'no'}")
    print(f"Redirect URI: {REDIRECT_URI}")
    print(f"Target Site ID: {EXPECTED_SITE_ID}")
    print(f"Target Site URL: {EXPECTED_SITE_URL}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FUWA3E Agent 2 WordPress.com OAuth2 read-only connector")
    subparsers = parser.add_subparsers(dest="command", required=True)

    configure = subparsers.add_parser("configure", help="open a masked window to store client_id and client secret locally")
    configure.add_argument("--client-id", required=True, help="WordPress.com Application Client ID")

    authorize = subparsers.add_parser("authorize", help="run Authorization Code Flow and store encrypted token")
    authorize.add_argument("--print-url", action="store_true", help="print the authorization URL without the secret")
    authorize.add_argument("--no-browser", action="store_true", help="do not open the default browser")

    subparsers.add_parser("verify-read", help="verify the target site and authenticated draft-read access")
    subparsers.add_parser("status", help="show non-secret local connector status")

    args = parser.parse_args(argv)
    try:
        if args.command == "configure":
            _configure(args.client_id)
            return 0
        if args.command == "authorize":
            if args.no_browser:
                config = _load_config()
                state = secrets.token_urlsafe(32)
                url = build_authorization_url(state=state, client_id=str(config["client_id"]))
                print(url)
                print("Authorization URL prepared; callback server was not started.")
                return 0
            _run_authorization(print_url=args.print_url)
            return 0
        if args.command == "verify-read":
            return _verify_read_only()
        if args.command == "status":
            return _status()
        raise OAuthError("unknown command")
    except OAuthError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Cancelled; no content write was attempted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
