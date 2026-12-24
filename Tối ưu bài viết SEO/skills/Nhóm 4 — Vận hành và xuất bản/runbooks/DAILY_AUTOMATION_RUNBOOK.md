# Quy trình tự động hóa hằng ngày

## Mục tiêu

Mỗi ngày automation dùng web research được cấp trong phiên chạy để tạo artifact `CODEX_WEB`, sau đó local batch đọc artifact và xử lý từng URL theo đúng completion contract đã dùng cho bài 2. Không dùng paid SERP API và không giả mạo web research bằng fixture.

## Lịch và nguồn dữ liệu

- Múi giờ: `Asia/Ho_Chi_Minh`.
- Thời gian chạy: 09:00 mỗi ngày.
- Workbook duy nhất: `Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx`.
- `Sheet1_Input` là nguồn keyword/URL do người dùng cung cấp; không tự bịa, không tự phân loại lại ngoài quy trình chuẩn hóa đã được phê duyệt.
- `Sheet2_Theo_dõi` là bảng theo dõi. Các URL trùng nhau dùng cùng một ngày tối ưu.
- Automation canonical phải lưu `rrule = "FREQ=DAILY;BYHOUR=9;BYMINUTE=0;BYSECOND=0"`; không dùng `RRULE:FREQ=...` trong trường `rrule`. Sau mọi thay đổi automation phải đọc lại file/record và xác nhận `ACTIVE`.

## Cấu hình web research một lần

- Automation phải tạo một JSON artifact theo schema `schema_version=1`, `provenance=CODEX_WEB`, `source_workbook_sha256`, `captured_at`, và `targets[url].queries[query]` với `organic_results` cùng `ai_overview` nếu quan sát được. Không ghi credential vào artifact.
- Artifact phải được tạo sau khi đọc queue/preflight để dùng đúng hash workbook và đúng URL/query Sheet1. Mỗi organic URL phải là HTTPS public; không chấp nhận URL private, redirect mù hoặc nguồn không rõ.
- Chạy `agent2-serp-preflight --config config/settings.live.yaml --web-research-file <artifact> --out runtime/agent2-serp-preflight` để kiểm tra provenance/hash/scope/schema mà không gọi network và không ghi CMS. Chỉ khi trả `SERP_PROVIDER_READY` mới chạy batch.
- Nếu web research hoặc artifact thiếu/sai, job phải `BLOCKED_WEB_RESEARCH_UNAVAILABLE`, không fallback fixture và không ghi CMS.
- Sau khi artifact đạt, mọi bài dùng cùng completion gate và cùng kiểu receipt; không có quy trình rút gọn riêng cho bài sau.

## Các bước mỗi lần chạy

