"""Static validation and safe loading for the v4 Skill registry."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any


EXPECTED_SKILL_IDS = {f"S{i:02d}" for i in range(1, 24)}
ALLOWED_PLATFORMS = {"pinterest", "linkedin", "threads", "x", "tumblr", "band", "all_allowlisted"}
ALLOWED_STATUSES = {"PLANNED", "SPEC_READY", "IMPLEMENTED", "TESTED", "BLOCKED"}
ALLOWED_SIDE_EFFECTS = {"NONE", "LOCAL", "READ_REMOTE", "CONTROLLED_WRITE"}


class SkillRegistryError(ValueError):
    """Raised when registry structure or dependency rules are invalid."""


def load_registry(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("skills"), list):
        raise SkillRegistryError("registry must contain a skills list")
    return data


def validate_registry(path: str | Path, project_root: str | Path | None = None) -> dict[str, Any]:
    data = load_registry(path)
    skills = data["skills"]
    ids = [item.get("skill_id") for item in skills]
    if set(ids) != EXPECTED_SKILL_IDS or len(ids) != len(set(ids)):
        raise SkillRegistryError("registry must contain each unique skill ID S01..S23 exactly once")
    slugs = [item.get("slug") for item in skills]
    if any(not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9-]+", slug) for slug in slugs) or len(slugs) != len(set(slugs)):
        raise SkillRegistryError("skill slugs must be unique lowercase slugs")
    by_id = {item["skill_id"]: item for item in skills}
    for item in skills:
        if item.get("status") not in ALLOWED_STATUSES:
            raise SkillRegistryError(f"invalid status for {item.get('skill_id')}")
        if item.get("side_effect_class") not in ALLOWED_SIDE_EFFECTS:
            raise SkillRegistryError(f"invalid side effect for {item.get('skill_id')}")
        if not isinstance(item.get("phase_required"), int) or not 0 <= item["phase_required"] <= 9:
            raise SkillRegistryError(f"invalid phase for {item.get('skill_id')}")
        scopes = item.get("platform_scope", [])
        if not isinstance(scopes, list) or any(scope not in ALLOWED_PLATFORMS for scope in scopes):
            raise SkillRegistryError(f"invalid platform scope for {item.get('skill_id')}")
        for dependency in item.get("depends_on", []):
            if dependency not in by_id:
                raise SkillRegistryError(f"unknown dependency {dependency} for {item.get('skill_id')}")
        if item.get("status") in {"IMPLEMENTED", "TESTED"} and project_root is not None:
            skill_path = Path(project_root) / item["path"]
            if not skill_path.is_file():
                raise SkillRegistryError(f"implemented skill path does not exist: {skill_path}")
    _assert_acyclic(by_id)
    return {"skill_count": len(skills), "ids": tuple(ids), "statuses": _status_counts(skills)}


def parse_skill_front_matter(path: str | Path) -> dict[str, str]:
    """Parse the required simple front matter without executing YAML."""

    text = Path(path).read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise SkillRegistryError(f"missing front matter: {path}")
    end = text.find("\n---", 4)
    if end < 0:
        raise SkillRegistryError(f"unterminated front matter: {path}")
    values: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if not line.strip() or ":" not in line:
            continue
        key, value = line.split(":", 1)
        values[key.strip()] = value.strip().strip('"\'')
    if not values.get("name") or not values.get("description"):
        raise SkillRegistryError(f"front matter requires name and description: {path}")
    return values


def _assert_acyclic(by_id: dict[str, dict[str, Any]]) -> None:
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(skill_id: str) -> None:
        if skill_id in visiting:
            raise SkillRegistryError(f"dependency cycle detected at {skill_id}")
        if skill_id in visited:
            return
        visiting.add(skill_id)
        for dependency in by_id[skill_id].get("depends_on", []):
            visit(dependency)
        visiting.remove(skill_id)
        visited.add(skill_id)

    for skill_id in by_id:
        visit(skill_id)


def _status_counts(skills: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in skills:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    return counts
