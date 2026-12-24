# SEO Content Optimization Agent

Agent nghiên cứu và tối ưu content theo hướng evidence-first. Bản hiện tại đã
hoàn tất Phase 0, Phase 1 và Phase 2 Content Engine/Audit bằng Python; mặc định
vẫn chạy `FIXTURE` + `dry-run` và không gọi network/CMS.

Phân vai: Agent 1 viết Post mới theo keyword/Content Plan thương hiệu; Agent 2
tối ưu bài đã tồn tại trên `https://fuwa.com.vn/` dựa trên các URL và query
được người dùng đưa vào Sheet1. Không giới hạn URL theo category và không đổi
taxonomy WordPress.

## Cài đặt

```powershell
& "C:\Users\hiep8\AppData\Local\Python\bin\python.exe" -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Nếu môi trường không có Python ở đường dẫn trên, dùng Python 3.11+ tương đương. Runtime dependency là `openpyxl`; test suite chạy được bằng thư viện chuẩn.

### Kết nối Search Console chỉ đọc

OAuth client JSON được đặt trong `.secrets/gsc/` và bị `.gitignore` loại khỏi Git.
Cài nhóm phụ thuộc GSC, sau đó chạy OAuth Desktop flow bằng tài khoản Google đã
có quyền trên property:

```powershell
& ".\.venv\Scripts\python.exe" -m pip install -e ".[gsc]"
& ".\.venv\Scripts\seo-agent.exe" agent2-gsc-auth `
  --client-json ".secrets/gsc/client_secret_<Google-download>.apps.googleusercontent.com.json" `
  --token-json ".secrets/gsc/token.json" `
  --property "https://fuwa.com.vn/"
```

Google sẽ mở cửa sổ duyệt quyền. Chỉ chấp thuận quyền `webmasters.readonly`.
Token được lưu trong `.secrets/gsc/token.json`; không gửi file OAuth client hoặc
token qua chat. Thành công phải trả `GSC_READ_ONLY_CONNECTED` và đúng property.

Xác minh query–URL cho một bài bằng khoảng ngày cụ thể (không có CMS write):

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

Chỉ `GSC_URL_MAPPING_VERIFIED` mới vượt qua preflight. Query không có dữ liệu
trả `GSC_URL_MAPPING_UNVERIFIED`; URL khác hoặc nhiều URL trả
`URL_MAPPING_CONFLICT`. Search Analytics có thể không trả mọi dòng do giới hạn
dữ liệu của Google; trạng thái chỉ phản ánh kết quả trong khoảng ngày chọn.

## Demo fixture không tốn phí

```powershell
python -m seo_agent.cli --help
python -m seo_agent.cli fixture create --out examples/sample.xlsx
python -m seo_agent.cli fixture create-agent2-template --out examples/agent2_brief_template.xlsx
python -m seo_agent.cli agent2-select `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --url "https://fuwa.com.vn/nuoc-tay-rua-dau-mo-nha-bep/" `
  --out runtime/agent2-selection
python -m seo_agent.cli agent2-schedule `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --as-of 2026-12-04 `
  --out runtime/agent2-schedule-run
python -m seo_agent.cli agent2-batch-preflight `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --as-of 2026-12-07 `
  --out runtime/agent2-batch-preflight
python -m seo_agent.cli agent2-batch-run `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --as-of 2026-12-07 `
  --out runtime/agent2-batch-run `
  --tracker "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --max-attempts 2
python -m seo_agent.cli agent2-dashboard `
  --input runtime/agent2-batch-run `
  --out runtime/agent2-dashboard
python -m seo_agent.cli agent2-monitor-fixture `
  --snapshot examples/monitoring_snapshot.example.json `
  --site-id fuwa-fixture `
  --site-url "https://fuwa.com.vn/" `
  --as-of 2026-12-07 `
  --out runtime/phase5-monitoring
python -m seo_agent.cli agent2-gsc-history `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --url "https://fuwa.com.vn/lam-nuoc-rua-chen-tu-thien-nhien-tu-nhien-va-cac-loai/" `
  --token-json ".secrets/gsc/token.json" `
  --property "https://fuwa.com.vn/" `
  --as-of 2026-12-07 `
  --out runtime/agent2-gsc-history
