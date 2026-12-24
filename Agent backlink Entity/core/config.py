"""Safe loader for the JSON-compatible YAML configuration subset."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import ALLOWED_PLATFORMS, ModelValidationError


FORBIDDEN_SECRET_KEYS = frozenset({"token", "access_token", "client_secret", "password", "secret"})


def load_config(path: str | Path) -> dict[str, Any]:
    """Load a config file without evaluating YAML tags or executable content."""

    path = Path(path)
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ModelValidationError(f"{path.name} must contain an object")
    _reject_secret_keys(data, path.name)
    return data


def validate_config_dir(config_dir: str | Path) -> dict[str, dict[str, Any]]:
    config_dir = Path(config_dir)
    files = ("brand.yaml", "platforms.yaml", "accounts.yaml", "placements.yaml", "campaigns.yaml", "quotas.yaml", "qa_rules.yaml")
    configs = {name: load_config(config_dir / name) for name in files}

    platform_config = configs["platforms.yaml"]
    if tuple(platform_config.get("allowlist", ())) != ALLOWED_PLATFORMS:
        raise ModelValidationError("platform allowlist must contain exactly the six roadmap platforms in canonical order")
    defaults = platform_config.get("defaults", {})
    if defaults.get("publish_enabled") is not False or defaults.get("platform_enabled") is not False:
        raise ModelValidationError("platform defaults must deny live execution")
    if defaults.get("quota") != 0 or defaults.get("emergency_stop") is not True:
        raise ModelValidationError("platform defaults must use quota=0 and emergency_stop=true")

    accounts = configs["accounts.yaml"].get("accounts", [])
    account_ids = set()
    for account in accounts:
        platform = account.get("platform")
        if platform not in ALLOWED_PLATFORMS:
            raise ModelValidationError(f"account platform {platform!r} is not allowlisted")
        if account.get("enabled") is not False:
            raise ModelValidationError("all Phase 1 accounts must be disabled")
        if account.get("permission_status") != "NEEDS_REVIEW":
            raise ModelValidationError("unverified account permission must remain NEEDS_REVIEW")
        account_id = account.get("account_id")
        if not account_id or account_id in account_ids:
            raise ModelValidationError("account IDs must be unique and non-empty")
        account_ids.add(account_id)

    for placement in configs["placements.yaml"].get("placements", []):
        if placement.get("account_id") not in account_ids:
            raise ModelValidationError("placement references an unknown account")
        if placement.get("platform") not in ALLOWED_PLATFORMS:
            raise ModelValidationError("placement platform is not allowlisted")
        if placement.get("approval") != "NEEDS_REVIEW":
            raise ModelValidationError("unverified placement must remain NEEDS_REVIEW")

    return configs


def _reject_secret_keys(value: Any, source: str) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = str(key).lower()
            if normalized in FORBIDDEN_SECRET_KEYS or normalized.endswith("_token"):
                raise ModelValidationError(f"secret-like key {key!r} is forbidden in {source}")
            _reject_secret_keys(child, source)
    elif isinstance(value, list):
        for child in value:
            _reject_secret_keys(child, source)
