---
name: agent2-daily
description: Lượt chạy hằng ngày 09:00 (Asia/Ho_Chi_Minh) của Agent 2 fuwa.com.vn — nghiên cứu web cho mọi URL/query đến hạn trong Sheet1, tạo artifact CODEX_WEB, preflight, chạy batch live auto-publish, ghi marker. Dùng khi chạy lịch hằng ngày hoặc chạy bù (catch-up).
---

# Lượt chạy hằng ngày Agent 2 (thay cho Codex Automation)

Quy trình canonical: `skills/Nhóm 4 — Vận hành và xuất bản/runbooks/DAILY_AUTOMATION_RUNBOOK.md`. Đọc toàn bộ file đó, `CLAUDE.md` và skill `fuwa3e-seo-optimizer-agent2` trước. Nếu file này mâu thuẫn với runbook canonical, runbook thắng.

Chạy từ thư mục gốc dự án, trong PowerShell. Biến dùng dưới đây:
- `$SEO = ".\.venv\Scripts\seo-agent.exe"`
- `$WB = "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx"`
- `$D` = ngày hôm nay theo giờ Việt Nam, dạng `YYYY-MM-DD`.

## Bước 0 — Ngày và marker
1. Lấy ngày theo `Asia/Ho_Chi_Minh` (ví dụ `& .\.venv\Scripts\python.exe -c "from datetime import datetime; from zoneinfo import ZoneInfo; print(datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).date())"`; nếu thiếu tzdata thì dùng UTC+7).
2. Nếu `runtime/agent2-daily/$D/AUTOMATION_COMPLETED.json` đã tồn tại và hợp lệ → báo đã chạy, dừng (idempotent).
3. Tạo `runtime/agent2-daily/$D/AUTOMATION_STARTED.json` gồm timestamp, cwd, workbook, `cms_write=false`, `runner="claude-code"`. Nếu sau 09:00 mà chưa có marker → đây là catch-up, vẫn chạy.

## Bước 1 — Workbook bị khóa?
Nếu tồn tại file khóa `Bảng từ khóa cần tối ưu\~$bảng từ khóa cần tối ưu.xlsx` → ghi `BLOCKED_WORKBOOK_LOCKED` vào marker, không ghi CMS, dừng và báo.

## Bước 2 — Queue và hash workbook
```powershell
& $SEO agent2-batch-preflight --input $WB --as-of $D --out "runtime/agent2-daily/$D/preflight"
```
Đọc kết quả trong thư mục `--out` để lấy: `source_sha256` (SHA-256 của file workbook) và danh sách URL + query Sheet1 đến hạn/quá hạn. Không tự thêm hay đổi query/URL.

## Bước 3 — Nghiên cứu web (Claude thay Codex)
Với **mỗi** URL và **mỗi** query Sheet1 của URL đó:
- Dùng WebSearch (và WebFetch khi cần đọc trang) để thu thập tối đa 5 kết quả organic public HTTPS liên quan nhất, bỏ quảng cáo, bỏ URL private/không rõ nguồn.
- WebSearch **không phải** bảng xếp hạng Google theo vị trí/thiết bị: ghi `warnings: ["SERP_TOP5_PARTIAL: thứ tự kết quả là thứ tự công cụ tìm kiếm trả về trong phiên, không phải vị trí Google đã xác minh"]`.
- AI Overview: chỉ ghi `AVAILABLE`/`PARTIAL` khi thực sự quan sát được trên Google. Nếu không quan sát được → `"ai_overview": {"status": "UNKNOWN", "answer_blocks": [], "citations": [], "topics": []}` (tương đương `AI_OVERVIEW_NOT_VERIFIED`; không coi là vắng AIO).
- Không bịa title/snippet/URL. Không ghi credential.

