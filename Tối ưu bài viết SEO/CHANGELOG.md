# Changelog

## 0.1.36 — 2026-12-22

- Bắt `http.client.HTTPException` (gồm `IncompleteRead`) cùng nhóm lỗi kết nối trong `providers.py`, `wordpress_post_writer.py`, `wordpress_rank_math.py` (DECISIONS 71). Một trang đối thủ trả body bị cắt giờ thành `LiveProviderUnavailable` thay vì làm job crash. POST bị cắt phản hồi đi vào GET reconcile, không retry.
- Test: 2 test mới; toàn bộ 159 test OK.

## 0.1.35 — 2026-12-15

- Sửa guard Focus Keyword của `write_rank_math_metadata`: thêm `expected_focus_keyword` (nguyên giá trị Rank Math lúc nghiên cứu) so khớp từng cụm sau chuẩn hóa (`focus_keyword_phrases`, `expected_focus_keyword_from_readback`); `focus_keyword` chỉ còn là từ khóa chính cho kiểm tra Title/Meta. Batch và `agent2-repair-metadata` dùng cùng hợp đồng (DECISIONS 65). Nguyên nhân: Post 3060 ngày 2026-12-15 có Focus Keyword nhiều cụm nên metadata luôn fail sau khi content đã ghi.
- Job lỗi ở bước metadata/cache sau khi đã commit content giờ báo `cms_writes` thực tế, `no_cms_write=false`, `partial_publish=true`, `content_receipt_path` (trước đây báo `cms_writes=0`).
- Test: `tests/test_focus_keyword_guard.py` (8 test), cùng `test_wordpress_post_writer`, `test_batch`, `test_cli_focus_selection` (26 test) OK.

## 0.1.34 — 2026-12-14

- Từ khóa chính cho Title/Meta: Rank Math `VERIFIED` (cụm đầu), nếu không thì query Sheet1 Volume cao nhất kèm cảnh báo `FOCUS_KEYWORD_<status>_PRIMARY_FROM_SHEET1_VOLUME` (`_select_primary_keyword`).
- SEO Title chỉ cần từ khóa chính, viết tự nhiên, viết hoa đầu câu, không ghép/lặp từ khóa (`_title_is_natural`, `metadata_issues`); thay mẫu Meta cũ "Tìm hiểu <a> và <b>: …". Ưu tiên Title/Meta do agent viết trong draft. Nguyên nhân: Post 6033 ngày 2026-12-14 có Title "nước giặt cho trẻ sơ sinh: nước giặt quần áo cho trẻ sơ sinh".
- Content draft `schema_version=2`: `queries` (primary/secondary), `seo_title`, `meta_description`; mỗi query phụ Sheet1 phải có section/ý trả lời trong draft (`query_coverage_issues`), thiếu ⇒ `BLOCKED_CONTENT_DRAFT_INVALID`.
- Test: `tests/test_live_hardening.py`, `tests/test_content_drafts.py` (130 test OK).

## 0.1.33 — 2026-12-11

- LIVE không còn chèn đoạn văn mẫu: `build_candidate(..., allow_template=False)` biến GAP thành gợi ý cho người viết. Nội dung mới chỉ đến từ content draft do agent viết theo quy tắc Agent 1 (`src/seo_agent/content_drafts.py`, provenance `AGENT_WRITTEN`).
- `agent2-batch-run --content-drafts-file`: kiểm hash workbook, HTML allowlist, heading không số thứ tự/không thương hiệu khác, không câu mẫu, `FUWA3E`, đoạn ≤110 từ, nguồn HTTPS public; gỡ section mẫu cũ (`remove_template_sections`). Auto-publish thiếu/sai draft ⇒ `BLOCKED_CONTENT_DRAFT_MISSING`/`_INVALID`, không ghi CMS; job có `CONTENT_DRAFT.json`.
- Audit thêm BLOCK `no-template-prose` và `brand-casing`.
- Runbook mục 3b, skill `/agent2-daily`, `AGENTS.md` và prompt Codex Automation 09:00 cập nhật: viết draft trước batch; nghiên cứu Google lỗi thì thử lại tối đa 3 lần trước khi BLOCKED (lượt 09:00 ngày 2026-12-11 bị chặn vì FETCH_FAILED một lần).
- Section draft được chèn trước FAQ/Kết luận/Bài viết liên quan (không nằm sau kết luận).
- Tối ưu lại 5 bài ngày 2026-12-11 (Post 18990, 4905, 4648, 6030, 19050): gỡ 26 section đoạn mẫu, thêm 10 section viết theo quy tắc Agent 1 có nguồn (`runtime/agent2-content-drafts/2026-12-11-reoptimize.json`); cả 5 `CONTENT_WRITE_VERIFIED`, Sheet2 đối soát vào `Tối ưu lần 1` (`runtime/agent2-daily/2026-12-11-reoptimize/`).
- Test: `tests/test_content_drafts.py`.

