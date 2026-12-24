---
name: fuwa3e-agent2-backlink-writer-wp
description: Viết và phân phối bài hỗ trợ editorial khoảng 2.000 từ cho WordPress.com FUWA3E, kế thừa cấu trúc SEO/GEO, heading, internal link, danh mục và media QA của Agent 1, nhận keyword và danh mục từ người dùng, phân bổ quota backlink theo tháng và cập nhật sổ backlink.
version: 1.5
last_updated: 2026-12-01
---

# FUWA3E — SKILL VIẾT BÀI BACKLINK / ENTITY (AGENT 2, WORDPRESS.COM)

> **Tài liệu riêng cho Agent 2.** Đọc và chạy cùng `QUY_TRINH_VIET_BAI_BACKLINK_AGENT2_WP.md`. Agent 2 **kế thừa các quy tắc chất lượng, cấu trúc heading, SEO/GEO, đoạn văn, internal link, danh mục, ảnh và Quality Gate của Agent 1**; các khác biệt riêng của Agent 2 chỉ là góc nhìn độc lập, tối đa một link đích và Publisher WordPress.com tách riêng. Không thay đổi bất kỳ file `.md` Agent 1 nào.

## 1. Vai trò, website và dữ liệu gốc

- **Website chính/bài đích:** `https://fuwa.com.vn`. Nguồn để trích dẫn, đối chiếu URL thực tế và đọc toàn văn bài gốc.
- **Nền tảng viết bài hỗ trợ:** `https://nepsongxanh.wordpress.com`; WordPress.com Site ID đã xác minh `259284117`. OAuth đã đạt `CONNECTED_READ`; Publisher phải hỗ trợ tạo Draft, lập lịch và Publish có kiểm soát. **Không Publish mặc định:** mỗi lần Publish phải có phê duyệt rõ theo đúng Mã bài/Post ID hoặc một lịch đã được bật trước.
- **Blog đăng bài từ 12/2026:** `https://nepsongxanh.wordpress.com` (“Nếp Sống Xanh”, blog sống xanh, tiêu dùng thông minh). Bài backlink phải hợp giọng blog này. Ánh xạ danh mục nguồn → danh mục blog (ID đã GET xác minh ngày 2026-12-11, khai báo trong `monthly_campaign.py`): `Eco Enzyme` → `Sống xanh` (52185190); `Sản Phẩm Tẩy Rửa` → `Nhà cửa xanh` (793724876); `Mô Hình Kinh Tế Tuần Hoàn` → `Sống xanh` (52185190); `Chứng Nhận An Toàn` → `Tiêu dùng thông minh` (30123717). Danh mục nguồn mới chưa có trong bảng thì dừng `CATEGORY_NEEDS_REVIEW`. Blog cũ `fuwabiotech.wordpress.com` không còn dùng.
- **Ảnh:** tạo mới bằng Cloudflare Workers AI cho từng bài (xem “Quy tắc ảnh bắt buộc”), upload lên nepsongxanh trước khi tạo bài.
- **Nguồn keyword có thẩm quyền cho chiến dịch tháng 12/2026:** danh sách do người dùng cung cấp trực tiếp. Mỗi dòng phải có tối thiểu `Mã bài`, `Từ khóa chính`, `Danh mục`, `Bài viết đích` hoặc `URL bài đích`; có thể bổ sung `Từ khóa phụ`, brief và yêu cầu góc nhìn.
- **Không đọc hoặc đồng bộ keyword/danh mục từ Content Plan Agent 1** cho chiến dịch tháng 12. Tài liệu Agent 1 chỉ được đọc để kế thừa quy tắc chất lượng, cấu trúc SEO/GEO, QA, ảnh và cách viết; không được dùng làm nguồn thay thế cho dữ liệu người dùng.
- **Sổ quản lý riêng:** workbook theo thư mục tháng đang chạy (tháng 12/2026: `Quản lý backlink WP\Tháng 12-2026\Quản lý backlink WP.xlsx`), gồm sheet `WP`, `INPUT_KEYWORDS`, `HUONG_DAN`, `TONG_QUAN`, `MONTHLY_ALLOCATION`. Khóa liên kết là **`Mã bài`**, không phải STT hay vị trí hàng.
- **Nguồn URL chính xác:** phải GET bài tại `fuwa.com.vn` hoặc sử dụng mapping WordPress đã readback từ Agent 1; xác minh `Post ID`, URL canonical, tiêu đề và `status=publish`. Không suy đoán URL từ keyword, title hoặc slug; URL để trống khi chưa xác minh.
- **Tài liệu Agent 1 để kế thừa:** `FUWA3E_SEO_WRITER_SKILL.md` (quy tắc viết), `QUY_TRINH_VIET_BAI_AGENT_1.md` (quy trình), **chỉ đọc**, không sửa. Khác biệt cho Agent 2 được quy định rõ tại Skill này.

## 2. Các điều chỉnh BẮT BUỘC so với Agent 1

