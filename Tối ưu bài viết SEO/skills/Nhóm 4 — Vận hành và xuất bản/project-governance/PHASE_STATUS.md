# Trạng thái Phase 0–5

## Phase 0 — Foundation

- [x] Packaging, config, env example, gitignore
- [x] URL/SSRF validation và redaction helper
- [x] SQLite job/artifact store, transition guards, budget ledger
- [x] CLI help, fixture generation, validation và research command
- [x] 35 skill handoff files được tổ chức dưới 4 nhóm trong `skills/`
- [x] Fixture workbook `.xlsx` và test suite

## Phase 1 — Research Engine

- [x] Read-only Excel reader, Vietnamese header mapping, row errors, dedup/conflict
- [x] Original page snapshot và extracted sections/metadata
- [x] SERP fixture adapter giữ rank 1–5, own URL và URL overlap mapping
- [x] AIO fixture adapter phân biệt AVAILABLE/NOT_AVAILABLE/PARTIAL/FETCH_FAILED/NOT_REQUESTED
- [x] Competitor observations với UNKNOWN khi fetch không thành công
- [x] Intent + keyword scope + evidence provenance
- [x] GAP matrix với ABSENT/PARTIAL/ADEQUATE/UNKNOWN và evidence IDs
- [x] Vietnamese report, artifacts và result workbook tách khỏi input

## Phase 2 — Optimization & Audit