## 0.1.32 — 2026-12-11

- Sửa `_metadata_candidate`: cắt SEO Title (60) / Meta Description (155) không còn làm rơi query Sheet1 hoặc Focus Keyword primary; nếu cắt làm mất cụm bắt buộc thì dựng lại từ query + Focus Keyword. Nguyên nhân Post `/nuoc-rua-chen-organic/` bị audit `focus-keyword-metadata` chặn ngày 2026-12-11 (title 63 ký tự bị cắt mất "organic").
- Thêm 3 regression test trong `tests/test_live_hardening.py`.
- `build_candidate` bỏ qua section có heading đã tồn tại trong bài (không chồng section khi chạy lại).
- Batch live có nhánh `RESUME_METADATA_ONLY`: nếu content hiện tại khớp `after_content_sha256` của một `CONTENT_WRITE_VERIFIED` receipt (GET + public verified, audit PASS) cùng URL thì không patch/ghi content lần nữa, chỉ chạy transaction metadata và đối soát Sheet2. Gốc tìm receipt là thư mục `agent2-daily` gần nhất của `--out`.
- Sự cố 2026-12-11: Post 18990 `/nuoc-giat-xa-thai-lan/` bị chồng 3 lớp section agent (2026-12-10, 09:38 và 11:46 ngày 2026-12-11; lớp 11:46 do gốc tìm receipt ban đầu sai). Đã rollback content về bản `d19eb5…` (sau vòng 2026-12-10, `ROLLBACK_VERIFIED`, guard hash `881e21…`) và đối soát Sheet2 về receipt vòng 2026-12-10. Idempotency: 0 bài đến hạn, 5/5 đã hoàn tất.
- Lọc topic GAP từ heading đối thủ (`research.py`): bỏ số thứ tự danh sách nhưng giữ số đếm, loại heading có tên thương hiệu khác (giữ thương hiệu site theo host URL), loại câu > 90 ký tự, relevance yêu cầu cụm hai từ chung với query hoặc heading cách/hướng dẫn/so sánh có từ nội dung chung. Đối chiếu coverage dùng heading đã làm sạch.
- `build_candidate` không thêm section có đoạn văn trùng đoạn đã có; audit thêm check BLOCK `no-duplicate-prose`.
- Kiểm offline trên research thật ngày 2026-12-11: không còn heading thương hiệu/lạc đề/số dính chữ, không còn đoạn văn lặp.
- Quyết định 59–60 trong `DECISIONS.md`. Toàn bộ suite: 116/116 đạt.
- Dọn section lỗi trên site (artifact `runtime/agent2-daily/2026-12-11-cleanup`): Post 18990 gỡ 4 section tên thương hiệu khác (`d19eb5…` → `38025b…`), Post 4905 gỡ 5 section lạc đề/số dính/lặp đoạn mẫu (`cfe1a8…` → `fc4c23…`); diff chỉ xóa, `CONTENT_WRITE_VERIFIED` + public verify. Lưu ý: `agent2-write-content` mặc định tự ghi Sheet2 và đã ghi nhầm vào `Tối ưu lần 2` + đổi CMS write thành `CONTENT_WRITE_VERIFIED`; đã đưa về vòng 1. Dùng `--tracker=` để tắt khi sửa chữa.

## 0.1.31 — 2026-12-10

- Re-arm scheduler 09:00 sau khi xác định biểu thức lịch cũ không tạo run record; chạy bù Post 18990. Sửa tracker để Sheet2 luôn ghi Focus Keyword Rank Math GET-only, trạng thái VERIFIED/NOT_SET/NOT_VERIFIED và đối soát Title/Meta.
- Thêm scheduler markers/catch-up/idempotency contract, chuẩn hóa `rrule`, và sửa mọi dòng live đã hoàn tất để Sheet2 ghi Focus Keyword GET-only, GSC, trạng thái lịch và audit note nhất quán.
- Thêm regression cho idempotent tracker repair; toàn bộ suite hiện tại: 99/99 đạt và `compileall` thành công.

