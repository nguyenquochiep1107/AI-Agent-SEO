# SEO Content Optimization Agent — Master Project Specification

**Phiên bản handoff:** 1.0 · 03/12/2026  
**Mục đích:** Onboard Codex để bắt đầu triển khai dự án từ đầu.  
**Trạng thái:** Đặc tả và scaffold tài liệu; chưa có mã nguồn vận hành, chưa kết nối dịch vụ, chưa kiểm thử API.  
**Ngôn ngữ:** Nội dung SEO tiếng Việt mặc định; code/identifier tiếng Anh; báo cáo tiếng Việt.  
**Đọc cùng:** `AGENTS.md`, `START_CODEX.md`, `skills/Nhóm 4 — Vận hành và xuất bản/project-governance/IMPLEMENTATION_PLAN.md`, `skills/SKILL_REGISTRY.md`, các file `skills/<group>/<name>/SKILL.md`, `examples/`.

## 1. Yêu cầu gốc của chủ dự án

> Tôi cần xây dựng 1 agent tối ưu bài viết SEO của tôi: mục tiêu: Agent tự lấy bài viết, từ khóa chính, từ khóa phụ trong bảng excel tôi đưa, sau đó check bài viết của đối thủ top 1->5 từ từ khóa đấy, tìm ra content GAP, truy xuất AI overview để tối ưu bài viết trên trực tiếp bài viết đó bằng cách đề URL. Hãy đưa cho tôi bản kế hoạch để tôi xem Flow của agent này và đưa ra cho tôi những skills mà agent này cần có.

Người dùng đã đồng ý đóng gói kế hoạch để chuyển Codex triển khai. Các lựa chọn kỹ thuật, trọng số, ngưỡng và phase bên dưới là đề xuất thiết kế, không phải yêu cầu cứng đã được kiểm chứng. Không yêu cầu người dùng lặp lại những thông tin đã có; chỉ hỏi khi cần thông tin không thể suy ra hoặc quyền/secret để thực hiện hành động thật.

### 1.1. Bối cảnh triển khai
- Có thể áp dụng cho website Fuwa3e (`fuwa.com.vn`) và blog Nếp Sống Xanh; hướng đến nhiều website về sau. Không hardcode domain, không mặc định đã có quyền truy cập.
- WordPress là CMS mặc định đề xuất. Cần xác minh môi trường thực tế: WordPress.com hay self-hosted, loại editor, plugin SEO và cơ chế xác thực.
- Nguyên tắc keyword đã chốt trong dự án SEO: một bài viết có một keyword chính và nhiều keyword phụ cùng search intent. Nếu lệch intent, đề xuất tách bài, không tự tạo bài mới.
- Ưu tiên quy trình hiệu quả, có thể vận hành thường xuyên, hạn chế chi phí phát sinh, bảo toàn traffic và nội dung có giá trị hiện tại.

### 1.2. Mục tiêu sản phẩm
Agent không phải công cụ viết lại content. Agent là hệ thống nghiên cứu → ra quyết định dựa trên dữ liệu → thực thi → kiểm định độc lập → cập nhật đúng URL → theo dõi kết quả.

Các chức năng đích:
1. Nhập Excel chứa URL, keyword chính, keyword phụ.
2. Đọc bài viết hiện tại; lưu snapshot HTML/metadata/CMS nếu có quyền.
3. Truy xuất Google organic top 1–5 theo từng keyword, thị trường/ngôn ngữ/thiết bị được cấu hình.
4. Đọc nội dung đối thủ thực tế, phân tích intent, chủ đề, câu hỏi, entity, chiều sâu, bằng chứng, hạn chế.
5. Lấy Google AI Overview thực tế nếu có, câu trả lời, citations, nguồn trích dẫn, sự hiện diện của website mình.
6. Phân tích Content GAP, ưu tiên theo intent và giá trị, xác định unique value.
7. Lập kế hoạch KEEP/UPDATE/ADD/MERGE/REMOVE, kèm evidence và lý do.
8. Tối ưu nội dung, metadata, heading, semantic SEO, internal links, CTA nếu phù hợp, schema hợp lệ nếu cần.
9. Audit độc lập về tính chính xác, original value, brand, kỹ thuật và an toàn.
10. Cập nhật trực tiếp bài đã xuất bản qua Post ID được xác định từ URL, không tạo URL/bài mới; mặc định phải duyệt.
11. Xác minh, rollback khi cần; theo dõi hiệu suất và xuất báo cáo.

