# Phase 2 Runbook — Content Engine và Independent Audit

Phase 2 mặc định chạy fixture/dry-run. Đã hoàn tất một lần tối ưu live có phạm vi riêng cho Post 4648 vào 2026-12-07; việc đó không biến các lần chạy sau thành tự động xuất bản. Luồng:

```text
Sheet1 query–URL validation via GSC → SERP/AIO research → GAP evidence → OptimizationPlan → Candidate section patch → Diff → Independent audit
```

## Bước 1 — Kiểm tra baseline

```powershell
& ".venv\Scripts\python.exe" -m unittest discover -s tests -v
```

Lần kiểm tra đóng Phase 2 ngày 2026-12-07: toàn bộ suite đạt 53/53 (`OK`, exit code 0). Log xác minh nằm tại `runtime/phase2-final-test.log`.

## Bước 1.5 — Kiểm tra Rule & Knowledge Pack

Rule Pack hiện đã được nhập từ Agent 1 bằng bridge và owner duyệt ở trạng thái
`APPROVED` ngày 2026-12-07. Phạm vi là quy tắc viết bài kế thừa của Agent 1 áp
dụng cho toàn bộ `https://fuwa.com.vn/`; từ cấm gồm `cam kết` và `an toàn tuyệt
đối`; mỗi candidate cần tối thiểu hai nguồn số liệu định lượng độc lập bên
ngoài FUWA. Kiểm tra `skills/Nhóm 3 — Kiểm định chất lượng/brand-compliance/knowledge/agent1_source_manifest.json` và bốn file policy
trước mỗi run. Việc pack được APPROVED không thay thế approval/audit/backup và
GET readback của một candidate live.

Nếu cần nhập lại sau khi Agent 1 thay đổi:

```powershell
& ".venv\Scripts\seo-agent.exe" import-agent1-rules `
  --agent1-dir "D:\Codex\Project\AI SEO Agent\Agent viết bài SEO" `
  --out-dir knowledge --replace
```

- `seo_policy.yaml`: action, protected fields, audit threshold.
- `brand_profile.yaml`: voice, audience, terms, CTA.
- `claim_policy.yaml`: claim nhạy cảm và nguồn bắt buộc.
- `content_constraints.yaml`: block/metadata/URL/link cần bảo toàn.

Không đưa API key/mật khẩu vào đây.

## Bước 1.7 — Nạp bảng keyword tối ưu bài cũ

Workbook hiện hành của Agent 2 là:

`Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx`

Parser đã xác minh workbook này có 41 dòng keyword và 24 URL duy nhất. Các
dòng trùng URL được gom thành một target bài viết. Cột `Từ khóa` chỉ là danh
sách keyword cần nghiên cứu, **không phải Focus Keyword**.

Agent 2 dùng đúng một workbook canonical cho cả dữ liệu nhập và theo dõi:

`Bảng từ khóa cần tối ưu/bảng từ khóa cần tối ưu.xlsx`

Sheet1/`Sheet1_Input` là nơi người dùng thêm query theo tháng; cột `Lịch tối ưu`
được đặt ở ngoài cùng bên trái để Agent đọc lịch. Sheet2/`Sheet2_Theo_dõi`
được Agent chuẩn hóa và cập nhật in-place. Không tạo bản
Excel theo dõi mới cho từng lần chạy. Giá trị lịch hợp lệ là `YYYY-MM-DD` hoặc
`YYYY-MM`. Nếu nhiều dòng cùng URL, chỉ cần một dòng đến hạn thì cả URL được
đưa vào target. Khi cần file tạm để xử lý, phải hợp nhất kết quả về workbook
canonical rồi xóa file `.xlsx` trung gian.

Kiểm tra các URL đến hạn:

```powershell
& ".venv\Scripts\seo-agent.exe" agent2-schedule `
  --input "Bảng từ khóa cần tối ưu/bảng từ khóa cần tối ưu.xlsx" `
  --as-of 2026-12-04 `
  --out runtime/agent2-schedule-run