## 0.1.29 — 2026-12-09

- Chuyển daily live research sang artifact `CODEX_WEB` từ web research miễn phí; paid SERP và `.env.serp` không còn là điều kiện vận hành.
- Lọc GAP nhiễu từ menu/cross-sell/SKU của trang đối thủ; live candidate không còn là structural placeholder và audit originality chỉ chặn prose trùng evidence.
- Audit live kiểm tra Focus Keyword primary trong cả SEO Title và Meta Description; writer đọc candidate theo byte nguyên trạng để không lỗi hash CRLF trên Windows.
- Sheet2 ghi rõ URL/anchor liên kết nội bộ được thêm, trạng thái GSC mới nhất, candidate/hash, receipts và chỉ chốt `ĐÃ GHI WP` sau Content + metadata readback.
- Đã chạy thật ngày 2026-12-09: Post 4648, Post 4905 và Post 6030 đều `CONTENT+METADATA_WRITE_VERIFIED`; batch idempotency chạy lại 0 bài, 0 CMS write.
- Kiểm thử sau hardening: 98/98 đạt và `compileall` thành công.

## 0.1.28 — 2026-12-09

- Thêm flow live `--auto-publish` theo `AUTO_APPROVED_POLICY`: audit độc lập, backup, freshness, Content/internal links, Rank Math metadata, public/cache readback và Sheet2 reconcile.
- GSC unavailable/unverified/conflict không còn chặn tối ưu khi URL/query Sheet1 và WordPress identity hợp lệ; thiếu GSC cluster thì bỏ qua có trạng thái.
- Batch preflight bỏ qua URL đã hoàn tất đủ Content + metadata cho các lịch đã đến; lần hiện tại chỉ ghi `Tối ưu lần 1`, không lấp nhầm `Tối ưu lần 2`.
- Cập nhật config live, automation 09:00, runbook, README và các skill on-page/internal-link/audit/publisher/orchestration.
- Toàn bộ suite: 92/92 kiểm thử đạt; bổ sung regression cho việc chuyển bản ghi vòng đầu từ `Tối ưu lần 2` về `Tối ưu lần 1`.
- Đã rehome bản ghi live bài 2 trong workbook canonical về `Tối ưu lần 1`; Sheet1 giữ nguyên, vùng `Tối ưu lần 2` được dọn và backup trước sửa được lưu cạnh workbook.
- Chuẩn hóa completion contract giống bài 2 cho mọi URL: provider/budget preflight, WordPress identity, Rank Math primary gate, GSC typed warning, live SERP/AIO, candidate/audit, Content + internal links, metadata, public/cache readback và Sheet2 `Tối ưu lần 1`.
- Live batch phân loại rõ lỗi thiếu provider/budget thành `BLOCKED_PROVIDER_CONFIG`; job không ghi CMS và vẫn chuyển sang URL kế tiếp.
- Thêm `.env.serp` skeleton local, `settings.live.smoke.yaml` read-only và lệnh `agent2-serp-preflight`; scheduler chạy preflight trước batch, không gọi network/CMS khi provider hoặc budget chưa sẵn sàng.
- Thêm `.env.serp` skeleton local, `settings.live.smoke.yaml` read-only và lệnh `agent2-serp-preflight`; scheduler chạy preflight trước batch, không gọi network/CMS khi provider hoặc budget chưa sẵn sàng.
- Live batch phân loại rõ lỗi thiếu provider/budget thành `BLOCKED_PROVIDER_CONFIG`; job không ghi CMS và vẫn chuyển sang URL kế tiếp.

## 0.1.27 — 2026-12-09

- Khôi phục Post 4905 từ draft về publish theo backup lịch sử; public permalink trả HTTP 200 và Content hash không đổi.
- Ghi Rank Math SEO Title/Meta Description bằng route site đang dùng, xác minh GET không cache; làm mới LiteSpeed cache bằng resave Content y hệt và xác minh URL chuẩn trả metadata mới.
- Sheet2 bài 2 đã reconcile từ Content và metadata receipts; hai internal links được đọc lại trong Content thật.
- Daily preflight bỏ qua bài đã hoàn tất đủ field cho lịch cũ; vẫn xử lý bài còn Content-only. Focus Keyword nhiều cụm kiểm tra primary theo Rank Math.

