"""Versioned SEO/brand/claim rules used by the Phase 2 content boundary."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .config import ConfigError, parse_simple_yaml
from .models import RulePack


class KnowledgeError(ValueError):
    pass


REQUIRED_FILES = ("seo_policy.yaml", "brand_profile.yaml", "claim_policy.yaml", "content_constraints.yaml")

# Canonical location for the project-owned Agent 2 rule pack.  Keep this in
# one place so CLI, workflow and batch execution cannot silently drift apart.
DEFAULT_KNOWLEDGE_DIR = "skills/Nhóm 3 — Kiểm định chất lượng/brand-compliance/knowledge"


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        data = parse_simple_yaml(path.read_text(encoding="utf-8"))
    except (OSError, ConfigError) as exc:
        raise KnowledgeError(f"Không đọc được rule file: {path}") from exc
    if not isinstance(data, dict):
        raise KnowledgeError(f"Rule file phải có mapping root: {path}")
    return data


def _required(data: dict[str, Any], key: str, path: Path) -> Any:
    value = data.get(key)
    if value is None or value == "":
        raise KnowledgeError(f"Thiếu key '{key}' trong {path.name}")
    return value


def load_rule_pack(directory: str | Path) -> RulePack:
    root = Path(directory)
    if not root.is_dir():
        raise KnowledgeError(f"Knowledge directory không tồn tại: {root}")
    paths = {name: root / name for name in REQUIRED_FILES}
    missing = [name for name, path in paths.items() if not path.is_file()]
    if missing:
        raise KnowledgeError(f"Thiếu rule files: {', '.join(missing)}")
    seo = _read_yaml(paths["seo_policy.yaml"])
    brand = _read_yaml(paths["brand_profile.yaml"])
    claims = _read_yaml(paths["claim_policy.yaml"])
    constraints = _read_yaml(paths["content_constraints.yaml"])
    pack_id = str(_required(seo, "policy_id", paths["seo_policy.yaml"]))
    status = str(_required(seo, "status", paths["seo_policy.yaml"])).upper()
    warnings: list[str] = []
    if status in {"TEMPLATE", "DRAFT"}:
        warnings.append("Rule Pack đang là TEMPLATE/DRAFT; chưa phải policy đã được chủ sở hữu phê duyệt.")
    if str(brand.get("status", status)).upper() in {"TEMPLATE", "DRAFT"}:
        warnings.append("Brand Profile đang là TEMPLATE/DRAFT; không dùng để publish tự động.")
    allowed_actions = [str(item).upper() for item in seo.get("allowed_actions", [])]
    required_actions = {"KEEP", "UPDATE", "ADD", "MERGE", "REMOVE"}
    if not required_actions.issubset(allowed_actions):
        raise KnowledgeError("seo_policy.allowed_actions phải bao gồm KEEP/UPDATE/ADD/MERGE/REMOVE")
    protected_fields = [str(item) for item in seo.get("protected_fields", [])]
    if "url" not in {item.casefold() for item in protected_fields}:
        raise KnowledgeError("seo_policy.protected_fields bắt buộc có url")
    pack = RulePack(
        pack_id=pack_id,
        status=status,
        source_dir=str(root),
        schema_version=str(seo.get("schema_version", "1.0")),
        locale=str(seo.get("locale", "vi-VN")),
        allowed_actions=allowed_actions,
        protected_fields=protected_fields,
        allowed_metadata_fields=[str(item) for item in seo.get("allowed_metadata_fields", [])],
        preserve_blocks=[str(item) for item in constraints.get("preserve_blocks", [])],
        forbidden_terms=[str(item) for item in brand.get("forbidden_terms", [])] + [str(item) for item in claims.get("forbidden_claim_patterns", [])],
        high_risk_categories=[str(item) for item in claims.get("high_risk_categories", [])] + [str(item) for item in brand.get("sensitive_topics", [])],
        require_evidence_for_new_claims=bool(seo.get("require_evidence_for_new_claims", claims.get("require_evidence_for_new_claims", True))),
        require_primary_source_for_high_risk=bool(claims.get("require_primary_source_for_high_risk", True)),
        allow_full_rewrite=bool(constraints.get("allow_full_rewrite", False)),
        allow_fixture_candidate=bool(seo.get("allow_fixture_candidate", False)),
        min_audit_score=int(seo.get("min_audit_score", 90)),
        max_repairs=int(seo.get("max_repairs", 2)),
        brand_name=str(brand.get("brand_name", "")),
        voice=str(brand.get("voice", "")),
        audience=str(brand.get("audience", "")),
        cta_policy=str(brand.get("cta_policy", "preserve_existing")),
        edit_mode=str(constraints.get("edit_mode", "MINIMAL_DIFF")).upper(),
        min_numeric_evidence=int(constraints.get("minimum_verified_numeric_evidence", claims.get("minimum_verified_numeric_evidence", 2))),
        require_numeric_evidence=bool(constraints.get("require_two_verified_numeric_evidence", claims.get("require_two_verified_numeric_evidence", True))),
        require_external_numeric_evidence=bool(constraints.get("numeric_evidence_external_only", claims.get("numeric_evidence_external_only", True))),
        min_external_numeric_sources=int(constraints.get("minimum_distinct_external_numeric_sources", claims.get("minimum_distinct_external_numeric_sources", 2))),
        max_content_shrink_ratio_before_review=float(constraints.get("max_content_shrink_ratio_before_review", 0.25)),
        warnings=warnings,
    )
    if not pack.brand_name or pack.brand_name.startswith("YOUR_"):
        pack.warnings.append("brand_name chưa được điền; candidate chỉ có thể ở trạng thái review.")
    if not pack.voice or pack.voice.startswith("YOUR_"):
        pack.warnings.append("voice chưa được điền; không được giả định giọng thương hiệu.")
    return pack