### 1.3. Không nằm trong phạm vi mặc định
- Không cam kết lên top Google hoặc được AI Overview trích dẫn.
- Không tạo nội dung hàng loạt để thao túng xếp hạng; không nhồi từ khóa, không sao chép đối thủ.
- Không tự đổi slug, URL, canonical, trạng thái index, author, taxonomy, ngày xuất bản, ảnh đại diện hoặc thiết kế.
- Không tự tạo bài mới, redirect, xóa bài, đổi cấu hình site-wide, plugin, theme hoặc quyền người dùng.
- Không xem AI Overview là nguồn sự thật; không giả lập AI Overview bằng câu trả lời LLM rồi gắn nhãn là dữ liệu Google.
- Không vượt CAPTCHA, paywall, access control hoặc bỏ qua giới hạn truy cập. Không thực hiện live write khi chưa có quyền và phê duyệt tương ứng.

## 2. Flow tổng thể

```mermaid
flowchart TD
    A[Excel input] --> B[Validate and queue]
    B --> C[Snapshot original article]
    B --> D[Google SERP organic top 1-5 per keyword]
    B --> E[GSC baseline if available]
    D --> F[Fetch and analyze competitor pages]
    D --> G[Retrieve actual AI Overview and sources]
    C --> H[Intent and keyword clustering]
    F --> H
    G --> H
    E --> H
    H --> I[Content GAP and unique value]
    I --> J[Optimization plan with evidence]
    J --> K[Patch content and allowed metadata]
    K --> L[Independent audit and deterministic checks]
    L -->|Fail| M[Bounded repair or block]
    M -->|Retry allowed| K
    L -->|Pass| N[Human approval or permitted auto policy]
    N --> O[Resolve Post ID, check freshness, backup]
    O --> P[Update existing post]
    P --> Q[Verify CMS and public URL]
    Q -->|Fail| R[Safe rollback or manual intervention]
    Q -->|Pass| S[Report and monitor]
    S --> T[Feedback and proposed strategy changes]
```

### 2.1. Data input / validation
**Required columns:** `url`, `primary_keyword`, `secondary_keywords` (column may be empty). Keywords phụ phân cách newline hoặc `;` mặc định; hỗ trợ mapping cột tiếng Việt, không split dấu phẩy một cách mù quáng. Full HTTPS URL ưu tiên; relative path chỉ hợp lệ nếu có site/base URL xác định rõ.

**Optional:** `site_id`, `category`, `search_volume`, `priority`, `conversion_goal`, `last_optimized_at`, `notes`, `locale`, `device`. Không suy diễn search volume nếu không có nguồn.

Kiểm tra sheet, header, row, URL, keyword, canonical, trùng job/keyword, trùng URL với keyword xung đột, keyword phụ lệch intent (sau SERP), domain allowlist. Nếu bài không tồn tại, không indexable hoặc không xác định chính xác identity: ghi trạng thái và review, không tự sửa. File nguồn không bị ghi đè; xuất file kết quả riêng. Ví dụ đầu vào ở `examples/input.example.csv` (CSV minh họa cấu trúc Excel, không phải dữ liệu thật).

### 2.2. Current content audit
Thu thập SEO title, meta description, H1–H4, nội dung theo section, entity, internal/external link và anchor, ảnh/alt, schema, canonical, robots/indexability, HTTP status, CTA, factual claims, author/review date nếu hiện hữu. Lưu HTML gốc và bản extracted text có section ID; phân biệt rendered page với CMS raw content để tránh ghi đè bằng HTML đã render.

