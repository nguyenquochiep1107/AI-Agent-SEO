---
name: band-content
description: Prepare conditional community-useful BAND content locally while distinguishing private community visibility from public backlink evidence.
---
# Objective and non-goals

Prepare an offline/conditional community package. Do not join groups, post,
create a fake member identity or count a private group as a public backlink.

# Triggers and exclusions

Trigger only with approved group rules and owner scope. Otherwise return
`BLOCKED` and preserve an offline fixture only.

# Required inputs and prerequisite checks

Require S02/S05 output, group rules, membership/write permission evidence,
visibility classification and disclosure.

# Step-by-step procedure

1. Check the conditional scope and group policy.
2. Render useful community text with disclosure and zero/one optional link.
3. Label private/community-only visibility separately.
4. Return local package for QA; never invoke an adapter write.

# Quy tắc viết bài BAND (bắt buộc, D-0044 — áp dụng khi app được duyệt)

Đọc và áp dụng toàn bộ `Skills/QUY_TAC_VIET_BACKLINK_SOCIAL.md` trước khi viết. Riêng BAND:

1. **Độ dài:** 800–1.500 ký tự.
2. **Mở bài** bằng câu hỏi hoặc tình huống cho cộng đồng nhóm, sau đó chia sẻ kinh nghiệm theo góc nhìn đã chọn.
3. **Link:** 1 URL ở cuối, câu dẫn chứa **anchor loại B** (thương hiệu + sản phẩm).
4. **Từ khóa:** tối đa 3 lần. Không đăng lặp lại cùng nội dung sang nhiều nhóm.
5. Bài trong BAND chỉ hiển thị trong nhóm (COMMUNITY_ONLY); không ghi nhận là backlink công khai.

# Mandatory rules and prohibited actions

No self-promotion that violates group rules, no mass/community posting and no
public-backlink claim for private visibility.

# Core validators / permitted tools / side effects

Use local renderer/QA and the BAND registry; side effect class `NONE` while
conditional. `S18` evidence is required before any later remote operation.

# Output schema and status codes

Return `skill_id=S11`, version, community disclosure, visibility class, link
count, hashes, evidence refs and timestamp.

# Failure handling and stop conditions

Missing rules, membership, permission or visibility evidence is `BLOCKED`; no
manual/browser fallback.

# Acceptance criteria and evidence

Offline fixture can render only when explicit conditional approval is supplied;
private output is never counted as public backlink.

# Examples (positive, negative, blocked)

Positive approved green-living group fixture; negative unsolicited group post;
blocked missing band_key/membership/rules.

# Tests / evals / source references

Use `templates/band/template.yaml`, `core/content_engine.py`, S11 fixtures and
the BAND feasibility evidence.