Ghi artifact `runtime/agent2-web-research/$D.json` (UTF-8) đúng schema mà `CodexWebResearchBundle` trong `src/seo_agent/providers.py` kiểm tra:
```json
{
  "schema_version": 1,
  "provenance": "CODEX_WEB",
  "source_workbook_sha256": "<source_sha256 từ bước 2>",
  "captured_at": "<ISO 8601 +07:00>",
  "targets": {
    "<URL Sheet1 chính xác>": {
      "queries": {
        "<query Sheet1 chính xác>": {
          "captured_at": "<ISO 8601>",
          "organic_results": [
            {"position": 1, "url": "https://...", "title": "...", "snippet": "...", "result_type": "organic"}
          ],
          "ai_overview": {"status": "UNKNOWN", "answer_blocks": [], "citations": [], "topics": []},
          "warnings": ["SERP_TOP5_PARTIAL: ..."]
        }
      }
    }
  }
}
```
Giữ nhãn `CODEX_WEB` (code yêu cầu đúng giá trị này).

## Bước 3b — Viết content draft (bắt buộc)
Code không viết nội dung và không còn chèn đoạn mẫu. Với mỗi URL đến hạn, đọc raw content hiện tại và chấm **toàn bài** theo khung Agent 1 (DECISIONS 68, runbook mục 3b: Sapo, Mục lục `#anchor`, 4 H2 × 2 H3 có `id`, đoạn dẫn sau H2, đoạn ≤ 3 câu/100 từ, từ khóa chính trong heading + bôi đậm lần đầu, `<h2>Kết luận</h2>` một đoạn 70–110 từ ở cuối, `FUWA3E`, 3.000–4.000 từ). Dùng research bước 3 (Top 1–5, content gap) để quyết định nội dung, rồi viết draft `mode: "STANDARDIZE"` (sections + `conclusion_html`) nếu bài đã gần đạt khung, hoặc `mode: "FULL_REWRITE"` (`article_html` toàn bài + `sources`, giữ nguyên văn mọi khối `[caption]…[/caption]`/ảnh/CTA/shortcode) nếu bài thiếu khung. Audit chặn bằng `agent1-framework`. Ghi `runtime/agent2-content-drafts/$D.json` (provenance `AGENT_WRITTEN`, `source_workbook_sha256` = hash bước 2). Thêm `--content-drafts-file "runtime\agent2-content-drafts\$D.json"` vào lệnh bước 5. URL thiếu/sai draft sẽ `BLOCKED_CONTENT_DRAFT_*`, không ghi CMS; sửa draft rồi chạy lại bước 5 với `--out "runtime\agent2-daily\$D\run-2"` (không dùng lại `--out` cũ vì hàng đợi giữ URL ở BLOCKED).

## Bước 4 — Preflight artifact
```powershell
& $SEO agent2-serp-preflight --config config\settings.live.yaml --web-research-file "runtime\agent2-web-research\$D.json" --out "runtime\agent2-serp-preflight\$D"
```
Chỉ tiếp tục khi kết quả là `SERP_PROVIDER_READY`. Ngược lại → `BLOCKED_WEB_RESEARCH_UNAVAILABLE`, không fallback fixture, không ghi CMS, sửa artifact nếu lỗi là do schema/scope rồi chạy lại preflight tối đa 2 lần.

## Bước 5 — Batch live auto-publish
```powershell
& $SEO agent2-batch-run --mode live --auto-publish `
  --config config\settings.live.yaml `
  --web-research-file "runtime\agent2-web-research\$D.json" `
  --content-drafts-file "runtime\agent2-content-drafts\$D.json" `
  --input $WB --tracker $WB --as-of $D `
  --wp-env-file .env.agent2 `
  --gsc-token-json .secrets\gsc\token.json `
  --gsc-property "https://fuwa.com.vn/" `
  --out "runtime\agent2-daily\$D\run"
```
Không đọc nội dung `.env.agent2` hay `.secrets`. Nếu một bài lỗi, ghi lại artifact/next action và để batch tiếp tục bài kế tiếp. Không retry mù thao tác ghi chưa rõ kết quả.

## Bước 6 — Kiểm tra hoàn tất và marker cuối
1. Đối chiếu batch result với completion contract trong runbook (Content + internal links receipt, metadata receipt, public/cache verify, Sheet2 D/E/G/J/K).
2. Ghi `runtime/agent2-daily/$D/AUTOMATION_COMPLETED.json` với processed/completed/blocked/failed/cms_writes, run id và tracker hash.
3. Báo cáo ngắn bằng tiếng Việt: bài nào hoàn tất, bài nào BLOCKED/NEEDS_REVIEW và lý do, bước tiếp theo.