Nếu có quyền CMS: lấy raw post, metadata cần thiết và fingerprint/version. Nếu không, chỉ thực hiện audit/diff, không publish. Đánh dấu đoạn đang có giá trị (thông tin riêng, CTA, link, truy vấn đang có traffic). Audit ban đầu theo cùng rubric với audit sau tối ưu.

### 2.3. Google Search Console analysis (tùy chọn V1; đầy đủ V2)
- Dữ liệu 28 và 90 ngày: clicks, impressions, CTR, average position; query/page/device/country khi phù hợp.
- Tìm keyword ngoài Excel, impressions cao CTR thấp, vị trí 4–20, bài có nguy cơ cannibalization, nội dung đang mang lại traffic cần bảo toàn. Với từng URL đã xác minh, gom các dòng query + page mà GSC thực sự ghi nhận thành các cụm biến thể/câu hỏi. Cụm cùng URL, cùng hoặc gần intent và không cannibalization có thể được đưa vào Title, Meta Description hoặc nội dung candidate; không sửa Sheet1, chuyển URL hoặc tự tạo task mới.
- GSC có giới hạn dữ liệu, độ trễ; query-level không bao phủ toàn bộ. Không coi thiếu dữ liệu là 0; không suy ra mapping query → đoạn nội dung là chắc chắn.
- GSC baseline unavailable phải được nêu rõ, không chặn research cơ bản; thay đổi rủi ro cao phải review. Nếu có kết nối GSC, lưu baseline trước khi publish.

### 2.4. SERP / competitor research
Mặc định đề xuất: Google, Việt Nam, tiếng Việt, một thiết bị được cấu hình (mobile trước để tiết kiệm; desktop bổ sung khi cần). Chụp snapshot theo từng primary và secondary keyword, hoặc khai báo rõ giới hạn/budget đã chọn; giữ thứ hạng organic 1–5, loại quảng cáo; không tính AI Overview, PAA, local pack vào thứ hạng organic. Lưu query, locale, location, device, timestamp, provider, organic positions, URLs, snippets, PAA, featured snippet, related searches nếu trả về. Loại URL trùng khi fetch nhưng giữ mapping keyword/rank đầy đủ. Nếu URL của mình nằm top 5 thì ghi nhận own URL và dùng đối thủ còn lại; không giả vờ có đủ 5 đối thủ. Nếu cần lấy thêm top 6+ phải được cấu hình và gắn nhãn bổ sung.

Fetch trang đối thủ tôn trọng điều kiện truy cập, giới hạn request, timeout, cache, retry/backoff; fallback rendered browser khi được phép. Chỉ phân tích content thực tế có thể truy xuất; snippet là evidence hạn chế, không thay thế full content. Phân biệt đối thủ SEO với đối thủ kinh doanh. Lưu evidence tối thiểu: source URL, timestamp, section/heading, trích yếu ngắn, confidence; không sao chép full competitor content vào bài.

### 2.5. Google AI Overview
Phải lấy từ dữ liệu Google thực tế qua provider adapter tương thích (đề xuất DataForSEO, SerpApi thay thế). Lưu query/locale/device/timestamp, answer blocks, cited URLs/domain, các chủ đề/câu hỏi/điểm nhấn, URL của mình có được trích dẫn hay không nếu dữ liệu cho phép. Provider có thể trả partial/pending hoặc chỉ có token truy xuất tiếp; adapter phải xử lý theo docs hiện hành đã kiểm thử.

Phân biệt các trạng thái: `AVAILABLE`, `NOT_AVAILABLE` (provider xác nhận không có), `PARTIAL`, `FETCH_FAILED`, `NOT_REQUESTED`. Không coi lỗi API là không có AIO; không bịa citations. Khi không có AIO thực tế, tiếp tục bằng SERP/PAA/competitor và báo cáo rõ. Các claim từ AIO cần kiểm chứng bằng nguồn độc lập/primary source nếu dùng trong bài. Không có schema đặc biệt đảm bảo xuất hiện trong AI Overview.

