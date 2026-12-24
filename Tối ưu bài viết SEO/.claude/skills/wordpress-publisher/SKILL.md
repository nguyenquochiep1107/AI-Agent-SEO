---
name: wordpress-publisher
description: Cổng ghi WordPress và Rank Math cho Agent 2 fuwa.com.vn — resolve URL/Post ID, backup, freshness, ghi content và metadata thành hai transaction, GET/public readback, rollback. Dùng trước mọi thao tác ghi hoặc rollback CMS.
---

# WordPress publisher — lối vào cho Claude

Quy tắc canonical:

- `skills/Nhóm 4 — Vận hành và xuất bản/wordpress-publisher/SKILL.md`
- `skills/Nhóm 4 — Vận hành và xuất bản/wordpress-publisher/references/WORDPRESS_RANK_MATH_CONNECTION.md`

Đọc đầy đủ cả hai trước khi chạy bất kỳ lệnh ghi nào (`agent2-batch-run --auto-publish`, `agent2-write-content`, `agent2-rollback`).

Nhắc lại các điểm không được vi phạm:
- Chỉ ghi qua CLI `seo-agent` có gate; không tự gọi REST API WordPress bằng tay.
- Content + internal links và Rank Math SEO Title + Meta Description là hai transaction riêng, mỗi transaction cần receipt, GET readback, public verify.
- Không sửa Focus Keyword, URL, slug, status, taxonomy, media hay field ngoài allowlist.
- Không retry mù thao tác ghi chưa rõ kết quả.
- Không đọc `.env.agent2`; chỉ truyền `--wp-env-file .env.agent2`.
