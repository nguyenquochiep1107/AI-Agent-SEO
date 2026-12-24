"""Bounded GET-only HTTP boundary with mock transport support."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any, Mapping, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .models import CapabilityStatus


class ReadOnlyViolation(ValueError):
    """Raised for a non-GET or unsafe endpoint request."""


class ReadOnlyTransportError(RuntimeError):
    """Raised when a transport cannot complete a bounded GET."""


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes = b""
    url: str = ""


@dataclass(frozen=True)
class ReadOnlyResult:
    status: CapabilityStatus
    reason: str
    url: str
    http_status: int | None = None
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes = b""
    attempts: int = 0
    error_kind: str | None = None
    rate_limit: Mapping[str, str] = field(default_factory=dict)

    def json(self) -> Any:
        if self.status != CapabilityStatus.SUPPORTED:
            raise ReadOnlyTransportError("response is not a supported JSON response")
        try:
            return json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ReadOnlyTransportError("response body is not valid JSON") from exc


class ReadOnlyTransport(Protocol):
    def request(self, method: str, url: str, headers: Mapping[str, str], timeout: float) -> HttpResponse: ...


class UrllibReadOnlyTransport:
    """Opt-in GET transport; it has no write method."""

    def request(self, method: str, url: str, headers: Mapping[str, str], timeout: float) -> HttpResponse:
        if method.upper() != "GET":
            raise ReadOnlyViolation("read-only transport only permits GET")
        request = Request(url, headers=dict(headers), method="GET")
        try:
            with build_opener(_NoRedirectHandler).open(request, timeout=timeout) as response:  # noqa: S310 - host/HTTPS checks happen in the client.
                return HttpResponse(response.status, dict(response.headers.items()), response.read(), response.geturl())
        except HTTPError as exc:
            return HttpResponse(exc.code, dict(exc.headers.items()) if exc.headers else {}, exc.read(), url)
        except (URLError, TimeoutError, OSError) as exc:
            raise ReadOnlyTransportError(str(exc)) from exc


class MockReadOnlyTransport:
    """Deterministic transport used by Phase 4 contract/eval tests."""

    def __init__(self, responses: Mapping[str, HttpResponse | list[HttpResponse]]) -> None:
        self._responses = {url: list(value) if isinstance(value, list) else [value] for url, value in responses.items()}
        self.requests: list[tuple[str, str, Mapping[str, str], float]] = []

    def request(self, method: str, url: str, headers: Mapping[str, str], timeout: float) -> HttpResponse:
        if method.upper() != "GET":
            raise ReadOnlyViolation("mock read-only transport only permits GET")
        recorded_headers = {
            key: "[REDACTED]" if key.lower() == "authorization" else value
            for key, value in headers.items()
        }
        self.requests.append((method.upper(), url, recorded_headers, timeout))
        values = self._responses.get(url)
        if not values:
            raise ReadOnlyTransportError(f"no mock response registered for {url}")
        return values.pop(0) if len(values) > 1 else values[0]


class ReadOnlyHttpClient:
    def __init__(
        self,
        allowed_hosts: set[str] | frozenset[str],
        transport: ReadOnlyTransport,
        timeout_seconds: float = 10.0,
        max_requests: int = 20,
        max_retries: int = 1,
    ) -> None:
        if timeout_seconds <= 0 or max_requests < 1 or max_retries < 0:
            raise ValueError("timeout, request budget and retry count must be positive")
        self.allowed_hosts = frozenset(host.lower().rstrip(".") for host in allowed_hosts)
        self.transport = transport
        self.timeout_seconds = timeout_seconds
        self.max_requests = max_requests
        self.max_retries = max_retries
        self.request_count = 0

    def request(self, method: str, url: str, headers: Mapping[str, str] | None = None) -> ReadOnlyResult:
        if method.upper() != "GET":
            raise ReadOnlyViolation("read-only HTTP client only permits GET")
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().rstrip(".")
        if parsed.scheme != "https" or not host or host not in self.allowed_hosts:
            raise ReadOnlyViolation("endpoint must be HTTPS and on the verified host allowlist")
        request_headers = {key: value for key, value in (headers or {}).items() if key.lower() != "authorization"}
        if headers:
            for key, value in headers.items():
                if key.lower() == "authorization":
                    request_headers["Authorization"] = value
                    break
        last_error: ReadOnlyResult | None = None
        for attempt in range(1, self.max_retries + 2):
            if self.request_count >= self.max_requests:
                return ReadOnlyResult(CapabilityStatus.NEEDS_REVIEW, "READ_BUDGET_EXCEEDED", url, attempts=attempt - 1, error_kind="BUDGET")
            self.request_count += 1
            try:
                response = self.transport.request("GET", url, request_headers, self.timeout_seconds)
            except ReadOnlyTransportError as exc:
                last_error = ReadOnlyResult(CapabilityStatus.NEEDS_REVIEW, "READ_TRANSPORT_ERROR", url, attempts=attempt, error_kind="TRANSPORT")
                if attempt <= self.max_retries:
                    continue
                return last_error
            result = self._classify(url, response, attempt)
            if response.status_code in {429, 500, 502, 503, 504} and attempt <= self.max_retries:
                last_error = result
                continue
            return result
        return last_error or ReadOnlyResult(CapabilityStatus.NEEDS_REVIEW, "READ_UNKNOWN", url)

    def get_json(self, url: str, headers: Mapping[str, str] | None = None) -> tuple[ReadOnlyResult, Any | None]:
        result = self.request("GET", url, headers)
        if result.status != CapabilityStatus.SUPPORTED:
            return result, None
        try:
            return result, result.json()
        except ReadOnlyTransportError:
            return ReadOnlyResult(CapabilityStatus.NEEDS_REVIEW, "INVALID_JSON", url, result.http_status, result.headers, result.body, result.attempts, "VALIDATION", result.rate_limit), None

    @staticmethod
    def _classify(url: str, response: HttpResponse, attempts: int) -> ReadOnlyResult:
        code = response.status_code
        if 200 <= code < 300:
            status, reason, kind = CapabilityStatus.SUPPORTED, "GET_OK", None
        elif code == 401:
            status, reason, kind = CapabilityStatus.NEEDS_REVIEW, "AUTH_REQUIRED_OR_EXPIRED", "AUTH"
        elif code == 403:
            status, reason, kind = CapabilityStatus.NEEDS_REVIEW, "PERMISSION_DENIED", "PERMISSION"
        elif code == 404:
            status, reason, kind = CapabilityStatus.NEEDS_REVIEW, "READ_NOT_FOUND", "NOT_FOUND"
        elif code == 429:
            status, reason, kind = CapabilityStatus.NEEDS_REVIEW, "RATE_LIMITED", "RATE_LIMIT"
        elif code >= 500:
            status, reason, kind = CapabilityStatus.NEEDS_REVIEW, "REMOTE_SERVER_ERROR", "TRANSPORT"
        else:
            status, reason, kind = CapabilityStatus.NEEDS_REVIEW, "REMOTE_HTTP_ERROR", "HTTP"
        rate_limit = {key: value for key, value in response.headers.items() if key.lower().startswith("x-rate-limit") or key.lower() == "retry-after"}
        return ReadOnlyResult(status, reason, url, code, dict(response.headers), response.body, attempts, kind, rate_limit)


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req: Request, fp: Any, code: int, msg: str, headers: Mapping[str, str], newurl: str) -> None:
        raise ReadOnlyTransportError("redirects are not followed by the read-only client")
