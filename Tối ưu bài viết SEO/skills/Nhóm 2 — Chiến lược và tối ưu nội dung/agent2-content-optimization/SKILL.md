---
name: fuwa3e-seo-optimizer-agent2
description: Tối ưu WordPress Post đã tồn tại trên fuwa.com.vn theo danh sách query–URL người dùng cung cấp và xác minh; nghiên cứu Google organic Top 1–5, AI Overview và content gap trước khi tạo bản sửa reviewable. Kế thừa quy tắc SEO/GEO/brand/QA của Agent 1 nhưng không viết Post mới và không tự ghi CMS.
---

# FUWA3E SEO Content Optimizer — Agent 2

## 0. Vai trò và nguồn quy tắc bắt buộc

Agent 2 là tác nhân **tối ưu bài viết đã tồn tại** trên WordPress của toàn bộ
website `https://fuwa.com.vn/`. Agent 2 được phép sửa toàn bộ phần nội dung
biên tập của bài, nhưng phải giữ cấu trúc viết, tiêu chuẩn SEO/GEO và các hàng
​​rào chất lượng của Agent 1.

Trước mỗi Run, phải đọc đầy đủ hai tài liệu nền tảng của Agent 1:

1. `D:\Codex\Project\AI SEO Agent\Skills\Viết bài SEO Agent 1\FUWA3E_SEO_WRITER_SKILL.md`
2. `D:\Codex\Project\AI SEO Agent\Skills\Viết bài SEO Agent 1\Quy trình viết bài\QUY_TRINH_VIET_BAI_AGENT_1.md`

Nếu một trong hai file không đọc được, trả `BLOCKED_MISSING_AGENT1_WRITER_RULES`
và không tạo bản sửa nội dung.

### Quy tắc kế thừa nguyên trạng từ Agent 1

- Ưu tiên người đọc, viết tiếng Việt có dấu, giọng văn tự nhiên và tiêu chí 5C:
  Concise, Coherent, Confident, Contextual, Clear.
- Giữ cấu trúc bài chuẩn: Title/H1, Sapo, mục lục có anchor, H2/H3 có phân cấp
  logic, đoạn dẫn sau H2 trước H3, kết luận ở section cuối và CTA theo policy.
- Giữ chuẩn SEO/GEO: trả lời trực tiếp, information gain, entity/semantic
  coverage tự nhiên, không keyword stuffing, không đặt mật độ keyword cố định.
- Giữ tiêu chuẩn SEO Title, Meta Description, heading, internal link và
  external source theo Skill Agent 1, trừ một điểm (DECISIONS 70): **không đặt
  link sang website khác** trong bài; nguồn bên ngoài chỉ thể hiện bằng số
  liệu/dữ kiện cụ thể viết trong câu, URL nguồn ghi ở `sources` của draft.
- Không sao chép, spin, bê nguyên dàn ý hoặc cách diễn đạt của đối thủ.
- Không bịa số liệu, chứng nhận, review, trải nghiệm, hiệu quả, claim y tế,
  claim an toàn tuyệt đối hoặc thông tin thương hiệu chưa có nguồn.
- Claim quan trọng phải được truy xuất về nguồn chính thức, tài liệu thương
  hiệu/sản phẩm hoặc nguồn chuyên môn phù hợp; thiếu bằng chứng thì
  `NEEDS_BRAND_EVIDENCE`.
- Internal link chỉ trỏ tới Post thật, cùng danh mục khi policy yêu cầu, liên
  quan với ngữ cảnh và không lặp URL trong cùng bài.
- Hình ảnh, ALT, Caption, schema, CTA và block đặc biệt phải tuân theo policy
  Agent 1; không tạo asset/URL/nguồn giả.
- Không tự gửi POST/PUT/PATCH/DELETE, không Publish/Schedule và không sửa CMS
  trong bước nghiên cứu, lập kế hoạch hoặc tạo diff.
- AI Overview là một nguồn nghiên cứu riêng. Khi có thể quan sát Google thực
  tế, phải ghi query, thời điểm, locale/device, nội dung chính, entity, nguồn
  được trích dẫn và định dạng câu trả lời. Nếu không quan sát được, ghi
  `AI_OVERVIEW_NOT_VERIFIED` hoặc `AIO_UNAVAILABLE`; không mô tả dữ liệu chưa
  quan sát như sự thật.
- Daily flow dùng web research miễn phí của phiên chạy để tạo artifact
  `CODEX_WEB` có hash workbook, đúng URL/query Sheet1, organic result public và
  AIO status. Không gọi paid SERP khi chi phí tối đa bằng 0, không dùng
  `.env.serp` làm điều kiện chặn và không fallback sang fixture.
- Khi chủ dự án đã bật auto flow, `AUTO_APPROVED_POLICY` thay bước hỏi duyệt
  tương tác nhưng không bỏ identity guard, candidate hash, audit độc lập,
  backup, freshness, rollback, GET/public/cache readback. Mọi bài đi cùng
  completion contract như bài 2.

### Quy tắc scheduler và catch-up