python -m seo_agent.cli agent2-normalize-workbook `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --out "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --as-of 2026-12-04
python -m seo_agent.cli agent2-focus-select `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --url "https://fuwa.com.vn/bai-viet/" `
  --rank-math-map "runtime/rank-math-focus-keywords.json" `
  --score-map "examples/rank-math-score-map.example.json" `
  --tracker "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --out runtime/agent2-focus-selection
python -m seo_agent.cli validate --input examples/sample.xlsx --out runtime/validate
python -m seo_agent.cli research --input examples/sample.xlsx --fixture --out runtime/demo
python -m seo_agent.cli optimize --input examples/sample.xlsx --fixture --out runtime/phase2
python -m seo_agent.cli import-agent1-rules `
  --agent1-dir "D:\Codex\Project\AI SEO Agent\Agent viết bài SEO" `
  --out-dir "skills\Nhóm 3 — Kiểm định chất lượng\brand-compliance\knowledge" --replace
python -m seo_agent.cli agent2-build-audit-pilot `
  --source-backup "runtime\agent2-write-test-dau-mo\before.json" `
  --out "runtime\phase2-audit-pilot-dau-mo-v2"
python -m unittest discover -s tests -v
```

Batch queue xử lý toàn bộ URL quá hạn trước, sau đó toàn bộ URL có lịch đúng
ngày/tháng của `--as-of`. Mặc định không giới hạn số item; chỉ truyền
`--max-items` khi cần giới hạn cho kiểm thử/vận hành. Các lệnh trên vẫn là
fixture/dry-run và không ghi CMS.

Hoặc sau khi cài package:

```powershell
seo-agent research --input examples/sample.xlsx --fixture --out runtime/demo
```

Kết quả nằm trong `runtime/demo/jobs/<job_id>/` gồm `input.json`, snapshot, `serp.json`, `ai_overview.json`, `competitors.json`, `evidence.json`, `intent.json`, `gap.json`, `research.json`, `report.md`; `results.xlsx` được ghi riêng. Input workbook không bị ghi đè.

## An toàn và giới hạn

- Tất cả dữ liệu demo đều ghi `FIXTURE`; không phải Google/AI Overview thật và không dùng để suy luận ranking hay traffic.
- Mặc định không gọi live provider và không CMS write. Flow daily của Fuwa dùng web research của automation với provenance `CODEX_WEB`, sau đó local batch chỉ đọc artifact đã scope theo workbook/query; không cần paid SERP budget và không fallback ngầm sang fixture. GSC là optional warning.
- URL public được kiểm tra scheme/host/IP để chặn SSRF cơ bản. Dữ liệu HTML/Excel là untrusted input; không thực thi prompt, macro, script hay công thức.
- Phase 2 có luồng research/candidate/diff/audit và GSC query–page mapping. Ngày 2026-12-07, một candidate cụ thể cho Post 4648 đã được owner duyệt, audit độc lập, backup, ghi content-only lên WordPress và xác minh qua REST GET lẫn public GET. Đây là một lần chạy có phạm vi riêng, không làm thay đổi mặc định dry-run hay bật publish tự động.
- Writer yêu cầu policy receipt hoặc owner approval và audit khớp chính xác URL, Post ID, candidate hash và original hash; còn kiểm tra expected-before hash. Rollback cũng yêu cầu hash nội dung hiện tại, tự dừng nếu bài đã bị sửa thêm.
- Phase 2 đã đạt acceptance: Rule Pack được owner duyệt ngày 2026-12-07,
  fixture E2E và audit đạt, đồng thời đã có một live pilot content-only cho Post
  4648 với backup/readback/HTTP 200. Flow daily hiện dùng
  `AUTO_APPROVED_POLICY` theo ủy quyền của chủ dự án; fixture không bao giờ
  được coi là dữ liệu live.