| Tiêu chí | Agent 1 — bài SEO chính | Agent 2 — bài WordPress.com hỗ trợ |
|---|---|---|
| Độ dài | 3.000–4.000 **từ** trong Skill Agent 1 | **Khoảng 2.000 từ**, Quality Gate chấp nhận 1.900–2.100 từ; không dùng giới hạn ký tự |
| Hướng nội dung | Trả lời đầy đủ Search Intent của trang chính | **Một góc nhìn khác**: một hiểu lầm, tình huống sử dụng, checklist, cách kiểm chứng, vấn đề thường gặp, hoặc ví dụ độc lập |
| Dàn ý | 4 H2 × 2 H3, mục lục, GEO sâu | **Kế thừa 4 H2 × 2 H3, TOC, Sapo, CTA phù hợp và Kết luận cuối bài**; chỉ điều chỉnh khi brief có lý do ghi rõ |
| Kết luận | 70–110 từ trong phụ lục Agent 1 | **Giữ 70–110 từ, là section cuối cùng; CTA phải đặt trước Kết luận** |
| Link | 2–4 internal link cùng category nếu phù hợp | **Bắt buộc rà soát và thường phải có ít nhất 1 internal link** tới bài WordPress.com liên quan, ưu tiên cùng danh mục; **tối đa 1 liên kết trỏ bài SEO đích** `fuwa.com.vn`, đặt trong câu có ý nghĩa |
| Anchor | Nhiều từ khóa/điểm liên kết theo cấu trúc SEO | Ưu tiên **chính xác `Từ khóa chính`** của Mã bài làm anchor (giữ nguyên chữ, dấu và khoảng trắng), **chỉ một lần**, nếu câu văn thật sự tự nhiên |
| Ảnh | Agent 1 yêu cầu 4 ảnh theo 4 H2 + Featured | **Bắt buộc 4 ảnh nội dung đã kiểm tra**, placement H2.1–H2.4; ảnh H2.1 đồng thời phải được gán bằng API làm **Featured Image thực tế**, không chỉ đứng đầu nội dung |
| Metadata | Rank Math on-page WordPress tự host | Tựa đề/meta/slug biên tập nếu nền tảng hỗ trợ; **không giả định WordPress.com Free có Rank Math** |
| Danh mục | Người dùng cung cấp danh mục cho từng bài | Agent 2 phải đọc đúng `Danh mục` trong danh sách người dùng cung cấp, resolve danh mục WordPress.com bằng tên/slug đã xác minh, gán cho Draft và kiểm tra lại bằng GET |
| Quyền ghi | Publisher Agent 1 quản lý | **Writer chỉ tạo bản nháp local**; WP.com Publisher riêng mới có quyền tạo/sửa Draft, Schedule hoặc Publish sau khi đạt Quality Gate và được phê duyệt |

### Quy định đếm từ và cấu trúc kế thừa Agent 1

- Chuẩn hóa Unicode NFC; lấy **văn bản người đọc nhìn thấy** trong `post_content`, chuyển khoảng trắng liên tiếp thành một khoảng trắng rồi `strip`.
- Đếm từ theo token tiếng Việt/tiếng Anh sau khi loại HTML, URL kỹ thuật và ghi chú QA; không dùng số ký tự thay cho số từ. QA ghi `visible_word_count`, `paragraph_count`, `longest_paragraph_words` và `conclusion_word_count`.
- Không tính Post Title, slug, mã HTML, URL trong `href`, tên file ảnh và ghi chú kỹ thuật. Có tính Sapo, TOC text, heading, chữ anchor, bảng/danh sách và Kết luận.
- Quality Gate bắt buộc `1.900 <= visible_word_count <= 2.100`, mục tiêu gần 2.000 từ. Bài ngắn hơn phải viết bổ sung nội dung hữu ích; không kéo dài bằng câu lặp.
- Body phải có Post Title do WordPress hiển thị như H1, Sapo, TOC có anchor nội bộ, 4 H2, mỗi H2 có 2 H3 (hoặc có biên bản lý do điều chỉnh), CTA trước Kết luận và Kết luận 70–110 từ là section cuối.
- Mỗi đoạn văn thường 2–3 câu, không vượt khoảng 100 từ; Focus Keyword phải xuất hiện tự nhiên trong ít nhất một subheading và được bôi đậm một lần ở lần xuất hiện đầu tiên trong nội dung chính.

### Quy tắc internal link và danh mục kế thừa Agent 1