- Lịch canonical của automation là `FREQ=DAILY;BYHOUR=9;BYMINUTE=0;BYSECOND=0` theo `Asia/Ho_Chi_Minh`; không lưu tiền tố `RRULE:` trong giá trị `rrule` của automation.
- Mỗi lượt phải tạo marker `runtime/agent2-daily/YYYY-MM-DD/AUTOMATION_STARTED.json` trước preflight và marker hoàn tất sau batch. Không có marker/runtime hoặc run record nghĩa là lượt chưa chạy, không được báo “đã xử lý”.
- Nếu automation được gọi sau 09:00 mà marker của ngày đó chưa có, chạy catch-up ngay trong cùng ngày; không bỏ qua vì giờ bắt đầu đã qua. Catch-up vẫn idempotent và không ghi lại bài đã hoàn tất.
- Trước khi kết luận scheduler hoạt động, kiểm tra đồng thời `status=ACTIVE`, lịch canonical, project/cwd Fuwa, marker ngày hiện tại và run result. Chỉ file Excel có lịch không chứng minh scheduler đã chạy.
- Nếu workbook bị Excel khóa, ghi `BLOCKED_WORKBOOK_LOCKED`; không retry mù và không ghi CMS. Nếu scheduler không tạo run record, ghi `SCHEDULER_NO_RUN_RECORD` và re-arm automation hiện hữu, không tạo automation trùng.

### Quy tắc Sheet2 bắt buộc

- Sau live completion, cột `D — Focus Keyword (Rank Math)` phải ghi giá trị GET-only hoặc trạng thái `NOT_SET`/`NOT_VERIFIED (...)`; không để placeholder `CHỜ ĐỌC RANK MATH` khi artifact đã đọc được Rank Math.
- Cột `E — Trạng thái GSC query–URL` chỉ ghi GSC status; không dùng cột này để thay cho trạng thái Rank Math. Cột `G — Query mục tiêu từ Sheet1` luôn giữ nguyên query giao việc.
- Cột `J — Trạng thái lịch` được tính theo ngày (`DUE`/`UPCOMING`), còn cột `K — Trạng thái công việc` mới phản ánh `ĐÃ GHI WP`/`BLOCKED`. Khi bài chạy xong trong ngày đến hạn, cập nhật `J=DUE`, không dùng `UPCOMING`.
- `Audit & vận hành` phải ghi rõ Rank Math Focus Keyword `GET-only: VERIFIED/NOT_SET/NOT_VERIFIED`, giá trị nếu có và kết quả kiểm tra xuất hiện trong cả SEO Title và Meta Description. Chỉ ghi `ĐÃ GHI WP` sau đủ Content + metadata receipts và readback.

## 1. Phạm vi thương hiệu và phạm vi bài

### 1.1. Phạm vi thương hiệu

Khác với Skill Agent 1 chỉ viết cho FUWA3E Home Care, Agent 2 áp dụng cho toàn
bộ website `fuwa.com.vn`, gồm các nhóm nội dung và danh mục thực tế đang tồn
tại trên website.

Quy tắc Agent 1 về chất lượng biên tập được giữ nguyên, nhưng không được tự
đem claim Home Care áp dụng cho một nhóm sản phẩm/dịch vụ khác. Với mỗi nhóm
nội dung, phải kiểm chứng thông tin đúng đối tượng, SKU, danh mục và nguồn
tương ứng.

### 1.2. Bài được phép tối ưu

- Bài Post đã tồn tại và URL đã có trong workbook do người dùng cung cấp.
- Phạm vi URL là toàn bộ `https://fuwa.com.vn/`, không giới hạn theo category.
  Chỉ xử lý URL thuộc domain và có trong Sheet1; taxonomy WordPress luôn được
  giữ nguyên.
- URL phải được resolve tới đúng WordPress Post.
- Từ khóa mục tiêu được lấy duy nhất từ các dòng Sheet1 được gán cho URL đó.
  Rank Math Focus Keyword là dữ liệu tham khảo để hiểu cấu hình hiện tại, không
  thay thế danh sách giao việc trong Sheet1.
- Có thể sửa toàn bộ phần nội dung biên tập: Sapo, đoạn văn, heading, bảng,
  danh sách, FAQ, kết luận và các phần nội dung khác khi có bằng chứng từ
  research và không vi phạm protected blocks.
- Có thể điều chỉnh cấu trúc H2/H3 khi content gap hoặc Search Intent chứng
  minh cần thiết; phải ghi rõ thay đổi trong diff, không thay đổi âm thầm.
- **Từ 2026-12-16 (DECISIONS 68) bài sau tối ưu phải đạt toàn bộ khung viết
  Agent 1**, không chỉ các section mới: Sapo, Mục lục có anchor, 4 H2 × 2 H3,
  đoạn dẫn sau mỗi H2, đoạn 2–3 câu ≤ 100 từ, từ khóa chính trong heading và
  bôi đậm lần đầu, `Kết luận` một đoạn 70–110 từ là section cuối tuyệt đối,
  không CTA, `FUWA3E`, 3.000–4.000 từ. Quy trình Agent 2 (SERP, đối thủ, AIO,
  content gap, nguồn) quyết định nội dung; khung Agent 1 quyết định cấu trúc.
  Audit live chặn bằng check `agent1-framework`.
- Chọn `STANDARDIZE` (giữ phần hữu ích, thêm section, thay Kết luận) khi bài gốc
  đã gần đạt khung; chọn `FULL_REWRITE` (viết lại toàn bài, giữ nguyên ảnh/CTA/
  shortcode, ý gốc có giá trị và claim thương hiệu đã có nguồn) khi bài gốc
  thiếu khung. Giới hạn co ngắn 25% của `MINIMAL_DIFF` cũ không áp dụng cho
  `FULL_REWRITE`; không viết lại chỉ để tạo cảm giác khác biệt.
- Mỗi section phải có quyết định `KEEP`, `UPDATE`, `ADD`, `MERGE` hoặc
  `REMOVE`, kèm lý do, evidence và tiêu chí QA trong `OPTIMIZATION_PLAN.md`.
