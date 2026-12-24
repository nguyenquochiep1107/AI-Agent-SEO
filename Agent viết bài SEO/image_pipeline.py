"""Safe local image planning and validation for the Agent 1 Publisher."""

from __future__ import annotations

import html
import mimetypes
import os
import re
import struct
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_TARGET_BYTES = 100 * 1024


class ImagePipelineError(RuntimeError):
    """Raised when an image cannot be safely prepared."""


@dataclass(frozen=True)
class ImageAsset:
    path: str
    mime_type: str
    width: int | None
    height: int | None
    bytes: int
    placement: str
    alt: str
    caption: str
    source_license: str
    status: str
    issues: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["issues"] = list(self.issues)
        return result


@dataclass(frozen=True)
class MediaPlan:
    draft_directory: str
    brief_path: str | None
    manifest_path: str | None
    assets: tuple[ImageAsset, ...]
    status: str
    issues: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "draft_directory": self.draft_directory,
            "brief_path": self.brief_path,
            "manifest_path": self.manifest_path,
            "assets": [asset.as_dict() for asset in self.assets],
            "status": self.status,
            "issues": list(self.issues),
        }


def _jpeg_size(data: bytes) -> tuple[int, int] | None:
    if not data.startswith(b"\xff\xd8"):
        return None
    index = 2
    while index + 9 < len(data):
        if data[index] != 0xFF:
            index += 1
            continue
        marker = data[index + 1]
        index += 2
        if marker in {0xD8, 0xD9}:
            continue
        if index + 2 > len(data):
            return None
        segment_length = struct.unpack(">H", data[index : index + 2])[0]
        if marker in set(range(0xC0, 0xC4)) | set(range(0xC5, 0xC8)) | set(range(0xC9, 0xCC)) | set(range(0xCD, 0xD0)):
            if index + 7 > len(data):
                return None
            height, width = struct.unpack(">HH", data[index + 3 : index + 7])
            return width, height
        index += segment_length
    return None


def image_dimensions(path: Path, mime_type: str) -> tuple[int, int] | None:
    data = path.read_bytes()
    if mime_type == "image/png" and data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if mime_type == "image/jpeg":
        return _jpeg_size(data)
    if mime_type == "image/webp" and data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        if data[12:16] == b"VP8X" and len(data) >= 30:
            width = 1 + int.from_bytes(data[24:27], "little")
            height = 1 + int.from_bytes(data[27:30], "little")
            return width, height
        # VP8 is the common lossy WebP bitstream. The width and height fields
        # follow the VP8 start code in the chunk payload and use 14 bits each.
        if data[12:16] == b"VP8 " and len(data) >= 30 and data[23:26] == b"\x9d\x01\x2a":
            width = int.from_bytes(data[26:28], "little") & 0x3FFF
            height = int.from_bytes(data[28:30], "little") & 0x3FFF
            return width, height
        # VP8L is the lossless WebP bitstream. Its four packed dimension bytes
        # begin immediately after the mandatory 0x2f signature.
        if data[12:16] == b"VP8L" and len(data) >= 25 and data[20] == 0x2F:
            packed = data[21:25]
            width = 1 + ((packed[0] | (packed[1] << 8)) & 0x3FFF)
            height = 1 + (((packed[1] >> 6) | (packed[2] << 2) | (packed[3] << 10)) & 0x3FFF)
            return width, height
    return None


def validate_image_asset(
    path: str | Path,
    *,
    placement: str,
    alt: str,
    caption: str,
    source_license: str,
) -> ImageAsset:
    file_path = Path(path)
    issues: list[str] = []
    mime_type, _ = mimetypes.guess_type(file_path.name)
    size = file_path.stat().st_size if file_path.is_file() else 0
    dimensions = image_dimensions(file_path, mime_type) if mime_type in ALLOWED_MIME_TYPES and file_path.is_file() else None
    width, height = dimensions if dimensions else (None, None)
    if not file_path.is_file():
        issues.append("IMAGE_FILE_NOT_FOUND")
    if mime_type not in ALLOWED_MIME_TYPES:
        issues.append("IMAGE_MIME_NOT_ALLOWED")
    if dimensions is None:
        issues.append("IMAGE_DIMENSIONS_NOT_VERIFIED")
    elif width != height:
        issues.append("IMAGE_NOT_SQUARE")
    if not source_license.strip():
        issues.append("IMAGE_LICENSE_NOT_VERIFIED")
    if not alt.strip():
        issues.append("IMAGE_ALT_MISSING")
    if not caption.strip():
        issues.append("IMAGE_CAPTION_MISSING")
    if not placement.strip():
        issues.append("IMAGE_PLACEMENT_MISSING")
    if size > MAX_TARGET_BYTES:
        issues.append("IMAGE_OVER_TARGET_BYTES")
    return ImageAsset(
        path=str(file_path.resolve()),
        mime_type=mime_type or "",
        width=width,
        height=height,
        bytes=size,
        placement=placement,
        alt=alt,
        caption=caption,
        source_license=source_license,
        status="READY" if not issues else "IMAGE_NEEDS_REVIEW",
        issues=tuple(issues),
    )