```

Kết quả `schedule.json` là danh sách đầu vào cho workflow tối ưu. Nếu workbook
chưa có cột lịch, trạng thái là `SCHEDULE_COLUMN_MISSING`; Agent không tự đoán
ngày từ cột thứ hạng như `Tháng 11`.

Chuẩn hóa workbook thành quy trình hai sheet. Dữ liệu Sheet2 chỉ được lấy từ
Sheet1; file mẫu trước đó chỉ tham khảo bố cục, không được nhập URL/keyword:

```powershell
& ".venv\Scripts\seo-agent.exe" agent2-normalize-workbook `
  --input "Bảng từ khóa cần tối ưu/bảng từ khóa cần tối ưu.xlsx" `
  --out "Bảng từ khóa cần tối ưu/bảng từ khóa cần tối ưu.xlsx" `
  --as-of 2026-12-04
```

`Sheet1_Input` là nơi thêm query theo tháng cùng URL đích. Người dùng đã lọc
danh sách để chỉ còn query cần tối ưu. `Sheet2_Theo_doi` gom theo URL và theo
dõi query được giao, mapping query–URL, lịch, các đợt tối ưu, thay đổi cụ thể,
evidence, GSC trước/sau, QA, candidate, backup, diff, CMS write và rollback.
Rank Math được đọc GET-only; thiếu hoặc có nhiều Focus Keyword không đổi phạm vi
query Sheet1. Khi Focus Keyword ở trạng thái VERIFIED, primary phrase phải xuất
hiện trong cả SEO Title và Meta Description candidate; không sửa giá trị Focus
Keyword.

Mỗi run phải đọc và đánh giá SEO Title/Meta Description. Nếu cần cải thiện,
candidate phải có bản mới và metadata write phải là transaction riêng. Ở flow
AUTO_PUBLISH, `AUTO_APPROVED_POLICY` thay bước duyệt tương tác nhưng vẫn cần
audit, backup, freshness và GET readback. GSC cũng
được dùng để lấy các query/page khác đang nhận impression trên đúng URL, gom
thành cụm và thêm tự nhiên khi cùng intent, không cannibalize và có dữ liệu đủ.
Sheet1 vẫn giữ nguyên; query mới chỉ được ghi trong evidence, candidate và
Sheet2 theo dõi.

Khi khởi động một dự án mới hoặc cần xóa trạng thái tối ưu cũ:

```powershell
--reset-tracking
```

Tùy chọn này chỉ làm rỗng trạng thái theo dõi trong Sheet2; không xóa Sheet1.

Khi ghi một candidate thật, phải có approval JSON và independent audit JSON
khớp đúng URL, Post ID, candidate SHA-256, original SHA-256 và phạm vi `content`
cùng expected-before hash mới nhất. Truyền workbook tracker để Agent tự tích
các cột đã sửa sau khi WordPress GET readback thành công:

```powershell
& ".venv\Scripts\seo-agent.exe" agent2-write-content `
  --url "https://fuwa.com.vn/example/" `
  --candidate "runtime/candidate.html" `
  --approval "runtime/approval.json" `
  --audit "runtime/independent-audit.json" `
  --wp-env-file ".env.agent2" `
  --tracker "Bảng từ khóa cần tối ưu/bảng từ khóa cần tối ưu.xlsx" `
  --expected-before-sha256 "<sha256-content-hien-tai>" `
  --changed-fields content `
  --confirm-content-write
```

Agent không tích trước khi write được xác minh. Với lệnh content-only, chỉ
`content`, `internal_links`, `gsc_queries` và `gsc_queries_added` được ghi sau
receipt có `write_fields=["content"]`. `title_des` chỉ được ghi sau metadata
transaction có receipt và GET readback cho `title`, `seo_title` hoặc
`meta_description`; không được đánh dấu Title/Des từ một content-only write.

Rollback phải dùng backup của chính lần ghi và hash hiện tại đã xác minh. Nếu
hash hiện tại không khớp, lệnh dừng để không đè lên chỉnh sửa mới:

```powershell
& ".venv\Scripts\seo-agent.exe" agent2-rollback `
  --backup "runtime/write/before.json" `
  --wp-env-file ".env.agent2" `
  --expected-current-sha256 "<sha256-content-hien-tai>" `
  --confirm-rollback