- [x] OptimizationPlan với KEEP/ADD/UPDATE boundary, evidence IDs, risk và acceptance checks
- [x] Candidate patch theo section, diff text/HTML, không regenerate toàn bài
- [x] Bảo toàn URL, metadata ngoài scope, CTA/media/shortcode và protected fragments
- [x] Deterministic independent audit: rubric 100, hard gates, evidence map, HTML structure, originality signal
- [x] CLI `optimize`, artifacts `plan.json`, `candidate.json`, `diff.*`, `audit.json`
- [x] Fixture E2E không CMS write; fixture audit có thể PASS chất lượng nhưng luôn `publish_ready=false`
- [x] Rule & Knowledge Pack contract, templates, validator và artifact `knowledge.json`
- [x] Bridge nhập Rule/Brand/Claim/Content constraints từ Agent 1, provenance manifest và CLI
- [x] Workbook brief riêng cho Agent 2 (`examples/agent2_brief_template.xlsx`) để điền URL và query đã lọc cần tối ưu
- [x] Parser workbook tối ưu thực tế: gom 41 keyword rows thành 24 URL targets
- [x] Sheet1 là danh sách query mục tiêu duy nhất; các URL trùng được gom thành một bài, không tự thêm/bớt query theo Rank Math hoặc Volume
- [x] Quy tắc xác minh từng cặp query–URL qua Search Console query + page; xung đột thì chặn query, chưa có dữ liệu thì báo `GSC_URL_MAPPING_UNVERIFIED`
- [x] Rank Math Focus Keyword được đọc riêng GET-only; không thay query Sheet1. Khi `VERIFIED`, primary phrase phải có trong SEO Title và Meta Description; metadata được ghi qua transaction/audit riêng.
- [x] Read-only Google OAuth + Search Analytics query/page adapter, token lưu dưới `.secrets/gsc/`, và CLI `agent2-gsc-auth` / `agent2-select`
- [x] Người dùng xác nhận OAuth live và quyền property qua `sites.list`: `siteOwner`, scope `webmasters.readonly`, token lưu cục bộ (2026-12-04)
- [x] Live query/page mapping đầu tiên (2026-12-04): kỳ 2026-08-01–2026-10-31 có 7 impressions, 0 clicks, average position 8.0
- [x] Mapping/metrics mới cho `nước tẩy chén bát` → Post 4648 (2026-12-07): GSC xác nhận duy nhất URL trong kỳ 2026-09-07–2026-12-05; 1 click, 5 impressions, CTR 20%, average position 8.4. Metrics được ghi in-place vào workbook canonical; không chứng minh tăng hạng sau tối ưu.
- [x] GSC query–page mapping read-only, trạng thái conflict/unverified, và ghi nhận mapping/query/metrics vào workflow/tracker sau khi write được xác minh; xử lý batch toàn bộ URL theo lịch được triển khai tiếp ở Phase 4.
- [x] Candidate bắt buộc kiểm tra Title/Meta Description; content-only write không được đánh dấu metadata đã sửa. Metadata live là transaction riêng có `AUTO_APPROVED_POLICY` hoặc owner approval, audit receipt, backup và GET readback.
- [x] Quy tắc ghi nhận query clusters cùng URL: query đã dùng, query được thêm hoặc lý do không thêm được lưu thẳng trong candidate/evidence/Sheet2; tự động enrichment hàng loạt deferred sang Phase 4.
- [x] Owner-approved SEO Policy, Brand Profile và Claim Policy cho phạm vi tối ưu toàn bộ `https://fuwa.com.vn/` ngày 2026-12-07; từ cấm gồm `cam kết`, `an toàn tuyệt đối`.
- [x] Audit-only pilot v2: minimal diff, section decisions, external numeric evidence map và QA artifact
- [x] Workbook schedule reader: cột `Lịch tối ưu` (`YYYY-MM-DD`/`YYYY-MM`), gom lịch theo URL và CLI `agent2-schedule`
- [x] Workbook vận hành hai sheet: `Sheet1_Input` cho query đã lọc theo tháng và `Sheet2_Theo_doi` cho query mục tiêu, trạng thái GSC mapping, lịch, volume theo query, hai đợt tối ưu, hiệu suất, diff/backup/QA/rollback; CLI `agent2-normalize-workbook`
- [x] Chủ dự án duyệt URL scope toàn `https://fuwa.com.vn/`; chỉ URL Sheet1, không giới hạn theo category và taxonomy giữ nguyên
- [x] Nghiên cứu live cho `nước tẩy chén bát` / Post 4648: GSC, SERP/AIO, gap, hai external numeric sources, diff và structural audit; lưu rõ một marketplace không đọc được đầy đủ là `UNKNOWN`
- [x] One-off production optimization cho Post 4648 ngày 2026-12-07: owner approval gắn candidate hash, independent audit PASS, backup, chỉ ghi `content`, REST GET khớp candidate, public GET HTTP 200; tracker cập nhật in-place trong workbook canonical duy nhất
- [x] Rule Pack SEO/Brand/Claim được owner duyệt toàn cục cho Agent 2 ngày 2026-12-07; bridge nhập lại sau thay đổi Agent 1 sẽ tạo pack `DRAFT` và yêu cầu review lại

## Phase 3 — Safe CMS Execution pilot

- [x] One-post content-only write cho Post 4648, có approval/audit gắn candidate và original hash, expected-before hash
- [x] Exact permalink/Post identity guard; approval thiếu hoặc candidate đổi hash thì zero POST
- [x] Backup trước ghi được đọc lại và kiểm tra hash trước POST; payload chỉ chứa `content`
- [x] GET raw readback và public GET probe; timeout sau commit được reconcile bằng GET, không retry POST mù
- [x] Nếu public verification thất bại mà hash hiện tại vẫn là candidate, hệ thống auto-rollback backup và xác minh; nếu có chỉnh sửa xen giữa thì dừng manual intervention
- [x] Rollback writer có guard `expected-current-sha256`; unit tests xác nhận khôi phục backup khi hash khớp và dừng nếu phát sinh chỉnh sửa mới
- [x] Queue/preflight đọc toàn bộ URL đến hạn từ lịch Excel bằng SQLite idempotent; live batch auto-publish chỉ chạy khi config Fuwa bật policy và technical gates

Pilot live trước đó được ghi nhận với Post ID `19552`. Lần chạy ngày 2026-12-07 cho Post 4648 cũng hoàn tất theo approval gắn candidate riêng. Rule Pack hiện `APPROVED` cho toàn domain; các run tự động dùng `AUTO_APPROVED_POLICY` theo ủy quyền ngày 2026-12-09 và vẫn phải tạo candidate, audit, backup, freshness, readback và rollback guard.