1. Đọc ngày hiện tại theo múi giờ Việt Nam và tạo `runtime/agent2-daily/YYYY-MM-DD/AUTOMATION_STARTED.json` với timestamp, project/cwd, workbook và `cms_write=false`. Nếu sau 09:00 mà marker chưa tồn tại, coi là catch-up; không bỏ qua lượt.
2. Kiểm tra workbook không đang bị Excel khóa. Nếu có lock file, ghi trạng thái `BLOCKED_WORKBOOK_LOCKED` vào marker/run artifact và dừng CMS.
3. Đọc queue/preflight, dùng web research cho mọi URL/query đến hạn và tạo một artifact `CODEX_WEB`; chạy `agent2-serp-preflight`, rồi chạy `agent2-batch-run --mode live --auto-publish --config config/settings.live.yaml --web-research-file <artifact> --input <workbook> --tracker <workbook> --as-of YYYY-MM-DD --out runtime/agent2-daily/<lượt>`. Luồng chọn mọi URL quá hạn trước, rồi đến hạn; bỏ qua URL đã có `LIVE_OPTIMIZATION_COMPLETE` đủ Content + metadata verified cho các ngày đã đến. Không giới hạn một bài.
3b. **Content draft do agent viết (bắt buộc từ 2026-12-11).** Code Python không viết nội dung; ở chế độ LIVE nó không bao giờ chèn đoạn văn mẫu. Trước batch, agent của lượt chạy phải viết cho **mỗi URL đến hạn** 2–4 section mới theo `D:\Codex\Project\AI SEO Agent\Skills\Viết bài SEO Agent 1\FUWA3E_SEO_WRITER_SKILL.md` (answer-first, đoạn 2–3 câu ≤110 từ, tiếng Việt có dấu, `FUWA3E` viết hoa, không nhắc thương hiệu khác, không chép đối thủ, mỗi claim có nguồn HTTPS public đã đọc, không bịa số liệu/chứng nhận). Đọc raw content hiện tại của bài (GET chỉ đọc qua pipeline hoặc trang public) để chỉ bổ sung phần thực sự thiếu so với SERP Top 5, không lặp heading/ý đã có. Ghi `runtime/agent2-content-drafts/YYYY-MM-DD.json`:
   `{"schema_version":2,"provenance":"AGENT_WRITTEN","writer_rules":"FUWA3E_SEO_WRITER_SKILL.md","source_workbook_sha256":"<hash bước 2>","targets":{"<URL Sheet1>":{"queries":[{"query":"<query chính>","role":"primary"},{"query":"<query phụ>","role":"secondary"}],"seo_title":"<tùy chọn>","meta_description":"<tùy chọn>","remove_template_sections":true,"sections":[{"heading":"<H2>","html":"<h2>…</h2><p>…</p>","sources":["https://…"]}]}}}`
   Quy tắc từ 2026-12-14 (DECISIONS 63–64, 66): `queries` phải liệt kê **mọi** query Sheet1 của URL. **Từ khóa chính = query Sheet1 có Volume cao nhất của URL** (hòa thì theo thứ tự Sheet1; từ 2026-12-15, thay quy tắc cũ lấy Rank Math), đánh `role: "primary"` cho query đó. Rank Math Focus Keyword chỉ để tham khảo; khác Sheet1 thì pipeline ghi cảnh báo `FOCUS_KEYWORD_DIFFERS_FROM_SHEET1`, không chặn. Mỗi query phụ phải xuất hiện nguyên cụm trong heading hoặc đoạn của ít nhất một section (section riêng hoặc ý trả lời trực tiếp). `seo_title` (≤60 ký tự) và `meta_description` (≤155 ký tự) nên do agent viết: chứa từ khóa chính, viết hoa đầu câu, tự nhiên, không ghép nhiều cụm từ khóa; từ khóa phụ để trong nội dung.
   Tùy chọn (DECISIONS 67): `text_replacements: [{"find":"<văn bản gốc>","replace":"<văn bản mới>","reason":"<lý do>"}]` để sửa cụm cấm/claim sai có sẵn trong bài; chỉ văn bản thuần, `find` phải xuất hiện đúng 1 lần trong raw content, không dùng để viết lại bài. Khi audit báo `rule-forbidden-terms` do nội dung gốc, sửa bằng mục này rồi chạy lại batch với `--out` mới.
   `html` chỉ dùng `h2 h3 h4 p ul ol li strong em a table thead tbody tr th td br`, bắt đầu bằng `<h2>` trùng `heading`; không script/style/iframe. Chạy batch với `--content-drafts-file runtime\agent2-content-drafts\YYYY-MM-DD.json`. Thiếu hoặc sai draft cho một URL ⇒ URL đó `BLOCKED_CONTENT_DRAFT_MISSING`/`_INVALID`, không ghi CMS; sửa draft rồi chạy lại batch với thư mục `--out` mới (ví dụ `runtime\agent2-daily\YYYY-MM-DD\run-2`; hàng đợi cũ giữ URL ở BLOCKED, URL đã hoàn tất được Sheet2 bỏ qua nên không ghi trùng).
   **Khung Agent 1 cho toàn bài (DECISIONS 68, từ 2026-12-16).** Trước khi viết draft, chấm **toàn bộ** raw content hiện tại theo khung Agent 1: Sapo; Mục lục có anchor `#id` tới mọi H2 thân bài (H2 phải có `id`); 4 H2 × 2 H3 (tối thiểu 3 H2); đoạn dẫn ≥ 25 từ (khuyến nghị 40–100) sau mỗi H2 trước H3; mọi đoạn ≤ 3 câu và ≤ 100 từ; từ khóa chính nguyên cụm trong một H2/H3/H4 và bôi đậm `<strong>` ở lần đầu xuất hiện trong thân bài; `<h2>Kết luận</h2>` là section cuối, đúng 1 đoạn 70–110 từ, chỉ tóm tắt, không link/CTA; `FUWA3E`; 3.000–4.000 từ. Chọn:
   - `"mode":"STANDARDIZE"` khi bài gốc đã đạt khung ngoại trừ phần thiếu có thể bổ sung bằng `sections` + `"conclusion_html":"<h2>Kết luận</h2><p>…</p>"` (thay kết luận cũ) + `text_replacements`;
   - `"mode":"FULL_REWRITE"` khi bài thiếu Sapo/Mục lục/đoạn dẫn/đoạn ngắn hoặc dưới 3.000 từ: `"article_html"` là **toàn bộ** post_content mới theo khung Agent 1 (không H1, không khối "Bài viết liên quan", link nội bộ để pipeline thêm), `"sources":["https://…"]` là nguồn đã đọc, giữ nguyên văn từng khối `[caption …]…[/caption]`/ảnh/CTA/shortcode của bài gốc và đặt mỗi ảnh ngay sau H2 liên quan; giữ ý gốc có giá trị và claim thương hiệu đã có, không thêm claim mới thiếu nguồn. Không kèm `sections`/`conclusion_html` trong mode này.
   **Không link ra website khác (DECISIONS 70, từ 2026-12-17).** Bài cuối không được có `<a href>` tới host ngoài `fuwa.com.vn` (kể cả link có sẵn trong bài gốc). Dẫn chứng viết thành số liệu/dữ kiện cụ thể ngay trong câu (con số, ngưỡng, thời gian, tiêu chuẩn), không link và không nêu tên thương hiệu, nhà bán lẻ hay website đối thủ làm nguồn; ví dụ sai: `Theo <a href="https://www.dienmayxanh.com/…">Điện Máy Xanh</a>, …`. URL nguồn chỉ ghi trong trường `sources` của draft. Check BLOCK `EXTERNAL_LINK_NOT_ALLOWED`; bài gốc có link ngoài phải dùng `FULL_REWRITE`.
   Audit chạy check BLOCK `agent1-framework` trên bài cuối cùng (kèm link nội bộ, đặt dạng `Xem thêm:` trước Kết luận) và ghi `AGENT1_FRAMEWORK.json`; FAIL ⇒ URL BLOCKED, không ghi CMS; sửa draft rồi chạy lại với `--out` mới.
