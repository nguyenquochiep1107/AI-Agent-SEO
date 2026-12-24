"""Bounded, SSRF-aware target verification with injectable transport."""

from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import re
import socket
from typing import Callable, Mapping, Protocol
from urllib.parse import urljoin, urlsplit
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .models import canonical_hash
from .target_registry import TargetRegistryError, normalize_target_url


class TargetTransport(Protocol):
    def get(self, url: str, timeout_seconds: float) -> "HttpResponse": ...


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    url: str
    headers: Mapping[str, str]
    body: str = ""


@dataclass(frozen=True)
class TargetVerification:
    input_url: str
    final_url: str | None
    status: str
    http_status: int | None
    canonical_url: str | None = None
    noindex: bool = False
    evidence: tuple[str, ...] = ()
    reason: str = ""
    skill_id: str = "S04"
    skill_version: str = "0.1.0"
    guard_refs: tuple[str, ...] = ("core/target_registry.py", "core/target_verifier.py")
    input_hash: str = ""

    def __post_init__(self) -> None:
        if not self.input_hash:
            object.__setattr__(self, "input_hash", canonical_hash({"input_url": self.input_url}))


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, new):  # type: ignore[override]
        return None


class UrllibTransport:
    def __init__(self, user_agent: str = "SocialBacklinkEntityAgent/0.1") -> None:
        self.user_agent = user_agent
        self.opener = build_opener(_NoRedirectHandler())

    def get(self, url: str, timeout_seconds: float) -> HttpResponse:
        request = Request(url, headers={"User-Agent": self.user_agent, "Accept": "text/html,application/xhtml+xml"}, method="GET")
        try:
            response = self.opener.open(request, timeout=timeout_seconds)
        except HTTPError as error:
            body = error.read(512_000).decode("utf-8", errors="replace")
            return HttpResponse(error.code, error.geturl(), dict(error.headers.items()), body)
        with response:
            body = response.read(512_000).decode("utf-8", errors="replace")
            return HttpResponse(response.status, response.geturl(), dict(response.headers.items()), body)


class TargetVerifier:
    def __init__(
        self,
        allowed_domains: tuple[str, ...] = ("fuwa.com.vn",),
        transport: TargetTransport | None = None,
        dns_resolver: Callable[[str], list[str]] | None = None,
        timeout_seconds: float = 8.0,
        max_redirects: int = 5,
    ) -> None:
        self.allowed_domains = allowed_domains
        self.transport = transport or UrllibTransport()
        self.dns_resolver = dns_resolver or self._resolve_dns
        self.timeout_seconds = timeout_seconds
        self.max_redirects = max_redirects

    def verify(self, url: str) -> TargetVerification:
        try:
            current = normalize_target_url(url, self.allowed_domains)
        except TargetRegistryError as exc:
            return TargetVerification(url, None, "INVALID_TARGET", None, reason=str(exc))
        visited: list[str] = []
        try:
            for _ in range(self.max_redirects + 1):
                self._guard_host(current)
                if current in visited:
                    return TargetVerification(url, current, "REDIRECT_LOOP", None, evidence=tuple(visited), reason="redirect loop")
                visited.append(current)
                response = self.transport.get(current, self.timeout_seconds)
                if 300 <= response.status_code < 400:
                    location = self._header(response.headers, "location")
                    if not location:
                        return TargetVerification(url, current, "REDIRECT_WITHOUT_LOCATION", response.status_code, evidence=tuple(visited), reason="redirect has no Location")
                    try:
                        current = normalize_target_url(urljoin(current, location), self.allowed_domains)
                    except TargetRegistryError as exc:
                        return TargetVerification(url, current, "REDIRECT_OUTSIDE_ALLOWLIST", response.status_code, evidence=tuple(visited), reason=str(exc))
                    continue
                noindex = self._is_noindex(response.headers, response.body)
                canonical = self._canonical(response.body, current)
                if response.status_code >= 500:
                    status = "SERVER_ERROR"
                elif response.status_code >= 400:
                    status = "HTTP_ERROR"
                elif self._looks_soft_404(response.body):
                    status = "SOFT_404"
                elif noindex:
                    status = "VERIFIED_NOINDEX"
                else:
                    status = "VERIFIED"
                return TargetVerification(url, response.url, status, response.status_code, canonical, noindex, tuple(visited), reason="verified" if status.startswith("VERIFIED") else status.lower())
            return TargetVerification(url, current, "REDIRECT_LIMIT", None, evidence=tuple(visited), reason="redirect limit exceeded")
        except (TimeoutError, socket.timeout) as exc:
            return TargetVerification(url, current, "TIMEOUT", None, evidence=tuple(visited), reason=str(exc))
        except TargetRegistryError as exc:
            return TargetVerification(url, current, "SSRF_BLOCKED", None, evidence=tuple(visited), reason=str(exc))
        except OSError as exc:
            return TargetVerification(url, current, "TRANSPORT_ERROR", None, evidence=tuple(visited), reason=type(exc).__name__)

    def _guard_host(self, url: str) -> None:
        hostname = (urlsplit(url).hostname or "").lower()
        if not hostname:
            raise TargetRegistryError("target host is missing")
        for address in self.dns_resolver(hostname):
            parsed = ipaddress.ip_address(address)
            if parsed.is_private or parsed.is_loopback or parsed.is_link_local or parsed.is_unspecified or parsed.is_reserved or parsed.is_multicast:
                raise TargetRegistryError("target resolves to a disallowed private/reserved address")

    @staticmethod
    def _resolve_dns(hostname: str) -> list[str]:
        return sorted({item[4][0] for item in socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)})

    @staticmethod
    def _header(headers: Mapping[str, str], name: str) -> str | None:
        lowered = name.lower()
        for key, value in headers.items():
            if key.lower() == lowered:
                return value
        return None

    @classmethod
    def _is_noindex(cls, headers: Mapping[str, str], body: str) -> bool:
        xrobots = cls._header(headers, "x-robots-tag") or ""
        return bool(re.search(r"\bnoindex\b", xrobots, re.I) or re.search(r"<meta[^>]+name=[\"']robots[\"'][^>]+content=[\"'][^\"']*noindex", body, re.I))

    @staticmethod
    def _canonical(body: str, current_url: str) -> str | None:
        match = re.search(r"<link[^>]+rel=[\"'][^\"']*canonical[^\"']*[\"'][^>]+href=[\"']([^\"']+)", body, re.I)
        return urljoin(current_url, match.group(1)) if match else None

    @staticmethod
    def _looks_soft_404(body: str) -> bool:
        sample = re.sub(r"<[^>]+>", " ", body).lower()
        return bool(re.search(r"\b(page|content)\s+not\s+found\b|\b404\s+not\s+found\b", sample))
