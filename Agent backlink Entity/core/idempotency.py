"""Stable instance and idempotency key helpers."""

from __future__ import annotations

from typing import Any, Mapping

from .models import canonical_hash


def make_instance_id(plan_key: Mapping[str, Any]) -> str:
    """Create a deterministic instance ID from the complete plan identity."""

    return f"inst_{canonical_hash(dict(plan_key))[:24]}"


def make_idempotency_key(instance_id: str, revision: int, payload_hash: str) -> str:
    if not instance_id or revision < 1 or not payload_hash:
        raise ValueError("instance_id, positive revision and payload_hash are required")
    return f"idem_{canonical_hash({'instance_id': instance_id, 'revision': revision, 'payload_hash': payload_hash})[:32]}"


def make_plan_key(
    campaign_id: str,
    platform: str,
    account_id: str,
    placement_id: str,
    angle_id: str,
    target_id: str | None,
) -> dict[str, Any]:
    return {
        "campaign_id": campaign_id,
        "platform": platform,
        "account_id": account_id,
        "placement_id": placement_id,
        "angle_id": angle_id,
        "target_id": target_id,
    }
