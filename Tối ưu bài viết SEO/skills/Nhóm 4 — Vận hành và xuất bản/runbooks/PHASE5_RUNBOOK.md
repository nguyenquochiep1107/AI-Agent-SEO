# Phase 5 Runbook — Monitoring, decay và feedback an toàn

Phase 5 dùng queue SQLite theo từng `site_id`. Worker chỉ đọc snapshot đã có
provenance rõ ràng, so sánh các cửa sổ tương đương và tạo proposal để người
duyệt. Không tự ghi WordPress, không tự sửa Rule Pack và auto-publish mặc định
luôn tắt.

## Chạy fixture monitoring

```powershell
& ".\.venv\Scripts\seo-agent.exe" agent2-monitor-fixture `
  --snapshot examples\monitoring_snapshot.example.json `
  --site-id fuwa-fixture `
  --site-url "https://fuwa.com.vn/" `
  --as-of 2026-12-07 `
  --out runtime\phase5-monitoring `
  --db runtime\phase5-monitoring\monitoring.sqlite3
```

Snapshot phải có baseline/current, cùng site/URL/query/device/country/search
type và cửa sổ ngày rõ ràng. Dữ liệu thiếu bị giữ là `NOT_AVAILABLE` hoặc
`INSUFFICIENT_DATA`; không đổi thành zero và không tạo decay claim.

Artifact `monitoring-run.json` lưu:

- trạng thái queue và số attempt;
- delta clicks/impressions/CTR/position;
- `DECAY_SIGNAL`, `NO_DECAY_SIGNAL` hoặc `INSUFFICIENT_DATA`;
- confounders như seasonality, query changes, Google updates;
- proposal có `version`, `PROPOSED_REVIEW_REQUIRED` hoặc
  `MANUAL_REVIEW_REQUIRED`.

## Kill switch và auto-low-risk

Bật kill switch cho site:

```powershell
& ".\.venv\Scripts\seo-agent.exe" agent2-monitor-control `
  --site-id fuwa-fixture `
  --site-url "https://fuwa.com.vn/" `
  --db runtime\phase5-monitoring\monitoring.sqlite3 `
  --kill-switch-on
```

Tắt kill switch dùng `--kill-switch-off`. Cờ auto-low-risk chỉ là opt-in
configuration và không cấp quyền CMS:

```powershell
& ".\.venv\Scripts\seo-agent.exe" agent2-monitor-control `
  --site-id fuwa-fixture `
  --site-url "https://fuwa.com.vn/" `
  --db runtime\phase5-monitoring\monitoring.sqlite3 `
  --auto-low-risk-on
```

Ngay cả khi cờ này bật, implementation hiện tại vẫn không publish và không
đổi policy. Chủ đề `safety`, `health`, `certification`, `children`,
`performance`, `environmental_impact` và `product_claims` luôn bị chặn vào
`MANUAL_REVIEW_REQUIRED`.

## Acceptance đã kiểm thử

- Queue idempotent, restart/retry tăng attempt và không trộn site.
- Kill switch chặn claim mới ngay cả khi queue đã đến hạn.
- Baseline/current không comparable thì không tạo decay signal.
- Decay chỉ là tín hiệu, không quy kết nguyên nhân và không tự tạo candidate.
- Learning proposal có version nhưng không tự sửa Rule Pack.
- Fixture E2E hoàn tất 4 cửa sổ 7/14/28/56 ngày, 1 decay proposal review,
  `cms_writes=0`.

Recurring OS scheduler và live auto-publish không bật trong bản này; muốn bật
phải có site-specific approval, credentials, budget, audit, backup, freshness
guard, kill switch và rollback test riêng.
