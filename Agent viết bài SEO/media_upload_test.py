"""Prepare, but do not execute, a WordPress Media upload test.

Default behavior is DRY_RUN=true. The planned write sequence is:
1. POST the local image to /wp-json/wp/v2/media.
2. GET the returned media ID and verify source_url, alt_text, and caption.
3. POST the existing draft ID 21109 with featured_media=media_id.
4. GET the draft and verify the media attachment.

No image is uploaded when this file is run with the default settings.
"""

from __future__ import annotations

import mimetypes
import os
from pathlib import Path
from typing import Any

from safety import SafetyError, get_safety_config, load_project_env


ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}


def prepare_media_test(image_path: str | Path, post_id: int = 21109) -> dict[str, Any]:
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(path)
    mime_type, _ = mimetypes.guess_type(path.name)
    if mime_type not in ALLOWED_MIME_TYPES:
        raise ValueError(f"unsupported image type: {mime_type or 'unknown'}")
    return {
        "dry_run": get_safety_config().dry_run,
        "image": str(path.resolve()),
        "mime_type": mime_type,
        "post_id": int(post_id),
        "steps": [
            "POST /wp-json/wp/v2/media",
            "GET media/{id} and verify source_url, alt_text, caption",
            f"POST /wp-json/wp/v2/posts/{int(post_id)} with featured_media",
            f"GET posts/{int(post_id)} and verify featured_media",
        ],
    }


def upload_media(*args: Any, **kwargs: Any) -> None:
    """Reserved for an approved staging run; always guarded before POST."""
    get_safety_config().assert_write_allowed(
        target="wordpress-media",
        fields={"upload"},
        allowed_fields={"upload"},
    )
    raise SafetyError("upload implementation is intentionally not enabled in this preparation step")


if __name__ == "__main__":
    project = Path(__file__).resolve().parent
    load_project_env(project)
    print("Media test plan prepared. DRY_RUN=true blocks upload and post attachment.")