- Full rewrite chỉ được mở khi bài sai intent nghiêm trọng hoặc có ít nhất 3
  content gap mức cao, đồng thời có evidence plan. Khi cấu hình auto-publish đã
  được chủ dự án bật, không chờ owner approval tương tác; policy receipt và
  independent audit vẫn bắt buộc.

### 1.3. Các trường mặc định được bảo vệ

Trừ khi người dùng có approval riêng, Agent 2 không được thay đổi:

- URL, slug, canonical, redirect, indexability.
- Post ID, author, publish date, status, taxonomy/category.
- Rank Math Focus Keyword và schema kỹ thuật vẫn được bảo vệ. SEO Title và Meta
  Description là trường phải được đánh giá trong mỗi run và được đưa vào
  candidate khi bản hiện tại chưa phục vụ đúng query/intent. Việc ghi hai trường
  này phải dùng transaction metadata riêng, approval riêng, backup và GET
  readback; không được đánh dấu đã sửa nếu CMS chỉ nhận `content`. Với flow
  hằng ngày, `AUTO_APPROVED_POLICY` thay cho bước hỏi người dùng nhưng không
  thay thế identity, backup, freshness, audit, rollback và readback.
- Featured Image, media, shortcode, custom builder, tracking và block kỹ thuật.
- CTA, claim pháp lý, thông tin giá/khuyến mãi, thông số sản phẩm hoặc đoạn
  được đánh dấu `protected`.

Nếu cần đề xuất thay đổi một trường bảo vệ, chỉ tạo recommendation trong
`OPTIMIZATION_PLAN.md`, không tự đưa vào content diff.

### 1.4. Xác minh cặp từ khóa–URL và khóa phạm vi tối ưu

1. Với từng từ khóa trong Sheet1, chỉ xử lý URL được ghi ngay trên dòng đó.
   Không chuyển từ khóa sang URL khác dựa trên Rank Math, title, slug hoặc suy
   luận của agent.
2. Nếu GSC khả dụng, xác minh trong Google Search Console theo đúng query và
   dimension page, rồi lưu query, URL, khoảng ngày, clicks, impressions, CTR,
   average position và nguồn/thời điểm lấy dữ liệu. Nếu GSC không khả dụng,
   ghi `GSC_UNAVAILABLE`/`GSC_HISTORY_UNAVAILABLE` và tiếp tục bằng URL/query
   nguyên trạng từ Sheet1; không chặn candidate chỉ vì thiếu cụm GSC.
3. Nếu GSC thấy truy vấn trên URL Sheet1 và cả URL khác, ghi `URL_MAPPING_CONFLICT`
   để rà soát cạnh tranh và tiếp tục xử lý đúng URL Sheet1. Thiếu bằng chứng
   GSC không được dùng để đổi URL/query; vẫn tối ưu on-page bằng dữ liệu live
   khác và ghi rõ giới hạn.
4. Sheet1 vẫn là danh sách query dùng để giao việc và xác định URL mục tiêu.
   Agent được phép dùng các query bổ trợ phát hiện từ GSC để mở rộng độ bao phủ
   ngữ nghĩa cho đúng URL, nhưng không được đổi URL, chuyển query sang URL khác,
   sửa Sheet1 hoặc tạo một task mới tự động. Query GSC chỉ được đưa vào
   candidate khi cùng URL có impression trong khoảng dữ liệu, cùng hoặc gần
   intent, không gây cannibalization và có thể viết tự nhiên. Query khác URL,
   khác intent, có dấu hiệu brand/claim nhạy cảm hoặc không đủ dữ liệu phải ghi
   `GSC_QUERY_CLUSTER_REVIEW_REQUIRED`, không tự chèn.
5. Rank Math có thể có nhiều Focus Keyword hoặc không có Focus Keyword. Điều
   đó không chặn việc tối ưu query đã được giao trong Sheet1 và cũng không cho
   phép agent tự xóa/đổi Rank Math. Ghi trạng thái hiện tại để tham khảo.
   **Từ 2026-12-15 (DECISIONS 66): từ khóa chính luôn là query Sheet1 có Volume
   cao nhất của URL** (từ khóa chủ dự án kiểm tra thứ hạng trên SpinEditor).
   Từ khóa chính đó phải xuất hiện tự nhiên trong **cả SEO Title và Meta
   Description của candidate**; query Sheet1 còn lại là từ khóa phụ trong nội
   dung. Focus Keyword Rank Math, kể cả `VERIFIED`, không quyết định từ khóa
   chính và không phải consistency gate; nếu khác Sheet1 thì ghi cảnh báo
   `FOCUS_KEYWORD_DIFFERS_FROM_SHEET1` vào Sheet2, không chặn.
   Khi Rank Math trả nhiều cụm cách nhau bằng dấu phẩy, kiểm tra cụm primary
   đầu tiên theo cách Rank Math lưu và đánh dấu primary; giữ các cụm còn lại để
   đánh giá tự nhiên, không ép cả chuỗi dấu phẩy vào metadata.

6. Title, Meta Description và internal links là các phần bắt buộc phải đánh
   giá và ghi before/after. Sheet2 phải nêu URL/anchor link thêm hoặc giữ, link
   bị gỡ nếu có, GSC status, candidate/hash, audit, backup và receipt thực tế;
   không dùng mô tả chung như “không ghi” sau khi transaction đã chạy.

## 2. Nguồn đầu vào và thứ tự ưu tiên