def discover_local_assets(draft_directory: str | Path) -> list[Path]:
    """Discover only local image files under an explicit draft asset folder."""
    root = Path(draft_directory)
    candidates: list[Path] = []
    for folder in (root / "images", root / "assets"):
        if folder.is_dir():
            candidates.extend(path for path in folder.rglob("*") if path.is_file())
    return sorted(
        path for path in candidates
        if mimetypes.guess_type(path.name)[0] in ALLOWED_MIME_TYPES
    )


def _clean_manifest_value(value: str) -> str:
    value = value.strip().strip("`").strip()
    return "" if value in {"", "—", "-", "Chưa có", "Chưa chốt"} else value


def _manifest_entries(root: Path) -> list[dict[str, str]]:
    """Read only explicit, local, authorized rows from IMAGE_MANIFEST.md.

    A manifest row is intentionally the authority for ALT, caption, placement,
    and license. A file merely present in ``images/`` is never considered
    publishable by discovery alone.
    """
    manifest = root / "IMAGE_MANIFEST.md"
    if not manifest.is_file():
        return []
    lines = manifest.read_text(encoding="utf-8").splitlines()
    header_index = next((index for index, line in enumerate(lines) if "| Placement |" in line), None)
    if header_index is None or header_index + 2 >= len(lines):
        return []
    headers = [item.strip().lower() for item in lines[header_index].strip().strip("|").split("|")]
    required = {"placement", "file/url", "source/license", "alt", "caption", "status"}
    if not required.issubset(headers):
        return []
    indexes = {name: headers.index(name) for name in required}
    entries: list[dict[str, str]] = []
    for line in lines[header_index + 2 :]:
        if not line.strip().startswith("|"):
            break
        cells = [item.strip() for item in line.strip().strip("|").split("|")]
        if len(cells) < len(headers):
            continue
        status = _clean_manifest_value(cells[indexes["status"]]).casefold()
        if status not in {"ready", "approved", "sẵn sàng", "đã duyệt"}:
            continue
        file_value = _clean_manifest_value(cells[indexes["file/url"]])
        source_license = _clean_manifest_value(cells[indexes["source/license"]])
        if not file_value or re.match(r"^https?://", file_value, re.IGNORECASE):
            # External URLs must be downloaded and re-verified separately; the
            # Publisher never fetches an unreviewed remote image implicitly.
            continue
        entries.append(
            {
                "file": file_value,
                "placement": _clean_manifest_value(cells[indexes["placement"]]),
                "source_license": source_license,
                "alt": _clean_manifest_value(cells[indexes["alt"]]),
                "caption": _clean_manifest_value(cells[indexes["caption"]]),
            }
        )
    return entries


def _resolve_manifest_file(root: Path, value: str) -> Path | None:
    candidate = Path(value)
    choices = [candidate] if candidate.is_absolute() else [root / candidate, root / "images" / candidate, root / "assets" / candidate]
    for path in choices:
        try:
            resolved = path.resolve()
            resolved.relative_to(root.resolve())
        except (OSError, ValueError):
            continue
        if resolved.is_file():
            return resolved
    return None


def build_media_plan(draft_directory: str | Path) -> MediaPlan:
    root = Path(draft_directory)
    brief = root / "IMAGE_BRIEF.md"
    manifest = root / "IMAGE_MANIFEST.md"
    entries = _manifest_entries(root)
    if not entries:
        return MediaPlan(
            draft_directory=str(root.resolve()),
            brief_path=str(brief.resolve()) if brief.is_file() else None,
            manifest_path=str(manifest.resolve()) if manifest.is_file() else None,
            assets=(),
            status="IMAGE_NEEDS_REVIEW",
            issues=("NO_AUTHORIZED_LOCAL_IMAGE_ASSET",),
        )
    validated_list: list[ImageAsset] = []
    for entry in entries:
        path = _resolve_manifest_file(root, entry["file"])
        if path is None:
            validated_list.append(
                ImageAsset(
                    path=str((root / entry["file"]).resolve()),
                    mime_type="",
                    width=None,
                    height=None,
                    bytes=0,
                    placement=entry["placement"],
                    alt=entry["alt"],
                    caption=entry["caption"],
                    source_license=entry["source_license"],
                    status="IMAGE_NEEDS_REVIEW",
                    issues=("IMAGE_FILE_NOT_FOUND",),
                )
            )
            continue
        validated_list.append(
            validate_image_asset(
                path,
                placement=entry["placement"],
                alt=entry["alt"],
                caption=entry["caption"],
                source_license=entry["source_license"],
            )
        )
    validated = tuple(validated_list)
    issues = tuple(issue for asset in validated for issue in asset.issues)
    return MediaPlan(
        draft_directory=str(root.resolve()),
        brief_path=str(brief.resolve()) if brief.is_file() else None,
        manifest_path=str(manifest.resolve()) if manifest.is_file() else None,
        assets=validated,
        status="READY" if not issues else "IMAGE_NEEDS_REVIEW",
        issues=tuple(sorted(set(issues))),
    )


