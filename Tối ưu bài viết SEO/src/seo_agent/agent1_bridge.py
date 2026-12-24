"""Import the verified Agent 1 contract into Agent 2's Rule & Knowledge Pack.

The bridge deliberately imports policy, not credentials or executable Agent 1
runtime state. The generated pack is marked ``DRAFT`` because Agent 2 has a
different write boundary: it edits an existing Post and must preserve its URL,
identity, media and CMS-owned blocks.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


class Agent1ImportError(ValueError):
    """Raised when the Agent 1 source cannot be imported safely."""


@dataclass(frozen=True)
class Agent1Source:
    path: Path
    role: str


REQUIRED_SOURCES = (
    ("AGENT.md", "agent identity and hard boundaries"),
    ("README.md", "agent scope and default sources"),
    ("QUY_TRINH_VA_QUY_TAC.md", "workflow and quality gates"),
)

OPTIONAL_ROOT_SOURCES = (
    ("content_plan.py", "Content Plan reader contract"),
    ("agent1_quality_gate.py", "quality gate implementation"),
    ("internal_link_policy.py", "internal-link implementation"),
    ("conclusion_quality.py", "conclusion quality implementation"),
    ("safety.py", "write safety implementation"),
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _source_entries(agent1_dir: Path) -> list[Agent1Source]:
    entries: list[Agent1Source] = []
    missing: list[str] = []
    for relative, role in REQUIRED_SOURCES:
        path = agent1_dir / relative
        if not path.is_file():
            missing.append(str(path))
        else:
            entries.append(Agent1Source(path, role))
    if missing:
        raise Agent1ImportError("Thiếu nguồn Agent 1 bắt buộc: " + "; ".join(missing))

    for relative, role in OPTIONAL_ROOT_SOURCES:
        path = agent1_dir / relative
        if path.is_file():
            entries.append(Agent1Source(path, role))

    official_skill = (
        agent1_dir.parent
        / "Skills"
        / "Viết bài SEO Agent 1"
        / "FUWA3E_SEO_WRITER_SKILL.md"
    )
    official_workflow = (
        agent1_dir.parent
        / "Skills"
        / "Viết bài SEO Agent 1"
        / "Quy trình viết bài"
        / "QUY_TRINH_VIET_BAI_AGENT_1.md"
    )
    for path, role in (
        (official_skill, "official SEO Writer Skill"),
        (official_workflow, "official SEO Writer workflow"),
    ):
        if path.is_file():
            entries.append(Agent1Source(path, role))

    return entries


def inspect_agent1(agent1_dir: str | Path) -> tuple[Path, list[Agent1Source]]:
    """Validate the source folder and return immutable source entries."""
    root = Path(agent1_dir).expanduser().resolve()
    if not root.is_dir():
        raise Agent1ImportError(f"Thư mục Agent 1 không tồn tại: {root}")
    return root, _source_entries(root)


def _policy_files() -> dict[str, str]:
    """Return the intentionally conservative FUWA3E-derived policy files."""
    return {
        "seo_policy.yaml": """schema_version: \"1.0\"
status: DRAFT
policy_id: fuwa3e-agent2-inherited-agent1-v1
locale: vi-VN
site_scope: \"https://fuwa.com.vn\"
url_scope: \"https://fuwa.com.vn/\"
url_scope_rule: \"Chỉ URL thuộc fuwa.com.vn có trong Sheet1; giữ nguyên taxonomy WordPress.\"
agent_role: OPTIMIZE_EXISTING_ARTICLES
input_contract: \"User-supplied keyword workbook + existing article URLs\"
new_post_allowed: false
source_agent: \"Agent 1 — Viết bài SEO — FUWA3E Home Care\"
primary_keyword_required: true
allowed_actions: [KEEP, UPDATE, ADD, MERGE, REMOVE]
protected_fields: [url, slug, canonical, indexability, identity, author, publish_date, taxonomy, media, featured_image, cta, tracking, gutenberg, shortcode, custom_builder, rank_math]
allowed_metadata_fields: [seo_title, meta_description]
require_evidence_for_new_claims: true
min_audit_score: 90
max_repairs: 2
allow_fixture_candidate: false
human_review_required_for: [brand_claim, health, safety, certification, performance, environmental_impact, price, review]
""",
        "brand_profile.yaml": """schema_version: \"1.0\"
