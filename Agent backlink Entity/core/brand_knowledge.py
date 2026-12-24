"""Versioned evidence-backed brand/entity snapshots."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .models import canonical_hash


class BrandKnowledgeError(ValueError):
    """Raised when a brand claim cannot be supported by evidence."""


@dataclass(frozen=True)
class BrandClaim:
    claim_id: str
    text: str
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True)
class BrandSnapshot:
    snapshot_id: str
    snapshot_hash: str
    entity_id: str
    brand: str
    official_url: str
    language: str
    description: str
    claims: tuple[BrandClaim, ...]
    disclosure: str
    status: str
    skill_id: str = "S02"
    skill_version: str = "0.1.0"

    @property
    def claim_refs(self) -> frozenset[str]:
        return frozenset(claim.claim_id for claim in self.claims)

    @property
    def evidence_refs(self) -> frozenset[str]:
        return frozenset(evidence_id for claim in self.claims for evidence_id in claim.evidence_ids)


def build_brand_snapshot(
    config: Mapping[str, Any],
    evidence_ids: set[str] | frozenset[str] = frozenset(),
    snapshot_id: str | None = None,
) -> BrandSnapshot:
    """Build a snapshot; unsupported claims fail closed."""

    entity_id = _required(config.get("entity_id"), "entity_id")
    brand = _required(config.get("brand"), "brand")
    official_url = _required(config.get("official_url"), "official_url")
    language = _required(config.get("language", "vi"), "language")
    description = str(config.get("description", ""))
    disclosure = str(config.get("disclosure", f"Nội dung do {brand} cung cấp."))
    claims: list[BrandClaim] = []
    for item in config.get("claims", []) or []:
        if not isinstance(item, Mapping):
            raise BrandKnowledgeError("each claim must be an object")
        claim_id = _required(item.get("claim_id"), "claim_id")
        text = _required(item.get("text"), f"claim {claim_id} text")
        refs = tuple(str(ref) for ref in item.get("evidence_ids", ()) if str(ref).strip())
        if not refs:
            raise BrandKnowledgeError(f"claim {claim_id} has no evidence")
        missing = [ref for ref in refs if ref not in evidence_ids]
        if missing:
            raise BrandKnowledgeError(f"claim {claim_id} references missing evidence: {', '.join(missing)}")
        claims.append(BrandClaim(claim_id, text, refs))
    payload = {
        "entity_id": entity_id,
        "brand": brand,
        "official_url": official_url,
        "language": language,
        "description": description,
        "claims": [{"claim_id": c.claim_id, "text": c.text, "evidence_ids": c.evidence_ids} for c in claims],
        "disclosure": disclosure,
    }
    content_hash = canonical_hash(payload)
    return BrandSnapshot(
        snapshot_id=snapshot_id or f"brand_{content_hash[:20]}",
        snapshot_hash=content_hash,
        entity_id=entity_id,
        brand=brand,
        official_url=official_url,
        language=language,
        description=description,
        claims=tuple(claims),
        disclosure=disclosure,
        status="PASS",
    )


def _required(value: Any, field_name: str) -> str:
    if value is None or not str(value).strip():
        raise BrandKnowledgeError(f"{field_name} is required")
    return str(value).strip()