def ai_image_provider_configured() -> bool:
    """Return whether an approved external image provider is explicitly configured."""
    return bool(os.getenv("AI_IMAGE_PROVIDER", "").strip())


def normalize_image_to_webp(
    asset: ImageAsset,
    output_directory: str | Path,
    *,
    crop_focus: tuple[float, float] = (0.5, 0.5),
) -> ImageAsset:
    """Create a square, size-bounded WebP derivative without replacing source.

    ``crop_focus`` is a normalized (x, y) focal point in the source image. It
    lets the Writer keep an off-center subject inside the square crop. Values
    are clamped by the crop window at image edges; the source asset is never
    modified.

    Pillow is optional because the current workspace has no image-processing
    dependency installed. If it is unavailable, the function fails closed and
    the Publisher reports that image preparation still needs attention.
    """
    transformable_issues = {"IMAGE_OVER_TARGET_BYTES", "IMAGE_NOT_SQUARE"}
    if asset.status != "READY" and not set(asset.issues).issubset(transformable_issues):
        raise ImagePipelineError("cannot normalize an image that has not passed validation")
    try:
        from PIL import Image
    except ImportError as exc:
        raise ImagePipelineError("IMAGE_NORMALIZER_UNAVAILABLE: Pillow is required for WebP preparation") from exc

    if (
        not isinstance(crop_focus, tuple)
        or len(crop_focus) != 2
        or any(not isinstance(value, (int, float)) for value in crop_focus)
        or any(not 0.0 <= float(value) <= 1.0 for value in crop_focus)
    ):
        raise ImagePipelineError("crop_focus must be a normalized (x, y) tuple between 0 and 1")

    source = Path(asset.path)
    destination_root = Path(output_directory)
    destination_root.mkdir(parents=True, exist_ok=True)
    destination = destination_root / f"{source.stem}.webp"
    with Image.open(source) as image:
        image = image.convert("RGB")
        edge = min(image.size)
        focus_x, focus_y = (float(value) for value in crop_focus)
        left = round(focus_x * image.width - edge / 2)
        top = round(focus_y * image.height - edge / 2)
        left = min(max(left, 0), image.width - edge)
        top = min(max(top, 0), image.height - edge)
        image = image.crop((left, top, left + edge, top + edge))
        # A square source can still be many megapixels.  Scale down a
        # derivative before compression so it meets the 1:1, 1000px-priority
        # and ~100KB house rules without ever replacing the source asset.
        # 760px is a final fallback only when an 800px WebP cannot meet the
        # byte ceiling even at the conservative quality floor.
        for target_edge in (1000, 800, 760):
            prepared = image
            if prepared.width > target_edge:
                prepared = prepared.resize((target_edge, target_edge), Image.Resampling.LANCZOS)
            quality = 82
            prepared.save(destination, "WEBP", quality=quality, method=6)
            while destination.stat().st_size > MAX_TARGET_BYTES and quality > 40:
                quality -= 6
                prepared.save(destination, "WEBP", quality=quality, method=6)
            if destination.stat().st_size <= MAX_TARGET_BYTES:
                break
    return validate_image_asset(
        destination,
        placement=asset.placement,
        alt=asset.alt,
        caption=asset.caption,
        source_license=asset.source_license,
    )


def prepare_ai_image_request(*, prompt: str, post_code: str, placement: str) -> dict[str, str]:
    """Prepare metadata only; generation remains an explicit external action."""
    if not ai_image_provider_configured():
        raise ImagePipelineError("AI image provider is not configured")
    if not prompt.strip() or not post_code.strip() or not placement.strip():
        raise ImagePipelineError("AI image request requires prompt, post code, and placement")
    return {
        "post_code": post_code,
        "placement": placement,
        "prompt": html.escape(prompt.strip()),
        "status": "PENDING_EXTERNAL_APPROVAL",
    }