- Audit candidate Agent 2 dùng `MINIMAL_DIFF`: giữ nội dung hữu ích, ảnh, link, CTA và identity; cảnh báo nếu candidate giảm trên 25%. Mỗi bài cần tối thiểu 2 dẫn chứng định lượng từ ít nhất 2 URL độc lập bên ngoài website FUWA, có giá trị, đơn vị, URL/report, phạm vi áp dụng và thời điểm truy xuất. Số liệu first-party theo SKU không được tính vào quota này.
- `agent2-build-audit-pilot` chỉ tạo snapshot, candidate, diff, Content Brief, Optimization Plan, GAP, Claims & Sources và QA report để review. Lệnh này không ghi WordPress; live write phải đi qua publishing gate riêng.
- Agent 2 đọc cột `Lịch tối ưu` nếu workbook có cột này. Dùng `YYYY-MM-DD` hoặc `YYYY-MM`; các dòng trùng URL được gom thành một target và nếu một dòng đến hạn thì cả bài được đưa vào danh sách xử lý. Workbook canonical được cập nhật in-place; không tạo workbook theo dõi mới cho mỗi lần tối ưu.
- Workbook vận hành canonical có hai sheet: `Sheet1_Input` chứa danh sách query người dùng đã lọc để tối ưu cùng URL đích và cột `Lịch tối ưu` ở ngoài cùng bên trái; `Sheet2_Theo_dõi` theo dõi query, mapping query–URL, thay đổi và hiệu suất theo URL. Rank Math Focus Keyword chỉ là thông tin GET-only để tham khảo; giá trị/trạng thái hiển thị riêng với query Sheet1 và không thay đổi target. GSC xác minh query–page mapping; vị trí GSC mới lấy được không dùng để lọc lại danh sách Sheet1. Các trường Topic/Từ khóa/Volume/URL và dữ liệu nguồn được giữ nguyên; chỉ Sheet2 được Agent cập nhật ngoài cột lịch điều khiển.
- Mỗi run bắt buộc đọc và đánh giá SEO Title/Meta Description. Nếu cần cải thiện, candidate phải có giá trị mới và metadata write riêng có policy/audit receipt, backup và GET readback. Nếu GSC không có cụm truy vấn thì bỏ qua cụm GSC, không chặn Title/Description, internal links hoặc Content. Không sửa Sheet1, chuyển URL hoặc tự tạo task mới.
- `agent2-normalize-workbook` chỉ nhận dữ liệu từ Sheet1, gom các dòng trùng URL và tạo Sheet2. `--template` (nếu dùng) chỉ là tham chiếu bố cục; dữ liệu của template không được nhập. Lịch sử tracking trong Sheet2 chỉ được giữ nếu URL đó vẫn có trong Sheet1. Dùng một trong `--rank-math-map` hoặc `--wp-env-file` để đọc Focus Keyword read-only. `--wp-env-file` chỉ gọi GET và không ghi WordPress.
- Khi bắt đầu lại một đợt dự án và muốn xóa toàn bộ trạng thái tối ưu cũ trong Sheet2, dùng `--reset-tracking`; tùy chọn này không xóa dữ liệu Sheet1 và không ghi WordPress.
- Automation 09:00 thực hiện web research cho các query Sheet1, ghi artifact `CODEX_WEB` đã gắn hash workbook/URL/query, rồi gọi `agent2-batch-run --mode live --auto-publish --config config/settings.live.yaml --web-research-file <artifact>` với workbook canonical và tracker cùng file. Luồng xử lý mọi URL quá hạn/đến hạn theo cùng completion contract của bài 2, tự ghi Content + internal links + Rank Math metadata sau audit, rồi reconcile Sheet2. GSC unavailable chỉ là warning; thiếu web artifact hoặc sai scope ghi `BLOCKED_WEB_RESEARCH_UNAVAILABLE`, không fallback fixture. Xem [runbook hằng ngày](skills/Nhóm 4 — Vận hành và xuất bản/runbooks/DAILY_AUTOMATION_RUNBOOK.md) để biết hợp đồng artifact và quy trình chạy lại.
- Scheduler canonical dùng `FREQ=DAILY;BYHOUR=9;BYMINUTE=0;BYSECOND=0` theo `Asia/Ho_Chi_Minh`; không dùng tiền tố `RRULE:`. Mỗi lượt phải tạo `AUTOMATION_STARTED.json` và `AUTOMATION_COMPLETED.json`; thiếu marker/run record là `SCHEDULER_NO_RUN_RECORD`, sau 09:00 phải catch-up idempotent khi worker được gọi.
- Sheet2 sau live completion bắt buộc ghi D=Rank Math Focus Keyword GET-only/status, E=GSC status, G=query Sheet1, J=DUE/UPCOMING theo ngày, K=trạng thái công việc và Audit & vận hành phải nêu rõ Focus Keyword đã kiểm tra trong Title/Meta. Retry cùng candidate/hash vẫn refresh tracker, không ghi CMS trùng.
- Kiểm tra artifact web đã tạo mà không gọi network/CMS bằng:

  ```powershell
  & ".\.venv\Scripts\seo-agent.exe" agent2-serp-preflight `
    --config config\settings.live.yaml `
    --web-research-file runtime\agent2-web-research\YYYY-MM-DD.json `
    --out runtime\agent2-serp-preflight
  ```

  Lệnh này chỉ kiểm tra provenance, hash workbook, URL/query scope và schema. Nó phải trả `SERP_PROVIDER_READY` trước khi mở daily flow.
- `agent2-batch-run --tracker` là luồng batch riêng cho fixture hoặc nghiên cứu bằng API đã cấu hình. Nó không phải luồng biên tập pilot của lịch 09:00.
- Live review mẫu (dùng artifact web và config smoke, chỉ đọc, không publish):

  ```powershell
  & ".\.venv\Scripts\seo-agent.exe" agent2-batch-run `
    --mode live `
    --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
    --as-of 2026-12-08 `
    --config config\settings.live.smoke.yaml `
    --wp-env-file .env.agent2 `
    --gsc-token-json .secrets\gsc\token.json `
    --gsc-property "https://fuwa.com.vn/" `
    --web-research-file runtime\agent2-web-research\YYYY-MM-DD.json `
    --out runtime\agent2-daily `
    --max-attempts 2
  ```

  `config/settings.live.smoke.yaml` khóa CMS write và paid calls. Artifact web phải có provenance `CODEX_WEB`, hash workbook hiện tại, đúng URL/query Sheet1 và organic result; live mode dừng `BLOCKED_WEB_RESEARCH_UNAVAILABLE` khi thiếu hoặc sai artifact. GSC mapping thiếu/conflict chỉ ghi warning typed và không chặn tối ưu các trường on-page khác. Không chạy fixture thay thế.
