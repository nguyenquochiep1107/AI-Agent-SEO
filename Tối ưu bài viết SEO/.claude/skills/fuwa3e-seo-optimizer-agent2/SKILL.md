---
name: fuwa3e-seo-optimizer-agent2
description: Tối ưu WordPress Post đã tồn tại trên fuwa.com.vn theo cặp query–URL trong Sheet1 (Agent 2) — nghiên cứu SERP Top 1–5, AI Overview, content gap, tạo candidate/diff/audit, metadata Rank Math. Dùng khi tối ưu, audit hoặc ghi lại một bài Fuwa.
---

# Agent 2 — lối vào cho Claude

Đây là lối vào. Quy tắc đầy đủ và canonical nằm ở:

`skills/Nhóm 2 — Chiến lược và tối ưu nội dung/agent2-content-optimization/SKILL.md`

Bắt buộc:
1. Đọc **toàn bộ** file canonical trên trước khi làm bất cứ việc gì, cùng `references/AGENT1_RULE_MAPPING.md` cạnh nó.
2. Đọc hai tài liệu Agent 1 mà file canonical yêu cầu (đã được cấp trong `.claude/settings.json`). Không đọc được → `BLOCKED_MISSING_AGENT1_WRITER_RULES`, dừng tạo bản sửa.
3. Đọc Rule Pack `skills/Nhóm 3 — Kiểm định chất lượng/brand-compliance/knowledge/`.
4. Tuân thủ `CLAUDE.md` và `AGENTS.md`. Nếu có mâu thuẫn, file canonical của skill và `DECISIONS.md` (quyết định mới nhất) thắng.

Ghi chú khi chạy bằng Claude: mọi chỗ ghi "Codex" trong tài liệu canonical áp dụng cho Claude. Artifact nghiên cứu web vẫn mang provenance `CODEX_WEB` (giữ nguyên tên).
