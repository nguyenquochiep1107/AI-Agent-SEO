"""Local draft package, JSON/Markdown preview and media manifest contracts."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
import json
from pathlib import Path
import sqlite3
from typing import Any, Mapping, Sequence

from .content_engine import ContentPackage
from .content_qa import QAReport
from .models import canonical_hash, iso_utc


class DraftPackageError(ValueError):
    """Raised when a local draft package violates its contract."""


class DraftKind(str, Enum):
    LOCAL_DRAFT = "LOCAL_DRAFT"
    NATIVE_DRAFT = "NATIVE_DRAFT"
    CONTAINER = "CONTAINER"
    SCHEDULED_POST = "SCHEDULED_POST"


@dataclass(frozen=True)
class DraftPackage:
    package_id: str
    instance_id: str
    revision: int
    platform: str
    account_id: str
    placement_id: str
    owner: str
    payload: Mapping[str, Any]
    payload_hash: str
    content_hash: str
    qa_status: str
    qa_report: Mapping[str, Any]
    target_url: str | None = None
    link_mode: str = "NO_LINK"
    disclosure: str = ""
    media_manifest: tuple[Mapping[str, Any], ...] = ()
    scheduled_at: str | None = None
    draft_kind: str = DraftKind.LOCAL_DRAFT.value
    created_at: str = field(default_factory=iso_utc)
    package_hash: str = ""

    def __post_init__(self) -> None:
        if not self.package_id.strip() or not self.instance_id.strip():
            raise DraftPackageError("package_id and instance_id are required")
        if self.revision < 1:
            raise DraftPackageError("revision must be positive")
        if self.draft_kind not in {kind.value for kind in DraftKind}:
            raise DraftPackageError(f"unknown draft kind {self.draft_kind!r}")
        expected_payload_hash = canonical_hash(dict(self.payload))
        if self.payload_hash != expected_payload_hash:
            raise DraftPackageError("payload_hash does not match payload")
        if self.draft_kind == DraftKind.SCHEDULED_POST.value and not self.scheduled_at:
            raise DraftPackageError("local scheduled post requires scheduled_at")
        if self.package_hash:
            if self.package_hash != canonical_hash(self.to_dict(include_hash=False)):
                raise DraftPackageError("package_hash does not match package")
        else:
            object.__setattr__(self, "package_hash", canonical_hash(self.to_dict(include_hash=False)))

    @classmethod
    def from_content_package(
        cls,
        package: ContentPackage,
        qa_report: QAReport,
        account_id: str,
        placement_id: str,
        owner: str,
        media_manifest: Sequence[Mapping[str, Any]] = (),
        draft_kind: DraftKind = DraftKind.LOCAL_DRAFT,
        scheduled_at: str | None = None,
    ) -> "DraftPackage":
        payload = {
            "platform": package.platform,
            "title": package.title,
            "text": package.text,
            "structured_payload": package.structured_payload,
            "target_url": package.target_url,
            "link_mode": package.link_mode,
            "link_count": package.link_count,
            "tags": package.tags,
            "claims_used": package.claims_used,
            "disclosure": package.disclosure,
        }
        payload_hash = canonical_hash(payload)
        package_id = f"draft_{canonical_hash({'instance_id': package.instance_id, 'revision': package.revision, 'payload_hash': payload_hash})[:24]}"
        report = asdict(qa_report)
        return cls(
            package_id=package_id,
            instance_id=package.instance_id,
            revision=package.revision,
            platform=package.platform,
            account_id=account_id,
            placement_id=placement_id,
            owner=owner,
            payload=payload,
            payload_hash=payload_hash,
            content_hash=package.content_hash,
            qa_status=qa_report.status,
            qa_report=report,
            target_url=package.target_url,
            link_mode=package.link_mode,
            disclosure=package.disclosure,
            media_manifest=tuple(dict(item) for item in media_manifest),
            draft_kind=draft_kind.value,
            scheduled_at=scheduled_at,
        )

    def to_dict(self, include_hash: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "package_id": self.package_id,
            "instance_id": self.instance_id,
            "revision": self.revision,
            "platform": self.platform,
            "account_id": self.account_id,
            "placement_id": self.placement_id,
            "owner": self.owner,
            "payload": self.payload,
            "payload_hash": self.payload_hash,
            "content_hash": self.content_hash,
            "qa_status": self.qa_status,
            "qa_report": self.qa_report,
            "target_url": self.target_url,
            "link_mode": self.link_mode,
            "disclosure": self.disclosure,
            "media_manifest": self.media_manifest,
            "scheduled_at": self.scheduled_at,
            "draft_kind": self.draft_kind,
            "created_at": self.created_at,
        }
        if include_hash:
            data["package_hash"] = self.package_hash
        return data

    def markdown_preview(self) -> str:
        payload = self.payload
        lines = [
            f"# Local draft preview — {self.platform}",
            "",
            str(payload.get("title") or self.platform),
            "",
            str(payload.get("text") or "").strip(),
            "",
            "## Review metadata",
            f"- Draft kind: `{self.draft_kind}`",
            f"- Instance: `{self.instance_id}`",
            f"- Revision: `{self.revision}`",
            f"- QA status: `{self.qa_status}`",
            f"- Target link count: `{payload.get('link_count', 0)}`",
            f"- Payload hash: `{self.payload_hash}`",
            f"- Package hash: `{self.package_hash}`",
            f"- Account: `{self.account_id}`",
            f"- Placement: `{self.placement_id}`",
            "",
            "## Structured payload",
            "```json",
            json.dumps(payload.get("structured_payload", {}), ensure_ascii=False, sort_keys=True, indent=2),
            "```",
            "",
            "## Media manifest",
            "```json",
            json.dumps(self.media_manifest, ensure_ascii=False, sort_keys=True, indent=2),
            "```",
            "",
            "This is a local human-review preview. It does not create a remote draft or publish.",
            "",
        ]
        return "\n".join(lines)

    def write_local_outputs(self, output_dir: str | Path) -> tuple[Path, Path]:
        directory = Path(output_dir)
        directory.mkdir(parents=True, exist_ok=True)
        json_path = directory / f"{self.package_id}.json"
        markdown_path = directory / f"{self.package_id}.md"
        json_path.write_text(json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        markdown_path.write_text(self.markdown_preview(), encoding="utf-8")
        return json_path, markdown_path

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "DraftPackage":
        data = dict(value)
        data["media_manifest"] = tuple(data.get("media_manifest", ()))
        return cls(**data)


class DraftConflict(DraftPackageError):
    """Raised when a revision already exists with a different payload."""


class DraftStore:
    """Persist local drafts in SQLite without invoking any platform."""

    def save(self, connection: sqlite3.Connection, package: DraftPackage) -> DraftPackage:
        existing = connection.execute(
            "SELECT package_hash FROM draft_packages WHERE instance_id=? AND revision=?",
            (package.instance_id, package.revision),
        ).fetchone()
        if existing:
            if existing[0] == package.package_hash:
                return package
            raise DraftConflict("same instance/revision already has a different package")
        connection.execute(
            "INSERT INTO draft_packages(package_id,instance_id,revision,package_json,package_hash,payload_hash,qa_status,row_revision,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (package.package_id, package.instance_id, package.revision, json.dumps(package.to_dict(), ensure_ascii=False, sort_keys=True), package.package_hash, package.payload_hash, package.qa_status, 1, package.created_at),
        )
        return package

    def load(self, connection: sqlite3.Connection, instance_id: str, revision: int) -> DraftPackage:
        row = connection.execute(
            "SELECT package_json FROM draft_packages WHERE instance_id=? AND revision=?",
            (instance_id, revision),
        ).fetchone()
        if not row:
            raise DraftPackageError("local draft package not found")
        return DraftPackage.from_dict(json.loads(row[0]))