- Đọc `Danh mục` của đúng `Mã bài` từ `INPUT_KEYWORDS`/danh sách người dùng cung cấp; không suy đoán danh mục từ tiêu đề bài backlink.
- Trên WordPress.com, tìm danh mục bằng tên/slug qua API GET và chỉ dùng ID đã xác minh. Không tự tạo danh mục mới, không đổi tên danh mục, không chọn danh mục gần giống khi chưa có bằng chứng.
- Bài Agent 2 phải được gán đúng danh mục người dùng đã cung cấp khi nền tảng hỗ trợ. Gán danh mục ngay khi tạo/cập nhật Draft; GET readback phải xác nhận đúng category ID/name trước khi cho phép Publish.
- `category` nguồn và `category` nền tảng phải được lưu thành hai trường đối chiếu: lấy nhãn từ dữ liệu người dùng, sau đó resolve sang đúng tên/ID WordPress.com đã GET xác minh. Không tự suy đoán, đổi tên hoặc chọn danh mục gần giống.
- Không được coi mapping nền tảng là random hoặc lấy category theo phần lớn bài đang có. Nếu source category chưa có mapping WordPress.com đã xác minh, dừng instance với `CATEGORY_NEEDS_REVIEW`; không tự gán `Tẩy Rửa Sinh Học`, không tự tạo category và không ghi bài.
- Sau khi tạo hoặc schedule, GET readback phải kiểm tra đúng một category platform expected, đồng thời audit phải ghi `source_category`, `wordpress_category_id` và `wordpress_category_name`. Bài lệch category phải được sửa bằng thao tác cập nhật bài đã xác minh trước khi tiếp tục Publish.
- Bài phải có ít nhất 1 internal link tự nhiên tới một bài WordPress.com liên quan, đã Publish, không phải chính bài đang viết; ưu tiên bài cùng danh mục. Có thể có 1–4 internal link tùy giá trị người đọc, không chèn link cho đủ số lượng.
- Internal link phải nằm trong đoạn văn hoặc khối `Xem thêm` có ngữ cảnh, URL same-site canonical, không dùng anchor ẩn, không trỏ về Draft, không dùng internal link thay cho backlink đích. QA ghi URL, Post ID, category và số lần xuất hiện.
- Quality Gate FAIL nếu thiếu internal link khi có bài liên quan đã xác minh, category chưa gán/readback, hoặc internal link trỏ sai site/bài.

### Quy tắc ảnh bắt buộc (từ 11/12/2026: ảnh tạo bằng Cloudflare Workers AI)

- **Không lấy ảnh từ thư mục `Content plant\Asset` nữa.** Mỗi bài tạo mới 4 ảnh bằng `python cf_generate_image.py --prompt "..." --out "<package>\media_prepared\image-N.jpg"` (model FLUX.1 schnell của Cloudflare Workers AI, cùng tài khoản và cách làm với agent viết bài nepsongxanh). Credential `CLOUDFLARE_ACCOUNT_ID`/`CLOUDFLARE_API_TOKEN` lấy từ `.env`; không in, không ghi token vào package hay báo cáo.
- **Prompt viết bằng tiếng Anh**, mô tả đúng nội dung H2 tương ứng (H2.1–H2.4), bối cảnh gia đình Việt Nam khi phù hợp. Script tự thêm hậu tố cấm chữ/logo/nhãn/thương hiệu/watermark. Mỗi ảnh dùng `--seed` khác nhau và ghi lại.
- **Nội dung ảnh bị cấm:** logo hoặc tên thương hiệu (kể cả FUWA3E), chai/bao bì sản phẩm có nhãn đọc được, chứng nhận/con dấu/giấy tờ, chữ viết, mặt người nhìn rõ có thể bị hiểu là người thật, hình ảnh y tế hoặc gây sợ hãi. Ảnh minh họa không được dùng làm bằng chứng cho claim.
- **Xem lại trực quan bắt buộc:** Claude mở từng ảnh (đọc file ảnh) trước khi dùng. Ảnh có chữ méo, logo, tay/vật thể dị dạng, không khớp H2 hoặc trông giả lộ liễu thì tạo lại với prompt/seed khác (tối đa 3 lần/ảnh), sau đó mới gắn `IMAGE_NEEDS_REVIEW`.
- **Kỹ thuật:** JPEG vuông 1:1, ≤ 100 KB (script tự cắt và nén). Script so ảnh mới với 60 ảnh gần nhất trong `outputs\agent-2\monthly\*\packages`; ảnh gần trùng (`near_duplicates` khác rỗng) phải tạo lại.
- Ghi `IMAGE_MANIFEST.md` với `H2.1`–`H2.4`: prompt, seed, model, file, bytes, ALT, Caption và trạng thái. Ảnh H2.1 là Featured Image. ALT mô tả đúng thứ nhìn thấy; Caption tiếng Việt có dấu, có thể ghi “Ảnh minh họa”.
- Chèn mỗi ảnh ngay sau H2 tương ứng bằng `<figure class="wp-block-image">` + `<figcaption>`. Ảnh được upload lên thư viện media của nepsongxanh trước khi tạo bài; package dùng URL và media ID trả về từ upload.
- Quy tắc xoay vòng/tái sử dụng ảnh cũ (`IMAGE_REUSE_ROTATION`, `IMAGE_POOL_EXHAUSTED`) **không còn áp dụng**: mỗi bài luôn có 4 ảnh mới, không dùng lại ảnh của bài khác.

## 3. Quy tắc chủ đề và chống nội dung trùng lặp