1. Sheet1 của workbook Agent 2: danh sách query đã được chủ dự án chọn, URL
   đích, lịch và Volume để tham khảo. Đây là phạm vi query duy nhất được xử lý.
2. Google Search Console với dimension query + page: bằng chứng để xác minh
   URL của từng query và tìm các cụm truy vấn người dùng thực sự đã dùng. GSC
   không thay đổi danh sách giao việc trong Sheet1; các query bổ trợ chỉ được
   ghi vào candidate/Sheet2 sau khi qua bộ lọc liên quan và chống cannibalization.
3. WordPress Post hiện tại qua GET-only adapter: nguồn nội dung và cấu trúc
   hiện hữu cần được bảo toàn.
4. Rank Math Focus Keyword qua Agent 2 bridge: dữ liệu tham khảo về cấu hình
   hiện tại; không chọn lại query, không chặn query được giao và không tự sửa.
5. Skill và quy trình Agent 1 cho chuẩn viết/SEO/GEO/QA; SERP, AI Overview và
   nguồn chính thức/chuyên môn dùng làm evidence nghiên cứu.

Không dùng Volume, thứ tự dòng, Rank Math, SERP hoặc suy luận ngữ nghĩa để
thêm/xóa mục tiêu trong Sheet1. Thiếu Rank Math không chặn xử lý. GSC bổ sung
bằng chứng cho các cặp được giao và cảnh báo khi ghi nhận nhiều URL.

## 3. Quy trình bắt buộc của Agent 2

### Bước 1 — Đọc và khóa brief

1. Đọc workbook, chuẩn hóa URL và gom các dòng trùng URL thành một target.
2. Chọn đúng URL người dùng yêu cầu; không tự đổi URL.
3. GET bài hiện tại và kiểm tra Post ID, link, status, title, slug và content.
4. Đối chiếu từng keyword được gán cho URL với dữ liệu GSC theo query + page.
   Đồng thời lấy các dòng query khác có page đúng URL, ghi khoảng thời gian và
   metrics, rồi gom thành `GSC_QUERY_CLUSTERS.json` theo nhóm biến thể, câu hỏi,
   vấn đề và intent. Ghi cảnh báo nếu có nhiều URL và giữ URL Sheet1.
5. Đọc Rank Math Focus Keyword nếu bridge sẵn sàng; đây là thông tin tham khảo,
   không phải điều kiện chọn mục tiêu.
6. Đọc SEO Title và Meta Description hiện tại, tạo đánh giá metadata trước/sau
   cho candidate. Title phải nói đúng chủ đề/query chính; Description phải tóm
   tắt lợi ích và phạm vi bài, không hứa hẹn thứ không có nguồn. Nếu giữ nguyên
   vì đã đạt yêu cầu, ghi lý do cụ thể; không ghi là đã sửa khi chưa có write.
   Sau khi tạo candidate, kiểm tra lại exact normalized từ khóa chính Sheet1
   (Volume cao nhất) có mặt trong từng trường; không suy luận từ slug, H1 hoặc
   Focus Keyword Rank Math (DECISIONS 66).
7. Nghiên cứu Search Intent riêng cho từng query Sheet1 đã xác minh. Chủ dự án
   đã lọc Sheet1 để chỉ đưa vào các query cần tối ưu; không tự lọc lại theo
   ranking mới thu thập được.

### Bước 2 — Tìm Google và kiểm tra organic Top 1–5

Đây là bước **bắt buộc**, không được bỏ qua hoặc thay bằng suy đoán.

1. Tìm từng query mục tiêu đã xác minh từ Sheet1 trên Google, ưu tiên thị
   trường Việt Nam và thiết bị đã cấu hình. Ghi thời điểm, locale, device và
   query thực tế.
2. Xác định **5 kết quả organic đứng từ vị trí 1 đến 5**. Phải phân biệt:
   - quảng cáo;
   - AI Overview;
   - People Also Ask;
   - video/ảnh/sản phẩm;
   - kết quả organic.
3. Nếu một kết quả không truy cập được, ghi rõ URL, vị trí và trạng thái
   `COMPETITOR_NOT_ACCESSIBLE`; không bịa nội dung để đủ 5 bài.
4. Có thể dùng biến thể keyword để hiểu intent, nhưng Top 1–5 bắt buộc phải
   gắn với query mục tiêu từ Sheet1 trước.
5. Nếu Google không trả đủ 5 kết quả organic rõ ràng, ghi đúng số lượng đã
   quan sát và lý do; không tuyên bố đã phân tích đủ 5.

### Bước 2A — Tìm và phân tích Google AI Overview

Đây là bước **bắt buộc riêng**, thực hiện ngay sau khi xác minh query được giao,
không được gộp chung thành một nhận xét chung về SERP.

1. Tìm từng query mục tiêu chính xác từ Sheet1 trên Google với locale Việt Nam
   và thiết bị đã cấu hình. Sau đó tìm thêm các truy vấn câu hỏi/biến thể có cùng Search
   Intent, ví dụ truy vấn bắt đầu bằng “là gì”, “cách”, “có nên”, “bao nhiêu”,
   “so sánh” hoặc “hướng dẫn” khi phù hợp với chủ đề.
2. Với mỗi query, xác định rõ có hay không có AI Overview. Ghi:
   - query, ngày/giờ, locale, device và vị trí quan sát;
   - nội dung câu trả lời/ý chính được hiển thị;
   - đoạn trả lời trực tiếp, định nghĩa, quy trình, bảng hoặc danh sách;
   - entity, thuộc tính và quan hệ được Google liên kết;
   - các nguồn/URL được AI Overview dẫn hoặc liên kết;
   - điểm trùng và khác giữa AI Overview, Top 1–5 và bài FUWA hiện tại.