## 0.1.26 — 2026-12-08

- Bổ sung completion gate: Rank Math Focus Keyword `VERIFIED` phải xuất hiện trong cả candidate SEO Title và Meta Description.
- Bổ sung regression test cho trường hợp thiếu Focus Keyword ở từng trường metadata.
- Đánh dấu lại tài liệu bài 2 là chưa hoàn tất live cho đến khi khôi phục/xác minh status, lưu metadata và có public/REST readback.
- Cập nhật các skill Agent 2/on-page/internal-link/audit/publisher/orchestration để dùng cùng checkpoint và Focus Keyword gate.
- Sửa tracker cho phép vòng `CHỜ DUYỆT` mới sau vòng `ĐÃ GHI WP`, tự dọn slot fixture khỏi active round và phân biệt `NOT_WRITTEN_REVIEW_ONLY` với dry-run.
- Ghi Sheet2 bài 2: vòng Content v2 đã xác minh riêng; vòng v4 Title/Meta + internal links đang chờ duyệt, chưa có CMS write.
- Chạy lại toàn bộ suite: 88/88 đạt.

## 0.1.25 — 2026-12-08

- Thêm completion gate cho live optimization: Content/internal links và Rank Math SEO Title/Meta Description phải có receipt/readback riêng trước khi Sheet2 chuyển `ĐÃ GHI WP`.
- Thêm `reconcile_agent2_tracker_completion`, chống đóng vòng khi thiếu trường bắt buộc, chống trùng receipt và ghi chi tiết M/N/O cùng Audit & vận hành.
- Bổ sung quy trình checkpoint/resume, GSC typed warning không chặn URL/query Sheet1 khi identity hợp lệ, và quy tắc không retry CMS POST mù.
- Thêm kiểm thử tracker cho trường hợp thiếu metadata và trường hợp reconciled đầy đủ.

## 0.1.24 — 2026-12-08

- Hoàn tất live reconciliation cho bài 2 Fuwa theo đúng URL/query của Sheet1; xác minh GET-only Post 4905, hash candidate v2 và Rank Math Focus Keyword riêng biệt.
- Tạo bộ artifact live có provenance và trạng thái rõ ràng: OPTIMIZATION_COVERAGE.json, SERP partial, AIO not verified, GSC target evidence và metadata review-only.
- Ghi Sheet2 canonical in-place: M4:AJ4 có bản ghi Tối ưu lần 1 live; D4/BJ4/BO4/BP4 có Rank Math/audit; fixture còn lại được giữ như lịch sử và không tính vòng chính thức.
- Chạy lại 17 regression test Agent 2 và toàn bộ 86 test bằng unittest: đều đạt.

## 0.1.23 — 2026-12-08

- Daily readiness now rejects fixture results and requires a complete live SEO coverage contract bound to Sheet1 queries and the candidate hash.
- Fixture runs are labeled `FIXTURE_DRY_RUN` in operational tracking and no longer consume official optimization rounds.
- Daily preflight records Rank Math Focus Keyword through GET-only readback and keeps it separate from Sheet1 target queries.

## 0.1.22 — 2026-12-08

- Public verification dùng permalink WordPress có dấu gạch chéo cuối, tránh 301 chuẩn khiến publisher tự rollback.
- Sheet2 vẫn ghi receipt sau khi xác minh CMS ngay cả khi các cột vòng tối ưu đã đầy; giữ nguyên nội dung lịch sử và chống ghi receipt trùng.

## 0.1.22 — 2026-12-08

- Public verification dùng permalink WordPress có dấu gạch chéo cuối, tránh 301 chuẩn khiến publisher tự rollback.
- Sheet2 vẫn ghi receipt sau khi xác minh CMS ngay cả khi các cột vòng tối ưu đã đầy; giữ nguyên nội dung lịch sử và chống ghi receipt trùng.

## 0.1.22 — 2026-12-08

- Public verification dùng permalink WordPress có dấu gạch chéo cuối, tránh 301 chuẩn khiến publisher tự rollback.
- Sheet2 vẫn ghi receipt sau khi xác minh CMS ngay cả khi các cột vòng tối ưu đã đầy; giữ nguyên nội dung lịch sử và chống ghi receipt trùng.

