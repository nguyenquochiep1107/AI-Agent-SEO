"""Local media provenance, license and accessibility validation."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import mimetypes


@dataclass(frozen=True)
class MediaRequest:
    path: str
    alt_text: str
    authorized: bool = False
    provenance: str = ""
    media_id: str | None = None


@dataclass(frozen=True)
class MediaValidationResult:
    status: str
    media_id: str | None
    path: str
    sha256: str | None
    mime_type: str | None
    size_bytes: int
    alt_text: str
    reason_codes: tuple[str, ...] = ()
    skill_id: str = "S12"
    skill_version: str = "0.1.0"


class MediaValidator:
    def __init__(self, max_bytes: int = 10_000_000) -> None:
        self.max_bytes = max_bytes

    def validate(self, request: MediaRequest) -> MediaValidationResult:
        path = Path(request.path)
        if not path.is_file():
            return self._blocked(request, "MEDIA_MISSING")
        if not request.authorized:
            return self._blocked(request, "MEDIA_LICENSE_UNVERIFIED")
        if not request.alt_text.strip():
            return self._blocked(request, "MEDIA_ALT_MISSING")
        size = path.stat().st_size
        if size <= 0:
            return self._blocked(request, "MEDIA_EMPTY")
        if size > self.max_bytes:
            return self._blocked(request, "MEDIA_TOO_LARGE")
        data = path.read_bytes()
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if not self._magic_matches(mime, data):
            return self._blocked(request, "MEDIA_MIME_MISMATCH")
        digest = hashlib.sha256(data).hexdigest()
        return MediaValidationResult("PASS", request.media_id or f"media_{digest[:20]}", str(path), digest, mime, size, request.alt_text.strip())

    def _blocked(self, request: MediaRequest, reason: str) -> MediaValidationResult:
        return MediaValidationResult("FAIL", request.media_id, request.path, None, None, 0, request.alt_text, (reason,))

    @staticmethod
    def _magic_matches(mime: str, data: bytes) -> bool:
        if mime == "image/png":
            return data.startswith(b"\x89PNG\r\n\x1a\n")
        if mime in {"image/jpeg", "image/jpg"}:
            return data.startswith(b"\xff\xd8\xff")
        if mime == "image/gif":
            return data.startswith((b"GIF87a", b"GIF89a"))
        if mime == "image/webp":
            return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
        return False