```

Khi muốn Agent tự đọc Focus Keyword, truyền env riêng của Agent 2:

```powershell
--wp-env-file ".env.agent2"
```

Đây là luồng GET-only qua WordPress/Rank Math bridge. Không truyền đồng thời
`--wp-env-file` và `--rank-math-map`; không ghi credential vào workbook.

Chọn một bài để tạo preflight:

```powershell
& ".venv\Scripts\seo-agent.exe" agent2-select `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --url "https://fuwa.com.vn/nuoc-tay-rua-dau-mo-nha-bep/" `
  --knowledge-dir knowledge `
  --out runtime/agent2-selection
```

### Kết nối GSC lần đầu

OAuth client Desktop JSON đã đặt tại `.secrets/gsc/`. Cài dependency riêng của
GSC và chạy trong PowerShell tại thư mục Agent 2 (thay tên file client bằng
file đang có trong `.secrets/gsc/`):

```powershell
& ".\.venv\Scripts\python.exe" -m pip install -e ".[gsc]"
& ".\.venv\Scripts\seo-agent.exe" agent2-gsc-auth `
  --client-json ".secrets/gsc/client_secret_<Google-download>.apps.googleusercontent.com.json" `
  --token-json ".secrets/gsc/token.json" `
  --property "https://fuwa.com.vn/"
```

Đăng nhập bằng đúng Google account có quyền trên property `https://fuwa.com.vn/`
và chỉ cấp `webmasters.readonly`. Nếu OAuth consent đang ở chế độ Testing,
thêm account đó vào danh sách Test users trong Google Auth Platform. Lệnh thành
công phải xác minh property qua `sites.list` và trả `GSC_READ_ONLY_CONNECTED`.
Token được lưu cục bộ trong `.secrets/gsc/`; không gửi JSON OAuth hoặc token qua
chat.

Xác minh query–URL của một target bằng dữ liệu Search Analytics:

```powershell
& ".\.venv\Scripts\seo-agent.exe" agent2-select `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --url "https://fuwa.com.vn/example/" `
  --gsc-token-json ".secrets/gsc/token.json" `
  --gsc-property "https://fuwa.com.vn/" `
  --gsc-start-date 2026-10-01 `
  --gsc-end-date 2026-11-30 `
  --out runtime/agent2-selection
```

Thay URL bằng URL có trong Sheet1 và chọn khoảng ngày phù hợp. Kết quả cùng
query, URL quan sát được, clicks, impressions, CTR, average position, property
và ngày truy vấn được lưu trong `runtime/agent2-selection/selection.json`.
Query không có dòng trả về là `GSC_URL_MAPPING_UNVERIFIED`; URL khác hoặc nhiều
URL là `URL_MAPPING_CONFLICT`; URL được giao và duy nhất trong kết quả là
`GSC_URL_MAPPING_VERIFIED`. Search Analytics có thể không trả mọi dòng do giới
hạn dữ liệu của Google; kết quả chỉ phản ánh các dòng API trả về trong kỳ đã
chọn.

Adapter đã được nối vào CLI; người dùng đã xác nhận OAuth/property live ngày
2026-12-04, và query–page metrics live được truy vấn lại ngày 2026-12-07.
Rank Math được đọc GET-only; thiếu/nhiều Focus Keyword không chặn query Sheet1.
Nếu primary VERIFIED, candidate phải đưa cụm đó vào SEO Title và Meta Description.
Không lọc lại query theo vị trí ranking vừa thu thập.

Khi có JSON export/readback Rank Math đã xác minh, có thể truyền:

```powershell
--rank-math-map runtime/rank-math-focus-keywords.json
```