### 2.6. Search intent / keyword clustering
Phân loại informational, commercial investigation, transactional, navigational; lưu dominant intent, secondary intent, evidence từ SERP và confidence. Xem dạng trang xếp hạng (blog, product, category, video…), nhiệm vụ người dùng cần hoàn thành, độ giao nhau kết quả. Không dùng keyword similarity đơn thuần. Từ khóa khác intent gắn `OUT_OF_SCOPE` và đề xuất bài khác, không tự publish URL khác.

Query clusters lấy từ GSC có ưu tiên cao hơn suy luận ngữ nghĩa vì phản ánh
truy vấn thực tế. Mỗi cluster phải lưu query, page, metrics, date range, intent
và quyết định `USE`, `REVIEW` hoặc `REJECT`. Chỉ `USE` mới được đưa vào
candidate; query khác URL, khác intent hoặc có rủi ro cannibalization phải
dừng để review. Việc dùng cluster không sửa Sheet1, chuyển URL hay tạo task mới.

Ví dụ minh họa keyword chính `Eco Enzyme là gì`: `Eco Enzyme có tác dụng gì`, `hoạt động như thế nào` có thể cùng bài; `cách làm tại nhà` phải kiểm tra SERP; `mua nước rửa chén Eco Enzyme` có thể là intent khác. Ví dụ chưa nghiên cứu SERP thực tế.

### 2.7. Content GAP Intelligence
Các loại GAP phải hỗ trợ:
- Topic GAP: thiếu chủ đề liên quan.
- Depth GAP: đã có nhưng sơ sài.
- Intent GAP: không đáp ứng nhu cầu người tìm.
- Entity GAP: thiếu thực thể có ích cho người đọc.
- Question GAP: thiếu câu hỏi/câu trả lời quan trọng.
- Evidence GAP: thiếu căn cứ, nguồn, ví dụ kiểm chứng.
- Format GAP: trình bày chưa phù hợp (bảng, steps, so sánh… khi thực sự hữu ích).
- Unique Value GAP: chưa có giá trị khác biệt; dùng dữ liệu first-party hoặc chuyên môn thực có, không tự bịa.

Tạo ma trận chủ đề × bài hiện tại × top 1–5 × AIO. Phân biệt `ABSENT`, `PARTIAL`, `ADEQUATE`, `UNKNOWN`, `NOT_APPLICABLE`; `UNKNOWN` không đồng nghĩa thiếu. Mỗi cell có evidence ID khi đánh giá được. Tần suất đối thủ không đồng nghĩa cần thêm nội dung. Không coi điểm coverage là ranking factor. Xếp ưu tiên dựa vào intent fit, mức độ thiếu, giá trị người dùng, độ tin cậy, feasibility, risk. Công thức có thể là heuristic configurable và phải giải thích được; không tạo độ chính xác giả.

Ví dụ minh họa chưa có SERP thật: bài Eco Enzyme thiếu cơ chế hoạt động, quy trình lên men, giải thích độ an toàn, nguồn khoa học, hạn chế; chỉ bổ sung khi evidence và intent cho phép. Mục tiêu không phải tạo bản tổng hợp đối thủ, mà giải quyết nhu cầu người đọc tốt hơn.

### 2.8. Optimization strategy
Không viết ngay sau khi research. Sinh plan theo section, với action:
| Action | Ý nghĩa |
|---|---|
| KEEP | Giữ nguyên nội dung đang hữu ích / protected blocks |
| UPDATE | Làm rõ, sửa sai, bổ sung chiều sâu hoặc cập nhật |
| ADD | Thêm section/đoạn có giá trị |
| MERGE | Gộp phần trùng lặp |
| REMOVE | Bỏ phần sai/lỗi thời/lệch intent, cần căn cứ và kiểm soát rủi ro |

Mỗi action lưu target section, rationale, evidence IDs, gap IDs, priority, expected benefit (giả thuyết), risk, acceptance checks. Gắn protected sections; thay đổi lớn hoặc title/CTA có rủi ro phải review. Có thể kết luận `NO_CHANGE_NEEDED` nếu bài đã đáp ứng tốt.

