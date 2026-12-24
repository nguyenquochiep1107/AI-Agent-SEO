---
name: linkedin-content
description: Render an evidence-backed professional LinkedIn post for an approved identity without impersonation or publishing.
---
# Objective and non-goals

Create a local professional post package. Do not treat a member profile as a
company page, invent B2B claims or call LinkedIn APIs.

# Triggers and exclusions

Trigger for an approved LinkedIn angle. Exclude unknown identity, unsupported
claims, undisclosed affiliation and any automated engagement.

# Required inputs and prerequisite checks

Require S02 snapshot, S05 angle, identity/policy evidence, optional target and
readback capability status.

# Step-by-step procedure

1. Compose evidence-backed text useful without the link.
2. Add affiliation disclosure when brand relationship is relevant.
3. Count zero or one target link and bind revision/evidence hashes.
4. Return local package for QA/review.

# Quy tắc viết bài LinkedIn (bắt buộc, D-0044)

Đọc và áp dụng toàn bộ `Skills/QUY_TAC_VIET_BACKLINK_SOCIAL.md` trước khi viết. Riêng LinkedIn:

1. **Độ dài:** 900–1.500 ký tự (giới hạn cứng 3.000).
2. **Hai dòng đầu** (khoảng 200 ký tự, phần hiện trước "xem thêm") phải nêu vấn đề hoặc bài học cụ thể, không chào hỏi chung chung.
3. **Cấu trúc:** vấn đề của khách hàng/ngành → góc nhìn hoặc kinh nghiệm của Fuwa Biotech → 3 ý đánh số → câu kết/CTA mềm.
4. **Link:** 1 URL ở cuối bài, câu dẫn chứa **anchor loại C** (mô tả tự nhiên, vd "hướng dẫn chọn nước giặt cho đồ ren"); kèm thẻ bài viết (article) trỏ cùng URL.
5. **Từ khóa:** tối đa 3 lần. Tối đa 3 hashtag ở cuối, có thể bỏ.
6. **Giọng:** doanh nghiệp, xưng "chúng tôi" (Fuwa Biotech), chuyên môn nhưng dễ hiểu; không quảng cáo lộ liễu kiểu "mua ngay".
7. Ký tự đặc biệt `( ) [ ] { } < > @ # * _ ~ | \` được script tự escape theo định dạng LinkedIn.

# Mandatory rules and prohibited actions

Never use a personal identity as a company identity or fabricate testimonials.

# Core validators / permitted tools / side effects

Use `ContentRenderer` and `ContentQA`; side effect class `NONE`.

# Output schema and status codes

Return `skill_id=S07`, version, identity evidence, revision/content hash,
disclosure, link count and evidence refs.

# Failure handling and stop conditions

Unknown identity, missing claim evidence or missing disclosure becomes
`NEEDS_REVIEW`/`FAIL`; no API write.

# Acceptance criteria and evidence

Professional post differs from other platform renderers and passes 0/1-link
and unsupported-claim fixtures.

# Examples (positive, negative, blocked)

Positive circular-economy insight with source; negative company claim without
evidence; blocked member/company identity mismatch.

# Tests / evals / source references

Use `templates/linkedin/template.yaml`, S02/S05, `core/content_engine.py` and
S07 eval fixtures.