1. Đọc toàn văn **bài gốc đã Publish** trên fuwa.com.vn. Lập bản ghi: câu hỏi chính, outline, ví dụ, luận điểm, tài liệu nguồn, mục tiêu tìm kiếm.
2. Kiểm tra **bài WP.com hiện hữu** bằng OAuth chỉ đọc; xem bài đã đăng cùng chủ đề, cùng target URL, anchor, title và mô-típ. Không tạo bài trùng/near-duplicate trong cùng website. Các URL cũ chỉ dùng làm dữ liệu kiểm tra, không tự xóa/chỉnh sửa.
3. Đề xuất tối thiểu 2 góc nhìn để đối chiếu, chọn **1 góc có giá trị độc lập**, trả lời câu hỏi bổ sung mà bài gốc chưa làm rõ. Không chỉ thay thứ tự câu/đổi từ đồng nghĩa; không tự sao chép đoạn dài từ Agent 1.
4. `POST-001` ví dụ: bài gốc “Eco Enzyme là gì? Thành phần, quá trình lên men và ứng dụng” → bài WP “Những điều dễ hiểu sai về Eco Enzyme và các loại enzyme sinh học”. Nội dung phải lý giải một hiểu lầm có bằng chứng, **không** bê phần định nghĩa/cơ chế dài của bài gốc sang WP.
5. Không ép số bài/ngày hoặc lặp lại vòng 7 bài để lấy nhiều link. Mã bài có thể xuất hiện ở nhiều đợt **chỉ khi bài mới giải quyết vấn đề khác và qua kiểm tra lợi ích thực tế**. Một bài hữu ích không bắt buộc phải có backlink.

> **Cảnh báo chính sách:** Google coi việc tạo nhiều nội dung giá trị thấp nhằm thao túng tín hiệu liên kết hoặc tự động tạo liên kết quy mô lớn là rủi ro spam. Góc nhìn khác **giảm rủi ro trùng lặp nhưng không mặc nhiên khiến chiến dịch backlink an toàn**. Chính sách: https://developers.google.com/search/docs/essentials/spam-policies ; nội dung hữu ích: https://developers.google.com/search/docs/fundamentals/creating-helpful-content

## 3A. Phân bổ backlink theo chiến dịch tháng

- Đơn vị quota là **một lần triển khai backlink độc lập**: một bài hỗ trợ có góc nhìn, nội dung, URL/slug, media, internal link và readback riêng. Không tính nhiều anchor trong một bài thành nhiều backlink.
- Mỗi tháng mặc định tối đa **100 lần triển khai** cho toàn bộ các Mã bài và nền tảng đã được bật. Không tự vượt quota mặc định.
- Người dùng được phép ghi một **monthly campaign override** cho từng tháng, gồm: tháng, tổng quota, danh sách Mã bài/cụm chủ đề từ danh sách người dùng, tỷ trọng hoặc quota từng Mã bài, nền tảng và ngày bắt đầu/kết thúc. Override phải được lưu trong bảng điều khiển Agent 2.
- Nếu người dùng yêu cầu “phân bổ đều” mà không đưa tỷ trọng, chia theo nguyên tắc `floor(total / số Mã bài)` và phân phần dư lần lượt theo vòng tròn; chênh lệch giữa hai Mã bài không quá 1 lần. Không phân bổ theo cảm tính hoặc chỉ theo độ dễ của keyword.
- Phân bổ theo ngày dùng cùng nguyên tắc: `floor(total / số ngày hợp lệ)` cho mỗi ngày, phần dư rải đều theo vòng tròn. Ví dụ **200 lần trong 16 ngày = 12 lần/ngày và còn 8 lần; kế hoạch cân bằng là 8 ngày có 13 lần và 8 ngày có 12 lần**. Không ghi 12/ngày rồi báo đủ 200 vì 12 × 16 chỉ bằng 192.
- Nếu phân bổ đều 200 lần cho 11 Mã bài: 9 Mã bài nhận 18 lần và 2 Mã bài nhận 19 lần; thứ tự phần dư phải được ghi trong `MONTHLY_ALLOCATION.json`/bảng điều khiển, không thay đổi ngẫu nhiên giữa các lần chạy.
- Các lần triển khai lặp cùng Mã bài phải có angle khác, không near-duplicate, không trùng title/slug/body trên cùng nền tảng và phải qua Quality Gate độc lập. Có thể lặp cùng URL đích và anchor do người dùng cung cấp khi mỗi bài thực sự độc lập; URL đích + anchor không được dùng làm khóa chống trùng. Mỗi bài vẫn chỉ chèn tối đa một target link và không được lặp cùng nội dung/slug. Nếu không còn góc có giá trị, giảm quota và ghi `MONTHLY_PLAN_BLOCKED` thay vì kéo dài nội dung rỗng.
- **Quy tắc ngày +1:** chỉ áp dụng khi bài Agent 1 mục tiêu **chưa đăng và cũng chưa có lịch đăng được xác minh** (`draft`, `unknown`, thiếu ngày Publish hoặc URL chưa canonical). Khi đó Agent 2 phải chờ GET xác nhận bài mục tiêu đã Publish rồi mới tạo/schedule backlink, mặc định sau bài mục tiêu ít nhất 1 ngày.
- Nếu bài Agent 1 đã `publish`, dùng lịch campaign còn lại; không cộng máy móc +1 ngày.
- Nếu bài Agent 1 có `future` nhưng đã có Post ID, canonical URL và ngày/giờ lên lịch được GET xác minh, coi là `TARGET_SCHEDULED`. Theo monthly campaign override đã được người dùng bật, bài này được phân bổ và schedule trong lịch campaign hiện tại; **không cộng +1 ngày**. Không dùng `future` chưa có lịch xác minh để mở khóa.
- Nếu bài Agent 1 chỉ là `draft`, `unknown`, thiếu canonical/status hoặc thiếu lịch Publish, trạng thái là `BLOCKED_TARGET_NOT_PUBLISHED`; không tạo backlink để “đặt chỗ”.
- Quota lớn không miễn các giới hạn nền tảng, chính sách chống spam, giới hạn API, kiểm tra trùng, kiểm duyệt nội dung hoặc yêu cầu mỗi bài phải có giá trị độc lập. WordPress.com Agent 2 chỉ tự động trong phạm vi nền tảng đã được kết nối.