## 0.1.21 — 2026-12-08

- Thống nhất URL đích theo Sheet1 cho chọn bài, batch và lịch. GSC overlap có bằng chứng trên đúng URL Sheet1 được giữ dưới dạng cảnh báo.
- Lệnh xuất bản content-only đối chiếu URL với Sheet1 canonical trước khi gọi WordPress. Giữ phê duyệt đúng candidate, kiểm định, backup, freshness và rollback.

## 0.1.21 — 2026-12-08

- Thống nhất URL đích theo Sheet1 cho chọn bài, batch và lịch. GSC overlap có bằng chứng trên đúng URL Sheet1 được giữ dưới dạng cảnh báo.
- Lệnh xuất bản content-only đối chiếu URL với Sheet1 canonical trước khi gọi WordPress. Giữ phê duyệt đúng candidate, kiểm định, backup, freshness và rollback.

## 0.1.20 — 2026-12-08

- Giữ URL Sheet1 làm đích biên tập khi GSC quan sát đủ query trên URL được giao và cả trên trang khác. Ghi cảnh báo cạnh tranh, cho phép chuẩn bị bản nháp và giữ cổng xuất bản riêng.

## 0.1.20 — 2026-12-08

- Giữ URL Sheet1 làm đích biên tập khi GSC quan sát đủ query trên URL được giao và cả trên trang khác. Ghi cảnh báo cạnh tranh, cho phép chuẩn bị bản nháp và giữ cổng xuất bản riêng.

## 0.1.19 — 2026-12-08

- Lịch 09:00 chuẩn bị toàn bộ URL quá hạn/đến hạn cho nghiên cứu web và biên tập theo skill Agent 2. Kết quả fixture cũ và API SERP trả phí không còn là điều kiện chạy lịch.
- Thêm manifest WordPress/GSC read-only và lệnh cập nhật Sheet2 dựa trên gói biên tập, diff và QA; kiểm tra lại mapping ở lượt sau.

## 0.1.18 — 2026-12-08

- Thêm live read-only batch runner theo lịch: đọc raw WordPress, xác minh GSC query–page, gọi SERP provider DataForSEO/SerpApi khi có cấu hình và tạo candidate/diff/audit theo Rule Pack.
- Live batch không fallback sang fixture, không ghi CMS và cập nhật Sheet2 với trạng thái `CHỜ DUYỆT`/`BLOCKED` cùng provenance, GSC, QA và artifact.
- Thêm `LiveContentFetcher`, adapter SERP cấu hình được và `config/settings.live.example.yaml`; paid SERP bị chặn mặc định cho đến khi owner bật budget rõ ràng.

## 0.1.17 — 2026-12-08

- Sửa thứ tự claim Agent 2 batch queue: xử lý toàn bộ URL quá hạn trước, sau đó toàn bộ URL có lịch đúng ngày/tháng hiện tại.
- Bỏ giới hạn mặc định một bài; `--max-items` chỉ còn là giới hạn tùy chọn, mặc định worker xử lý hết queue đến hạn.
- Thêm kiểm thử hồi quy cho trường hợp đồng thời có URL quá hạn và URL đến hạn đúng ngày chạy.
- Thêm cập nhật tiến độ batch fixture vào `Sheet2_Theo_dõi` qua `--tracker`; ghi rõ trạng thái chờ duyệt, QA, candidate, diff, artifact và không CMS write. `ĐÃ GHI WP` vẫn chỉ dành cho receipt `CONTENT_WRITE_VERIFIED`.

## 0.1.16 — 2026-12-07