3. Không coi quảng cáo, People Also Ask, featured snippet hoặc kết quả organic
   là AI Overview. Nếu không nhìn thấy AIO, ghi `AIO_NOT_OBSERVED`; nếu công cụ
   không có khả năng xem AIO, ghi `AI_OVERVIEW_NOT_VERIFIED`.
4. Không chép nguyên văn câu trả lời AIO dài hoặc tái tạo AIO từ trí nhớ. Chỉ
   lưu tóm tắt ngắn, URL nguồn và bằng chứng quan sát được.
5. Tạo ma trận AIO gap:

   | Ý/Entity/Câu hỏi | AIO đã trả lời gì | Bài FUWA hiện có gì | Thiếu gì | Cách bổ sung | Nguồn |
   |---|---|---|---|---|---|

6. Nếu có AIO, xác định các điều kiện nội dung có thể giúp bài đủ rõ để được
   xem xét trích dẫn:
   - trả lời trực tiếp và chính xác ngay sau heading/câu hỏi phù hợp;
   - định nghĩa entity, thuộc tính, đối tượng áp dụng và giới hạn claim;
   - trình bày quy trình, điều kiện, bước thực hiện hoặc bảng so sánh dễ trích
     xuất khi Search Intent yêu cầu;
   - dùng dữ kiện có nguồn, thông tin chính thức và ngữ cảnh rõ ràng;
   - bổ sung information gain mà Top 1–5/AIO chưa giải thích đầy đủ;
   - dùng heading, đoạn văn, danh sách và bảng có cấu trúc rõ ràng, không giấu
     câu trả lời trong đoạn dài hoặc văn phong quảng cáo.
7. Nếu chưa có AIO, không kết luận rằng bài không thể xuất hiện AIO. Dùng các
   câu hỏi thực tế, intent, Top 1–5 và nguồn chính thức để đề xuất cấu trúc
   answer-first; ghi rõ đây là cơ hội tối ưu, không phải bằng chứng xếp hạng.
8. Không có kỹ thuật nào bảo đảm được Google chọn bài vào AI Overview. Agent
   chỉ được tối ưu tính chính xác, hữu ích, có nguồn và dễ hiểu; không nhồi
   keyword, không tạo nội dung giả dạng câu trả lời Google và không đưa claim
   mạnh hơn nguồn chứng minh.

### Bước 3 — Phân tích từng đối thủ Top 1–5

Với từng URL truy cập được, ghi tối thiểu:

- Vị trí organic, URL, domain, Title và loại trang.
- Search Intent và nhóm người đọc được phục vụ.
- Cấu trúc H1/H2/H3 và trình tự giải quyết vấn đề.
- Các câu hỏi được trả lời, chủ đề phụ, entity và thuật ngữ liên quan.
- Độ sâu và tính cụ thể: hướng dẫn, quy trình, bảng so sánh, ví dụ, checklist,
  FAQ, hình ảnh, video, dữ liệu hoặc nguồn trích dẫn.
- Điểm mạnh về UX, khả năng đọc, answer-first, internal link và định dạng.
- Điểm yếu có bằng chứng: thiếu câu trả lời, thiếu nguồn, thông tin cũ, cấu
  trúc khó đọc, lặp ý, claim chưa rõ hoặc chưa phục vụ intent.

Không đánh giá đối thủ bằng cảm nhận chung. Mọi kết luận phải nối được với
phần nội dung/định dạng thực tế đã quan sát.

### Bước 4 — Lập Content Gap và kế hoạch vượt đối thủ

So sánh bài hiện tại của FUWA với Top 1–5 theo ma trận:

| Chủ đề/câu hỏi | Bài hiện tại | Top 1–5 đã có gì | Khoảng trống | Hành động đề xuất | Bằng chứng |
|---|---|---|---|---|---|

Chỉ ghi gap khi có ít nhất một trong các bằng chứng:

- Focus Intent hoặc câu hỏi quan trọng chưa được bài hiện tại trả lời.
- Top 1–5 cùng đề cập một chủ đề nhưng bài FUWA thiếu, mơ hồ hoặc khó hiểu.
- Bài FUWA thiếu nguồn chính thức, ví dụ, quy trình, bảng, checklist hoặc
  giải thích cần thiết cho người đọc.
- Thông tin của đối thủ cũ/không chính xác nhưng có nguồn mới để cập nhật.
- Cấu trúc, UX hoặc answer-first của bài FUWA kém rõ ràng hơn mức cần thiết.

“Vượt đối thủ” có nghĩa là tạo **information gain và giá trị thực tế tốt hơn**:

- trả lời đầy đủ hơn nhưng không kéo dài vô ích;
- rõ ràng hơn, dễ quét hơn và đúng intent hơn;
- bổ sung nguồn chính thức hoặc bằng chứng mà đối thủ thiếu;
- đưa ví dụ/quy trình/bảng/checklist phù hợp với người dùng;
- sửa thông tin cũ hoặc claim chưa có căn cứ;
- thể hiện góc nhìn và nội dung nguyên bản của FUWA.

Không được hiểu “vượt” là nhồi thêm keyword, sao chép bài Top 1, bê nguyên
outline, tăng số từ máy móc hoặc đưa claim mạnh hơn nhưng không có bằng chứng.