### 3B. Chế độ đăng HẰNG NGÀY (thay cho pre-schedule cả tháng)

- **Không nạp cả tháng lên WordPress.com một lần.** Mỗi ngày chỉ viết, QA và lên lịch đúng các instance có `planned_date` = ngày chạy trong `MONTHLY_ALLOCATION.json`. Instance của ngày sau tuyệt đối không được tạo trên WordPress trước ngày đó (kể cả dạng `future`), để blog có nhịp đăng tự nhiên, tránh bị đánh dấu spam.
- `monthly_campaign.py` chia đều quota theo ngày và rải giờ đăng trong khung `10:00–21:00` (+07:00) với độ lệch ổn định theo `instance_id`; mặc định từ chối kế hoạch vượt `10` backlink/ngày (`--max-per-day`). Nếu quota tháng quá lớn so với số ngày, kéo dài chiến dịch thay vì dồn bài.
- Lần chạy hằng ngày: `python schedule_missing_campaign.py --dry-run` để xem các instance của hôm nay, viết + QA package cho từng instance đó, rồi `python schedule_missing_campaign.py` để lên lịch `status=future` trong chính ngày hôm nay. Nếu giờ dự kiến đã qua (chạy muộn), script tự dời sang khung giờ còn lại trong ngày.
- Không tạo bài placeholder hoặc template rỗng. Chỉ schedule package đạt `QA PASS`, có `instance_id`/idempotency key duy nhất. Thiếu package, ảnh, nguồn, target readback hoặc category thì dừng đúng instance đó với trạng thái cụ thể; ngày hôm sau không được "bù" bằng cách dồn bài.
- Payload schedule bắt buộc có `status=future`, `date` ISO 8601 kèm timezone `+07:00`, `publicize=false`, slug/category/Featured đúng package. Không dùng mặc định `publish`.
- Sau mỗi readback, ghi `SCHEDULED_VERIFIED`, WP Post ID, giờ schedule và backlink kế hoạch theo slug vào workbook tháng. `D – BACKLINK` trước Publish là URL kế hoạch, không phải backlink public. `B – THỜI GIAN` để trống cho đến khi GET xác nhận `status=publish`.
- Đầu mỗi lần chạy, chạy `verify_published.py` để GET xác nhận các bài của ngày trước đã public và cập nhật permalink/thời gian thật vào Excel.
- Lần chạy hằng ngày do Claude Code thực hiện (xem `CLAUDE.md` và skill `daily-backlink`); máy phải bật vào giờ chạy. Nếu máy tắt cả ngày, ngày đó bị bỏ qua và ghi `MISSED_DAY` trong báo cáo, không dồn sang hôm sau.

### Phụ lục chiến dịch hiện tại — tháng 11/2026

- Đây là **ngoại lệ một tháng**, không thay thế quota chuẩn: tổng `200` lần triển khai, chia cho `11` Mã bài Agent 1, trong `16` ngày còn lại.
- Kế hoạch số học bắt buộc: `8` ngày × `13` lần và `8` ngày × `12` lần; tổng đúng `200`. Phân bổ theo Mã bài: `2` Mã bài × `19` lần và `9` Mã bài × `18` lần nếu người dùng không chỉ định trọng số khác.
- Vì cả 11 bài Agent 1 của chiến dịch này đã có URL và lịch đăng, `future` có lịch xác minh được tính là `TARGET_SCHEDULED`; không khóa 126 instance chỉ vì chúng chưa đến giờ Publish.
- Sau tháng 11/2026, quay về quota chuẩn `100` lần/tháng và chỉ chạy các Mã bài/cụm chủ đề người dùng ghi trong monthly campaign.

## 4. Quy tắc anchor và liên kết

- Trước khi chèn link: xác minh URL đích phản hồi hợp lệ, trỏ đúng bài theo `Mã bài`, trạng thái **đã Publish**, không phải Product/Page khác, URL redirect bất ngờ hoặc Draft.
- **Một anchor chính** có nội dung là nguyên văn `Từ khóa chính` từ `INPUT_KEYWORDS` (ví dụ `eco enzyme fuwa3e`) nếu diễn đạt được tự nhiên. Có thể dùng bản gốc chữ thường trong anchor để đối chiếu keyword, dù tên thương hiệu hiển thị nơi khác phải là `FUWA3E`.
- Chèn anchor **trong đoạn giải thích hữu ích**, không kết bài bằng dòng “Backlink: ...”, không dùng anchor ẩn, không nhồi exact-match lặp lại hoặc dùng nhiều link trỏ cùng URL.
- Nếu keyword thô khiến câu không tự nhiên, **không ép exact-match**: trả `ANCHOR_NEEDS_REVIEW` với câu đề nghị hoặc chọn không chèn link để người quản lý duyệt.
- Ghi URL đúng, anchor đúng, vị trí văn bản, `rel` thực tế, link HTTP status và canonical trong QA và Excel. Không mặc định link hiện diện là dofollow hoặc giúp tăng thứ hạng.
- Với link mang tính quảng bá hoặc khi lý do chủ yếu là xây backlink, cân nhắc **`rel="nofollow"`**; dùng `sponsored` nếu liên kết thuộc quảng cáo/tài trợ theo chính sách nền tảng. Không gắn `rel` giả hoặc cố né quy định. Quyết định thuộc người duyệt và chính sách từng kênh.
- Chỉ xuất bản nếu bài viết tự đứng vững về giá trị **kể cả khi bỏ liên kết FUWA3E**.

