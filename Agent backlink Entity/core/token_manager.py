"""Metadata-only token manager for bounded read-only capability checks.

Secrets are resolved just-in-time from an environment/keyring boundary and are
never stored in project config, evidence records or audit output.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
import os
from threading import Lock
from typing import Callable, Mapping

from .models import CapabilityStatus


class TokenManagerError(ValueError):
    """Raised when token metadata is unsafe or inconsistent."""


@dataclass(frozen=True)
class TokenRef:
    ref_id: str
    provider: str
    account_id: str
    scopes: tuple[str, ...] = ()
    env_var: str | None = None
    keyring_ref: str | None = None
    expires_at: str | None = None
    revoked: bool = False

    def __post_init__(self) -> None:
        for name, value in (("ref_id", self.ref_id), ("provider", self.provider), ("account_id", self.account_id)):
            if not value.strip():
                raise TokenManagerError(f"{name} is required")
        if not self.env_var and not self.keyring_ref:
            raise TokenManagerError("a token must reference an environment variable or keyring entry")
        if self.env_var and ("=" in self.env_var or " " in self.env_var):
            raise TokenManagerError("env_var must be a variable name, not a secret value")
        if self.keyring_ref and any(secret in self.keyring_ref.lower() for secret in ("token=", "secret=", "password=")):
            raise TokenManagerError("keyring_ref cannot contain an inline secret")


@dataclass(frozen=True)
class TokenResolution:
    status: CapabilityStatus
    reason: str
    ref_id: str
    scopes: tuple[str, ...] = ()
    expires_at: str | None = None
    redacted_ref: str = ""


@dataclass(frozen=True)
class RefreshMetadata:
    expires_at: str | None
    scopes: tuple[str, ...] = ()


class _TokenHandle:
    """Transient bearer material with a redacted representation."""

    __slots__ = ("_value", "redacted_ref", "scopes")

    def __init__(self, value: str, redacted_ref: str, scopes: tuple[str, ...]) -> None:
        self._value = value
        self.redacted_ref = redacted_ref
        self.scopes = scopes

    def authorization_header(self) -> str:
        return f"Bearer {self._value}"

    def __repr__(self) -> str:
        return f"_TokenHandle(redacted_ref={self.redacted_ref!r}, scopes={self.scopes!r})"


class TokenManager:
    """Keep token metadata and resolve secret material only for one request."""

    def __init__(self) -> None:
        self._records: dict[str, TokenRef] = {}
        self._locks: dict[str, Lock] = {}
        self._guard = Lock()

    def register(self, token_ref: TokenRef) -> None:
        with self._guard:
            if token_ref.ref_id in self._records:
                raise TokenManagerError(f"duplicate token ref {token_ref.ref_id!r}")
            self._records[token_ref.ref_id] = token_ref
            self._locks[token_ref.ref_id] = Lock()

    def get(self, ref_id: str) -> TokenRef:
        try:
            return self._records[ref_id]
        except KeyError as exc:
            raise TokenManagerError(f"unknown token ref {ref_id!r}") from exc

    def revoke(self, ref_id: str) -> TokenResolution:
        with self._guard:
            record = self.get(ref_id)
            self._records[ref_id] = replace(record, revoked=True)
        return self._resolution(self._records[ref_id], CapabilityStatus.NEEDS_REVIEW, "TOKEN_REVOKED")

    def resolve(self, ref_id: str, environ: Mapping[str, str] | None = None) -> tuple[TokenResolution, _TokenHandle | None]:
        record = self.get(ref_id)
        if record.revoked:
            return self._resolution(record, CapabilityStatus.NEEDS_REVIEW, "TOKEN_REVOKED"), None
        if _is_expired(record.expires_at):
            return self._resolution(record, CapabilityStatus.NEEDS_REVIEW, "TOKEN_EXPIRED"), None
        if record.keyring_ref:
            return self._resolution(record, CapabilityStatus.NEEDS_REVIEW, "KEYRING_LOOKUP_REQUIRED"), None
        values = environ if environ is not None else os.environ
        secret = values.get(record.env_var or "")
        if not secret:
            return self._resolution(record, CapabilityStatus.NEEDS_REVIEW, "TOKEN_MISSING"), None
        return self._resolution(record, CapabilityStatus.SUPPORTED, "TOKEN_RESOLVED"), _TokenHandle(
            secret, self._redacted_ref(record), record.scopes
        )

    def refresh(self, ref_id: str, refresher: Callable[[TokenRef], RefreshMetadata]) -> TokenResolution:
        """Refresh metadata under a per-reference single-flight lock.

        The callback must rotate the secret in the external env/keyring boundary;
        this method only records expiry/scope metadata and never stores a token.
        """
        lock = self._locks.get(ref_id)
        if lock is None:
            raise TokenManagerError(f"unknown token ref {ref_id!r}")
        with lock:
            current = self.get(ref_id)
            metadata = refresher(current)
            if not isinstance(metadata, RefreshMetadata):
                raise TokenManagerError("refresher must return RefreshMetadata")
            updated = replace(current, expires_at=metadata.expires_at, scopes=metadata.scopes, revoked=False)
            with self._guard:
                self._records[ref_id] = updated
            return self._resolution(updated, CapabilityStatus.SUPPORTED, "TOKEN_METADATA_REFRESHED")

    def inventory(self) -> tuple[TokenResolution, ...]:
        return tuple(self._resolution(record, CapabilityStatus.NEEDS_REVIEW, "METADATA_ONLY") for record in self._records.values())

    @staticmethod
    def _redacted_ref(record: TokenRef) -> str:
        source = record.env_var or record.keyring_ref or record.ref_id
        return f"{record.provider}:{record.account_id}:{source}"

    @classmethod
    def _resolution(cls, record: TokenRef, status: CapabilityStatus, reason: str) -> TokenResolution:
        return TokenResolution(status, reason, record.ref_id, record.scopes, record.expires_at, cls._redacted_ref(record))


def _is_expired(value: str | None) -> bool:
    if not value:
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return True
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed <= datetime.now(timezone.utc)