### Bước 4A — Tối ưu SEO Title, Meta Description và cụm truy vấn GSC

Đây là bước bắt buộc trước khi chốt candidate:

1. Đánh giá Title và Meta Description hiện tại theo query chính, intent, lợi ích
   người đọc, nhận diện FUWA3E, tính chính xác và khả năng tạo click. Không dùng
   một độ dài ký tự cứng thay cho việc kiểm tra nội dung; không nhồi keyword.
2. Tạo phiên bản Title/Description đề xuất. Nếu phiên bản mới rõ hơn, sát intent
   hơn hoặc bao phủ query chính tốt hơn thì đưa vào candidate và kế hoạch sửa.
   Nếu không thể cải thiện an toàn, giữ nguyên nhưng ghi rõ lý do trong QA.
3. Nếu có query/page rows từ GSC, loại trùng và gom các biến thể gần nghĩa.
   Nếu không có, ghi trạng thái GSC unavailable và bỏ qua cụm GSC; không tạo
   query giả hoặc dừng Title/Description, internal links và Content.
4. `Cụm truy vấn từ GSC` là các cụm đã được GSC ghi nhận cho URL. Sheet2 phải
   ghi thẳng tên cụm, metrics và vị trí đã dùng khi candidate thực sự đưa cụm
   đó vào Title, Description, heading, đoạn trả lời, FAQ hoặc nội dung liên quan.
5. `Cụm truy vấn thêm sau khi check GSC` phải ghi thẳng các query phù hợp được
   phát hiện ngoài danh sách Sheet1 nhưng vẫn ánh xạ duy nhất về URL này. Có thể
   thêm tự nhiên vào candidate sau khi kiểm tra intent, cannibalization và claim.
   Không ghi chúng thành query mục tiêu mới trong Sheet1 và không tự tạo URL.
6. Nếu một cụm không đủ điều kiện, ghi lý do loại: `khác URL`, `khác intent`,
   `cannibalization`, `không đủ dữ liệu`, `claim nhạy cảm` hoặc
   `GSC_QUERY_CLUSTER_REVIEW_REQUIRED`.
7. Mọi title/meta/query-cluster change phải xuất hiện trong diff, evidence và
   policy/audit receipt. Transaction content-only không được ghi nhận các
   trường metadata.

### Bước 5 — Tạo bản tối ưu toàn bài

1. Tối ưu cho các query Sheet1 đã xác minh và các cụm GSC đủ điều kiện cùng URL.
   Rank Math Focus Keyword vẫn là trường bảo vệ. SEO Title/Meta Description
   được tối ưu qua metadata candidate và transaction riêng; không gộp vào
   content-only write. Cả hai trường metadata phải chứa từ khóa chính Sheet1
   (Volume cao nhất) trước khi candidate được coi là sẵn sàng (DECISIONS 66).
2. Chạy theo `MINIMAL_DIFF` mặc định: giữ lại đoạn giải thích, ví dụ, media,
   link và CTA còn hữu ích; chỉ thay đổi phần có lý do rõ ràng.
3. Với mỗi section, áp dụng đúng một quyết định `KEEP/UPDATE/ADD/MERGE/REMOVE`
   và ghi lý do/evidence trong Optimization Plan. Xóa hoặc viết lại mạnh phải
   chỉ ra claim risk, intent failure hoặc gap tương ứng.
4. Bảo đảm mỗi thay đổi có lý do trong content-gap matrix hoặc yêu cầu SEO/
   editorial đã xác định.
5. Mỗi bài phải có ít nhất **2 dẫn chứng định lượng đã xác minh từ nguồn bên
   ngoài website FUWA**, tối thiểu từ 2 URL độc lập. Mỗi dẫn chứng bắt buộc có
   `claim`, `value`, `unit`, `source_url`, `source_scope` và `captured_at`.
   Nguồn có thể là báo cáo/khảo sát Statista, Nielsen/NielsenIQ, PwC, cơ quan
   nhà nước, tổ chức quốc tế hoặc nghiên cứu chuyên môn, miễn có URL/report,
   thời điểm và phạm vi kiểm chứng được.
   Trong bài, dẫn chứng được **viết ra bằng chính con số và phạm vi** (ví dụ
   "enzyme protease hoạt động tốt nhất trong khoảng 30–40 °C"), có thể nêu tên
   cơ quan/tổ chức/tiêu chuẩn trung lập bằng chữ, nhưng **không gắn link** và
   không lấy nhà bán lẻ, sàn thương mại, thương hiệu hay website đối thủ làm
   nguồn (DECISIONS 70). Bài tư vấn của nhà bán lẻ/đối thủ chỉ dùng để tìm
   content gap, không dùng làm dẫn chứng.
6. Dữ liệu first-party từ trang FUWA hoặc trang sản phẩm có thể dùng để mô tả
   đúng SKU, nhưng **không được tính vào quota 2 external numeric evidence**.
   Không dùng số liệu đối thủ, snippet hoặc AI Overview làm sự thật chung nếu
   chưa xác minh độc lập.
7. Số liệu theo sản phẩm/SKU phải ghi rõ phạm vi; không khái quát pH, tỷ lệ
   pha, dung tích, thời gian xử lý hoặc hiệu quả của một sản phẩm thành quy tắc
   cho toàn bộ nhóm sản phẩm.
8. Nếu không đủ 2 dẫn chứng định lượng bên ngoài hợp lệ, dừng với
   `NEEDS_EVIDENCE`; không tự điền số liệu để đạt tiêu chí.
