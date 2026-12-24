---
name: threads-content
description: Render an independent conversational Threads post package without automated replies or remote writes.
---
# Objective and non-goals

Create one useful local Threads post from a verified angle. Avoid thread farms,
reply automation and unsupported product claims.

# Triggers and exclusions

Trigger for an approved Threads profile/angle. Exclude container publishing,
reply/mention automation and unverified media capability.

# Required inputs and prerequisite checks

Require S02/S05 output, profile/policy evidence, optional target and media
capability status.

# Step-by-step procedure

1. Render an independent conversational text package.
2. Add zero or one target link only when useful.
3. Keep media references local and provenance-bound.
4. Return for S13 QA and human review.

# Quy tắc viết bài Threads (bắt buộc, D-0044)

Đọc và áp dụng toàn bộ `Skills/QUY_TAC_VIET_BACKLINK_SOCIAL.md` trước khi viết. Riêng Threads:

1. **Độ dài:** 300–480 ký tự, tính cả URL (giới hạn cứng 500).
2. **Dòng mở:** ≤ 80 ký tự, là một nhận định hoặc câu hỏi gây chú ý, không mở bằng tên thương hiệu.
3. **Thân:** 2–4 ý ngắn (gạch đầu dòng hoặc câu ngắn), mỗi ý một lời khuyên cụ thể theo góc nhìn đã chọn.
4. **Link:** câu dẫn ngay trước URL chứa **anchor loại B** (thương hiệu + sản phẩm, vd "nước giặt đồ lót FUWA3E"); URL đặt cuối bài và gửi kèm `link_attachment` để có thẻ xem trước.
5. **Từ khóa:** tối đa 2 lần. Tối đa 1 chủ đề (topic tag); không chuỗi hashtag.
6. **Không** tự trả lời, tag người khác, hay kêu gọi follow/like.
7. **Giọng:** trò chuyện, xưng "mình", như chia sẻ kinh nghiệm cá nhân của người làm thương hiệu.

# Mandatory rules and prohibited actions

Never create a remote container or publish from this Skill.

# Core validators / permitted tools / side effects

Use local renderer/QA only; side effect class `NONE`.

# Output schema and status codes

Return `skill_id=S08`, version, text, media refs, link count, hashes, evidence
refs and timestamp.

# Failure handling and stop conditions

Unknown profile/capability or policy returns `NEEDS_REVIEW`; no fallback to
browser or manual posting.

# Acceptance criteria and evidence

Independent content and 0/1-link cases pass; duplicate/reply automation cases
block.

# Examples (positive, negative, blocked)

Positive household knowledge post; negative auto-reply request; blocked missing
profile policy evidence.

# Tests / evals / source references

Use `templates/threads/template.yaml`, `core/content_engine.py` and S08 evals.