Định dạng mapping: `{ "URL bài viết": "Focus Keyword" }`. Đây chỉ là input
đã xác minh, không phải cơ chế suy đoán.

### Xác minh query–URL bằng GSC trước tối ưu

Danh sách từ khóa trong Sheet1 đã được chủ dự án lọc để chỉ còn query cần cải
thiện. Agent không chọn lại từ khóa theo Volume, Rank Math hoặc vị trí mới thu
thập. Trước khi tạo candidate, xác minh từng cặp query–URL bằng dữ liệu Search
Console theo cả query và page. Lưu thời gian, clicks, impressions, CTR,
average position và nguồn dữ liệu; các metric được ghi nhận làm bằng chứng,
không dùng để loại lại query khỏi danh sách đã giao.

- URL khớp duy nhất: tiếp tục research và tối ưu đúng query trong Sheet1.
- GSC trả URL khác hoặc nhiều URL cho query: ghi `URL_MAPPING_CONFLICT`, giữ
  URL Sheet1 làm đích và tiếp tục các phần on-page khác.
- Không có GSC credentials/export/dữ liệu: ghi `GSC_URL_MAPPING_UNVERIFIED`,
  không tuyên bố đã xác minh GSC nhưng vẫn tối ưu URL/query Sheet1 bằng dữ liệu
  WordPress và research live khác.

Rank Math Focus Keyword được lưu làm readback riêng. Dù có một hay nhiều Focus
Keyword, Agent chỉ tối ưu query Sheet1 đã gán cho URL và không tự xóa/thay đổi
Focus Keyword. SEO Title/Meta Description phải được đánh giá trong mỗi run; nếu
primary VERIFIED thì phải xuất hiện trong cả hai trường. Query cluster GSC cùng
URL chỉ là dữ liệu bổ trợ khi có evidence; thiếu dữ liệu thì ghi trạng thái và
không chặn Content, Title/Description hoặc internal links.

### Bước 1B — Metadata và query clusters

- Đọc Title/H1, SEO Title và Meta Description hiện tại; lập quyết định
  `KEEP` hoặc `UPDATE` có lý do và evidence.
- Ưu tiên sửa Title/Description khi thiếu query chính, không khớp intent, không
  nói rõ lợi ích hoặc có claim không được chứng minh. Không đổi chỉ để tạo khác
  biệt nếu bản hiện tại đã phù hợp.
- Nhóm query từ GSC theo biến thể gần nghĩa, câu hỏi, vấn đề và intent. Chỉ
  thêm cụm vào Title, Description, heading, câu trả lời, FAQ hoặc đoạn liên quan
  khi query cùng URL, có ý định phù hợp và không gây cannibalization.
- Cụm đã có trong dữ liệu GSC ghi thẳng tên query, metrics và vị trí dùng ở cột
  `Cụm truy vấn từ GSC`; cụm mới phát hiện ngoài Sheet1 ghi thẳng tên query,
  lý do phù hợp và vị trí thêm ở cột `Cụm truy vấn thêm sau khi check GSC`.
- Nếu không đủ điều kiện, ghi lý do review; không tự sửa Sheet1 hoặc chuyển URL.

## Bước 2 — Chạy Phase 2 bằng fixture

Workbook brief trống để nhập các query đã chọn cần tối ưu cùng URL bài viết hiện tại:

```powershell
& ".venv\Scripts\seo-agent.exe" fixture create-agent2-template `
  --out examples/agent2_brief_template.xlsx
```

Không dùng Content Plan Agent 1 để thay thế brief tối ưu bài cũ: Content Plan
của Agent 1 là nguồn giao việc cho Post mới. Agent 2 chỉ nhận URL bài cũ và
các query đã được người dùng lọc trong Sheet1, thuộc toàn domain
`https://fuwa.com.vn/`. Không giới hạn theo category và không sửa taxonomy.

