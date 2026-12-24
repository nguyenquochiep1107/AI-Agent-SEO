---
name: workflow-orchestration
description: Checkpoint, state machine, resume và idempotency cho pipeline Agent 2 fuwa.com.vn (Sheet1 → snapshot → research → candidate → audit → write → readback → Sheet2). Dùng khi chạy lại, resume, hoặc kiểm tra một lượt đã hoàn tất chưa.
---

# Workflow orchestration — lối vào cho Claude

Quy tắc canonical: `skills/Nhóm 4 — Vận hành và xuất bản/workflow-orchestration/SKILL.md`.
Đọc kèm `skills/Nhóm 4 — Vận hành và xuất bản/project-governance/DECISIONS.md` (mục 45–48 trở đi) và `DAILY_AUTOMATION_RUNBOOK.md`.

Không kết luận một lượt đã chạy hay một bài đã hoàn tất nếu thiếu marker, run record, batch result, receipts Content + metadata và tracker reconciliation của cùng ngày.