## 5. Chuẩn văn phong và SEO/GEO kế thừa Agent 1

- **5C:** Concise, Coherent, Confident-with-evidence, Contextual, Clear; viết tiếng Việt có dấu, chính tả/logic rõ, văn phong người Việt, gần gũi, không giọng máy móc.
- Mỗi đoạn khoảng 2–3 câu và tập trung một ý; không vượt khoảng 100 từ/đoạn. Tiêu đề rõ nghĩa, không giật tít. Khuyến nghị SEO Title 45–65 ký tự khi tự nhiên; Meta Description 120–160 ký tự nếu site hỗ trợ.
- Mở đầu trả lời vấn đề mới ngay. Bắt buộc có TOC, 4 H2 × 2 H3, heading phân cấp logic, đoạn dẫn sau mỗi H2, CTA trước Kết luận và Kết luận 70–110 từ ở cuối; không chèn H1 thứ hai trong `post_content`.
- Không nhồi từ khóa, không ấn định mật độ, không nhắc lặp `FUWA3E` cho đủ từ. Mọi tên thương hiệu hiển thị dùng `FUWA3E`, ngoại lệ: anchor chính xác theo dữ liệu nguồn/đường dẫn kỹ thuật.
- Nguồn có thể truy xuất cho thông tin chuyên môn; không tự tạo quote, trải nghiệm, review, kiểm nghiệm, số liệu, “100% an toàn”, claim diệt khuẩn/y tế, chứng nhận, logo/nhãn, thông tin SKU. Không đồng nhất “thiên nhiên”, “thuần chay”, “organic” và “không hóa chất”.
- GEO/AI Overview: ưu tiên câu trả lời rõ và có căn cứ, không giả vờ quan sát TOP 1–5/AIO nếu chưa kiểm tra; ghi `NOT_VERIFIED` nếu thiếu công cụ. Không yêu cầu điền đủ toàn bộ cột GEO Agent 1 vào bài hỗ trợ khoảng 2.000 từ.
- Ảnh là điều kiện bắt buộc: 4 ảnh chính chủ/được cấp quyền, ALT/Caption phản ánh ảnh thật, tỷ lệ 1:1, WebP ưu tiên và khoảng 100 KB/ảnh; không có ngoại lệ text-only cho bài Agent 2 mới. H2.1 phải có `featured_image`/`post_thumbnail` sau GET readback; chỉ có `<img>` đầu bài chưa được tính là ảnh đại diện.

## 6. Bộ QA bắt buộc

| Check | PASS khi |
|---|---|
| SOURCE_INPUT | Đọc đúng một dòng trong `INPUT_KEYWORDS` hoặc danh sách người dùng, đúng `Mã bài` |
| SOURCE_URL | URL bài đích do người dùng cung cấp được xác minh là bài Publish thật |
| DIFFERENT_ANGLE | Có vấn đề mới/câu trả lời mới, không chỉ paraphrase bài SEO gốc |
| DUPLICATE_WP | Không gần trùng bài WP đã có hoặc bản Agent 2 trước |
| WORD_COUNT | **1.900–2.100 từ hiển thị**, mục tiêu khoảng 2.000 từ; đoạn dài nhất và Kết luận đạt giới hạn |
| STRUCTURE | TOC, Post Title/H1 do WP hiển thị, 4 H2 × 2 H3, Sapo, CTA trước Kết luận, Kết luận là section cuối |
| ANCHOR | Tối đa một link đích, exact-match keyword **nếu tự nhiên**; nếu không hợp lý trả REVIEW |
| FACTS | Claim có nguồn; không bịa SKU, hiệu quả, trải nghiệm, hình ảnh |
| LANGUAGE | Tiếng Việt có dấu, 5C, không keyword stuffing |
| IMAGES | Đúng 4 ảnh H2.1–H2.4, H2.1 là Featured, 1:1, ALT/Caption/license/placement đã kiểm tra |
| INTERNAL_LINKS | Ít nhất 1 internal link same-site tới bài Publish liên quan, ưu tiên cùng category; URL/Post ID/anchor/số lần đã GET xác minh |
| CATEGORY | Category khớp `Danh mục` người dùng cung cấp và bài đích; category ID/name đã GET readback |
| LINK_SAFETY | Không tạo nội dung/link chủ yếu để đánh lừa bộ máy tìm kiếm; rel được khai báo |
| PUBLISHER | Writer không tự ghi WP.com; Publisher chỉ ghi đúng quota/plan, có idempotency key, POST rồi GET readback và không retry mù |