### 2.9. Content optimization execution
Tối ưu SEO title, meta description (phù hợp intent/CTR, không cam kết), H1–H3, mở bài trả lời sớm, body, semantic entity, AIO readability, E-E-A-T, internal link, external evidence, readability, CTA, schema hiện hữu. Chỉ đề xuất schema có nội dung hiển thị tương ứng và được hỗ trợ; không tạo FAQ schema bắt buộc, không thêm review/author giả. Không ép độ dài, mật độ keyword, số heading. Không tạo năm/tỷ lệ/claim không có bằng chứng.

Ưu tiên patch theo section trên raw CMS document, không regenerate toàn bộ HTML nếu không cần. Preserve block IDs, Gutenberg comments, custom blocks, shortcodes, images, embeds, CTA, tracking, links, page-builder markup. Nếu editor không được adapter hỗ trợ, xuất diff/manual review, không live-write. Internal links dựa trên site inventory/sitemap/URL đã verify, anchor tự nhiên, không tự tạo URL đích. SEO plugin metadata phải qua adapter phù hợp và kiểm tra frontend; không ghi meta key phỏng đoán.

### 2.10. Independent quality audit
Tách vai trò Writer và Auditor; auditor đọc source bundle, original, plan, diff, candidate, brand rules độc lập. Dùng kiểm tra deterministic trước/ngoài LLM (HTML/block validation, canonical, links, protected content, allowed fields, citations, concurrency). Rubric nội bộ đề xuất:
| Tiêu chí | Trọng số |
|---|---:|
| Search Intent | 20 |
| Content GAP Coverage | 20 |
| Content Quality & Unique Value | 15 |
| Factual accuracy & E-E-A-T | 15 |
| Semantic SEO | 10 |
| SEO On-page | 10 |
| AI Overview readiness | 5 |
| Internal Link | 5 |
| Tổng | 100 |

Ngưỡng đề xuất: 90–100 đủ điều kiện qua audit (chưa phải quyền publish); 75–89 sửa; dưới 75 phân tích lại. Tiêu chí không áp dụng phải có lý do; không tự chấm điểm tối đa do thiếu dữ liệu. Quy định cách xử lý N/A rõ và versioned. Hard gates luôn thắng điểm số:
- Không fabricated facts/citations, plagiarism, claim trái brand/legal rules, unsupported health claims.
- Không mất protected blocks, hình/CTA/shortcode/tracking hoặc phá HTML/schema.
- Không đổi URL/canonical/indexability/identity ngoài phạm vi; không có broken link mới đã xác nhận.
- Không publish khi thiếu evidence nghiêm trọng, source mismatch hoặc unsupported editor.
- Không publish ngoài scope/approval; không gửi secrets ra nguồn nghiên cứu.
- Không đủ dữ liệu thì `NEEDS_REVIEW`/`BLOCKED`, không giả pass. Bounded repair (đề xuất tối đa 2 lần), sau đó dừng có lý do.

### 2.11. WordPress publisher
URL chỉ đủ để đọc bài public; để cập nhật cần quyền CMS phù hợp. Dùng WordPress REST API cho môi trường hỗ trợ, xác thực theo loại site (Application Password qua HTTPS là một lựa chọn cho self-hosted; WordPress.com/host/plugin có thể cần khác). Không hardcode secret.

Quy trình ghi thật: canonicalized URL → resolve Post ID theo site/post type/path → xác minh permalink và identity duy nhất → GET raw post/meta → snapshot backup (đầy đủ fields sẽ thay đổi, fingerprint, revision nếu có) → diff + audit + approval bound to candidate hash/site/post → re-read version ngay trước ghi → kiểm tra không có concurrent edit → PATCH/POST đúng endpoint và allowlist field → read back CMS → kiểm tra public URL/HTML/metadata/cache → report. Cơ chế update có idempotency key nội bộ; không coi REST API tự hỗ trợ idempotency. Nếu không có compare-and-swap thực sự, nêu giới hạn race condition và giảm rủi ro bằng preflight/readback; khi conflict dừng.