## Phase 4 — Batch & durable operations (đang triển khai)

- [x] `agent2-batch-preflight`: đọc lịch canonical, gom URL đến hạn và tạo manifest; fixture vẫn `no_cms_write=true`, live auto-publish dùng policy đã cấu hình.
- [x] SQLite queue bền vững, queue key theo workbook SHA-256 + URL + query/schedule, enqueue idempotent sau restart
- [x] Queue claim/finish có `IN_PROGRESS`, `RETRYABLE`, `COMPLETED`/`BLOCKED` và tăng attempt; worker có thể resume mà không POST trùng
- [x] Batch preflight giữ nguyên phạm vi Sheet1; live auto-publish không yêu cầu duyệt tương tác nhưng vẫn tạo candidate/audit và technical gates riêng cho từng URL.
- [x] Batch research → candidate → audit theo queue với resume/retry bounded; fixture E2E audit PASS, queue `COMPLETED`, không CMS write
- [x] GSC history/performance windows 7/14/28/56/90 ngày, phân biệt unavailable/zero và priority scoring có lý do; CLI read-only đã thêm
- [x] Dashboard artifact offline JSON/Markdown/HTML cho queue/audit; không network/CMS. Interactive monitoring UI vẫn không cần cho CLI MVP

Live smoke read-only Phase 4 (2026-12-07): URL trong Sheet1 được GSC xác nhận
`MAPPING_VERIFIED` cho cửa sổ 28 ngày (1 click, 3 impressions, CTR 33.33%, vị
trí 10.0) và 90 ngày (1 click, 5 impressions, CTR 20%, vị trí 8.4). Đây là
metrics quan sát được, không phải bằng chứng uplift và không cấp quyền CMS.

## Phase 5 — Monitoring & feedback (V3 safe MVP)

- [x] Durable monitoring queue theo `site_id`, idempotent theo site/URL/ngày/cửa sổ, retry/resume có attempt
- [x] Multi-site isolation: site URL collision, target cross-host và snapshot khác site đều bị chặn
- [x] Cửa sổ monitoring 7/14/28/56 ngày, baseline/current comparable guard và confounders
- [x] Content-decay signal không quy kết nguyên nhân và không tự tạo candidate
- [x] Learning proposal có version/status/evidence, không tự sửa Rule Pack
- [x] Kill switch theo site; sensitive topics luôn `MANUAL_REVIEW_REQUIRED`
- [x] Auto-low-risk monitoring vẫn mặc định false; riêng flow Agent 2 Fuwa có `AUTO_APPROVED_POLICY` theo ủy quyền ngày 2026-12-09 và chỉ publish trong allowlist cùng technical gates.
- [x] Fixture E2E: 4 cửa sổ, decay proposal review, `cms_writes=0`

Phase 5 safe MVP đã đạt acceptance. Recurring scheduler đã bật cho flow Fuwa; live auto-publish dùng `CODEX_WEB` miễn phí, không yêu cầu paid SERP hoặc ngân sách SERP.

## Lịch biên tập Agent 2 — 2026-12-08

- Đối soát bài 2 chưa hoàn tất live: Content v2 của Post 4905 đã có GET/public readback; SEO Title/Meta Description và internal-link candidate v4 mới ở trạng thái review, chưa có metadata receipt/readback.
- SERP được ghi SERP_TOP5_PARTIAL, AIO AI_OVERVIEW_NOT_VERIFIED; không suy diễn vị trí Google hoặc AIO. Sheet2 canonical đã tách vòng Content v2 khỏi vòng v4 `CHỜ DUYỆT`; các fixture cũ không còn chiếm active round.
- Kiểm thử sau bổ sung Focus Keyword gate và tracker round resume: toàn bộ suite 88/88 đạt bằng `python -m unittest discover -s tests -v`.
- Automation 09:00 đã đổi sang preflight live và biên tập theo skill Agent 2.
- Kiểm thử local: 79/79 đạt. Lượt xác minh workbook thật dừng ở `BLOCKED_WORKBOOK_LOCKED`; chưa xác nhận biên tập end-to-end theo lịch mới.
- Cập nhật sau khi Excel được đóng: 81/81 kiểm thử đạt. Kiểm tra live chọn đúng URL organic trong Sheet1 với bằng chứng GSC trên trang đích và có cảnh báo overlap. Cổng xuất bản kiểm tra Sheet1 canonical; kiểm tra chỉ đọc, chưa ghi CMS.