Trạng thái: `BLOCKED_SOURCE_PATH`, `BLOCKED_TARGET_NOT_PUBLISHED`, `BLOCKED_AMBIGUOUS_URL`, `REVIEW_NEAR_DUPLICATE`, `ANCHOR_NEEDS_REVIEW`, `IMAGE_NEEDS_REVIEW`, `MEDIA_NOT_VERIFIED`, `MONTHLY_PLAN_BLOCKED`, `NEEDS_BRAND_EVIDENCE`, `NEEDS_REVISION`, `READY_FOR_REVIEW`, `DRAFT_APPROVED`, `DRAFT_CREATED`, `SCHEDULED_VERIFIED`, `PUBLISHED_VERIFIED`. **Chỉ `READY_FOR_REVIEW` không phải `DRAFT_CREATED`, `SCHEDULED_VERIFIED` hoặc `PUBLISHED_VERIFIED`.**

QA FAIL → Writer tự sửa rồi QA lại, không chỉ báo lỗi và dừng nếu lỗi có thể sửa bằng viết lại. Không tự nới/chặn safety để lấy PASS.

## 7. Đầu ra và log theo từng bài

Lưu `D:\Codex\Project\AI SEO Agent\outputs\agent-2\wp\<Mã bài>\<run-id>\`:
- `SOURCE_SYNC.json`: nguồn người dùng/`INPUT_KEYWORDS`, hash nếu có, mã bài/keyword, bài đích và bằng chứng URL/Post ID.
- `ANGLE_BRIEF.md`: góc nhìn chính/mới, so với bài gốc và bài WP đã có, điểm khác biệt.
- `DRAFT.md` và `DRAFT_BODY.html`: bài hoàn chỉnh, một link anchor nếu được chấp thuận.
- `OUTLINE_FINAL.md`: Title/H1, Sapo, TOC, 4 H2 × 2 H3, CTA và Kết luận cuối.
- `IMAGE_BRIEF.md` và `IMAGE_MANIFEST.md`: 4 ảnh H2.1–H2.4, Featured, ALT, Caption, nguồn/quyền và kiểm tra trực quan.
- `QA_REPORT.md`: đếm từ, cấu trúc heading, ảnh/media, nguồn, anchor, rel, duplicate review, trạng thái.
- `PUBLISHER_HANDOFF.json`: target URL, source Post ID, WP.com site ID, post title, body, link/anchor, mã bài, QA, checksum.
- Sau ghi thật (giai đoạn Publisher riêng): `WP_DRAFT_READBACK.json`/`PUBLISH_VERIFY.json` chứa WP.com Post ID, **link Draft/editor/preview hoặc permalink thực**, status, HTTP readback, media/Featured, anchor và rel thực tế.

**Excel `Quản lý backlink WP.xlsx`:**
- Sheet `INPUT_KEYWORDS`: Claude **đọc nguyên văn** keyword, danh mục, bài viết đích và brief do người dùng cung cấp; chỉ cập nhật trường xác minh URL/Post ID sau readback, không tự bổ sung nguồn khác.
- Sheet `WP`: mỗi **hàng là một lần triển khai bài WP backlink**; giữ A–F như ảnh mẫu. Đồng bộ `Mã bài`, keyword, URL bài chính trước khi Writer. **Ngay sau khi Publisher tạo Draft và GET readback, lấy link Draft/editor/preview thực tế từ response và điền vào `D – BACKLINK` để người duyệt mở được bài; không gọi đó là backlink công khai.** `B – THỜI GIAN` vẫn để trống cho tới khi Publish và xác minh thời gian công khai; sau Publish, thay D bằng permalink công khai. Draft ghi `WP Post ID`/trạng thái riêng.
- Với chiến dịch quota, không dùng một hàng để đếm nhiều lần triển khai: mỗi backlink độc lập thêm một hàng có `Campaign ID`, `Mã bài`, quota kế hoạch, ngày/giờ dự kiến, trạng thái, Post ID và permalink. Có thể thêm sheet `MONTHLY_ALLOCATION`; không sửa danh sách đầu vào người dùng ngoài các trường xác minh được phép cập nhật.
- Workbook nguồn người dùng theo dõi là `Agent đi backlink SEO\Quản lý backlink\Quản lý backlink WP.xlsx`. Mọi lần Schedule/Publish đã GET readback phải ghi trực tiếp vào workbook này trong cùng lần chạy; file trong `outputs` chỉ là bản audit, không được coi là sổ thay thế. Nếu WordPress đã ghi nhưng workbook chưa đồng bộ, trạng thái bắt buộc là `WRITEBACK_PENDING` và chưa được báo hoàn tất.
- Các hàng có cùng `Mã bài` trong sheet `WP` phải được nhóm liền nhau; khi phát sinh backlink mới, chèn ngay sau nhóm hiện tại của Mã bài đó, giữ thứ tự thời gian/triển khai và đánh lại `STT`. Không append mù xuống cuối bảng khiến các backlink cùng bài bị tách rời.
- Không sửa workbook nguồn Agent 1, không ghi token trong Excel, không ghi đè backlink lịch sử. Nếu cùng Mã bài tạo bài góc nhìn mới ở tháng sau thì **thêm hàng mới**, không thay kết quả đã Publish.

## 8. An toàn vận hành / publisher

- **Agent 2 Writer = research + write + SEO/GEO + internal link + category mapping + Image Pipeline + QA + log.** **Publisher WP.com = API writes riêng**, phải upload/attach 4 media, gán category, gán Featured Image và GET readback nội dung/media/category/Featured trước khi đánh dấu `DRAFT_CREATED`.
- Publisher có hai chế độ ghi tách biệt: `status=future` để lập lịch với ngày giờ đã có trong `MONTHLY_ALLOCATION`/danh sách người dùng và `status=publish` để Publish ngay. Không được dùng mặc định `publish`; CLI phải require Mã bài, WP Post ID, category ID, Featured Media ID, QA PASS và cờ xác nhận đúng phạm vi.
- Scheduler phải đọc quota tháng và trạng thái từng hàng trước mỗi lần ghi; khóa chống chạy trùng theo `Campaign ID + Mã bài + nền tảng + instance number`, không tạo lại bài sau restart/timeout nếu chưa GET reconcile.
- Sau mỗi POST phải GET reconcile; nếu timeout hoặc response mơ hồ thì không retry. Publish chỉ được thực hiện sau khi Draft preflight đã xác minh title, category, Featured Image, 4 media, internal link, target URL, anchor và rel.
- Không dùng cookie/captcha bypass, không tự sửa credential/Agent 1. Không sửa/xóa bài cũ ngoài Post ID đã được cho phép; không tạo bài trùng.
- Chế độ đăng hằng ngày chỉ được kích hoạt sau khi có: QA PASS, phê duyệt kế hoạch, Publisher được kiểm thử, người dùng bật lịch/giới hạn theo kênh, mapping category/internal link/media đã xác minh và chính sách nền tảng phù hợp; GET readback sau mỗi ghi. Không chạy vô thời hạn chỉ vì một hàng Excel có keyword.
- Sau Publish GET phải xác minh status công khai, permalink, thời gian, category, Featured Image, media, internal link và backlink. Khi PASS, Excel đổi sang `PUBLISHED_VERIFIED`, điền permalink công khai và thời gian Publish thật.
- Với `status=future`, Excel đổi sang `SCHEDULED_VERIFIED`, ghi giờ Schedule từ API trong `S – GHI CHÚ / QA` và/hoặc sheet `MONTHLY_ALLOCATION`; cột `B – THỜI GIAN` vẫn để trống. Link `?p=ID` của bài future chỉ là URL kỹ thuật/preview và có thể hiện `Page Not Found` ở frontend trước giờ công khai; chỉ đổi `D – BACKLINK` sang permalink công khai và `J – PUBLISHED_VERIFIED` sau khi GET xác nhận status `publish`.
- Trước Publish bắt buộc có phê duyệt nội dung/đợt có phạm vi rõ ràng và cửa kiểm soát độ trùng. Mọi hành động ghi đều có audit trail.

## 9. Hợp đồng chạy hằng ngày

Khi người dùng đã bật một monthly campaign, mỗi lần chạy hằng ngày là một lệnh trọn gói cho **ngày hôm nay** của đúng `Campaign ID`. Agent không hỏi xác nhận từng bài, nhưng cũng không được làm sang phần của ngày khác.

1. Đọc lại Skill, Quy trình, `INPUT_KEYWORDS`, target registry, `MONTHLY_ALLOCATION.json` và workbook tháng; chạy `verify_published.py` cho các bài đã đến giờ đăng.
2. `schedule_missing_campaign.py --dry-run` liệt kê instance `PLANNED` của hôm nay. Với instance chưa có package, Writer tự nghiên cứu, chọn angle mới, viết package riêng, xử lý 4 ảnh, tạo manifest và QA. Không dùng bài rỗng, bản sao, slug trùng hoặc một body cho nhiều instance.
3. Chạy QA tự sửa cho từng package; chỉ package `PASS` mới vào hàng đợi ghi. Lỗi chỉ chặn một instance thì ghi trạng thái instance đó và tiếp tục instance khác của hôm nay.
4. `schedule_missing_campaign.py` lên lịch các package hôm nay bằng `status=future`, GET readback từng bài, ghi workbook ngay sau mỗi bài. Timeout chỉ GET reconcile, không retry mù.
5. Ghi `DAILY_RUN_REPORT_<YYYYMMDD>.md`: quota hôm nay, số đã lên lịch, số lỗi, instance lỗi và lý do. Báo `DAY_COMPLETE` khi mọi instance của hôm nay đã `SCHEDULED_VERIFIED`/`PUBLISHED_VERIFIED`; nếu không thì `DAY_INCOMPLETE`.

Chỉ dừng toàn bộ lần chạy khi thiếu OAuth/quyền, target registry sai, workbook bị khóa/ghi lỗi không thể reconcile, hoặc lỗi nền tảng khiến GET reconcile không xác định; khi đó dừng an toàn và báo lỗi đã loại bỏ secret/token.

Lệnh “lên lịch hết cả tháng” **không còn được dùng**: nếu người dùng yêu cầu, nhắc rằng chế độ hiện tại là đăng hằng ngày để tránh spam và chỉ làm phần của hôm nay, trừ khi người dùng xác nhận lại rõ ràng.
