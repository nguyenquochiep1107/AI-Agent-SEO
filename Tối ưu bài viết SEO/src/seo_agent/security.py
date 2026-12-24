"""Security boundaries for untrusted Excel and web input."""

from __future__ import annotations

import hashlib
import ipaddress
import re
from urllib.parse import urljoin, urlsplit, urlunsplit


class UnsafeUrlError(ValueError):
    pass


_UNSAFE_LOG_VALUE = re.compile(r"(?i)(password|secret|token|api[_-]?key|authorization)\s*[:=]\s*[^\s,;]+")


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _host_is_private(hostname: str) -> bool:
    lowered = hostname.rstrip(".").lower()
    if lowered in {"localhost", "localhost.localdomain", "ip6-localhost", "ip6-loopback"}:
        return True
    if lowered.endswith((".local", ".internal", ".localhost")):
        return True
    try:
        address = ipaddress.ip_address(lowered)
    except ValueError:
        return False
    return bool(
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
        or address.is_multicast
        or address.is_unspecified
    )


def validate_public_url(
    value: str,
    *,
    base_url: str | None = None,
    allowed_hosts: set[str] | None = None,
    require_https: bool = True,
) -> str:
    """Return a normalized URL or raise for malformed/private/unsafe targets."""

    raw = str(value or "").strip()
    if not raw:
        raise UnsafeUrlError("URL trống")
    if raw.startswith("/"):
        if not base_url:
            raise UnsafeUrlError("URL tương đối cần base_url")
        raw = urljoin(base_url.rstrip("/") + "/", raw.lstrip("/"))

    parts = urlsplit(raw)
    if parts.scheme.lower() not in {"https", "http"}:
        raise UnsafeUrlError("Chỉ cho phép http/https; scheme nguy hiểm bị từ chối")
    if require_https and parts.scheme.lower() != "https":
        raise UnsafeUrlError("URL phải dùng HTTPS")
    if parts.username or parts.password:
        raise UnsafeUrlError("URL chứa credentials không được phép")
    hostname = parts.hostname
    if not hostname:
        raise UnsafeUrlError("URL thiếu hostname")
    hostname = hostname.rstrip(".").lower()
    if _host_is_private(hostname):
        raise UnsafeUrlError("Hostname/IP private, loopback hoặc reserved bị từ chối")
    if allowed_hosts and hostname not in {host.lower().rstrip(".") for host in allowed_hosts}:
        raise UnsafeUrlError(f"Hostname không nằm trong allowlist: {hostname}")
    try:
        port = parts.port
    except ValueError as exc:
        raise UnsafeUrlError("Port không hợp lệ") from exc
    if port is not None and not (1 <= port <= 65535):
        raise UnsafeUrlError("Port ngoài phạm vi")
    path = parts.path or "/"
    return urlunsplit((parts.scheme.lower(), hostname + (f":{port}" if port else ""), path, parts.query, ""))


def validate_redirect(original_url: str, final_url: str, *, allowed_hosts: set[str] | None = None) -> str:
    """Validate a redirect target without allowing a network boundary bypass."""

    original = validate_public_url(original_url, allowed_hosts=allowed_hosts)
    final = validate_public_url(final_url, allowed_hosts=allowed_hosts)
    original_host = urlsplit(original).hostname
    final_host = urlsplit(final).hostname
    if allowed_hosts is None and original_host != final_host:
        raise UnsafeUrlError("Redirect cross-domain cần allowlist rõ ràng")
    return final


def redact_secrets(value: str) -> str:
    return _UNSAFE_LOG_VALUE.sub(lambda match: f"{match.group(1)}=<redacted>", str(value))


def safe_report_value(value: object) -> str:
    text = str(value)
    text = text.replace("\x00", "")
    return redact_secrets(text)