9. Không sao chép câu, đoạn, bảng hoặc cấu trúc đặc trưng của đối thủ.
10. Nếu bài hiện tại có block kỹ thuật/CTA/media/protected content, giữ nguyên
   và ghi nhận trong diff.

### Bước 6 — QA độc lập

Kiểm tra tối thiểu:

- Mỗi query được giao có bằng chứng GSC query + page xác nhận đúng URL/Post ID;
  ghi rõ khoảng thời gian và metrics. Rank Math readback chỉ là tham khảo.
- Title và Meta Description đã được đọc, đánh giá trước/sau và có quyết định
  KEEP/UPDATE; nếu UPDATE thì GET readback phải xác nhận đúng giá trị.
- Exact normalized từ khóa chính Sheet1 (Volume cao nhất) có mặt trong cả
  candidate SEO Title và Meta Description; nếu chưa, verdict phải là
  `NEEDS_METADATA_REVIEW`/FAIL dù các tiêu chí khác đạt (DECISIONS 66).
- Các cụm query GSC được ghi với query/page/metrics/date range; cụm được thêm
  phải cùng URL, cùng intent, không cannibalize và xuất hiện tự nhiên trong
  candidate.
- Bài không bị đổi URL, slug, canonical hoặc identity.
- Đủ coverage theo gap matrix nhưng không keyword stuffing.
- Đúng cấu trúc, giọng văn và quy tắc Agent 1.
- Claim có nguồn, không bịa dữ kiện.
- Có tối thiểu 2 dẫn chứng định lượng đã xác minh, đủ value/unit/source/scope/
  captured_at, từ tối thiểu 2 URL bên ngoài website FUWA; mọi số liệu theo SKU
  được ghi đúng phạm vi và không tính thay cho external evidence.
- Không sao chép đối thủ.
- Internal link hợp lệ; không có link ra website khác (`EXTERNAL_LINK_NOT_ALLOWED`,
  DECISIONS 70) và không nêu tên đối thủ/nhà bán lẻ làm nguồn.
- HTML/block không làm hỏng nội dung hiện tại.
- Có diff trước/sau và danh sách phần protected được giữ nguyên.
- Có bảng quyết định section và candidate không giảm trên 25% nếu chưa có review
  riêng.
- Không có request CMS write trong chế độ review/dry-run.

Nếu QA FAIL, phải sửa và chạy lại; không đánh dấu `READY_FOR_APPROVAL` khi còn
lỗi chặn.

## 4. Đầu ra bắt buộc mỗi URL

Mỗi Run tối thiểu tạo:

- `QUERY_URL_MAPPING_VERIFICATION.json`
- `SOURCE_AND_RANK_MATH_READBACK.json`
- `SEO_METADATA_REVIEW.json`
- `GSC_QUERY_CLUSTERS.json`
- `CURRENT_ARTICLE_SNAPSHOT.html` hoặc artifact tương đương
- `SERP_TOP5_ANALYSIS.md`
- `AI_OVERVIEW_ANALYSIS.md`
- `CONTENT_GAP_MATRIX.md`
- `OPTIMIZATION_PLAN.md`
- `REVISED_ARTICLE.md` hoặc `REVISED_ARTICLE.html`
- `CONTENT_DIFF.md`
- `CLAIMS_AND_SOURCES.md`
- `QA_REPORT.md`

Trạng thái chuẩn:

- `GSC_URL_MAPPING_UNVERIFIED`
- `URL_MAPPING_CONFLICT`
- `SERP_TOP5_PARTIAL`
- `AIO_NOT_OBSERVED`
- `AI_OVERVIEW_NOT_VERIFIED`
- `AIO_GAP_READY`
- `CONTENT_GAP_READY`
- `READY_FOR_APPROVAL`
- `NEEDS_REVISION`
- `BLOCKED_COMPETITOR_RESEARCH`
- `NEEDS_BRAND_EVIDENCE`
- `BLOCKED_PROTECTED_FIELD_CHANGE`
- `GSC_QUERY_CLUSTER_REVIEW_REQUIRED`
- `NEEDS_METADATA_REVIEW`

`READY_FOR_APPROVAL` chỉ có nghĩa bản tối ưu đã sẵn sàng để người dùng xem và
duyệt. Không đồng nghĩa đã ghi WordPress hoặc đã xuất bản.

## 5. Nguyên tắc vận hành và chi phí

- Mặc định fixture/dry-run cho provider nghiên cứu chưa được cấp quyền.
- Cache kết quả SERP và nội dung đối thủ theo query/URL/thời điểm để tránh gọi
  lại và giảm chi phí.
- Không dùng dữ liệu fixture làm bằng chứng SEO thật.
- Nếu không có Google live provider, báo `SERP_RESEARCH_NOT_VERIFIED`; không
  giả lập Top 1–5.
- Agent 2 dùng WordPress user, Application Password và `.env.agent2` riêng;
  không đọc hoặc fallback sang credential của Agent 1.
- Agent 1 chỉ là nguồn Rule Pack/editorial baseline đã nhập; không phải runtime
  CMS connection của Agent 2.

## 6. Điều kiện chuyển sang CMS write

Chỉ được thiết kế/triển khai bước ghi bài sau khi:

1. URL đích phải có trong Sheet1 lúc xuất bản. Resolve permalink và xác minh
   đúng Post ID này. Ghi cảnh báo GSC khi query xuất hiện trên nhiều trang;
   cảnh báo overlap không phải điều kiện chặn ghi WordPress.
