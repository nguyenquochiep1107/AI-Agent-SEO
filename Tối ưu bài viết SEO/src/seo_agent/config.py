"""Small validated configuration loader with a dependency-free YAML subset."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .models import Provenance


class ConfigError(ValueError):
    pass


def _scalar(value: str) -> Any:
    value = value.strip()
    if not value:
        return None
    if value.startswith(("'", '"')) and value.endswith(value[0]):
        return value[1:-1]
    lowered = value.lower()
    if lowered in {"true", "yes"}:
        return True
    if lowered in {"false", "no"}:
        return False
    if lowered in {"null", "none", "~"}:
        return None
    if value.startswith("[") and value.endswith("]"):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return [_scalar(item) for item in value[1:-1].split(",") if item.strip()]
    try:
        return int(value)
    except ValueError:
        try:
            return float(value)
        except ValueError:
            return value


def parse_simple_yaml(text: str) -> dict[str, Any]:
    """Parse the flat/nested YAML subset used by the example settings file.

    The loader intentionally rejects complex YAML instead of pretending to support
    anchors, tags or executable custom constructors.
    """

    root: dict[str, Any] = {}
    stack: list[tuple[int, Any]] = [(-1, root)]
    lines = [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    for index, line in enumerate(lines):
        indent = len(line) - len(line.lstrip(" "))
        if "\t" in line[:indent]:
            raise ConfigError("YAML không chấp nhận tab indentation")
        content = line.strip()
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if not stack:
            raise ConfigError(f"Indentation không hợp lệ ở dòng: {line}")
        parent = stack[-1][1]
        if content.startswith("-"):
            if not isinstance(parent, list):
                raise ConfigError("List YAML không nằm dưới key mapping")
            parent.append(_scalar(content[1:].strip()))
            continue
        if ":" not in content:
            raise ConfigError(f"Dòng YAML thiếu ':' ở dòng: {line}")
        key, raw_value = content.split(":", 1)
        key = key.strip()
        raw_value = raw_value.strip()
        if not key:
            raise ConfigError("Key YAML trống")
        if raw_value:
            if not isinstance(parent, dict):
                raise ConfigError("Key mapping nằm trong list không hỗ trợ")
            parent[key] = _scalar(raw_value)
            continue
        next_content = ""
        if index + 1 < len(lines):
            next_content = lines[index + 1].strip()
        child: Any = [] if next_content.startswith("-") else {}
        if not isinstance(parent, dict):
            raise ConfigError("Mapping cha không hợp lệ")
        parent[key] = child
        stack.append((indent, child))
    return root


@dataclass(slots=True)
class SerpSettings:
    provider: str = "fixture"
    preferred_live_provider: str = "dataforseo"
    organic_limit: int = 5
    include_ai_overview: bool = True
    max_keywords_per_job: int = 10
    max_requests_per_job: int = 40
    cache_ttl_hours: int = 24


@dataclass(slots=True)
class BudgetSettings:
    allow_paid_calls: bool = False
    max_cost_per_job_usd: float = 0.0
    max_cost_per_day_usd: float = 0.0
    max_requests_per_job: int = 40


@dataclass(slots=True)
class QaSettings:
    min_score: int = 90
    max_repairs: int = 2
    require_human_for_sensitive_claims: bool = True


@dataclass(slots=True)
class CmsSettings:
    provider: str = "mock"
    allow_live_write: bool = False
    auto_publish: bool = False
    allowed_sites: list[str] = field(default_factory=list)
    preserve_url: bool = True
    require_approval: bool = True
    require_backup: bool = True
    allowed_fields: list[str] = field(default_factory=lambda: ["content"])


@dataclass(slots=True)
class Settings:
    mode: str = "HUMAN_APPROVAL"
    dry_run: bool = True
    provenance_mode: Provenance = Provenance.FIXTURE
    locale: str = "vi-VN"
    country: str = "VN"
    device: str = "mobile"
    serp: SerpSettings = field(default_factory=SerpSettings)
    budget: BudgetSettings = field(default_factory=BudgetSettings)
    qa: QaSettings = field(default_factory=QaSettings)
    cms: CmsSettings = field(default_factory=CmsSettings)
    monitoring_enabled: bool = False

    def validate(self) -> None:
        if self.provenance_mode == Provenance.FIXTURE and self.serp.provider != "fixture":
            raise ConfigError("FIXTURE mode phải dùng provider=fixture để tránh fallback ngầm")
        if self.serp.organic_limit != 5:
            if self.serp.organic_limit < 1:
                raise ConfigError("organic_limit phải >= 1")
        if self.serp.max_keywords_per_job < 1 or self.serp.max_requests_per_job < 1:
            raise ConfigError("Giới hạn request/keyword phải dương")
        if self.budget.max_cost_per_job_usd < 0 or self.budget.max_cost_per_day_usd < 0:
            raise ConfigError("Budget không được âm")
        if self.dry_run and self.cms.allow_live_write:
            raise ConfigError("dry_run không thể bật cùng allow_live_write")
        if self.cms.allow_live_write and not self.cms.allowed_sites:
            raise ConfigError("Live CMS write cần allowed_sites rõ ràng")
        if self.cms.auto_publish:
            if self.dry_run or not self.cms.allow_live_write:
                raise ConfigError("auto_publish cần dry_run=false và cms.allow_live_write=true")
            if self.cms.require_approval:
                raise ConfigError("auto_publish phải tắt owner approval; technical gates vẫn bắt buộc")
            if not self.cms.require_backup:
                raise ConfigError("auto_publish bắt buộc cms.require_backup=true")
            required_fields = {"content", "seo_title", "meta_description"}
            if not required_fields.issubset({str(item).strip() for item in self.cms.allowed_fields}):
                raise ConfigError("auto_publish phải allow content, seo_title và meta_description")


def _settings_from_mapping(data: dict[str, Any]) -> Settings:
    serp = data.get("serp") or {}
    budget = data.get("budget") or {}
    qa = data.get("qa") or {}
    cms = data.get("cms") or {}
    provenance_raw = str(data.get("provenance_mode", "FIXTURE")).upper()
    try:
        provenance = Provenance(provenance_raw)
    except ValueError as exc:
        raise ConfigError(f"provenance_mode không hợp lệ: {provenance_raw}") from exc
    settings = Settings(
        mode=str(data.get("mode", "HUMAN_APPROVAL")),
        dry_run=bool(data.get("dry_run", True)),
        provenance_mode=provenance,
        locale=str(data.get("locale", "vi-VN")),
        country=str(data.get("country", "VN")),
        device=str(data.get("device", "mobile")),
        serp=SerpSettings(
            provider=str(serp.get("provider", "fixture")),
            preferred_live_provider=str(serp.get("preferred_live_provider", "dataforseo")),
            organic_limit=int(serp.get("organic_limit", 5)),
            include_ai_overview=bool(serp.get("include_ai_overview", True)),
            max_keywords_per_job=int(serp.get("max_keywords_per_job", 10)),
            max_requests_per_job=int(serp.get("max_requests_per_job", 40)),
            cache_ttl_hours=int(serp.get("cache_ttl_hours", 24)),
        ),
        budget=BudgetSettings(
            allow_paid_calls=bool(budget.get("allow_paid_calls", False)),
            max_cost_per_job_usd=float(budget.get("max_cost_per_job_usd", 0)),
            max_cost_per_day_usd=float(budget.get("max_cost_per_day_usd", 0)),
            max_requests_per_job=int(budget.get("max_requests_per_job", serp.get("max_requests_per_job", 40))),
        ),
        qa=QaSettings(
            min_score=int(qa.get("min_score", 90)),
            max_repairs=int(qa.get("max_repairs", 2)),
            require_human_for_sensitive_claims=bool(qa.get("require_human_for_sensitive_claims", True)),
        ),
        cms=CmsSettings(
            provider=str(cms.get("provider", "mock")),
            allow_live_write=bool(cms.get("allow_live_write", False)),
            auto_publish=bool(cms.get("auto_publish", False)),
            allowed_sites=list(cms.get("allowed_sites", [])),
            preserve_url=bool(cms.get("preserve_url", True)),
            require_approval=bool(cms.get("require_approval", True)),
            require_backup=bool(cms.get("require_backup", True)),
            allowed_fields=list(cms.get("allowed_fields", ["content"])),
        ),
        monitoring_enabled=bool((data.get("monitoring") or {}).get("enabled", False)),
    )
    settings.validate()
    return settings


def load_settings(path: str | os.PathLike[str] | None = None) -> Settings:
    if path is None:
        return Settings()
    config_path = Path(path)
    try:
        text = config_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"Không đọc được config: {config_path}") from exc
    if config_path.suffix.lower() == ".json":
        data = json.loads(text)
    else:
        data = parse_simple_yaml(text)
    if not isinstance(data, dict):
        raise ConfigError("Config root phải là mapping")
    return _settings_from_mapping(data)

