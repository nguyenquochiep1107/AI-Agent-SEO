---
name: backlink-entity-qa
description: Verify target-link count, entity context and usefulness without claiming dofollow, indexing or ranking impact.
---
# Objective and non-goals

Check the complete payload for zero-or-one target link and evidence-backed
entity context. Do not force link placement or infer SEO authority.

# Triggers and exclusions

Trigger after rendering and before S13 completion. Exclude unverified target,
multiple target links and unsupported ranking/index claims.

# Required inputs and prerequisite checks

Require package, target record, brand snapshot, link mode and structured fields.

# Step-by-step procedure

1. Count target URL in text, URL fields, blocks and media/link fields.
2. Check target status and entity evidence.
3. Confirm content remains useful with no link.
4. Return a local link/entity report.

# Quy tắc kiểm tra backlink (bắt buộc, D-0044)

Kiểm tra theo checklist mục 9 của `Skills/QUY_TAC_VIET_BACKLINK_SOCIAL.md`, thêm:

1. Đúng 1 link, trỏ URL `URL_VERIFIED`, không link ngoài khác.
2. Loại anchor khớp nền tảng (Tumblr A, Threads B, LinkedIn C, Pinterest A, BAND B) hoặc theo xoay vòng đã ghi;
   tỷ lệ anchor toàn chiến dịch gần A 30% / B 40% / C 30%, lệch quá 15 điểm thì báo `ANCHOR_MIX_REVIEW`.
3. Mật độ từ khóa trong giới hạn từng nền tảng; vượt thì `NEEDS_REVISION`.
4. Không câu bị cấm ở mục 5; có thì `BLOCKED_CLAIM`.
5. Không ghi dofollow/index/ranking khi chưa có bằng chứng.

# Mandatory rules and prohibited actions

Zero links is valid. Never claim dofollow, Google index or ranking causality.

# Core validators / permitted tools / side effects

Use content package fields and deterministic QA; side effect class `NONE`.

# Output schema and status codes

Return `skill_id=S15`, version, content hash, link count, target status,
entity evidence refs, reason codes and timestamp.

# Failure handling and stop conditions

Unknown target or more than one target link blocks; unsupported SEO claims are
removed or sent to review.

# Acceptance criteria and evidence

0/1 links pass when otherwise valid; 2 links fail; URL/brand commonality alone
does not create duplicate or SEO claims.

# Examples (positive, negative, blocked)

Positive useful no-link package; negative duplicate target URL in text and field;
blocked target verification unknown.

# Tests / evals / source references

Use `core/content_engine.py`, `core/content_qa.py`, S04 and S15 eval fixtures.