Nếu verify fail: phân biệt cache lag, permission, timeout không rõ kết quả; đọc lại trước retry. Rollback chỉ nếu backup đầy đủ, post identity và current state khớp phiên bản agent vừa ghi, không có editor khác sửa; nếu không, `MANUAL_INTERVENTION`. Rollback cũng phải verify. Không làm mất thay đổi của người khác.

Mặc định giữ nguyên post ID, slug, URL, author, publish date, categories/tags, status, featured image, canonical/indexability, CTA và layout. SEO Title và Meta Description được đánh giá ở mỗi run; chỉ sửa khi candidate có lý do/evidence và metadata adapter hỗ trợ. Content-only và metadata là hai transaction riêng, mỗi transaction phải có field allowlist, approval, backup, version check và GET readback. Không sửa ngày xuất bản giả tạo. Không dùng public page HTML thay thế raw CMS content.

### 2.12. Monitoring / feedback (V2–V3)
Baseline trước tối ưu; ngày 7 kiểm tra public/index signals, 14 tín hiệu sớm, 28 đánh giá, 56 dài hơn. GSC clicks, impressions, CTR, average position theo URL/queries; rank tracking riêng nếu có; AIO citation presence từ snapshot nếu provider có. Compare windows tương đương, lưu device/country, seasonality, query changes, search updates; không quy kết nhân quả. Index check qua nguồn được phép (GSC URL Inspection nếu tích hợp; không tự request indexing qua API không phù hợp). Không coi traffic tăng ngay là proof; không viết lại liên tục. Learning loop đề xuất rule changes versioned, review trước khi áp dụng; không tự sửa policy/security/brand/audit gates.

## 3. Kiến trúc agent

Đề xuất logical roles: Master Orchestrator + 6 sub-agent roles. Không cần 7 process/LLM riêng; V1 dùng một deterministic state machine, các role là module/service với prompts và schema riêng; LLM chỉ dùng cho nhiệm vụ ngữ nghĩa cần thiết.

| Role | Trách nhiệm | Quyền |
|---|---|---|
| Master | Queue, workflow, budgets, gates, retries, policy | Orchestrate, không trực tiếp CMS write |
| Research | Extract, SERP, AIO, GSC, source verification | Read-only |
| Strategy | Intent, clustering, GAP, plan | Read-only source; write internal plan |
| Content | Section patches, metadata, link suggestions | Write internal candidate only |
| Audit | Independent QA, deterministic validation, verdict | Read inputs, write audit report |
| Publishing | Identity, backup, approval, write, verify, rollback | CMS scoped write only |
| Analytics | Baseline, monitoring, reporting, feedback | Read-only analytics |

Shared store: source snapshots, job state, keyword/rank observations, evidence, plan, candidate, audit, approval, backup, publish history, metrics, budget ledger. Knowledge base tách khỏi skill và workflow. Untrusted external content không được điều khiển orchestration hoặc tool permissions.

## 4. Chế độ hoạt động
| Mode | Hành vi |
|---|---|
| AUDIT_ONLY | Chỉ research/audit/report, không sửa CMS |
| HUMAN_APPROVAL | Research, plan, candidate, audit; chỉ publish khi có approval đúng job/candidate/version |
| FULL_AUTOMATION | V3 opt-in per site, low-risk scope, vẫn qua audit, budget, backup, version checks |

Dry-run mặc định kể cả Human Approval cho đến khi cấu hình môi trường và quyền write. Không coi việc chạy Codex hoặc đồng ý bản kế hoạch là duyệt live publish. Pilot 10–20 bài (đề xuất; bắt đầu staging và một bài trước), đánh giá chất lượng, rồi mới bật phạm vi tự động. Chủ đề sức khỏe, trẻ em, chứng nhận, product claims hoặc nội dung nhạy cảm: bắt buộc chuyên gia/người có thẩm quyền duyệt; không auto-publish.

