---
name: content-angle-planning
description: Produce a useful, platform-fit and link-optional content angle from verified target and brand context.
---
# Objective and non-goals

Create a deterministic angle plan that remains useful if the link is removed.
This Skill does not write final platform content or create policy-evading
variants.

# Triggers and exclusions

Trigger after target/account/placement planning and before rendering. Exclude
unverified claims, new communities, duplicate history and link-only pitches.

# Required inputs and prerequisite checks

Require target ID/status, brand snapshot, audience, purpose, format, placement
and prior angle history.

# Step-by-step procedure

1. Confirm target and placement are approved for the requested platform.
2. Select one audience/use case/purpose/format combination.
3. Bind claims to evidence and state that the link is optional.
4. Derive a stable angle ID and utility statement.
5. Return the plan for a platform-specific renderer.

# Quy tắc chọn góc nhìn (bắt buộc, D-0044)

Áp dụng mục 1–2 của `Skills/QUY_TAC_VIET_BACKLINK_SOCIAL.md`: đọc bài gốc và ghi 3–5 ý chính trước khi chọn góc; chọn 1 trong 7 kiểu góc
nhìn, khác cách trình bày của bài gốc nhưng bám đúng chủ đề chính của bài đích và ý định của từ khóa
(không lấy ý phụ của trang làm chủ đề, D-0052); cùng MÃ BÀI mỗi nền tảng một góc khác nhau; không lặp góc đã dùng trong
lịch sử `KIEM_SOAT_BACKLINK`. Không đọc được bài gốc thì trả `BLOCKED_SOURCE_NOT_READ`.

# Mandatory rules and prohibited actions

Do not use angle changes to evade moderation or duplicate detection. Do not
force a target link or imply independent-user identity.

# Core validators / permitted tools / side effects

Use `AnglePlanner` and local history. Side effect class: `NONE`.

# Output schema and status codes

Output `skill_id`, `skill_version`, `angle_id`, `target_id`, `platform`,
`audience`, `purpose`, `format`, `evidence_id`, `link_optional`, `utility`,
`reason_codes` and `timestamp`.

# Failure handling and stop conditions

Stop on missing target, unsupported placement, absent evidence for a required
claim or a duplicate angle requiring review.

# Acceptance criteria and evidence

Same inputs yield the same angle ID. The utility statement remains valid with
zero links. A platform-specific angle differs by purpose/format, not by spammy
text mutation.

# Examples (positive, negative, blocked)

- Positive: a Vietnamese household cleaning checklist angle.
- Negative: a repeated exact angle is sent to duplicate review.
- Blocked: missing brand evidence prevents a claim-based angle.

# Tests / evals / source references

Use `core/angle_planner.py`, `core/models.py` and S05 fixtures.
