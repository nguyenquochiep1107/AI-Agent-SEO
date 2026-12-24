---
name: tumblr-content
description: Render an NPF-oriented Tumblr microblog package with tags, alt text and an optional target link.
---
# Objective and non-goals

Create a local Tumblr microblog package. Do not copy an entire website article
or assume draft/queue/permalink behavior before read-only evidence.

# Triggers and exclusions

Trigger for an approved Tumblr blog angle. Exclude unverified NPF fields,
unlicensed media and remote draft/queue operations.

# Required inputs and prerequisite checks

Require S05 angle, blog capability/policy evidence, optional target, tags and
media provenance.

# Step-by-step procedure

1. Render text blocks, tags and alt text according to the local template.
2. Include zero or one target link.
3. Bind evidence and media hashes to the revision.
4. Return local package to QA.

# Quy tắc viết bài Tumblr (bắt buộc, D-0044)

Đọc và áp dụng toàn bộ `Skills/QUY_TAC_VIET_BACKLINK_SOCIAL.md` trước khi viết. Riêng Tumblr:

1. **Độ dài:** 450–800 từ hiển thị. Tiêu đề (heading1) chứa từ khóa chính hoặc biến thể, không trùng tiêu đề bài gốc.
2. **Cấu trúc:** đoạn mở nêu vấn đề thực tế (2–3 câu) → 3–5 mục heading2 theo góc nhìn đã chọn → đoạn kết có câu hỏi mở cho người đọc.
3. **Link:** đúng 1 link, đặt trong đoạn thứ 2–4, gắn vào **anchor loại A** (từ khóa có volume cao nhất của URL ở lần đầu, xoay vòng ở lần sau). Câu chứa link phải giải thích người đọc nhận được gì.
4. **Từ khóa:** tối đa 4 lần kể cả tiêu đề; dùng thêm biến thể tự nhiên.
5. **Tag:** 4–6 tag. Tag 1 = từ khóa chính, có `FUWA3E`, còn lại là chủ đề rộng (vd "giặt đồ", "sống xanh"). Không tag không liên quan.
6. **Ảnh:** nếu có ảnh hợp lệ (ảnh sản phẩm từ fuwa.com.vn hoặc ảnh tự tạo đã duyệt) thì 1 ảnh có ALT mô tả; không có thì để trống, không dùng ảnh trôi nổi.
7. **Giọng:** thân thiện, xưng "mình/bạn", câu ngắn, ví dụ cụ thể.

# Mandatory rules and prohibited actions

Do not claim a scheduled item is published or reuse the full source article.

# Core validators / permitted tools / side effects

Use local renderer/media/QA only; side effect class `NONE`.

# Output schema and status codes

Return `skill_id=S10`, version, NPF-oriented blocks/tags, link count, hashes,
evidence refs and timestamp.

# Failure handling and stop conditions

Unknown NPF/readback contract, missing alt or duplicate returns review/block.

# Acceptance criteria and evidence

Block/link/tag/alt fixtures validate without any Tumblr API call.

# Examples (positive, negative, blocked)

Positive short educational microblog; negative copied full article; blocked
unknown blog/permalink capability.

# Tests / evals / source references

Use `templates/tumblr/template.yaml`, `core/content_engine.py` and S10 evals.