4. Với từng job, đọc WordPress raw snapshot, Rank Math GET-only, research live, candidate, diff và independent audit. GSC unavailable/unverified/history unavailable hoặc URL_MAPPING_CONFLICT là warning typed; giữ URL/query Sheet1 và vẫn tối ưu Title, Meta Description, internal links và Content khi WordPress identity hợp lệ. Không dùng connector Nếp Sống Xanh.
5. Khi audit PASS, publisher tự tạo `AUTO_APPROVED_POLICY` gắn URL/Post ID/candidate hash, backup và freshness guard, rồi ghi tách hai transaction: Content + internal links, sau đó Rank Math SEO Title + Meta Description. Từ khóa chính Sheet1 (Volume cao nhất) phải có trong cả Title và Meta Description; không sửa Focus Keyword. Guard metadata so Focus Keyword lúc đọc với lúc ghi (DECISIONS 65), không so với từ khóa chính. Mỗi transaction phải có GET readback, public URL verify và rollback guard. Không hỏi người dùng.
6. Sau khi cả hai transaction đạt, tự làm mới cache khi cần, rồi ghi Sheet2 `Tối ưu lần 1` với before/after, phần đã sửa, URL link giữ/gỡ/thêm, GSC status, evidence, candidate/hash, backup, audit và receipts. Đồng thời bắt buộc ghi D=Focus Keyword GET-only, E=GSC status, G=query Sheet1, J=DUE và K=ĐÃ GHI WP. `Tối ưu lần 2` chỉ dành cho lịch/tháng sau; không ghi vào đó trong lượt đầu.
7. Ghi `AUTOMATION_COMPLETED.json` với processed/completed/blocked/failed/cms_writes, run id và tracker hash. Chỉ báo thành công khi có batch result, receipts và tracker reconciliation; automation ACTIVE một mình không đủ.
8. Fixture chỉ dùng để kiểm thử riêng. Fixture ghi `FIXTURE_DRY_RUN`, không chiếm cột `Tối ưu lần 1/2`, không được dùng làm dữ liệu live hay làm điều kiện publish. Nếu một bài bị lỗi, ghi artifact/next action và tiếp tục bài kế tiếp.

## Hợp đồng hoàn tất giống bài 2

Một URL chỉ được coi là đã tối ưu khi đi đủ cùng một chuỗi sau; thiếu bất kỳ nhóm nào thì giữ `BLOCKED`/`NEEDS_REVIEW` và không ghi nhận hoàn tất:

