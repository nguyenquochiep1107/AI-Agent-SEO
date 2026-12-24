"""Dated official policy evidence and freshness gating for S16."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable
from urllib.parse import urlparse

from .models import ALLOWED_PLATFORMS, CapabilityStatus, canonical_hash


@dataclass(frozen=True)
class PolicySnapshot:
    platform: str
    placement_id: str
    official_sources: tuple[str, ...]
    checked_at: str
    fresh_until: str | None
    rules: tuple[str, ...]
    verdict: str
    policy_hash: str
    evidence_refs: tuple[str, ...] = ()
    reason_codes: tuple[str, ...] = ()
    skill_id: str = "S16"
    skill_version: str = "0.1.0"


class PolicySnapshotBuilder:
    def build(
        self,
        platform: str,
        placement_id: str,
        official_sources: Iterable[str],
        checked_at: str,
        fresh_until: str | None,
        rules: Iterable[str],
        evidence_refs: Iterable[str] = (),
    ) -> PolicySnapshot:
        sources = tuple(sorted(set(official_sources)))
        normalized_rules = tuple(sorted(set(rule.strip() for rule in rules if rule.strip())))
        refs = tuple(sorted(set(evidence_refs)))
        reasons: list[str] = []
        if platform not in ALLOWED_PLATFORMS:
            verdict = "BLOCKED"
            reasons.append("PLATFORM_NOT_ALLOWLISTED")
        else:
            for source in sources:
                parsed = urlparse(source)
                if parsed.scheme != "https" or not parsed.netloc:
                    reasons.append("OFFICIAL_SOURCE_NOT_HTTPS")
            if not sources:
                reasons.append("OFFICIAL_POLICY_SOURCE_MISSING")
            if not normalized_rules:
                reasons.append("POLICY_RULES_MISSING")
            if not _is_fresh(fresh_until):
                reasons.append("POLICY_STALE_OR_MISSING_EXPIRY")
            verdict = "PASS" if not reasons else "NEEDS_REVIEW"
        payload = {
            "platform": platform,
            "placement_id": placement_id,
            "official_sources": sources,
            "checked_at": checked_at,
            "fresh_until": fresh_until,
            "rules": normalized_rules,
            "evidence_refs": refs,
            "verdict": verdict,
            "reason_codes": tuple(sorted(set(reasons))),
        }
        return PolicySnapshot(platform, placement_id, sources, checked_at, fresh_until, normalized_rules, verdict, canonical_hash(payload), refs, tuple(sorted(set(reasons))))


def _is_fresh(fresh_until: str | None) -> bool:
    if not fresh_until:
        return False
    try:
        value = datetime.fromisoformat(fresh_until.replace("Z", "+00:00"))
    except ValueError:
        return False
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value > datetime.now(timezone.utc)
