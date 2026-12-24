"""Deterministic, evidence-aware content angle planning."""

from __future__ import annotations

from dataclasses import dataclass

from .idempotency import make_plan_key
from .models import canonical_hash


@dataclass(frozen=True)
class AngleRequest:
    target_id: str
    platform: str
    placement_id: str
    audience: str
    purpose: str
    format: str
    evidence_id: str | None = None
    link_optional: bool = True


@dataclass(frozen=True)
class AnglePlan:
    angle_id: str
    target_id: str
    platform: str
    audience: str
    purpose: str
    format: str
    evidence_id: str | None
    link_optional: bool
    utility_statement: str
    skill_id: str = "S05"
    skill_version: str = "0.1.0"
    guard_refs: tuple[str, ...] = ("core/angle_planner.py", "core/models.py")
    input_hash: str = ""

    def __post_init__(self) -> None:
        if not self.input_hash:
            object.__setattr__(self, "input_hash", canonical_hash({"target_id": self.target_id, "platform": self.platform, "audience": self.audience, "purpose": self.purpose, "format": self.format, "evidence_id": self.evidence_id}))


class AnglePlanner:
    def plan(self, request: AngleRequest) -> AnglePlan:
        for name, value in (("target_id", request.target_id), ("platform", request.platform), ("placement_id", request.placement_id), ("audience", request.audience), ("purpose", request.purpose), ("format", request.format)):
            if not value or not value.strip():
                raise ValueError(f"{name} is required")
        key = make_plan_key("angle", request.platform, request.placement_id, request.placement_id, request.purpose, request.target_id)
        angle_id = f"angle_{canonical_hash({**key, 'audience': request.audience, 'format': request.format})[:20]}"
        utility = f"Giải quyết nhu cầu {request.purpose.strip()} cho {request.audience.strip()} bằng định dạng {request.format.strip()}, hữu ích ngay cả khi bỏ liên kết."
        return AnglePlan(angle_id, request.target_id, request.platform, request.audience.strip(), request.purpose.strip(), request.format.strip(), request.evidence_id, request.link_optional, utility)