- Hoàn thiện các guard Phase 3: exact permalink, backup hash verification, approval fail-closed, timeout reconciliation, public GET probe và auto-rollback an toàn khi public verification thất bại.
- Bắt đầu Phase 4 bằng `agent2-batch-preflight`: queue SQLite bền vững, idempotent theo workbook SHA-256/URL/query/schedule, gom URL đến hạn và mặc định `no_cms_write=true`.
- Thêm test mock cho concurrent-safe rollback path, timeout sau commit, public verification failure, exact identity và queue restart/idempotency.
- Bổ sung `agent2-batch-run`: worker fixture/dry-run xử lý research → candidate → audit theo queue, bounded retry và artifact riêng; không có CMS write.
- Bổ sung `agent2-gsc-history` và `performance.py`: các cửa sổ GSC 7/14/28/56/90 ngày, giữ `NOT_AVAILABLE` khác zero, delta có baseline guard và operational priority có giải thích.
- Thêm `agent2-dashboard`: dashboard offline JSON/Markdown/HTML từ batch artifact, không network và không CMS write.
- Hoàn thiện Phase 5 safe MVP: monitoring queue SQLite đa site, cửa sổ 7/14/28/56 ngày, comparable guard, decay signals, versioned learning proposals, sensitive-topic manual gate và kill switch.
- Thêm `agent2-monitor-fixture` và `agent2-monitor-control`; auto-low-risk mặc định tắt, không tự publish hoặc sửa Rule Pack.

## 0.1.15 — 2026-12-07

- Owner-approved Agent 2 Rule Pack: kế thừa quy tắc viết bài Agent 1 cho toàn bộ `fuwa.com.vn`, cấm `cam kết` và `an toàn tuyệt đối`, bắt buộc tối thiểu hai nguồn số liệu định lượng độc lập bên ngoài FUWA.
- Cập nhật các test hồi quy theo quy trình hiện hành: Sheet1/GSC là nguồn phạm vi query, Rank Math chỉ tham khảo; toàn bộ 53 test đạt.
- Đóng Phase 2 Content Engine & Independent Audit sau fixture E2E và live pilot Post 4648 có backup, audit, content-only write, GET readback và public HTTP 200. Batch CMS/metadata automation được tách sang Phase 4.

## 0.1.14 — 2026-12-07

- Chốt một workbook theo dõi canonical tại `Bảng từ khóa cần tối ưu/bảng từ khóa cần tối ưu.xlsx`.
- Hợp nhất Sheet1 dữ liệu nguồn và Sheet2 theo dõi có mô tả thay đổi vào cùng một file.
- Loại bỏ các bản Excel tracker/schedule trung gian; các artifact JSON/Markdown/HTML vẫn giữ riêng cho audit.
- Cập nhật runbook, README và quyết định triển khai để các lần sau ghi in-place, không tạo file Excel mới.

## 0.1.13 — 2026-12-07

- Hardened WordPress content publishing with candidate-specific owner approval, independent audit verification and a required expected-before SHA-256 check.
- Added a current-content hash guard to rollback so later edits are not overwritten.
- Completed one approved content-only optimization of FUWA Post 4648; WordPress REST readback matched the candidate and the public page returned HTTP 200.
- (Historical 0.1.13 behavior) Exported an updated Agent 2 tracking workbook as a separate output and left the source workbook unchanged; at that time the global Rule Pack remained `DRAFT`.
- (Historical 0.1.13 test snapshot) Targeted WordPress writer/rollback tests passed 5/5; the repository-wide suite then had 4 failures and 1 error. Those regression tests were updated in 0.1.15 and the current suite passes 53/53.
- Updated Agent 2 policy: review SEO Title/Meta Description on every run, use eligible same-URL GSC query clusters in the candidate, and keep Sheet1/URL ownership unchanged.
- Clarified tracker labels and blocked false metadata/query-cluster status when the CMS receipt only contains `content`.
- Changed optimization-round tracker cells from TRUE/FALSE to human-readable details; the tracker now records the actual links, GSC queries used, newly added queries, or the reason no change was made.

## 0.1.12 — 2026-12-04

- Added read-only Google Search Console OAuth Desktop flow with the `webmasters.readonly` scope and local token storage under `.secrets/gsc/`.
- Added `agent2-gsc-auth` property-access verification and Search Analytics query/page checks to `agent2-select`; missing or conflicting mappings fail closed.
- Added the optional `.[gsc]` dependency group and documented local setup. Live OAuth/property access and real GSC results remain unverified until the user runs the commands.
- Fixed the local PEP 517 backend metadata so pip recognizes and installs optional `gsc` dependencies.
- No CMS write capability was added to the GSC adapter.

## 0.1.11 — 2026-12-04

- Made the user's Sheet1 query–URL list the sole optimization scope; it is already filtered to queries that need work, so preflight does not reclassify them by later ranking data.
- Replaced the old Rank Math/Volume focus-keyword selection flow with per-query GSC query + page mapping verification; Rank Math is reference-only.
- Added explicit `GSC_URL_MAPPING_UNVERIFIED` and `URL_MAPPING_CONFLICT` handling. The live GSC adapter is still unimplemented, so current preflight stops safely.

