"""Common content package and six platform-specific local renderers."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Mapping

from .angle_planner import AnglePlan
from .brand_knowledge import BrandSnapshot
from .models import ALLOWED_PLATFORMS, canonical_hash
from .media_production import MediaRequest


PLATFORM_SKILLS = {
    "pinterest": "S06",
    "linkedin": "S07",
    "threads": "S08",
    "x": "S09",
    "tumblr": "S10",
    "band": "S11",
}


class ContentContractError(ValueError):
    """Raised when content cannot form a safe local package."""


@dataclass(frozen=True)
class ContentRequest:
    instance_id: str
    revision: int
    platform: str
    brand_snapshot: BrandSnapshot
    angle: AnglePlan
    text: str
    title: str = ""
    alt_text: str = ""
    target_url: str | None = None
    link_mode: str = "NO_LINK"
    media: tuple[MediaRequest, ...] = ()
    tags: tuple[str, ...] = ()
    claims_used: tuple[str, ...] = ()
    disclosure: str | None = None
    band_rules_approved: bool = False


@dataclass(frozen=True)
class ContentPackage:
    instance_id: str
    revision: int
    platform: str
    skill_id: str
    skill_version: str
    title: str
    text: str
    structured_payload: Mapping[str, Any]
    target_url: str | None
    link_mode: str
    link_count: int
    media: tuple[MediaRequest, ...]
    tags: tuple[str, ...]
    claims_used: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    disclosure: str
    input_hash: str
    content_hash: str

    def markdown_preview(self) -> str:
        """Return a local human-review preview; it never invokes a publisher."""
        lines = [f"# {self.title or self.platform}", "", self.text.strip(), ""]
        lines.append(f"Platform: {self.platform}")
        lines.append(f"Skill: {self.skill_id}@{self.skill_version}")
        lines.append(f"Revision: {self.revision}")
        lines.append(f"Target link count: {self.link_count}")
        if self.target_url:
            lines.append(f"Target URL: {self.target_url}")
        if self.tags:
            lines.append("Tags: " + ", ".join(self.tags))
        lines.append("Disclosure: " + self.disclosure)
        lines.append("Content hash: " + self.content_hash)
        return "\n".join(lines) + "\n"


class ContentRenderer:
    def render(self, request: ContentRequest) -> ContentPackage:
        self._validate_request(request)
        disclosure = (request.disclosure or request.brand_snapshot.disclosure).strip()
        text = request.text.strip()
        title = request.title.strip()
        fields: dict[str, Any]
        if request.platform == "pinterest":
            fields = {"title": title, "description": text, "alt_text": request.alt_text.strip(), "link": request.target_url}
        elif request.platform == "linkedin":
            fields = {"text": f"{text}\n\n{disclosure}".strip()}
        elif request.platform == "threads":
            fields = {"text": text}
        elif request.platform == "x":
            fields = {"text": text}
        elif request.platform == "tumblr":
            fields = {"blocks": [{"type": "text", "text": text}], "tags": list(request.tags), "alt_text": request.alt_text.strip()}
        else:
            fields = {"text": f"{text}\n\n{disclosure}".strip(), "community_disclosure": disclosure}
        link_count = _count_target_link(fields, request.target_url)
        payload = {
            "platform": request.platform,
            "title": title,
            "text": text,
            "structured_payload": fields,
            "target_url": request.target_url,
            "link_mode": request.link_mode,
            "media": [{"path": media.path, "alt_text": media.alt_text, "media_id": media.media_id} for media in request.media],
            "tags": request.tags,
            "claims_used": request.claims_used,
            "disclosure": disclosure,
        }
        input_hash = canonical_hash({"instance_id": request.instance_id, "revision": request.revision, "platform": request.platform, "angle_id": request.angle.angle_id, "brand_snapshot": request.brand_snapshot.snapshot_hash})
        content_hash = canonical_hash(payload)
        return ContentPackage(request.instance_id, request.revision, request.platform, PLATFORM_SKILLS[request.platform], "0.1.0", title, text, fields, request.target_url, request.link_mode, link_count, request.media, request.tags, request.claims_used, tuple(sorted(request.brand_snapshot.evidence_refs)), disclosure, input_hash, content_hash)

    @staticmethod
    def _validate_request(request: ContentRequest) -> None:
        if request.platform not in ALLOWED_PLATFORMS:
            raise ContentContractError(f"platform {request.platform!r} is outside the six-platform allowlist")
        if request.revision < 1 or not request.instance_id.strip():
            raise ContentContractError("instance_id and positive revision are required")
        if request.angle.platform != request.platform:
            raise ContentContractError("angle platform does not match content platform")
        if not request.text.strip():
            raise ContentContractError("content text is required")
        if request.link_mode not in {"NO_LINK", "OPTIONAL"}:
            raise ContentContractError("link_mode must be NO_LINK or OPTIONAL")
        if request.link_mode == "NO_LINK" and request.target_url:
            raise ContentContractError("NO_LINK package cannot carry a target URL")
        if request.claims_used and not set(request.claims_used).issubset(request.brand_snapshot.claim_refs):
            raise ContentContractError("content uses a claim without evidence-backed brand reference")
        if request.platform == "band" and not request.band_rules_approved:
            raise ContentContractError("BAND content is conditional until group rules are approved")
        if request.platform == "pinterest" and not request.alt_text.strip():
            raise ContentContractError("Pinterest package requires alt text")


def _count_target_link(payload: Any, target_url: str | None) -> int:
    if not target_url:
        return 0
    count = 0

    def walk(value: Any, key: str | None = None) -> None:
        nonlocal count
        if key == "target_url" or key == "link":
            return
        if isinstance(value, Mapping):
            for child_key, child in value.items():
                walk(child, str(child_key))
        elif isinstance(value, (list, tuple)):
            for child in value:
                walk(child)
        elif isinstance(value, str):
            count += value.count(target_url)

    walk(payload)
    return count + 1