## Flow hardening — 2026-12-08

- [x] Quy định completion gate bắt buộc Content, internal links, SEO Title và Meta Description có bằng chứng riêng trước khi đóng vòng Sheet2.
- [x] Thêm checkpoint/resume contract; GSC unavailable/unverified/conflict là warning typed khi WordPress identity và URL Sheet1 vẫn hợp lệ.
- [x] Thêm tracker reconciliation helper để không ghi generic “Không sửa…” sau khi field đã được đánh giá, và không đánh dấu `ĐÃ GHI WP` khi thiếu receipt metadata.
- [x] Bổ sung gate Rank Math: Focus Keyword `VERIFIED` phải xuất hiện trong cả candidate SEO Title và Meta Description; thiếu một trường thì dừng trước publish/reconcile.
- [x] Đồng bộ cùng quy tắc vào các skill on-page, internal-link, content/technical audit, universal audit, publisher và workflow orchestration.
- [x] Tracker cho phép vòng live review mới sau lịch sử `ĐÃ GHI WP`, dọn fixture khỏi active round và ghi rõ `NOT_WRITTEN_REVIEW_ONLY`.
- [x] Metadata bài 2 đã được ghi qua Rank Math REST và public readback; URL chuẩn trả giá trị mới sau cache refresh, không coi preview cũ là receipt.

## Lịch 2026-12-09

- [x] Post 4905 đã khôi phục `publish` đúng URL Sheet1; Content hash và hai internal links được GET xác minh.
- [x] Rank Math SEO Title/Meta Description được ghi và URL chuẩn đã trả bản mới sau cache refresh; Sheet2 vòng 2 có Content + metadata receipts.
- [x] Preflight ngày 09/12 đọc đúng 3 URL đến hạn; Post 4905 được nhận diện đã hoàn tất và không bị ghi lại.
- [x] Web research miễn phí được chuyển thành artifact `CODEX_WEB`; preflight trả `SERP_PROVIDER_READY`, không dùng paid SERP hoặc `.env.serp`.
- [x] Post 4648 và Post 6030 đã đi đủ research → candidate → audit → `AUTO_APPROVED_POLICY` → Content/internal links → Rank Math metadata → public/cache readback.
- [x] Sheet2 canonical ghi rõ Tối ưu lần 1 cho Post 4648, Post 4905 và Post 6030; Title/Description, internal links, Content, GSC, evidence, candidate/hash, backup, diff, CMS write và rollback đều có receipt.
- [x] GSC conflict/unavailable được ghi dạng warning; URL/query Sheet1 vẫn được giữ nguyên. Tối ưu lần 2 không bị ghi.
- [x] Lượt idempotency sau cùng xử lý 0 bài và 0 CMS write; không POST trùng bài đã hoàn tất.

## Lịch 2026-12-10