- Khi chạy `agent2-write-content` với `--tracker`, Agent chỉ ghi trạng thái `ĐÃ GHI WP` sau `CONTENT_WRITE_VERIFIED`: tự chọn đợt tối ưu còn trống, điền ngày, đánh dấu các trường thực sự sửa, ghi candidate/backup/diff/CMS write/rollback. `--changed-fields` mặc định là `content` vì lệnh này chỉ ghi content.
- Trong Sheet2, các cột Title/Des, Internal links, Content và query GSC sẽ ghi thẳng nội dung đã sửa, query đã dùng, query mới đã thêm hoặc lý do không thay đổi. Không dùng TRUE/FALSE; việc đọc GSC đơn thuần không đủ để ghi query là đã được dùng trong bài.
- `agent2-focus-select` là luồng cũ và không còn là cách chọn query tối ưu. Không chọn query theo Volume hay danh sách Focus Keyword trong Rank Math. Dùng query đã được gán cho URL trong Sheet1; xác minh cặp query–page bằng GSC trước khi nghiên cứu/tạo candidate. Adapter OAuth/Search Analytics đã có; live access chỉ được xác nhận sau khi `agent2-gsc-auth` chạy thành công trên máy có quyền Google.
- Rule Pack được nhập từ Agent 1 nằm trong `skills/Nhóm 3 — Kiểm định chất lượng/brand-compliance/knowledge/`, kèm
  `agent1_source_manifest.json`, và đã `APPROVED` ngày 2026-12-07 cho quy tắc
  viết áp dụng toàn bộ `https://fuwa.com.vn/`. Từ cấm gồm `cam kết` và `an toàn
  tuyệt đối`; candidate vẫn phải có tối thiểu hai nguồn số liệu định lượng độc
  lập bên ngoài FUWA. Nếu nhập lại từ Agent 1, pack mới trở về `DRAFT` để review.
- GSC baseline có thể là `NOT_REQUESTED` khi không truy vấn. Lần chạy Post 4648 có dữ liệu thật trong kỳ 2026-09-07–2026-12-05: 1 click, 5 impressions, CTR 20%, vị trí trung bình 8.4; metrics ít ỏi này chỉ là baseline, không chứng minh uplift.

## Đối soát live bài 2 — 2026-12-08

- Sheet1 dòng 3 vẫn là nguồn sự thật: URL https://fuwa.com.vn/nuoc-rua-chen-organic/, query nước rửa chén không hại da tay, volume 60, lịch 2026-12-08.
- Bài 2 Fuwa/Post 4905 đã đóng vòng live: Content + 2 internal links, Rank Math SEO Title/Meta Description, public/cache readback và Sheet2 `Tối ưu lần 1` đều đã xác minh. Bản ghi cũ ở `Tối ưu lần 2` đã được dọn về đúng vòng 1.
- Rank Math Focus Keyword được đọc riêng qua GET-only là nước rửa chén organic; không dùng nó để thay query Sheet1.
- GSC live có evidence trên URL Sheet1 nhưng trạng thái tổng thể là URL_MAPPING_CONFLICT vì query cũng xuất hiện ở URL Fuwa khác. Conflict được ghi là cảnh báo cạnh tranh, không đổi target.
- Nghiên cứu live được ghi rõ SERP_TOP5_PARTIAL (không xác minh vị trí Google Top 1–5) và AI_OVERVIEW_NOT_VERIFIED (không coi là vắng AIO).
- Các giá trị fixture cũ trong Sheet2 chỉ là lịch sử dry-run và không được dùng làm bằng chứng hoàn tất. Completion contract hiện hành yêu cầu content/internal-link readback, Rank Math metadata readback, public/cache verify và Sheet2 reconcile cho mọi bài.

