"""Owner-approved target URL registry with no implicit target creation."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit


class TargetRegistryError(ValueError):
    """Raised when a target is outside the owner-approved URL policy."""


@dataclass(frozen=True)
class RegisteredTarget:
    target_id: str
    input_url: str
    topic: str
    link_policy: str
    normalized_url: str = ""
    status: str = "UNVERIFIED"
    evidence_refs: tuple[str, ...] = ()


class TargetRegistry:
    def __init__(self, allowed_domains: tuple[str, ...] = ("fuwa.com.vn",)) -> None:
        self.allowed_domains = tuple(domain.lower().lstrip(".") for domain in allowed_domains)
        self._targets: dict[str, RegisteredTarget] = {}

    def register(self, target: RegisteredTarget) -> RegisteredTarget:
        normalized = normalize_target_url(target.input_url, self.allowed_domains)
        if target.target_id in self._targets and self._targets[target.target_id].normalized_url != normalized:
            raise TargetRegistryError("target ID cannot be silently reassigned")
        stored = RegisteredTarget(
            target_id=target.target_id,
            input_url=target.input_url,
            topic=target.topic,
            link_policy=target.link_policy,
            normalized_url=normalized,
            status=target.status,
            evidence_refs=target.evidence_refs,
        )
        self._targets[target.target_id] = stored
        return stored

    def get(self, target_id: str) -> RegisteredTarget:
        try:
            return self._targets[target_id]
        except KeyError as exc:
            raise TargetRegistryError(f"unknown target: {target_id}") from exc

    def all(self) -> tuple[RegisteredTarget, ...]:
        return tuple(self._targets[key] for key in sorted(self._targets))


def normalize_target_url(url: str, allowed_domains: tuple[str, ...] = ("fuwa.com.vn",)) -> str:
    if not isinstance(url, str) or not url.strip():
        raise TargetRegistryError("target URL is required")
    parts = urlsplit(url.strip())
    if parts.scheme.lower() != "https":
        raise TargetRegistryError("target URL must use HTTPS")
    if parts.username or parts.password:
        raise TargetRegistryError("target URL cannot contain credentials")
    hostname = (parts.hostname or "").lower().rstrip(".")
    domains = tuple(domain.lower().lstrip(".") for domain in allowed_domains)
    if not any(hostname == domain or hostname.endswith("." + domain) for domain in domains):
        raise TargetRegistryError(f"target host {hostname!r} is outside the approved domain allowlist")
    port = parts.port
    if port not in (None, 443):
        raise TargetRegistryError("target URL may only use the default HTTPS port")
    path = parts.path or "/"
    return urlunsplit(("https", hostname, path, parts.query, ""))
