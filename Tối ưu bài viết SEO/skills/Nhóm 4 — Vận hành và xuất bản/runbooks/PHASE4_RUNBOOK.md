# Phase 4 Runbook — Batch, queue và GSC performance

Phase 4 bắt đầu bằng một queue an toàn. Queue chỉ chuẩn bị các URL đến hạn
theo workbook canonical; không tạo candidate giả, không gọi CMS và không bỏ qua
approval theo từng candidate.

## Chạy batch preflight

Từ thư mục Agent 2:

```powershell
& ".\.venv\Scripts\seo-agent.exe" agent2-batch-preflight `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --as-of 2026-12-07 `
  --out runtime\agent2-batch-preflight
```

Lệnh tạo:

- `runtime/agent2-batch-preflight/batch-manifest.json`: danh sách queue và
  trạng thái lịch;
- `runtime/agent2-batch-preflight/batch.sqlite3`: queue bền vững;
- `runtime/agent2-batch-preflight.log`: log CLI nếu chạy theo mẫu trên.

Các trường an toàn bắt buộc trong manifest:

- `no_cms_write: true` và `cms_writes: 0`;
- `candidate_approval_required: true`;
- `queue_key` ổn định theo SHA-256 workbook, URL, query và lịch;
- lần chạy lại cùng workbook không tạo queue item trùng (`enqueued_count=0`,
  `reused_count` tăng).
- worker claim atomically chuyển item sang `IN_PROGRESS`; lỗi `RETRYABLE` có thể
  claim lại với attempt tăng, còn `COMPLETED`/`BLOCKED` không chạy lại.

Queue item tiếp theo phải đi qua research → GSC mapping → candidate → audit →
approval riêng. Không triển khai batch live không cần owner approval từng
candidate vì trái với policy bảo vệ CMS của repository.

## Chạy worker fixture toàn batch

Sau preflight, worker dưới đây claim queue theo lịch và chạy research →
candidate → audit. Đây là fixture/dry-run; không có nhánh CMS write:

```powershell
& ".\.venv\Scripts\seo-agent.exe" agent2-batch-run `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --as-of 2026-12-07 `
  --out runtime\phase4-batch-run `
  --knowledge-dir knowledge `
  --max-items 10 `
  --max-attempts 2
```

Artifact chính:

- `batch-run.json`: kết quả claim/finish, audit score, trạng thái retry và
  `cms_writes=0`;
- `workflow/jobs/<job_id>/`: `original.json`, SERP/AIO/evidence, `gap.json`,
  `plan.json`, `candidate.json`, `diff.*`, `audit.json`, `report.md`;
- `batch.sqlite3`: trạng thái durable. `RETRYABLE` có thể chạy lại; item
  `COMPLETED` hoặc `BLOCKED` không bị POST lại.

`max-attempts` là giới hạn retry của queue. Nếu audit không đạt, item được
`BLOCKED`; nếu worker lỗi, item là `RETRYABLE` cho tới giới hạn rồi `FAILED`.

## Đọc lịch sử performance GSC

Lệnh dưới đây chỉ gọi Search Analytics read-only cho các query đang có trong
Sheet1 của một URL. Dòng không trả về được giữ là `NOT_AVAILABLE`, không đổi
thành 0. Priority là điểm triage, không phải dự báo ranking:

```powershell
& ".\.venv\Scripts\seo-agent.exe" agent2-gsc-history `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --url "https://fuwa.com.vn/lam-nuoc-rua-chen-tu-thien-nhien-tu-nhien-va-cac-loai/" `
  --token-json ".secrets\gsc\token.json" `
  --property "https://fuwa.com.vn/" `
  --as-of 2026-12-07 `
  --periods 7,14,28,56,90 `
  --out runtime\agent2-gsc-history
```

Artifact `history.json` lưu từng query, cửa sổ ngày, observed pages, mapping
status, clicks/impressions/CTR/position, priority và lý do. Không có
`MAPPING_VERIFIED` thì priority bị chặn; URL conflict không được reclassify.

## Tạo dashboard offline

```powershell
& ".\.venv\Scripts\seo-agent.exe" agent2-dashboard `
  --input runtime\phase4-batch-run `
  --out runtime\agent2-dashboard
```

Lệnh tạo `dashboard.json`, `dashboard.md` và `dashboard.html` từ artifact local.
Đây là dashboard kiểm tra một batch, không phải scheduler/monitoring liên tục;
không gọi network, không đọc credential và không có CMS write.

## Acceptance hiện tại

- Workbook canonical của tháng được đọc đúng Sheet1 và URL trùng được gom.
- Queue không tạo duplicate sau restart.
- Workbook nguồn không bị sửa và không có CMS write.
- Các lỗi publishing nguy hiểm (permalink không khớp, approval lệch hash,
  timeout, public verification fail, concurrent edit) đều fail-closed.
- Worker fixture xử lý queue đến hạn qua research → candidate → audit, có
  artifact riêng, retry bounded và không CMS write.
- Performance windows GSC 7/14/28/56/90 ngày giữ nguyên trạng thái thiếu dữ
  liệu; delta chỉ tính khi cả hai cửa sổ có dữ liệu; priority có mapping và
  lý do rõ ràng.

Phần còn lại của Phase 4 chỉ là interactive monitoring UI/scheduler nâng cao.
Đây không phải điều kiện cần cho CLI MVP; các live GSC/CMS run vẫn cần
credentials, scope, budget và approval cụ thể.