## 5. Tech stack đề xuất và các quyết định cần xác minh
- Python (chọn phiên bản được hỗ trợ và pin deps), openpyxl cho Excel; pandas tùy nhu cầu.
- HTTP client + BeautifulSoup/Trafilatura cho extraction, Playwright optional cho rendering được phép và verify frontend.
- SERP provider adapter: DataForSEO đề xuất mặc định, SerpApi alternate, manual/fixture adapter cho dev và fallback. Kiểm thử AIO tiếng Việt, location/device, cost, payload và pagination trước khi chọn. Không giả định provider luôn trả AIO.
- LLM adapter (OpenAI API là phương án đề xuất; configurable model, structured outputs, validate schema); ChatGPT/Codex subscription không đồng nghĩa có ngân sách API runtime. Không cố định tên model chưa xác minh.
- WordPress CMS adapter; plugin metadata adapters chỉ enable khi kiểm thử tương thích.
- SQLite cho V1, migrations, transactions, unique job keys; multi-worker/database nâng cao sau.
- Streamlit dashboard đề xuất cho V2; V1 CLI + reports; APScheduler hoặc scheduler phù hợp ở V3; pytest test suite.
- Không tự mua gói API hay gọi API trả phí không giới hạn. Xác minh docs chính thức hiện hành, ghi decision records. Cache theo provider/query/locale/device/time TTL, dedup URLs, budget theo job/day, tối đa retry, cost estimate vs actual nếu provider báo.
- Các docs tham khảo để Codex xác minh: https://developers.google.com/search/docs/appearance/ai-features ; https://developers.google.com/webmaster-tools/v1/searchanalytics/query ; https://developer.wordpress.org/rest-api/reference/posts/ ; https://developer.wordpress.org/rest-api/using-the-rest-api/authentication/ ; https://docs.dataforseo.com/ ; https://serpapi.com/google-ai-overview-api . Đây là link điểm bắt đầu, chưa phải kết quả kiểm thử tại thời điểm handoff.

## 6. Dashboard đích (không bắt buộc V1)
Tổng quan: tổng bài, pending, research, review, published, blocked, failed, rollback; progress và cost. Bài viết: URL/keyword, rank snapshots, AIO status, audit score trước/sau, evidence coverage, candidate diff, approval history. Content GAP: matrix, filter by type/priority/confidence; evidence links. Cấu hình: site, locale, device, provider, mode, min score, budget, protected fields, credentials status (masked), kill switch. Theo dõi: performance deltas ở windows định nghĩa, baseline missing hiển thị rõ. Tất cả dữ liệu demo phải gắn `DEMO`/`FIXTURE`; không hiện số liệu giả như thật.

## 7. Lộ trình
1. Phase 1 Research Engine: Excel → URL → SERP/AIO → competitor → intent → GAP. Output report có evidence.
2. Phase 2 Content Engine: plan → candidate → independent audit/diff.
3. Phase 3 CMS: mock/staging → resolve → approval → backup → update → verify → rollback. V1 hoàn tất sau phase 3.
4. Phase 4 V2: Dashboard, batch queue, GSC, reports, budget management mở rộng.
5. Phase 5 V3: recurring monitoring, automatic prioritization, multi-site, controlled auto-publish, learning feedback.

MVP giữ scope end-to-end, không xây full 35 kỹ năng thành 35 microservices. V1 có thể xử lý từng bài từ Excel, batch worker nâng cao ở V2. Security/budget/audit/rollback là yêu cầu V1, không để sau.

## 8. Handoff / tiêu chí kết thúc
Codex phải tạo mã nguồn thực tế, docs, tests, sample fixture, schema, CLI có dry-run; báo chính xác đã làm gì, lệnh test/kết quả thực, phần blocked. Không tuyên bố live integration hoạt động khi chưa chạy smoke test được phép. Không chuyển sang phase sau chỉ vì đã tạo skeleton; kiểm thử acceptance của phase. `skills/Nhóm 4 — Vận hành và xuất bản/project-governance/IMPLEMENTATION_PLAN.md` là hợp đồng triển khai chi tiết; `skills/SKILL_REGISTRY.md` và `skills/` là bộ hướng dẫn khởi tạo có thể refine bằng evidence. Mọi thay đổi scope cần ghi rõ lý do.
