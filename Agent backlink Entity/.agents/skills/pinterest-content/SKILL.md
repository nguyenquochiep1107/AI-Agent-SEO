---
name: pinterest-content
description: Render a useful local Pinterest Pin package with authorized media, alt text and zero-or-one optional target link.
---
# Objective and non-goals

Create a local Pin package from an approved angle and board capability. Do not
call Pinterest, create a remote draft or claim public visibility.

# Triggers and exclusions

Trigger for a Pinterest content revision. Exclude unlicensed media, unsupported
claims, more than one target link and browser/manual posting.

# Required inputs and prerequisite checks

Require S05 angle, S02 brand snapshot, S12 media result/capability, board rules,
policy verdict and link mode.

# Step-by-step procedure

1. Render title, description and alt text using the Pinterest template.
2. Include no link or exactly one owner-approved target link.
3. Bind media hash/license and evidence refs to the revision.
4. Return local package for S13 QA and human review.

# Quy tắc viết Pin Pinterest (bắt buộc, D-0044 — áp dụng khi có Standard access)

Đọc và áp dụng toàn bộ `Skills/QUY_TAC_VIET_BACKLINK_SOCIAL.md` trước khi viết. Riêng Pinterest:

1. **Tiêu đề:** ≤ 100 ký tự, bắt đầu bằng **anchor loại A** (từ khóa của URL).
2. **Mô tả:** 250–500 ký tự (giới hạn 800), 2–3 câu lợi ích/mẹo theo góc nhìn đã chọn, nhắc FUWA3E 1 lần.
3. **Link:** chỉ ở trường link của Pin, trỏ URL bài đích đã xác minh.
4. **Ảnh:** dọc 2:3 (vd 1000×1500), có ALT mô tả; chỉ dùng ảnh được phép.
5. **Board:** theo DANH MỤC của bài đích; không tạo board mới khi chưa duyệt.

# Mandatory rules and prohibited actions

Do not invent visual claims, use unlicensed assets or force a link.

# Core validators / permitted tools / side effects

Use `ContentRenderer`, `MediaValidator` and `ContentQA`. Side effect class:
`NONE`.

# Output schema and status codes

Return `skill_id=S06`, version, instance/revision, input/content hash, fields,
media refs, link count, evidence refs, reason codes and timestamp.

# Failure handling and stop conditions

Missing title/alt/media/evidence or link count above one returns `FAIL` or
`NEEDS_REVIEW`; no publisher is called.

# Acceptance criteria and evidence

Golden cases cover no-link, one-link, two-link, missing asset, bad license and
unsupported claim.

# Examples (positive, negative, blocked)

Positive checklist with authorized image; negative two target links; blocked
missing alt text or board policy.

# Tests / evals / source references

Use `templates/pinterest/template.yaml`, `core/content_engine.py`,
`core/content_qa.py` and S06 fixtures.