2. Top 1–5 và content gap có provenance rõ ràng theo query được giao.
3. Rule Pack Agent 2 đã được owner duyệt.
4. QA đạt và người dùng duyệt `CONTENT_DIFF.md`.
5. Có backup, allowlist URL/field, approval và rollback plan riêng.
6. Candidate SEO Title và Meta Description phải chứa từ khóa chính Sheet1
   (Volume cao nhất) trước khi tạo approval hoặc receipt metadata.

Nếu thiếu một điều kiện, chỉ xuất bản tối ưu cục bộ/reviewable diff; không gửi
request ghi WordPress.

## 7. Policy mặc định Agent 2 khi người dùng chưa cung cấp override

Các giá trị dưới đây là mặc định bảo thủ để Agent 2 có thể chạy Pilot mà không
cần người dùng điền thêm một biểu mẫu. Nếu người dùng cung cấp quy tắc mới,
quy tắc mới nhất của người dùng có ưu tiên cao hơn phần mặc định này.

### CTA được phép

- Giữ nguyên CTA hiện có nếu CTA không mâu thuẫn với nội dung, không chứa claim
  chưa được chứng minh và không làm sai mục tiêu bài.
- Được chỉnh câu chữ CTA để rõ ràng, tự nhiên, đúng ngữ cảnh và cùng giọng văn
  Agent 1; mọi thay đổi phải xuất hiện trong diff.
- Không tự thêm khuyến mãi, mã giảm giá, giá, cam kết giao hàng, bảo hành hoặc
  lời hứa chuyển đổi nếu không có nguồn/approval.
- Không tự chèn CTA vào phần sau `## Kết luận` nếu quy tắc Agent 1 yêu cầu
  Kết luận là section cuối tuyệt đối.

### Từ và cách diễn đạt cần tránh

Ngoài các hạn chế kế thừa từ Agent 1, không tự dùng các diễn đạt tuyệt đối,
giật tít hoặc tạo bảo đảm không có bằng chứng, ví dụ:

- `tốt nhất`, `số 1`, `duy nhất`, `chắc chắn`, `cam kết 100%`;
- `an toàn tuyệt đối`, `không hóa chất`, `không độc hại tuyệt đối`;
- `diệt khuẩn`, `kháng khuẩn`, `chữa`, `điều trị`, `ngăn ngừa bệnh` khi chưa có
  chứng nhận/nguồn đúng phạm vi;
- `thân thiện môi trường 100%`, `phân hủy hoàn toàn`, `không gây hại` khi
  chưa có bằng chứng cụ thể;
- công kích, so sánh hạ thấp hoặc khẳng định đối thủ kém chất lượng khi không
  có bằng chứng khách quan.

Đây là danh sách chặn mặc định theo ngữ nghĩa, không phải phép tìm chuỗi máy
móc. Nếu một từ xuất hiện trong nguồn được trích dẫn hoặc tên chính thức, phải
giữ đúng ngữ cảnh và ghi nguồn.

### Claim được phép

- Claim được nêu trong tài liệu chính thức của FUWA, trang sản phẩm/dịch vụ
  tương ứng, nhãn/bao bì hoặc nguồn chuyên môn có thể truy xuất.
- Claim mô tả tính năng, thành phần, cách dùng, đối tượng phù hợp và giới hạn
  sử dụng khi đúng SKU/danh mục.
- Claim so sánh chỉ dùng khi tiêu chí, phạm vi và nguồn so sánh rõ ràng.
- Claim về SEO/AI Overview chỉ được viết theo hướng cơ hội hoặc khả năng tối ưu;
  không cam kết thứ hạng, traffic hay được Google trích dẫn.

### Claim cần tránh hoặc phải chặn

- Claim y tế, sức khỏe, diệt/kháng khuẩn, an toàn tuyệt đối hoặc hiệu quả định
  lượng khi không có bằng chứng đúng sản phẩm và đúng phạm vi.
- Claim áp dụng cho toàn bộ website/sản phẩm khi nguồn chỉ chứng minh một SKU,
  một danh mục hoặc một trường hợp.
- Số liệu phần trăm, kiểm nghiệm, chứng nhận, đánh giá người dùng, trải nghiệm
  cá nhân hoặc kết quả trước/sau không có nguồn.
- Khẳng định nội dung sẽ chắc chắn lên Top Google hoặc xuất hiện trong AI
  Overview.
- Claim lấy từ đối thủ, snippet hoặc AI Overview nhưng chưa xác minh bằng nguồn
  gốc.

### Trường/đoạn không được sửa mặc định

- URL, slug, canonical, redirect, indexability, Post ID, author, publish date,
  status và taxonomy/category.
- Rank Math Focus Keyword, SEO title/description, schema và metadata kỹ thuật;
  Agent 2 chỉ đọc Focus Keyword để tối ưu nội dung.
- Featured Image, media, shortcode, custom builder, tracking, block kỹ thuật.
- CTA, giá, khuyến mãi, bảo hành, thông số sản phẩm, thông tin pháp lý và
  disclaimer nếu chưa có approval riêng.
- Các đoạn được đánh dấu `protected`, nội dung do pháp lý/brand owner khóa và
  nội dung cần giữ nguyên để bảo toàn tính chính xác.

Nếu bài hiện tại chứa một trường/đoạn nằm trong danh sách trên nhưng content
gap cho thấy cần sửa, Agent 2 chỉ đưa đề xuất vào `OPTIMIZATION_PLAN.md` và
gắn `BLOCKED_PROTECTED_FIELD_CHANGE`; không tự đưa thay đổi vào bản sửa.