status: DRAFT
brand_id: fuwa3e-home-care
brand_name: FUWA3E
audience: \"Người dùng Việt Nam quan tâm giải pháp làm sạch Home Care và cần thông tin rõ ràng để lựa chọn, sử dụng đúng.\"
voice: \"Tiếng Việt có dấu 100%; chuyên nghiệp nhưng gần gũi, rõ ràng, hữu ích, trung thực; áp dụng 5C: Concise, Coherent, Confident có căn cứ, Contextual và Clear.\"
tone: [clear, helpful, honest, professional, friendly]
allowed_terms: [FUWA3E, Home Care, Eco-Enzyme, \"enzyme vỏ dứa\"]
forbidden_terms: [\"cam kết lên Top\", \"bảo đảm lên Top\", \"bảo đảm xuất hiện trong Google AI Overview\"]
cta_policy: preserve_existing
sensitive_topics: [health, children, certification, product_claims, safety, performance, environmental_impact]
visible_brand_casing: FUWA3E
""",
        "claim_policy.yaml": """schema_version: \"1.0\"
status: DRAFT
require_evidence_for_new_claims: true
require_primary_source_for_high_risk: true
require_two_verified_numeric_evidence: true
minimum_verified_numeric_evidence: 2
minimum_distinct_external_numeric_sources: 2
numeric_evidence_external_only: true
numeric_evidence_rule: \"Mỗi bài phải có ít nhất 2 dẫn chứng định lượng đã xác minh từ nguồn bên ngoài website FUWA; mỗi dẫn chứng có giá trị, đơn vị, URL/report, phạm vi áp dụng và thời điểm truy xuất.\"
numeric_evidence_source_rule: \"Cho phép nguồn Statista, Nielsen/NielsenIQ, PwC, cơ quan nhà nước, tổ chức quốc tế hoặc nghiên cứu chuyên môn khi URL/report, thời điểm và phạm vi được kiểm chứng; không dùng snippet, đối thủ hoặc AI Overview làm nguồn độc lập.\"
first_party_numeric_data_rule: \"Số liệu từ trang FUWA/SKU có thể mô tả sản phẩm nhưng không được tính vào quota external numeric evidence.\"
numeric_evidence_failure_status: NEEDS_EVIDENCE
high_risk_categories: [health, safety, certification, performance, disinfection, environmental_impact, ingredients, manufacturing_origin, price, review]
forbidden_claim_patterns: [\"không hóa chất\", \"an toàn tuyệt đối\", \"100% an toàn\", \"chữa bệnh\", \"tác dụng y tế\", \"cam kết lên Top\", \"bảo đảm lên Top\", \"bảo đảm xuất hiện trong Google AI Overview\"]
approved_claims: []
claim_scope_rule: \"Chỉ khẳng định theo đúng SKU, nhãn, tài liệu chính thức hoặc nguồn chuyên môn đã xác minh; thiếu bằng chứng thì bỏ hoặc viết lại, không suy diễn.\"
source_rule: \"Mỗi claim trọng tâm phải có URL/file và phạm vi sử dụng; phân biệt dữ kiện, tuyên bố thương hiệu và trải nghiệm.\"
""",
        "content_constraints.yaml": """schema_version: \"1.0\"
status: DRAFT
preserve_blocks: [cta, media, featured_image, shortcode, tracking, gutenberg, custom_builder, toc, existing_internal_links, rank_math, schema]
allow_full_rewrite: true
edit_mode: MINIMAL_DIFF
full_rewrite_requires: [intent_failure, high_priority_gap_count, evidence_plan, owner_approval]
full_rewrite_high_priority_gap_threshold: 3
max_content_shrink_ratio_before_review: 0.25
require_section_decision_table: true
require_two_verified_numeric_evidence: true
minimum_verified_numeric_evidence: 2
minimum_distinct_external_numeric_sources: 2
numeric_evidence_external_only: true
numeric_evidence_fields: [claim, value, unit, source_url, source_scope, captured_at]
numeric_evidence_failure_status: NEEDS_EVIDENCE
numeric_evidence_source_rule: \"Ít nhất 2 URL độc lập bên ngoài website FUWA; chấp nhận báo cáo/khảo sát Statista, Nielsen/NielsenIQ, PwC, cơ quan nhà nước, tổ chức quốc tế hoặc nghiên cứu chuyên môn khi có URL/report, thời điểm và phạm vi xác minh được.\"
first_party_numeric_data_rule: \"Dữ liệu từ trang FUWA/SKU chỉ dùng mô tả đúng sản phẩm và không được tính vào quota external numeric evidence.\"
allow_url_change: false
allow_canonical_change: false
allow_indexability_change: false
allow_new_internal_links_without_verified_destination: false
preserve_existing_cta: true
preserve_existing_media: true
preserve_existing_identity: true
preserve_existing_metadata_unless_allowlisted: true
edit_scope: \"Được phép rewrite toàn bộ nội dung biên tập khi có GAP/evidence; vẫn bảo vệ trường kỹ thuật, media, CTA và nội dung protected.\"
preservation_rule: \"Giữ lại phần nội dung đang hữu ích; mặc định patch theo section và không cắt quá 25% nếu chưa có review.\"
section_decision_rule: \"Mỗi section phải được đánh dấu KEEP/UPDATE/ADD/MERGE/REMOVE kèm lý do và evidence.\"
conclusion_rule: \"Kết luận là section cuối, một đoạn 70–110 từ, không CTA và không thêm claim mới.\"
paragraph_rule: \"Đoạn văn nội dung thường 2–3 câu; xem xét tách nếu vượt 3 câu hoặc khoảng 100 từ.\"
internal_link_rule: \"Chỉ link tới Post thật, cùng danh mục, liên quan, đã xác minh; mỗi URL tối đa một lần; không bịa URL.\"
""",
    }


def write_agent1_rule_pack(
    agent1_dir: str | Path,
    output_dir: str | Path,
    *,
    replace: bool = False,
) -> dict[str, object]:
    """Generate a versioned Rule Pack and source manifest from Agent 1.

    Existing non-template packs are never overwritten unless ``replace=True``.
    The operation does not copy Agent 1 source files and never reads ``.env``.
    """
    root, sources = inspect_agent1(agent1_dir)
    out = Path(output_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    policy = _policy_files()
    paths = [out / name for name in policy]
    if not replace:
        protected = [
            str(path)
            for path in paths
            if path.exists() and "status: TEMPLATE" not in path.read_text(encoding="utf-8")
        ]
        if protected:
            raise Agent1ImportError(
                "Rule Pack hiện hữu không phải TEMPLATE; dùng --replace nếu đã review: "
                + "; ".join(protected)
            )
    for path, content in ((out / name, content) for name, content in policy.items()):
        path.write_text(content.rstrip() + "\n", encoding="utf-8")

    manifest = {
        "schema_version": "1.0",
        "import_type": "AGENT1_RULES_TO_AGENT2_KNOWLEDGE",
        "status": "DRAFT",
        "agent1_dir": str(root),
        "site_scope": "https://fuwa.com.vn",
        "url_scope": "https://fuwa.com.vn/",
        "url_scope_approval": "OWNER_APPROVED_2026-12-04; Sheet1 URLs only; WordPress taxonomy unchanged",
        "agent_role": "OPTIMIZE_EXISTING_ARTICLES",
        "input_contract": "User-supplied keyword workbook + existing article URLs",
        "excluded_from_import": [
            ".env",
            "credentials",
            "tokens",
            "WordPress write state",
            "Agent 1 Content Plan",
            "Agent 1 keyword workbook",
        ],
        "sources": [
            {
                "path": str(source.path),
                "role": source.role,
                "sha256": _sha256(source.path),
            }
            for source in sources
        ],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "review_required": [
            "Xác nhận mọi URL đầu vào là bài đã tồn tại trên fuwa.com.vn và có trong Sheet1.",
            "Xác nhận quyền sửa nội dung hiện có theo từng post/section.",
            "Xác nhận CTA được phép và các từ/claim cấm bổ sung.",
            "Xác nhận metadata SEO nào được phép ghi lên CMS.",
        ],
    }
    (out / "agent1_source_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {
        "output_dir": str(out),
        "status": "DRAFT",
        "site_scope": "https://fuwa.com.vn",
        "source_count": len(sources),
        "files": [path.name for path in paths] + ["agent1_source_manifest.json"],
    }