1. **Scope và identity:** đọc URL, query, volume và lịch từ Sheet1; resolve đúng Post ID, permalink, status, slug; lưu raw snapshot và hash trước sửa.
2. **Metadata readback:** đọc Rank Math Focus Keyword GET-only. Không thay query Sheet1. Từ khóa chính Sheet1 (Volume cao nhất) phải có trong SEO Title và Meta Description candidate; Focus Keyword khác Sheet1 chỉ là cảnh báo (DECISIONS 66).
3. **Research live:** ghi GSC typed status (GSC thiếu dữ liệu chỉ là warning), SERP organic, AIO status, competitor observations, sources và content-gap evidence. Không dùng fixture thay live.
4. **Candidate/audit:** tạo plan, claims/sources, candidate Content, internal links và SEO metadata; internal links chỉ dùng URL Fuwa đã có/xác minh trong Sheet1, deduplicate; independent audit phải PASS.
5. **Content transaction:** tạo policy receipt, backup, freshness/expected-before guard; ghi Content + internal links; xác minh REST GET, public URL và rollback guard.
6. **Metadata transaction:** ghi riêng Rank Math SEO Title + Meta Description; xác minh GET/public readback và cache refresh khi cần; không sửa Focus Keyword, URL, status, taxonomy hoặc field ngoài allowlist.
7. **Tracker:** chỉ sau khi cả hai transaction có receipt verified mới ghi `ĐÃ GHI WP`, `Tối ưu lần 1`, before/after, section đã sửa, link giữ/gỡ/thêm, GSC status, evidence, candidate/hash, backup, audit và receipt. `Tối ưu lần 2` để dành cho lịch/tháng sau.

Đây là chuẩn hoàn tất của bài 2: Content + internal links + Rank Math metadata + public/cache verification + Sheet2 reconciliation. Một bài chỉ có Content receipt, candidate preview, hoặc audit PASS nhưng chưa metadata receipt thì chưa hoàn tất.

## Phân biệt query được giao và Rank Math

- Cột `Query mục tiêu từ Sheet1` giữ nguyên query giao việc; đây là nguồn duy nhất quyết định query và URL cần tối ưu.
- Cột `Focus Keyword (Rank Math)` ghi giá trị hoặc trạng thái GET-only (`NOT_SET`, `NOT_EXPOSED`, `NOT_CONFIGURED`, `CONNECTION_ERROR`). Không lấy giá trị này thay query Sheet1 và không tự ghi Rank Math.
- Sau khi live completion, không để cột này ở `CHỜ ĐỌC RANK MATH` nếu `SOURCE_AND_RANK_MATH_READBACK.json` đã có status/value; phải reconcile lại cùng candidate/hash.
- Từ 2026-12-15 (DECISIONS 66): từ khóa chính luôn là query Sheet1 có Volume cao nhất của URL, vì đó là từ khóa chủ dự án kiểm tra thứ hạng trên SpinEditor. SEO Title và Meta Description candidate đều phải chứa từ khóa chính này; query Sheet1 còn lại là từ khóa phụ trong nội dung. Focus Keyword Rank Math (kể cả `VERIFIED`, nhiều cụm ngăn bởi dấu phẩy) không quyết định từ khóa chính; nếu cụm đầu khác Sheet1 thì ghi cảnh báo `FOCUS_KEYWORD_DIFFERS_FROM_SHEET1` vào Sheet2 để chủ dự án tự cập nhật Rank Math nếu muốn, không chặn tối ưu.
- `agent2-daily-prepare` lưu `SOURCE_AND_RANK_MATH_READBACK.json`. Nếu Rank Math chưa đọc được, vẫn tiếp tục dùng query Sheet1 khi các điều kiện GSC khác đạt; ghi rõ trạng thái chưa xác minh.
- GSC `URL_MAPPING_CONFLICT`, `GSC_UNAVAILABLE` và `GSC_HISTORY_UNAVAILABLE` đều là warning; không được đổi query/URL Sheet1 và không chặn phần tối ưu khác.

## Cổng xuất bản WordPress

Publisher đối chiếu URL với `Sheet1_Input` trong workbook canonical trước khi gọi WordPress và xác minh permalink/Post ID. `AUTO_APPROVED_POLICY` bỏ bước hỏi người dùng nhưng không bỏ audit độc lập, candidate hash, backup, kiểm tra phiên bản, rollback guard, GET readback, public verify hay cache refresh. Content/internal links và Rank Math metadata là hai transaction riêng.

## Idempotency và phục hồi

- Luồng biên tập đọc lại lịch và mapping từ đầu mỗi lượt. Trạng thái fixture và các job bị chặn trước đó không loại bài khỏi lịch. Tái dùng gói đã audit chỉ khi xác minh còn cùng URL, query, lịch, phiên bản raw và bộ quy tắc. Chạy record lặp với cùng candidate path không chiếm thêm một vòng Sheet2.
- Không retry mù một thao tác ghi chưa rõ kết quả.
- Khi lỗi, giữ artifact và báo nguyên nhân; lần chạy sau tiếp tục từ trạng thái bền vững.
- Không ghi credential, token hoặc dữ liệu bí mật vào log/report.
- Nếu workbook đã được ghi nhưng tracker thiếu Focus Keyword/GSC/schedule status, tạo
  tracker-reconciliation receipt, sửa Sheet2 không ghi CMS, cập nhật hash artifact,
  rồi chạy idempotency check trước khi kết luận hoàn tất.
