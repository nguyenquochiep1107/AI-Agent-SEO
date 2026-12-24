"""Prepare Agent 2 image derivatives for the WordPress.com media gate.

The utility is deliberately local-only. It never uploads media or edits a
WordPress post. It creates auditable 1:1 JPEG derivatives and a JSON manifest;
the Writer/Publisher still has to visually review the crop before use.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps


SUPPORTED = {".jpg", ".jpeg", ".png", ".webp"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _save_under_limit(image: Image.Image, destination: Path, max_bytes: int) -> dict[str, Any]:
    """Save a readable JPEG, reducing quality then dimensions if necessary."""

    width = height = image.width
    quality = 88
    while True:
        candidate = image.resize((width, height), Image.Resampling.LANCZOS)
        candidate.save(
            destination,
            format="JPEG",
            quality=quality,
            optimize=True,
            progressive=True,
            subsampling="4:2:0",
        )
        if destination.stat().st_size <= max_bytes:
            return {
                "width": width,
                "height": height,
                "bytes": destination.stat().st_size,
                "quality": quality,
            }
        if quality > 50:
            quality -= 6
            continue
        if min(width, height) <= 640:
            raise ValueError(f"cannot reach {max_bytes} bytes without an unreadable derivative: {destination}")
        width = max(640, width - 80)
        height = width
        quality = 84


def prepare_image(source: Path, destination: Path, *, max_bytes: int = 100_000, size: int = 900) -> dict[str, Any]:
    """Create a centered 1:1 derivative and return auditable metadata."""

    with Image.open(source) as original:
        source_width, source_height = original.size
        image = ImageOps.exif_transpose(original).convert("RGB")
        cropped = ImageOps.fit(
            image,
            (size, size),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
            bleed=0,
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    saved = _save_under_limit(cropped, destination, max_bytes)
    with Image.open(destination) as check:
        if check.size[0] != check.size[1]:
            raise ValueError(f"derivative is not square: {destination}")
        check.verify()
    return {
        "source": str(source),
        "derived": str(destination),
        "source_width": source_width,
        "source_height": source_height,
        "source_bytes": source.stat().st_size,
        "derived_width": saved["width"],
        "derived_height": saved["height"],
        "derived_bytes": saved["bytes"],
        "quality": saved["quality"],
        "crop": "center_1x1",
        "sha256": _sha256(destination),
        "status": "READY_FOR_VISUAL_REVIEW",
    }


def prepare_directory(source_dir: Path, output_dir: Path, *, max_bytes: int = 100_000, size: int = 900) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    files = sorted(path for path in source_dir.iterdir() if path.is_file() and path.suffix.casefold() in SUPPORTED)
    if not files:
        raise ValueError(f"no supported images found in {source_dir}")
    for source in files:
        destination = output_dir / f"{source.stem}.jpg"
        records.append(prepare_image(source, destination, max_bytes=max_bytes, size=size))
    manifest = output_dir / "MEDIA_DERIVATIVE_MANIFEST.json"
    manifest.write_text(json.dumps({"max_bytes": max_bytes, "target_ratio": "1:1", "items": records}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return records


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Create auditable 1:1 image derivatives for Agent 2")
    parser.add_argument("--source-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--max-bytes", type=int, default=100_000)
    parser.add_argument("--size", type=int, default=900)
    return parser


def main() -> int:
    args = _parser().parse_args()
    records = prepare_directory(args.source_dir, args.output_dir, max_bytes=args.max_bytes, size=args.size)
    print(json.dumps({"count": len(records), "output_dir": str(args.output_dir), "manifest": str(args.output_dir / 'MEDIA_DERIVATIVE_MANIFEST.json')}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