```powershell
& ".venv\Scripts\seo-agent.exe" optimize `
  --input examples/sample.xlsx `
  --config config/settings.example.yaml `
  --fixture `
  --knowledge-dir knowledge `
  --out runtime/phase2
```

Kết quả nằm ở `runtime/phase2/jobs/<job_id>/`:

- `plan.json`: action, rationale, evidence IDs, risk, acceptance checks.
- `candidate.json`: original/candidate hash, section changes, protected fragments, claims map.
- `diff.txt` và `diff.html`: thay đổi có thể review.
- `audit.json`: score, hard gates, verdict, `publish_ready`.
- `report.md`: báo cáo tiếng Việt gộp research + Phase 2.
- `knowledge.json`: Rule Pack/version/status dùng trong run.

### Lần tối ưu live đã xác minh: nước tẩy chén bát

Nghiên cứu live, raw WordPress snapshot, candidate, receipt và báo cáo của Post 4648 nằm trong
`runtime/phase2-research-nuoc-tay-chen-bat/`. Có thể dựng lại candidate từ
snapshot đã lưu bằng lệnh:

```powershell
& ".\.venv\Scripts\python.exe" "runtime\phase2-research-nuoc-tay-chen-bat\build_review_candidate.py"
```

Lệnh này chỉ dựng artifact local; nó không gọi WordPress và không sửa workbook.
Candidate đã được ghi một lần vào bài gốc sau khi owner duyệt đúng hash và
independent audit PASS. WordPress REST GET khớp candidate, public GET trả HTTP
200, và chỉ field `content` được ghi. Bản theo dõi riêng nằm tại
`Bảng từ khóa cần tối ưu/bảng từ khóa cần tối ưu.xlsx`; đây là workbook canonical
duy nhất và được cập nhật in-place. Rule Pack hiện đã được owner duyệt; approval
của Post 4648 vẫn là approval riêng cho đúng candidate và không bật publish
hàng loạt.

## Bước 3 — Review bắt buộc

Kiểm tra:

1. Candidate chỉ sửa section cần thiết; không đổi URL, canonical, identity, CTA, media, shortcode hoặc metadata ngoài allowlist.
2. Mỗi thay đổi có evidence ID resolve được trong `evidence.json`.
3. `audit.verdict` phải là `PASS`; nếu `REPAIR`/`BLOCKED` thì dừng và sửa candidate/nguồn.
4. `publish_ready` vẫn phải là `false` trong fixture. `FIXTURE_NOT_PUBLISHABLE` là đúng, không phải lỗi.
5. Run hiện hành không có `RULE_PACK_NOT_APPROVED` vì Rule Pack đã `APPROVED`.
   Nếu bridge tạo pack mới ở `DRAFT` sau khi Agent 1 thay đổi, gate này phải
   xuất hiện và live write phải dừng.
6. Không dùng score audit để suy ra ranking/traffic.

## Bước 4 — Điều kiện Phase 3 và chuyển sang Phase 4

Chỉ mở rộng sang workflow CMS tổng quát khi Phase 2 có:

- writer thật đã được duyệt về brand/claim/voice;
- GSC query–page mapping adapter/export ingestion đã xác minh được các query đầu vào, có trạng thái conflict/unverified rõ ràng;
- nguồn live đã được verify, không còn fixture-only;
- editor type và raw CMS format được xác nhận;
- audit độc lập pass, protected diff pass;
- người dùng cung cấp site scope, staging URL, credentials local và budget rõ ràng.

Một lần ghi production theo approval candidate-specific đã diễn ra cho Post
4648. Điều này xác minh đường ghi content-only cho bài đó; chưa xác minh
batching, mọi loại editor, toàn bộ rollback trên production hay tự động xuất
bản theo lịch.

Không dùng `--fixture` để kiểm tra publish. Các acceptance guard của Phase 3 đã
được kiểm thử bằng mock và pilot content-only cho Post 4648. Phase 4 chỉ mở
batch preflight/worker khi vẫn giữ approval từng candidate; publish hàng loạt
không approval là ngoài policy và không được bật.