- [x] Phát hiện lượt 09:00 chưa tạo runtime hoặc run record; automation vẫn lưu `ACTIVE` nhưng biểu thức lịch có tiền tố không tương thích với scheduler.
- [x] Re-arm automation hiện hữu, chuẩn hóa lịch thành `FREQ=DAILY;BYHOUR=9;BYMINUTE=0;BYSECOND=0`, giữ execution environment local và project Fuwa.
- [x] Chạy bù bài 4 Post 18990 tại `https://fuwa.com.vn/nuoc-giat-xa-thai-lan/` với query Sheet1 `nước giặt xả`; research `CODEX_WEB`, audit PASS 90, `AUTO_APPROVED_POLICY`.
- [x] Ghi Content + 2 internal links + Rank Math SEO Title/Meta Description; Content/public/cache readback đều VERIFIED, rollback guard còn hiệu lực.
- [x] Sheet2 dòng 6 đã reconcile ở Tối ưu lần 1; Tối ưu lần 2 không ghi. GSC `URL_MAPPING_CONFLICT` chỉ là warning, không đổi query Sheet1.
- [x] Tracker correction: Sheet2 cột Focus Keyword (Rank Math) ghi `nước giặt xả thái lan`, trạng thái `VERIFIED`; Audit & vận hành ghi rõ GET-only check và kiểm tra keyword trong SEO Title/Meta Description.
- [x] Reconcile toàn bộ các dòng live đã hoàn tất: rows 3–6 đều có Focus Keyword GET-only `VERIFIED`, GSC status riêng, `J=DUE`, `K=ĐÃ GHI WP` và Audit note kiểm tra Title/Meta; không có CMS write trong bước sửa tracker.
- [x] Cập nhật Agent 2, workflow orchestration, daily runbook, publisher, error-handling, README và automation prompt với scheduler marker/catch-up, chuẩn `rrule`, tracker D/E/G/J/K và trạng thái `SCHEDULER_NO_RUN_RECORD`.
- [x] Idempotency sau catch-up: 0 bài xử lý lại, 0 CMS write bổ sung.

## Auto-publish hardening — 2026-12-09

- [x] Bỏ bước hỏi owner trong daily flow bằng `AUTO_APPROVED_POLICY`, giữ technical gates và bounded rollback.
- [x] Batch live hỗ trợ Content + internal links + Rank Math SEO Title/Meta Description, public/cache readback và Sheet2 reconcile.
- [x] GSC unavailable/unverified/conflict là warning typed; GSC query clusters optional.
- [x] Batch preflight bỏ qua URL đã complete đủ Content + metadata cho lịch đã đến; lần hiện tại chỉ ghi `Tối ưu lần 1`.
- [x] Automation 09:00 cập nhật sang `agent2-batch-run --mode live --auto-publish`.
- [x] Kiểm thử local: 99/99 đạt; bổ sung regression cho việc chuyển bản ghi vòng đầu từ `Tối ưu lần 2` về `Tối ưu lần 1`, lọc GAP live, giữ nguyên newline candidate/hash và sửa tracker idempotent.
- [x] Scheduler đã được đăng ký lại trong Codex ở trạng thái `ACTIVE`; cấu hình cũ đã pause. Lượt catch-up ngày 10/12 đã hoàn tất live bằng `CODEX_WEB`, không bị `BLOCKED` bởi paid SERP.
- [x] Completion contract của bài 2 đã được chuẩn hóa thành quy trình bắt buộc cho mọi URL, gồm provider/budget readiness và cùng bộ receipt Content/metadata/public/Sheet2.
- [x] Live batch trả mã `BLOCKED_PROVIDER_CONFIG` khi thiếu SERP provider/budget, không fallback fixture, không ghi CMS và tiếp tục URL kế tiếp.
- [x] Bổ sung `.env.serp` skeleton local, config smoke read-only và `agent2-serp-preflight`; scheduler kiểm tra provider/budget trước daily batch.
- [x] Không cần paid SERP/budget; daily flow dùng `CODEX_WEB` từ web research miễn phí, thiếu/sai artifact thì `BLOCKED_WEB_RESEARCH_UNAVAILABLE`, không fallback fixture.
- [x] Workbook canonical đã được mở khóa và rehome bản ghi bài 2 từ `Tối ưu lần 2` về `Tối ưu lần 1`; `AK:AT` đã dọn trống, Sheet1 và các vùng ngoài phạm vi được xác minh không đổi.

