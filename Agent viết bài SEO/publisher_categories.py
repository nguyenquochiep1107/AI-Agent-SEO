"""Resolve Content Plan category names to administrator-supplied WordPress IDs.

The WordPress categories REST route is restricted on the production site. This
registry lets the shared Publisher use IDs copied by an administrator from
WordPress Admin without asking for category-management permissions. The
Publisher still verifies the assigned ID by GETting the resulting Draft.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_REGISTRY_PATH = "publisher_category_map.json"
PRODUCTION_SITE = "https://fuwa.com.vn"


class PublisherCategoryError(RuntimeError):
    """Raised when a category cannot be resolved safely."""


def resolve_category_id(
    project_path: str | Path,
    category_name: str,
    *,
    registry_path: str | Path | None = None,
) -> tuple[int, str]:
    project = Path(project_path)
    source = Path(registry_path) if registry_path is not None else Path(DEFAULT_REGISTRY_PATH)
    if not source.is_absolute():
        source = project / source
    try:
        registry: Any = json.loads(source.read_text(encoding="utf-8"))
    except OSError as exc:
        raise PublisherCategoryError(f"category ID registry not readable: {source}") from exc
    except json.JSONDecodeError as exc:
        raise PublisherCategoryError(f"category ID registry is invalid JSON: {source}") from exc

    if not isinstance(registry, dict) or registry.get("site") != PRODUCTION_SITE:
        raise PublisherCategoryError("category ID registry must target exactly https://fuwa.com.vn")
    categories = registry.get("categories")
    if not isinstance(categories, dict):
        raise PublisherCategoryError("category ID registry has no categories mapping")
    entry = categories.get(category_name)
    if not isinstance(entry, dict):
        raise PublisherCategoryError(f"no administrator-supplied category ID for {category_name!r}")
    category_id = entry.get("id")
    source_note = entry.get("source")
    if isinstance(category_id, bool) or not isinstance(category_id, int) or category_id <= 0:
        raise PublisherCategoryError(f"invalid WordPress category ID for {category_name!r}")
    if not isinstance(source_note, str) or not source_note.strip():
        raise PublisherCategoryError(f"category ID provenance is missing for {category_name!r}")
    return category_id, source_note.strip()