## 0.1.10 — 2026-12-04

- Changed the default multi-focus selection to highest exact-match Sheet1 Volume for the same URL.
- Added incomplete/conflicting/tied Volume states and recorded the first live post's missing Volume in Sheet2.
- Kept actual Rank Math metadata write pending a separate guarded WordPress publishing adapter.

## 0.1.9 — 2026-12-04

- Added `agent2-focus-select` to select one Rank Math Focus Keyword from verified per-candidate editor scores.
- Added auditable score capture schema, tie/incomplete/unavailable fail-closed states and Sheet2 selection tracking.
- Kept Rank Math metadata write separate from content write; the new step does not change WordPress.

## 0.1.8 — 2026-12-04

- Added a fail-closed preflight state for multiple Rank Math Focus Keywords: `FOCUS_KEYWORD_REVIEW_REQUIRED`.
- Agent 2 no longer treats a comma-separated multi-focus readback as a single publishable primary keyword.

## 0.1.7 — 2026-12-04

- Added automatic Sheet2 tracker updates after verified WordPress content writes via `agent2-write-content --tracker`.
- Added round selection, optimization date, changed-field checklist, candidate/backup/diff/CMS write/rollback receipt fields and fail-closed tracker behavior.

## 0.1.6 — 2026-12-04

- Corrected workbook normalization provenance: Sheet2 now contains only targets present in Sheet1.
- Stopped importing rows from the supplied tracking workbook; its layout is reference-only. Existing Sheet2 tracking is retained only for URLs still present in Sheet1.
- Added `--reset-tracking` for a clean project start without deleting Sheet1 or touching WordPress.

## 0.1.5 — 2026-12-04

- Fixed Agent 2 tracker duplication: Focus Keyword is removed from legacy/secondary keyword columns when duplicated.
- Fixed volume aggregation: `Volume theo URL` now contains only the exact matching primary Focus Keyword volume; multiple-focus or unmatched cases remain blank with an explicit review note.
- Added regression coverage for primary-volume selection and keyword deduplication.

## 0.1.4 — 2026-12-04

- Added two-sheet Agent 2 workbook normalization: monthly keyword input in `Sheet1_Input` and URL-level optimization/performance tracking in `Sheet2_Theo_doi`.
- Added Rank Math focus-keyword pending/verified state, explicit keyword classification, two optimization rounds, GSC before/after fields, change descriptions, evidence, QA, backup, diff, CMS write and rollback tracking.
- Added `agent2-normalize-workbook`; it is dry-run with respect to CMS and never infers a primary keyword from volume or row order.

## 0.1.3 — 2026-12-04

- Added explicit Agent 2 workbook scheduling through the `Lịch tối ưu` column.
- Added `agent2-schedule` due-target reporting with strict date/month parsing, duplicate-URL grouping and fail-closed handling for missing years.
- Added a separate schedule-enabled workbook copy so the user-provided source workbook remains immutable; live bulk publishing remains disabled.

## 0.1.0 — 2026-12-03

- Implemented fixture-first Phase 0 foundation and Phase 1 research vertical slice.
- Added typed contracts, SQLite job state, artifacts, budget caps, CLI, Excel fixture generation and tests.
- Added explicit fail-closed live provider boundary; no network or CMS write in default mode.
- Added Agent 1 → Agent 2 Rule Pack bridge with source hashes, safe credential exclusion, CLI import and tests.

## 0.1.1 — 2026-12-04

- Added Agent 2 minimal-diff/preservation rules, section decision table and full-rewrite guard.
- Added mandatory two-point verified numeric evidence policy with source scope and timestamp fields.
- Added audit-only pilot candidate workflow for the kitchen-grease article; no CMS write in this run.

## 0.1.2 — 2026-12-04

- Clarified that the minimum two numeric evidence points must come from at least two independent external URLs, not FUWA/SKU product pages.
- Added verified external survey evidence from The Conference Board/Nielsen and PwC Vietnam to the audit-only kitchen-grease candidate.
- Allowed Statista/Nielsen/NielsenIQ as evidence providers only when report URL, date and scope are recorded; removed unsupported legacy figures.