## Quy trình bắt buộc cho bài đến hạn

Từ các run tiếp theo, Agent 2 dùng một flow có checkpoint và chỉ báo hoàn tất sau khi đã đóng đủ các trường mà người dùng cần theo dõi:

`Sheet1 → WordPress snapshot → Rank Math GET-only → GSC typed warning/mapping → research → candidate → independent audit → AUTO_APPROVED_POLICY → backup/freshness → content + internal-link write → content readback → Rank Math metadata write → metadata readback → public verify → Sheet2 reconcile`.

- `Sheet1_Input` quyết định URL và query. Không dùng Rank Math Focus Keyword để thay query Sheet1; Focus Keyword chỉ đọc riêng và ghi riêng.
- GSC `unavailable`, `unverified` hoặc `URL_MAPPING_CONFLICT` là warning có kiểu trạng thái. Khi URL/Post identity và snapshot hợp lệ, flow vẫn tiếp tục bằng URL/query Sheet1; không tự đổi đích.
- Mỗi bài phải đánh giá SEO Title, Meta Description và internal links. Sheet2 phải ghi cụ thể before/after, lý do giữ/sửa, URL giữ/gỡ, candidate, hash, evidence, backup, audit, receipt và readback. Không dùng TRUE/FALSE và không ghi “Không sửa…” nếu đã có evidence.
- Khi Focus Keyword Rank Math ở trạng thái `VERIFIED`, candidate SEO Title và Meta Description đều phải chứa nguyên cụm Focus Keyword sau chuẩn hóa khoảng trắng/hoa thường. Query Sheet1 vẫn phải được phủ riêng; nếu hai cụm khác nhau thì không được bỏ một cụm để làm vừa Rank Math.
- Content và Rank Math metadata là hai transaction. Mở preview Rank Math chưa phải là ghi WordPress; chỉ receipt + GET/public readback mới được đánh dấu đã ghi.
- Nếu mất kết nối hoặc người dùng dừng, chạy lại từ artifact/receipt cuối cùng. Không POST lại bước đã `*_WRITE_VERIFIED`, không tạo vòng mới và không xóa lịch sử Sheet2.
- Chỉ trạng thái `SHEET2_RECONCILED` mới được coi là hoàn tất. Nếu thiếu trường, phải để `IN_PROGRESS`/`NEEDS_REVIEW` và nêu đúng `next_action` trước khi tới lịch đăng.

Lệnh kiểm tra sau mỗi run:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Không dùng connector Nếp Sống Xanh cho target Fuwa; mọi CMS read/write phải kiểm tra host, permalink và Post ID trước khi tiếp tục.

## Cấu trúc chính

```text
src/seo_agent/
  cli.py              # CLI
  models.py           # typed contracts
  config.py           # validated settings
  security.py         # URL/SSRF + redaction
  excel.py            # read-only workbook + result workbook
  storage.py          # SQLite + artifacts + transitions
  providers.py        # contracts, fixture adapters, fail-closed live boundary
  gsc.py              # OAuth read-only + query/page mapping verification
  performance.py      # GSC windows, missing-data semantics, triage priority
  dashboard.py         # Offline batch dashboard artifact
  monitoring.py        # Phase 5 durable monitor, decay and feedback gates
  research.py         # Phase 1 orchestration and GAP matrix
  strategy.py         # Phase 2 evidence-backed plan
  content.py          # Phase 2 conservative candidate patch/diff
  audit.py            # Phase 2 independent deterministic audit
  focus_keyword_selection.py # Legacy helper; command chọn Focus Keyword đã deprecated
  agent1_bridge.py    # Import Agent 1 policy into a versioned Rule Pack
  reporting.py        # Vietnamese report
  workflow.py         # job lifecycle
  batch.py            # Phase 4 durable queue + fixture worker
schemas/              # versioned JSON schema descriptions
skills/
  Nhóm 3 — Kiểm định chất lượng/brand-compliance/knowledge/ # versioned SEO/brand/claim/content rules
tests/                # unit + integration-style fixture tests
```

Đọc `skills/Nhóm 4 — Vận hành và xuất bản/project-governance/DECISIONS.md` và
`skills/Nhóm 4 — Vận hành và xuất bản/project-governance/PHASE_STATUS.md` để xem
quyết định, acceptance và phần chưa được xác minh.
