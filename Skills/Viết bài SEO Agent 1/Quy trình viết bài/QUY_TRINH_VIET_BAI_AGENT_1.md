# QUY TRÌNH VIẾT BÀI SEO + GEO – AGENT 1 (FUWA3E HOME CARE)

> **Loại tài liệu:** Quy trình bắt buộc (`workflow`), không thay thế `FUWA3E_SEO_WRITER_SKILL.md`.  
> **Phạm vi:** Nghiên cứu → viết Post mới → QA → bàn giao Publisher. Không tự xuất bản công khai. **Chỉ khi người dùng yêu cầu rõ một bản nháp để xem trực tiếp trên WordPress**, được thực hiện giai đoạn Publisher Preview Draft tách biệt tại Bước 11 với kiểm soát an toàn.  
> **Phiên bản:** 1.2 – 06/11/2026 (chuẩn hóa đường dẫn Skill/Content Plan; bổ sung chế độ WP Draft Preview được ủy quyền, không Publish).  
> **Nguyên tắc:** Thực hiện tuần tự, không bỏ qua bước; gặp điều kiện chặn thì báo rõ và dừng phần việc phụ thuộc.

## 0. Bản đồ thư mục và thứ tự ưu tiên tài liệu

**PROJECT_ROOT:** `D:\Codex\Project\AI SEO Agent`

| Nguồn | Đường dẫn Codex cần mở | Công dụng |
|---|---|---|
| Skill SEO Writer | `D:\Codex\Project\AI SEO Agent\Skills\Viết bài SEO Agent 1\FUWA3E_SEO_WRITER_SKILL.md` | Toàn bộ tiêu chí viết/QA, SEO/GEO, 5C, hình ảnh, liên kết |
| Quy trình hiện tại | `D:\Codex\Project\AI SEO Agent\Skills\Viết bài SEO Agent 1\Quy trình viết bài\QUY_TRINH_VIET_BAI_AGENT_1.md` | Điều phối từng bước và điều kiện dừng |
| **Bảng từ khóa Agent 1** | `D:\Codex\Project\AI SEO Agent\Bảng từ khóa\FUWA3E_AGENT1_TU_KHOA_PHAN_LOAI_THEO_DANH_MUC_WEB` | 47 từ khóa SEO và 17 Long-tail, thuộc danh mục website đã phân loại |
| **Content Plan Agent 1** | `D:\Codex\Project\AI SEO Agent\Content plant\FUWA3E_AGENT1_CONTENT_PLAN_SEO_GEO_LICH_07_30_11_2026.xlsx` | 11 bài POST-001...POST-011, lịch đăng, brief SEO/GEO và outline |
| WordPress hiện tại | `https://fuwa.com.vn/` (chỉ đọc trong Bước 1–10; Bước 11 chỉ được tạo bản nháp nếu có ủy quyền) | Kiểm tra bài đã có, URL và danh mục thật |
| Thư mục kết quả | `D:\Codex\Project\AI SEO Agent\outputs\agent-1\<MA_BAI>\` | Lưu nháp, nghiên cứu, báo cáo QA; chỉ tạo trên máy cục bộ |

**Quy tắc tìm file nguồn:**

1. Với `D:\Codex\Project\AI SEO Agent\Bảng từ khóa\FUWA3E_AGENT1_TU_KHOA_PHAN_LOAI_THEO_DANH_MUC_WEB`: nếu đó là thư mục, tìm các workbook `.xlsx` bên trong và xác minh file mang tên `FUWA3E_AGENT1_TU_KHOA_PHAN_LOAI_THEO_DANH_MUC_WEB.xlsx`; nếu là đường dẫn cơ sở không có đuôi, thử chính xác đường dẫn này với `.xlsx`. Không chọn file Agent 2 hoặc file từ khóa khác có tên gần giống.
2. Với Content Plan, ưu tiên mở đúng đường dẫn Codex đã xác minh ở lần chạy gần nhất: `D:\Codex\Project\AI SEO Agent\Content plant\FUWA3E_AGENT1_CONTENT_PLAN_SEO_GEO_LICH_07_30_11_2026.xlsx`. Nếu người dùng đã chuyển file, tìm theo tên chính xác trong PROJECT_ROOT, xác minh vị trí thực tế. Nếu thiếu hoặc có hai bản khác nhau cùng được coi là hiện hành, báo `BLOCKED_MISSING_CONTENT_PLAN` hoặc `BLOCKED_AMBIGUOUS_SOURCE` trước khi viết.
3. Bảng từ khóa là **nguồn đối chiếu**, Content Plan là **nguồn giao việc cho từng Mã bài**. Không được coi sheet từ khóa là bảng đã có Ngày đăng/Mã bài/outline.
4. Không tự sửa file gốc, đặt lại tên hoặc di chuyển nguồn. Không đọc file `.env`/in khóa WordPress để thu thập nội dung.
5. **Một bản Skill chính thức:** ưu tiên `D:\Codex\Project\AI SEO Agent\Skills\Viết bài SEO Agent 1\FUWA3E_SEO_WRITER_SKILL.md`. Nếu phát hiện bản cùng tên ở vị trí khác, kiểm tra nội dung/version; **nếu khác nhau thì dừng `BLOCKED_AMBIGUOUS_SOURCE`** và báo các đường dẫn, không chọn tùy tiện.

## BƯỚC 1 – ĐỌC KỸ SKILL VÀ CAM KẾT TUÂN THỦ 100%

1. Mở file **`D:\Codex\Project\AI SEO Agent\Skills\Viết bài SEO Agent 1\FUWA3E_SEO_WRITER_SKILL.md`**.
2. Đọc từ đầu đến cuối, bao gồm giới hạn tác vụ, nguồn dữ liệu, quy tắc SEO, **3.000–4.000 từ**, H2 có đoạn dẫn trước H3, nghiên cứu TOP 1–5/AI Overview, 5C, GEO, internal link cùng danh mục, chuẩn ảnh **1:1 và ~100 KB**, QA và bàn giao.
3. Ghi nhận rằng **Skill SEO Writer không phải Publisher**. Ở các Bước 1–10 không đăng hoặc sửa WordPress, upload Media, gửi request ghi hoặc đặt Rank Math metadata. Bước 11 là **giai đoạn Publisher Preview Draft độc lập**, chỉ có hiệu lực khi người dùng yêu cầu tạo nháp trên WP để xem trực tiếp và các chốt an toàn cho phép.
4. Nếu file không tồn tại/không đọc được hoặc thiếu phần quy tắc quan trọng, trả `BLOCKED_MISSING_SKILL`. Không suy diễn quy tắc từ trí nhớ.
5. Đã đọc file Skill trong bước này thì **không mở đi mở lại chỉ vì Skill có liên kết quay về quy trình**.

**Đầu ra bước 1:** `skill_loaded=true`, đường dẫn đã đọc, danh sách quy tắc bắt buộc và các hạn chế.

## BƯỚC 2 – ĐỌC BẢNG TỪ KHÓA AGENT 1 VÀ CONTENT PLAN

1. Mở bảng từ khóa tại **`D:\Codex\Project\AI SEO Agent\Bảng từ khóa\FUWA3E_AGENT1_TU_KHOA_PHAN_LOAI_THEO_DANH_MUC_WEB`** theo quy tắc xác định file ở Bước 0.
2. Đọc sheet `01_TU_KHOA_POST` và `02_LONG_TAIL_POST`. Xác minh từ khóa, danh mục đã phân loại, Long-tail; **không tự thêm, xóa, phân lại danh mục**. Sheet `03_DANH_MUC_WEBSITE` là bảng tham chiếu danh mục.
3. Tiếp tục mở **Content Plan thật** có tên `FUWA3E_AGENT1_CONTENT_PLAN_SEO_GEO_LICH_07_30_11_2026.xlsx`. Đọc `01_CONTENT_PLAN` để lấy **Ngày đăng, Mã bài, Danh mục, Focus Keyword, Secondary Keywords, Long-tail Keywords, Search Intent, các cột GEO, yêu cầu ảnh, trạng thái**.
4. Đọc `02_OUTLINE_H2_H3` và đối chiếu với `Mã bài`; đọc `03_KEYWORD_MAPPING` để xác nhận keyword gốc đã được phân cho đúng bài. Không dùng keyword của POST khác.
5. Nếu chưa có Mã bài được chỉ định, chỉ được chọn bài theo **chỉ thị hiện tại của người dùng hoặc cơ chế lịch đã được phê duyệt**; không tự coi ngày đến hạn là lệnh xuất bản. Nếu nhiều bài cùng ngày/trạng thái không rõ, báo lựa chọn.
6. Không suy đoán Title, Meta, Link bài hoặc Link ảnh còn trống thành dữ liệu đã có. Không thay đổi ngày đăng, Focus/Secondary, Long-tail, Search Intent, danh mục hay outline gốc trong Excel.
7. Nếu không tìm thấy Content Plan, không đủ sheet hoặc bản keyword và Content Plan mâu thuẫn nghiêm trọng: báo `BLOCKED_MISSING_CONTENT_PLAN`/`NEEDS_INPUT_RECONCILIATION` trước khi viết.

**Đầu ra bước 2:** `POST-ID`, ngày đăng, brief khóa, từ khóa gốc/có dấu, danh mục, outline và GEO, đường dẫn nguồn đã đọc; ghi nhận điểm bất nhất nếu có.

## BƯỚC 3 – KIỂM TRA TRÙNG FOCUS KEYWORD, ĐÁNH GIÁ INTENT VÀ XÁC MINH DANH MỤC

1. Lấy **Focus Keyword của Mã bài từ `01_CONTENT_PLAN`**. Đối chiếu với các **Mã bài khác** trong Content Plan và Focus Keyword **đã gán thực tế** cho các URL/Post trên `fuwa.com.vn` (đã đăng, lên lịch, bản nháp nếu có quyền). Dùng WordPress REST/API SEO metadata hoặc nguồn chỉ đọc hợp lệ. Chuẩn hóa chữ hoa/thường, khoảng trắng, dấu câu và biến thể có dấu/không dấu khi vẫn là cùng cụm từ; không biến cụm khác nghĩa thành trùng.
2. **Nếu xác minh được cùng Focus Keyword** tại Mã bài khác hoặc URL đã có: trả `BLOCKED_DUPLICATE_FOCUS_KEYWORD`, ghi từ khóa + Mã bài/URL + bằng chứng; **dừng tạo Post mới**, không tự sửa Focus Keyword trong Excel. Không coi chỉ vì từ khóa có trong Title, slug hoặc nội dung là bằng chứng của Focus Keyword đã gán.
3. **Nếu không đọc được Focus Keyword gốc** của những URL cần so sánh (ví dụ Rank Math không mở field): ghi `FOCUS_KEYWORD_NOT_VERIFIED` và những gì đã kiểm tra. **Được tiếp tục tạo bản thảo để test**, nhưng QA phải gắn `NEEDS_FOCUS_KEYWORD_VERIFICATION` và không bàn giao là `READY_FOR_PUBLISHER` trước khi được xác minh hoặc duyệt rõ ràng.
4. **Đánh giá Search Intent riêng:** nếu URL cũ cùng chủ đề/intent, ghi `INTENT_OVERLAP_WARNING`, nêu URL và điểm trùng/khác. **Không tự chặn viết bài chỉ vì trùng Search Intent.** Khi viết, phải có góc tiếp cận, câu trả lời hoặc thông tin riêng theo brief và content gap có thật.
5. **Nếu nội dung chính gần như giống bài đang có** (chứ không chỉ cùng chủ đề), ghi `REVIEW_NEAR_DUPLICATE` và bằng chứng. Có thể tiếp tục nghiên cứu/viết bản thảo để người phụ trách kiểm tra, nhưng **không tự đánh dấu `READY_FOR_PUBLISHER`** và không tự xuất bản khi chưa được duyệt.
6. Xác minh danh mục từ Excel tồn tại trên WordPress; giữ đúng danh mục được duyệt. Không đổi danh mục chỉ để có internal link.

**Đầu ra:** `DUPLICATE_CHECK.md` có kết quả đối chiếu Focus Keyword, bằng chứng/URL, trạng thái `BLOCKED_DUPLICATE_FOCUS_KEYWORD` hoặc cảnh báo `INTENT_OVERLAP_WARNING` hoặc yêu cầu duyệt `REVIEW_NEAR_DUPLICATE`/`NEEDS_FOCUS_KEYWORD_VERIFICATION`, cùng xác minh danh mục thực tế. Phân biệt `PASS`, `WARNING`, `REVIEW`, `BLOCKED`, `NOT_VERIFIED`; không giả vờ đã xác minh nếu thiếu metadata/quyền truy cập.

## BƯỚC 4 – NGHIÊN CỨU TOP 1–5 VÀ AI OVERVIEW

1. Tra cứu Google theo **Focus Keyword**, dùng cách viết tiếng Việt có dấu tự nhiên. Ghi ngày tra cứu, vị trí/thiết bị/thị trường khi biết.
2. Với TOP 1–5 **organic có thể truy cập được**, ghi URL nguồn, cấu trúc nội dung, Search Intent, định dạng trình bày và thông tin chính. Phân biệt quảng cáo, hộp AI, diễn đàn và kết quả organic.
3. Kiểm tra **AI Overview nếu quan sát được**; ghi rõ câu hỏi, tóm tắt nội dung và nguồn có thể xác minh. Nếu công cụ không xem được AIO, ghi `AI_OVERVIEW_NOT_VERIFIED`, tuyệt đối không mô tả như đã thấy.
4. Phân tích content gap: 2–3 vấn đề có giá trị chưa được giải đáp đầy đủ **nếu nghiên cứu thực tế cho thấy có**; không bịa content gap để đủ số.
5. Không chép nguyên văn, không sao chép cấu trúc độc đáo của đối thủ, không dùng hình đối thủ trái phép; hướng tới giá trị riêng có bằng chứng.

**Đầu ra:** `SERP_RESEARCH.md` gồm nguồn/URL/ngày, nhận xét TOP 1–5, AIO (nếu có) và content gap.

## BƯỚC 5 – KIỂM CHỨNG THÔNG TIN FUWA3E

- Đọc tài liệu thương hiệu, sản phẩm, thành phần, chứng nhận, USP **có thực trong dự án hoặc nguồn chính thức được truy cập hợp lệ**; ghi nguồn cho từng tuyên bố quan trọng. Không tự giả định có thư mục brand cố định nếu người dùng chưa cung cấp.
- Chỉ viết claim phù hợp SKU/bối cảnh; không suy luận Thuần chay = Organic = an toàn tuyệt đối; không đưa claim y tế, diệt khuẩn hay hiệu quả định lượng khi chưa được xác minh.
- Nếu thiếu bằng chứng quan trọng: gắn `NEEDS_BRAND_EVIDENCE`; loại bỏ hoặc viết lại phần claim thay vì bịa.

**Đầu ra:** `CLAIMS_AND_SOURCES.md` (nguồn, URL/file, claim cho phép và nội dung không được khẳng định).

## BƯỚC 6 – LẬP OUTLINE CUỐI CÙNG

- Dựa vào `02_OUTLINE_H2_H3`, câu hỏi GEO, Search Intent, content gap và nguồn đã kiểm chứng.
- Mặc định 4 H2 × 2 H3; có thể thay đổi khi thực sự cần để trả lời trọn vẹn intent. **Bắt buộc có đoạn dẫn ngắn ngay sau mỗi H2 trước H3 đầu tiên**.
- Dự kiến độ dài toàn bài **3.000–4.000 từ**; phân bố tự nhiên, không ép số từ cứng cho từng H2/H3, chỉ vượt phạm vi khi có duyệt ngoại lệ.
- Outline phải có sapo, mục lục, các H2/H3, đoạn trả lời trực tiếp GEO khi phù hợp, kết luận + CTA; bullet có ý nghĩa, không nhét icon/emoji.

**Đầu ra:** `OUTLINE_FINAL.md` và các thay đổi so với outline gốc (nếu có; không ghi đè Excel).

## BƯỚC 7 – VIẾT NỘI DUNG SEO + GEO

- Viết tiếng Việt **có dấu 100% trong nội dung hiển thị**, kiểm tra 5C (Concise, Coherent, Confident, Contextual, Clear).
- Có Sapo, TOC, Heading hợp lệ, đoạn dẫn sau H2, nội dung H3, kết luận và CTA. Dùng bullet **1–2 nhóm mỗi H2 khi phù hợp**, không thêm bullet vào mọi đoạn văn.
- Focus Keyword bôi đậm ở **lần đầu xuất hiện trong thân bài**; đưa Focus, Secondary và Long-tail vào các vị trí tự nhiên. Với cụm dài trên 4 từ, có thể tách thành phần có nghĩa và dùng biến thể, từ gần nghĩa; không làm sai nghĩa, không cố nhồi từ khóa/mật độ cố định.
- Trả lời trực tiếp những câu hỏi GEO từ Excel và giải thích sâu sau đó; có dẫn chứng nguồn nếu đề cập dữ kiện. Nội dung nguyên bản, có information gain, không sao chép top/AI Overview.
- Internal Link chỉ tới **Post thật, cùng danh mục, liên quan**, đặt riêng một dòng dạng **`Xem thêm: [Tên bài thật](URL thật)`**; không tự bịa link. External Link đặt gần claim cần xác minh. CTA link phải tuân thủ quy tắc Skill hoặc để không link khi không đủ điều kiện.
- Viết SEO Title (ưu tiên ~50–65 ký tự), Meta description (~140–160 ký tự) có dấu, đề xuất slug; đây là chuẩn biên tập, không phải mốc bắt buộc của Google.

**Đầu ra:** `DRAFT.md`, nếu cần thêm `DRAFT_BODY.html` chỉ gồm HTML ngữ nghĩa sạch, không chèn H1 trùng nếu WP quản lý Title.

## BƯỚC 8 – CHUẨN BỊ HÌNH ẢNH THEO BRIEF

- Đọc cột yêu cầu ảnh từ `01_CONTENT_PLAN`; dự kiến 4–6 ảnh khi phù hợp, phân bổ gần H2/H3 tương ứng.
- Ảnh vuông **1:1**, mục tiêu **~100 KB/ảnh** (ưu tiên WebP, 1000 × 1000 px hoặc kích thước tương đương); kiểm tra chất lượng thực tế, không bóp méo hoặc cắt nhãn.
- Chỉ ghi `source/license`, `width`, `height`, `bytes`, `ALT`, `caption`, `placement`, `file/URL` **khi đã có tài nguyên thật và quyền sử dụng**. Nếu thiếu ảnh, tạo `IMAGE_BRIEF.md`, đánh dấu `IMAGE_NEEDS_REVIEW`, không tạo URL giả.
- Ảnh có thương hiệu/chứng nhận/sản phẩm phải trung thực; không tự tạo hoặc sửa sai logo/nhãn. ALT có dấu, mô tả đúng nội dung, không nhồi keyword không dấu.

**Đầu ra:** `IMAGE_MANIFEST.md` và `IMAGE_BRIEF.md` nếu còn thiếu ảnh.

## BƯỚC 9 – QUALITY GATE VÀ RÀ SOÁT TRƯỚC BÀN GIAO

1. Đã đọc và tuân thủ **Skill** + **quy trình này**, đối chiếu đúng hai Excel nguồn và đúng Mã bài; `DUPLICATE_CHECK.md` ghi rõ kết quả so trùng Focus Keyword, cảnh báo intent và đánh giá nội dung gần trùng.
2. Có nguồn SERP được xác minh; AIO không thấy thì ghi `NOT_VERIFIED`, không tưởng tượng kết quả.
3. 3.000–4.000 từ hoặc có ngoại lệ được duyệt; cấu trúc H2/H3, đoạn dẫn sau H2, Sapo/TOC/kết luận/CTA đầy đủ.
4. Title, Meta, slug phù hợp; tiếng Việt có dấu, chính tả, 5C, từ khóa tự nhiên.
5. Dẫn chứng có nguồn; không có claim thương hiệu, số liệu, chứng nhận, ảnh hoặc URL giả.
6. Internal Link **cùng danh mục, đúng định dạng `Xem thêm:`**, external link tin cậy.
7. Ảnh hợp lệ 1:1 và xấp xỉ 100 KB, đủ chú thích/ALT; nếu không đạt thì báo `IMAGE_NEEDS_REVIEW`.
8. GEO answer-first và information gain hữu ích; không cam kết chắc chắn được AI Overview dẫn nguồn.
9. Trong luồng Writer không tự cập nhật WordPress và không sửa cột khóa Excel; riêng Publisher Preview Draft ở Bước 11 chỉ khi có ủy quyền, không đánh dấu `Đã đăng`/`READY_FOR_PUBLISHER` chỉ vì đã tạo bản nháp.

**Trạng thái được dùng:** `READY_FOR_PUBLISHER`, `NEEDS_REVISION`, `NEEDS_LENGTH_APPROVAL`, `NEEDS_BRAND_EVIDENCE`, `IMAGE_NEEDS_REVIEW`, `BLOCKED_DUPLICATE_FOCUS_KEYWORD`, `NEEDS_FOCUS_KEYWORD_VERIFICATION`, `REVIEW_NEAR_DUPLICATE`, `BLOCKED_MISSING_SKILL`, `BLOCKED_MISSING_WORKFLOW`, `BLOCKED_MISSING_CONTENT_PLAN`, `BLOCKED_AMBIGUOUS_SOURCE`, `NEEDS_INPUT_RECONCILIATION`. `INTENT_OVERLAP_WARNING` là **cảnh báo trong báo cáo**, không phải trạng thái chặn.

**Đầu ra:** `QA_REPORT.md` ghi từng tiêu chí PASS/FAIL/NOT_VERIFIED, số từ thực tế, vấn đề còn tồn và quyết định bàn giao.

## BƯỚC 10 – BÀN GIAO CHO PUBLISHER, CẬP NHẬT EXCEL ĐÚNG QUYỀN

- Lưu các file kết quả tại `D:\Codex\Project\AI SEO Agent\outputs\agent-1\<MA_BAI>\` (nếu có quyền ghi thư mục dự án). Trả đường dẫn cục bộ của bản thảo, tệp nghiên cứu, ảnh và báo cáo QA.
- Chỉ khi `READY_FOR_PUBLISHER`, xuất payload gồm `Mã bài`, ngày đăng, danh mục, keyword đã chốt, Title/H1, Meta, slug, nội dung HTML/Markdown, danh sách hình/ALT/Caption, nguồn và liên kết, `qa_status`.
- Nếu được ủy quyền cập nhật Excel, **chỉ Writer được ghi Title và Meta đúng dòng Mã bài**; giữ nguyên ngày đăng, từ khóa, intent, GEO và outline. Tên/link ảnh chỉ ghi khi có tài nguyên thật. `Link bài viết`, trạng thái xuất bản, Rank Math và thao tác WordPress thuộc **Publisher Skill**, không suy đoán.
- Không tự xuất bản công khai, upload media, sửa URL hiện có hoặc bỏ qua bước duyệt vì đến Ngày đăng. Nếu người dùng **chỉ rõ muốn xem bài trong WordPress**, được chuyển sang **Bước 11 – Publisher Preview Draft** tách biệt, chỉ với `status=draft` và không làm mất các cờ QA.

**Đầu ra cuối cùng tối thiểu:** `DUPLICATE_CHECK.md`, `SERP_RESEARCH.md`, `OUTLINE_FINAL.md`, `DRAFT.md`, `IMAGE_MANIFEST.md` (hoặc brief thiếu ảnh), `QA_REPORT.md`, `PUBLISHER_HANDOFF.md`. Nếu bị chặn do trùng Focus Keyword, chỉ tạo báo cáo tương ứng, không giả tạo bản thảo.

## Danh sách tự kiểm tra trước khi kết thúc

- [ ] Đã đọc đúng `FUWA3E_SEO_WRITER_SKILL.md` và `QUY_TRINH_VIET_BAI_AGENT_1.md`.
- [ ] Đã đọc đúng **bảng từ khóa gốc** và **Content Plan** (không nhầm hai file).
- [ ] Khóa đúng `Mã bài` và giữ nguyên Ngày đăng / Danh mục / Keyword gốc.
- [ ] Đã đối chiếu **trùng Focus Keyword**; báo riêng `INTENT_OVERLAP_WARNING` và `REVIEW_NEAR_DUPLICATE` khi có. Đã nghiên cứu SERP TOP 1–5, AI Overview khi có thể; không bịa dữ liệu.
- [ ] Đã hoàn thành bài 3.000–4.000 từ, SEO/GEO, hình ảnh theo yêu cầu.
- [ ] Đã hoàn thành Quality Gate và báo cáo đúng trạng thái.
- [ ] Writer không tự đăng/cập nhật Production. Nếu được phép Publisher Preview Draft thì chỉ tạo một bản nháp `status=draft`, xác minh ID/trạng thái và giữ nguyên các cảnh báo QA; không Publish.


## BƯỚC 11 – TÙY CHỌN: TẠO BẢN NHÁP TRÊN WORDPRESS ĐỂ DUYỆT TRỰC TIẾP

**Mục tiêu:** Người quản lý xem bài trực tiếp trong wp-admin/Preview của FUWA3E, không cần xuất bản công khai. **Đây là giai đoạn Publisher Preview Draft riêng, không phải hoạt động viết bài của SEO Writer.** Chỉ làm nếu **prompt hiện tại** nói rõ cần tạo WordPress Draft cho **một Mã bài cụ thể**. Nếu chỉ yêu cầu test Writer/bản thảo cục bộ thì **không chạy Bước 11**.

### Điều kiện bắt buộc trước khi có một request ghi

1. Đã đọc Skill và quy trình hiện hành, có `DRAFT.md`, `QA_REPORT.md`, `DUPLICATE_CHECK.md` cho đúng Mã bài. Không tạo Post nếu `BLOCKED_DUPLICATE_FOCUS_KEYWORD` đã xác minh, không có bản thảo đáng tin cậy, hoặc đang có lỗi an toàn/copyright nghiêm trọng. **`REVIEW_NEAR_DUPLICATE`, `NEEDS_FOCUS_KEYWORD_VERIFICATION` và `IMAGE_NEEDS_REVIEW` có thể cho phép một Draft để người quản lý xem**, nhưng phải giữ nguyên cảnh báo: Draft **không phải** sự chấp thuận xuất bản và không được gắn `READY_FOR_PUBLISHER`.
2. Xác minh rõ site đích là `https://fuwa.com.vn` (không phải staging) và tài khoản WordPress có quyền tạo Draft. Trước khi POST, xác nhận người dùng đã ủy quyền **một Post dạng Draft trên Production**. Không suy đoán quyền từ việc đọc GET đơn thuần.
3. Kiểm tra cấu hình an toàn của mã dự án. Nếu `DRY_RUN=true`, chốt ghi Production, thiếu quyền/credential, không hỗ trợ publisher hoặc các biện pháp bảo vệ đang chặn thao tác: **DỪNG và báo điều kiện cần người dùng xác nhận/cấu hình**. Tuyệt đối không sửa `.env`, `safety.py`, chốt bảo vệ hoặc làm đường vòng để cố POST.
4. Tìm Draft hiện có liên quan đúng Mã bài/slug/tựa đề trong WordPress và kết quả các lần thử trước. Không tạo thêm bản thứ hai nếu chưa chắc chưa tồn tại. Nếu đã có Draft, trả ID/link và yêu cầu người dùng quyết định trước khi sửa bản cũ. Tránh gọi POST lặp lại khi phản hồi mạng không chắc chắn.
5. Lấy category ID từ WordPress thực tế, kiểm tra đúng danh mục trong Content Plan. Không tự đoán category ID hoặc đổi danh mục. Chuẩn bị HTML nội dung sạch, không chèn H1 trùng với WordPress Title, giữ TOC/heading/links thực, không nhúng ảnh giả, shortcode lạ hoặc dữ liệu chưa kiểm chứng. Nếu ảnh chưa có, Draft có thể là **bản xem trước văn bản**, và phải ghi `IMAGE_NEEDS_REVIEW`.

### Một lần ghi có kiểm soát

6. Khi tất cả chốt ghi cho phép, sử dụng WordPress REST API đã xác thực với **`POST /wp-json/wp/v2/posts`**, payload **bắt buộc `status: "draft"`** và chỉ các trường cần thiết như `title`, `content`, `slug`, `categories` sau khi xác minh. **Không dùng `publish`, `future` hoặc sửa các Post hiện hữu**. Không sử dụng lệnh ghi khác để thử Rank Math, upload Media hay chỉnh `.htaccess`.
7. Kiểm tra response và xác minh lại bằng GET theo Post ID rằng **`status == "draft"`**, đúng tựa đề/nội dung/danh mục và không tạo trùng. Nếu không xác minh được, báo `WP_DRAFT_NOT_VERIFIED`; không tuyên bố thành công hoặc tự gọi POST lại.
8. Báo người dùng **Post ID, trạng thái Draft, link sửa trong admin** theo mẫu `https://fuwa.com.vn/wp-admin/post.php?post=<ID>&action=edit` chỉ khi API đã trả ID thật, và hướng dẫn dùng nút **Preview/Xem trước** trong WordPress. Đây không phải public URL; không tuyên bố đã Publish hay index.
9. Lưu báo cáo `WP_DRAFT_PREVIEW_REPORT.md` tại thư mục output của Mã bài. Ghi rõ các cờ QA còn mở (`REVIEW_NEAR_DUPLICATE`, `NEEDS_FOCUS_KEYWORD_VERIFICATION`, `IMAGE_NEEDS_REVIEW`...), các mục chưa cài Rank Math và ảnh chưa được upload. **Không tự thay đổi Excel, không đánh dấu `Đã đăng`, không kích hoạt lịch đăng.**

**Đầu ra:** `WP_DRAFT_CREATED` chỉ khi đã xác minh Draft thật; ngược lại `WP_DRAFT_BLOCKED`/`WP_DRAFT_NOT_VERIFIED` với nguyên nhân. Không có ngoại lệ tự Publish: muốn công khai phải có quy trình Publisher riêng, kiểm tra và yêu cầu rõ ràng của người dùng.

## PHỤ LỤC CẬP NHẬT — QUALITY GATE KẾT LUẬN VÀ RANK MATH

Phụ lục này được bổ sung sau toàn bộ quy trình hiện có. Không xóa, sửa, rút gọn hoặc thay thế nội dung cũ. Khi xử lý tác vụ mới, yêu cầu cập nhật mới nhất của chủ dự án được áp dụng; nếu có mâu thuẫn với nội dung cũ, phải ghi nhận mâu thuẫn trong báo cáo và không tự chỉnh dòng cũ.

### 1. Chuẩn Kết luận bắt buộc

- Kết luận phải là **một đoạn văn duy nhất, 70–110 từ**.
- Chỉ tóm tắt nội dung trọng tâm đã có trong bài; không thêm kiến thức, claim, luận điểm hoặc hướng dẫn mới; không lặp lại phần chuyên môn quá dài.
- Văn phong tự nhiên, dễ hiểu, đúng khách hàng mục tiêu.
- Không chứa CTA và không xuất hiện dòng `CTA:` trong nội dung bài viết. Nếu cần CTA theo brief hoặc quy tắc liên quan, đặt tại khu vực riêng bên ngoài Kết luận, không trộn vào đoạn Kết luận.

### 2. Quality Gate trước bàn giao

Writer phải kiểm tra và ghi PASS/FAIL/NOT_VERIFIED cho các điểm sau:

1. Có đúng một đoạn Kết luận hay không.
2. Số từ Kết luận có trong khoảng 70–110 hay không.
3. Kết luận có tóm tắt đúng các nội dung chính đã viết hay không.
4. Kết luận có thêm kiến thức mới hoặc diễn giải không cần thiết hay không.
5. Kết luận và toàn bài có CTA hoặc dòng `CTA:` hay không.

Nếu bất kỳ điểm bắt buộc nào không đạt, phải tự chỉnh Kết luận và chạy lại Quality Gate. Không báo QA PASS hoặc `READY_FOR_PUBLISHER` khi Kết luận chưa đạt.

### 3. Focus Keyword Rank Math — trách nhiệm Publisher

1. Đọc Focus Keyword từ đúng dòng `Mã bài` trong sheet `01_CONTENT_PLAN`; không lấy từ Mã bài khác, tiêu đề, slug hoặc nội dung để thay thế.
2. Bàn giao phải giữ mapping `Mã bài → Focus Keyword → WordPress Post ID`; trước ghi phải GET xác minh Post ID, loại Post và `status=draft`.
3. Core WordPress REST không mặc định expose/ghi Rank Math metadata. Publisher phải kiểm tra khả năng hỗ trợ thực tế; nếu chưa có, chỉ sử dụng private bridge đã được phê duyệt, không sửa Rank Math plugin và không tự cài bridge Production.
4. Chỉ gửi field `rank_math_focus_keyword` tới endpoint được allowlist, sau khi Safety gate riêng cho phép. Không ghi Product, Media, Post đã Publish, field khác, Publish hoặc Schedule.
5. Sau request, bắt buộc GET readback và đối chiếu với Content Plan. Chỉ báo `RANK_MATH_FOCUS_KEYWORD_VERIFIED` khi khớp thực tế; nếu bất kỳ bước nào lỗi hoặc chưa xác minh được, báo `RANK_MATH_FOCUS_KEYWORD_NOT_VERIFIED`, không retry mù và không báo thành công.
6. Luồng Production phải giữ `DRY_RUN=true`, dùng opt-in một lần cho đúng site/Post Draft/Mã bài, tối đa một request metadata trong một lần chạy; không thay đổi credential hoặc Safety chung.

## PHỤ LỤC CẬP NHẬT — ĐOẠN VĂN VÀ FOCUS KEYWORD TRONG SUBHEADING

Phụ lục này bổ sung bước kiểm tra cho mọi bài Agent 1; không xóa hoặc viết lại các bước hiện có. Quy tắc bắt buộc về Focus Keyword trong subheading làm rõ điều kiện “nếu tự nhiên” ở phần SEO on-page cũ.

### Khi viết và biên tập

- Mỗi đoạn văn trong Sapo, thân bài, Kết luận và FAQ nên tập trung vào một ý, thường có **2–3 câu** rồi xuống dòng.
- Tách hoặc viết lại đoạn có hơn 3 câu hoặc dài khoảng **trên 100 từ**. Chia tại điểm chuyển ý tự nhiên, không cắt máy móc.
- Mỗi bài phải có Focus Keyword của đúng Mã bài trong ít nhất một subheading **H2/H3/H4**, ưu tiên H2 khi phù hợp outline và Search Intent.
- Giữ đúng thứ tự từ và khoảng trắng của Focus Keyword từ Content Plan trong ít nhất một heading để Rank Math nhận diện. Không thay khoảng trắng trong cụm bằng dấu gạch nối, không chèn từ vào giữa, không đổi dữ liệu nguồn. Heading vẫn phải tự nhiên và phản ánh đúng nội dung mục.

### QA trước bàn giao

1. Rà các đoạn văn thuộc nội dung chính; ghi số câu và số từ của đoạn dài nhất. Sửa mọi đoạn vượt tiêu chí trên và kiểm tra lại.
2. Đối chiếu Focus Keyword với H2/H3/H4; ghi heading đáp ứng tiêu chí. Nếu chưa có, sửa heading phù hợp trước khi bàn giao.
3. Nếu còn đoạn quá dài hoặc không có subheading chứa Focus Keyword, đánh dấu `FAIL`/`NEEDS_REVISION`; Writer phải sửa và chạy lại QA. Không bàn giao `QA PASS` hoặc `READY_FOR_PUBLISHER` khi chưa đạt.

## PHỤ LỤC CẬP NHẬT — CHỌN ẢNH TỪ THƯ VIỆN CHUNG

1. Dùng thư viện dùng chung `D:\Codex\Project\AI SEO Agent\Content plant\Asset` cho mọi Mã bài; không yêu cầu người dùng chia ảnh thành thư mục riêng theo bài.
2. Lập chỉ mục và xem ảnh trực quan; đối chiếu nội dung ảnh với bài, SKU và placement H2/H3. Không chọn chỉ dựa vào tên file.
3. Ghi đường dẫn asset, Mã bài sử dụng, placement, ALT, Caption, kích thước, dung lượng và thông tin nguồn/quyền trong `IMAGE_MANIFEST.md`. Được tái sử dụng asset khi phù hợp với nhiều bài và phải ghi nhận từng lần dùng.
4. Không suy ra tính năng, SKU, chứng nhận hoặc bối cảnh thương hiệu vượt quá điều ảnh và nguồn xác minh được. Nếu không tìm được ảnh phù hợp hoặc không xác minh được quyền/claim thiết yếu, giữ `IMAGE_NEEDS_REVIEW` và nêu rõ phần còn thiếu.
5. Tuân thủ chuẩn ảnh hiện hành về tỷ lệ 1:1, WebP ưu tiên và dung lượng mục tiêu; không làm giảm khả năng đọc nhãn để đạt kích thước file. Việc chọn ảnh không tự cấp quyền upload Media hay cập nhật WordPress; mọi bước ghi Production vẫn phải theo Safety và Publisher Preview được ủy quyền.

## PHỤ LỤC CẬP NHẬT — BATCH DRAFT TOÀN CONTENT PLAN VÀ TỐI ƯU ẢNH

Phụ lục này bổ sung cách xử lý hàng loạt; giữ nguyên nguyên văn các bước cũ để truy vết. Với yêu cầu được ủy quyền rõ là xử lý toàn Content Plan, phụ lục này mở rộng Bước 11 từ một Mã bài sang danh sách Mã bài trong workbook. Đây chỉ là chế độ tạo/cập nhật Draft; không cho phép Publish, Schedule hoặc thay đổi Content Plan.

### A. Nạp danh sách và chạy Writer

1. Đọc động toàn bộ các dòng có Mã bài trong sheet `01_CONTENT_PLAN`; đối chiếu `02_OUTLINE_H2_H3` và `03_KEYWORD_MAPPING`. Không hard-code `POST-001`, Post ID hoặc số lượng bài.
2. Xử lý từng Mã bài trong Run riêng, tạo đủ các đầu ra quy định ở Bước 10. Writer tự chạy research, viết và Quality Gate cho từng bài; không yêu cầu chủ dự án gửi từng mã.
3. Trường tùy chọn còn trống, ví dụ Secondary Keywords, được ghi nhận là không được cung cấp; không tự đặt thêm. Thiếu dữ liệu bắt buộc, QA FAIL, duplicate Focus Keyword đã xác minh hoặc lỗi identity được báo riêng theo Mã bài.
4. Trước khi bắt đầu ghi Production, lập manifest batch với workbook/version, danh sách Mã bài, số bài, đường dẫn Run và trạng thái QA/ảnh. Batch preflight phải hoàn tất cho toàn danh sách trước request ghi đầu tiên. Không ghi nếu có lỗi chặn cấp batch như site/auth/category chưa xác minh, Safety không đạt hoặc mapping không duy nhất.

### B. Xác định Post và ghi Draft theo lô

1. Với mỗi mã, GET tìm bằng binding metadata `_fuwa3e_agent1_post_code`, sau đó đối chiếu thêm slug, title, Post type, category và status. Slug/title đơn lẻ không đủ chứng minh Post thuộc Mã bài.
2. Nếu có một Draft được xác minh khớp đúng mã, cập nhật Draft đó có kiểm soát; không tạo trùng. Nếu không có Post tương ứng, tạo một Post mới. Nếu có nhiều ứng viên, metadata sai/thiếu, Post đã Publish/Scheduled hoặc identity mâu thuẫn, dừng mã đó và báo; không sửa/xóa Post để dọn trùng.
3. Từng POST chỉ được gửi một lần. Khi timeout hoặc response mơ hồ, GET đối chiếu; tuyệt đối không retry POST. Sau mỗi item, xác minh readback trước khi chuyển item tiếp theo. Nếu batch dừng giữa chừng, lưu bảng tiến độ và chạy tiếp theo cơ chế idempotent, không lặp các item đã xác minh.
4. Batch Production cần một Safety gate riêng chỉ có hiệu lực trong tiến trình, ràng buộc chính xác site `https://fuwa.com.vn`, workbook/version hoặc hash, danh sách mã được duyệt, số lượng tối đa và thao tác Draft. Giữ nguyên `assert_write_allowed()`, gate đơn bài và `DRY_RUN=true`; không đặt biến opt-in trong `.env` và không bật quyền Publish, Schedule, Product, Delete hoặc endpoint ngoài allowlist.
5. Batch Preview không yêu cầu người dùng xác nhận từng bài. Một ủy quyền theo lô áp dụng cho đúng danh sách trong manifest; thay đổi danh sách/workbook cần preflight và opt-in mới. `REVIEW_NEAR_DUPLICATE`, `IMAGE_NEEDS_REVIEW` và các cảnh báo chưa được xác minh được giữ trong báo cáo, không làm bài thành `READY_FOR_PUBLISHER`.
6. Chỉ khi toàn bộ write/readback hoàn tất mới báo batch hoàn tất. Nếu một item lỗi sau khi các item trước đã xác minh, dừng phần còn lại, báo rõ từng Post đã hoàn tất/chưa hoàn tất và tiếp tục lần sau theo mapping đã xác minh. Không xóa bài đã tạo để giả lập rollback.

### C. Crop ảnh từ thư viện chung

1. Với mỗi Mã bài, chọn ảnh phù hợp từ `Content plant\Asset`, xem nội dung trực quan, giữ nguyên asset gốc và sao chép vào thư mục Run của bài.
2. Dùng `normalize_image_to_webp()` trong `image_pipeline.py` để crop vuông và nén bản phái sinh: tỷ lệ 1:1, ưu tiên 1000 × 1000 px hoặc 800 × 800 px nếu vẫn rõ, mục tiêu ≤100 KB, WebP.
3. Kiểm tra ảnh phái sinh sau xử lý. Crop phải giữ đúng chủ thể và không cắt logo, nhãn, chữ, chứng nhận, khuôn mặt hoặc chi tiết quan trọng. Không kéo giãn, ghép dựng hay chỉnh sửa làm sai bằng chứng. Nếu không có khung crop an toàn, không upload ảnh đó và ghi `IMAGE_NEEDS_REVIEW`.
4. Trong `IMAGE_MANIFEST.md`, ghi asset nguồn, file phái sinh, kích thước/dung lượng, crop, placement, ALT, Caption và nguồn/quyền. Chỉ dùng file phái sinh đã được kiểm tra trực quan trong Media Publisher.
5. Upload/attach Media là thao tác Production riêng, chỉ chạy khi có Safety opt-in theo batch, map đúng Draft đã xác minh và GET readback Featured Image/nội dung/ALT/Caption. Không coi chọn/crop ảnh cục bộ là bằng chứng đã upload thành công.

### D. Điều kiện triển khai

Quy tắc batch trong phụ lục này là quy trình mục tiêu; chỉ được dùng trên Production sau khi Batch Publisher và Safety gate tương ứng đã được triển khai, kiểm thử. Entry point hiện tại `run_agent1.py` chỉ nhận một `--post-code`; chưa hỗ trợ chạy cả Content Plan. Khi gate batch chưa có, tiếp tục dùng chế độ đơn bài an toàn và báo rõ, không tự lặp lệnh đơn bài để vượt giới hạn.

## PHỤ LỤC CẬP NHẬT — HOÀN TẤT PUBLISHER: RANK MATH, ẢNH VÀ KẾT LUẬN CUỐI BÀI

Phụ lục này chỉ bổ sung điều kiện cho giai đoạn Publisher sau Writer/QA; không thay thế quy tắc cũ, không cho phép Publish, Schedule, sửa Content Plan hoặc nới lỏng Safety.

### 1. Focus Keyword Rank Math là điều kiện bắt buộc của run Publisher đầy đủ

1. Khi người dùng ủy quyền tạo/cập nhật Draft **kèm hoàn tất SEO metadata**, Publisher phải chạy với `--require-rank-math`. Flag này phải kiểm tra opt-in Rank Math hợp lệ **trước request ghi Draft đầu tiên**; nếu chưa có `PRODUCTION_RANK_MATH_DRAFT_ONLY=true`, site/mã bài không khớp hoặc giới hạn không bằng một, dừng trước khi tạo/sửa Draft.
2. Sau khi Draft được GET xác minh đúng `Mã bài → Post ID → slug → title → status=draft`, chỉ được gửi một POST tới private bridge allowlist cho đúng field `rank_math_focus_keyword`. Giá trị phải đọc động từ đúng dòng Content Plan; không suy ra từ nội dung, title hoặc slug.
3. Bắt buộc GET readback Bridge sau POST. Chỉ coi run Publisher đầy đủ là hoàn tất khi nhận `RANK_MATH_FOCUS_KEYWORD_VERIFIED` và giá trị readback khớp chính xác Focus Keyword Content Plan.
4. Nếu Bridge/permission/binding/readback lỗi hoặc phản hồi không rõ, báo `RANK_MATH_FOCUS_KEYWORD_NOT_VERIFIED`, không retry POST, không báo hoàn tất SEO metadata và không đặt `READY_FOR_PUBLISHER`.
5. Gate Rank Math luôn là opt-in theo tiến trình, đúng một Mã bài và một request metadata. Không lưu opt-in trong `.env`, không ghi field Rank Math khác, không ghi Product/Media/Post Published và không đổi credential.

### 2. Chuẩn hiển thị ảnh trong WordPress

1. Mỗi ảnh do Media Publisher chèn phải dùng figure căn giữa (`wp-block-image aligncenter`); ảnh hiển thị giữa khung nội dung, không bám trái/phải.
2. Caption phải nằm ngay dưới ảnh, căn giữa và in nghiêng. ALT vẫn là thuộc tính mô tả kỹ thuật của ảnh; không thay ALT bằng caption hoặc nhồi Focus Keyword.
3. Vị trí ảnh phải lấy từ `IMAGE_MANIFEST.md` và được chèn sau Sapo hoặc đúng H2/H3 đã chỉ định. Sau upload phải GET readback để xác minh URL ảnh, ALT, Caption, Featured Image và nội dung figure/placement.
4. Không dùng CSS/theme toàn cục, không sửa Flatsome hoặc plugin để ép định dạng. Chỉ dùng markup figure của Post Draft đã xác minh; nếu WordPress sanitize mất căn giữa/caption in nghiêng, báo `MEDIA_PRESENTATION_NOT_VERIFIED` và không tự coi ảnh đạt.

### 3. Kết luận là section cuối tuyệt đối

1. `## Kết luận` phải là heading/section cuối của bài. Sau đoạn Kết luận chỉ được có khoảng trắng cuối file; không có H2/H3, CTA, FAQ, bảng, danh sách, ảnh, link, ghi chú hoặc đoạn văn bổ sung.
2. Không dùng `## Bước tiếp theo`, `## Liên hệ`, tiêu đề CTA hoặc bất kỳ section kết thúc nào sau Kết luận. Nếu brief yêu cầu hành động tiếp theo, thông tin đó phải được xử lý ở phần thân bài phù hợp hoặc báo mâu thuẫn với quy tắc này.
3. Quality Gate phải FAIL với mã `CONCLUSION_NOT_FINAL_SECTION` nếu phát hiện heading/section sau Kết luận. Writer phải xóa hoặc di chuyển phần sau Kết luận, rồi chạy lại QA; không sửa tiêu chí để đạt PASS.

### 4. Readback và trạng thái bàn giao

1. Báo cáo Publisher phải ghi rõ riêng: Post ID, status Draft, slug, category, content QA, số ảnh/Featured Image, trạng thái trình bày ảnh, Focus Keyword yêu cầu và Focus Keyword readback thực tế.
2. `DRAFT_PREVIEW_ONLY` không đồng nghĩa `READY_FOR_PUBLISHER`. Bất kỳ lỗi Focus Keyword, trình bày ảnh, duplicate/overlap hoặc QA nào còn mở phải giữ nguyên trạng thái cảnh báo.

## PHỤ LỤC VẬN HÀNH — MỘT AGENT XỬ LÝ TOÀN BỘ CONTENT PLAN

Phụ lục này bổ sung trách nhiệm vận hành của Agent 1 và giữ nguyên các bước, gate và giới hạn bảo vệ đã có.

### A. Trách nhiệm end-to-end

1. Agent 1 là tác nhân thống nhất cho luồng **Writer → QA → Image Pipeline → Publisher**. Khi nhận một lệnh xử lý theo lô, Agent 1 tự đọc Content Plan, tự viết các bài còn thiếu, tự chạy QA và tự chuyển bài đạt điều kiện sang Publisher; không yêu cầu chủ dự án cung cấp từng bản thảo hoặc từng Post ID.
2. Một DRAFT/QA/HANDOFF chưa tồn tại chỉ là trạng thái công việc chưa hoàn tất của Agent 1. Agent phải tự tạo trong cùng Run, trừ khi thiếu dữ liệu bắt buộc, không xác minh được nguồn/asset, không có quyền hoặc Safety/technical preflight thất bại.
3. Nếu người dùng không nêu danh sách giới hạn, phạm vi là toàn bộ Mã bài đang có trong `01_CONTENT_PLAN`. Không hard-code `POST-001`, số lượng bài hoặc Post ID.
4. Batch phải dùng entry point dùng chung và manifest riêng. Không dùng vòng lặp thủ công các lệnh đơn bài để né giới hạn một request hoặc một opt-in.

### B. Lệnh “viết và đưa lên WordPress”

1. Agent phải tự hoàn tất Writer, Quality Gate, Image Pipeline, Rank Math và identity mapping cho từng Mã bài trước khi ghi Production.
2. Batch preflight phải kiểm tra toàn bộ danh sách trước request ghi đầu tiên. Mỗi bài phải có DRAFT, QA, slug, category, Focus Keyword và phương án Media tương ứng; lỗi của bài nào phải được ghi theo bài đó.
3. Bài QA FAIL phải được Writer sửa và chạy lại. Không chuyển lỗi nội dung, duplicate identity, category, quyền, mapping hoặc Safety thành cảnh báo không chặn.
4. Sau khi các bài đạt điều kiện, Publisher tự tạo/cập nhật đúng Draft hoặc lên lịch theo operation được phê duyệt, rồi GET readback cho từng bài. Người dùng không phải thực hiện thao tác lặp lại cho từng Mã bài.

### C. Schedule Production an toàn

1. Lên lịch là operation riêng, không dùng gate tạo Draft, gate cập nhật Draft hoặc gate Rank Math để thay thế. Cần có `PRODUCTION_SCHEDULE_ONLY` và Batch Schedule Safety Gate riêng, chỉ có hiệu lực trong tiến trình.
2. Chỉ gửi `status=future` với ngày/giờ lấy đúng từ Content Plan; trước đó phải xác minh `Mã bài → Post ID → post type → slug → category → status=draft → quyền chỉnh sửa`.
3. Sau request phải GET xác minh `status=future`, ngày/giờ, slug, category, content, Media, Featured Image, binding Agent 1 và Focus Keyword. Timeout/response không rõ chỉ được GET kiểm tra, không retry POST.
4. Ngày đã qua là lỗi chặn của Mã bài đó. Không tự Publish, không tự đổi ngày và không sửa Content Plan. Báo rõ ngày đã qua để chủ dự án quyết định ngày mới.
5. Schedule không được áp dụng cho Post đã Publish, Post ngoài Agent 1, Product, Media hoặc Post có identity mâu thuẫn. Không tạo bản trùng.

### D. Tiêu chí báo cáo batch

Báo cáo cuối phải có bảng cho mọi Mã bài: Writer/QA, warning, ảnh/Media, Focus Keyword readback, Post ID, slug, category, status thực tế, ngày dự kiến/ngày thực tế, URL Editor và lỗi còn mở. Chỉ báo batch hoàn tất khi từng bài đã có readback tương ứng; nếu dừng giữa chừng phải phân biệt rõ `COMPLETED`, `BLOCKED` và `NOT_STARTED`.

## PHỤ LỤC LÀM RÕ — CÔNG KHAI THEO LỊCH CONTENT PLAN

1. “Công khai theo lịch” không phải là Publish ngay. Publisher phải gửi Post với `status=future`/Scheduled và để WordPress tự công khai khi tới thời điểm đã đặt.
2. Ngày/giờ lập lịch phải được lấy từ đúng dòng Mã bài trong Content Plan. Nếu workbook chỉ có ngày, không được tự suy đoán giờ; chỉ dùng giờ mặc định đã được cấu hình và ghi vào manifest, nếu chưa có thì dừng với lỗi thiếu cấu hình giờ.
3. Sau khi ghi, GET readback bắt buộc phải xác minh `status=future`, ngày/giờ, Mã bài, Post ID, slug, category, nội dung, Media, Featured Image và Focus Keyword. Chỉ sau readback mới báo `SCHEDULED_VERIFIED`.
4. Ngày kế hoạch đã qua phải trả `BLOCKED_PAST_SCHEDULE_DATE`. Không gửi ngày quá khứ, không đổi thành `publish`, không tự đổi ngày và không sửa Content Plan.
5. Schedule Production cần Safety Gate riêng, ví dụ `PRODUCTION_SCHEDULE_ONLY=true`, opt-in đúng site, đúng workbook/manifest, đúng danh sách Mã bài và giới hạn request. Gate tạo Draft, gate update Draft hoặc gate Rank Math không được dùng thay thế.
6. Với Content Plan hiện hành chỉ có ngày, mặc định runtime là `--schedule-time 09:00` theo múi giờ WordPress. Giá trị có thể đổi qua tham số runtime, phải được hash trong manifest và không được ghi đè Content Plan.

## PHỤ LỤC LÀM RÕ — PUBLISH NGAY BÀI ĐÃ QUÁ NGÀY

1. Khi lệnh hiện tại xác nhận rõ “bài đã qua ngày Publish ngay”, Mã bài có ngày Content Plan nhỏ hơn ngày hiện tại được xử lý bằng `status=publish`. Đây là operation riêng, không dùng gate Schedule hoặc gate Draft để thay thế.
2. Chỉ áp dụng quyền này cho các Mã bài quá hạn nằm trong manifest batch. Bài có ngày tương lai vẫn phải giữ `status=future`; không Publish sớm, không tự đổi ngày và không sửa Content Plan.
3. Trước Publish phải hoàn tất Writer, QA, Media/Featured Image theo phạm vi được duyệt, Rank Math readback, xác minh identity `Mã bài → Post ID → post type → slug → category → status`, quyền và duplicate. Bất kỳ lỗi chặn nào phải dừng đúng Mã bài.
4. Nếu có Draft đúng binding, chỉ chuyển Draft đó sang Publish. Nếu chưa có Post, chỉ tạo Publish sau khi Publish Safety Gate xác minh đúng mã, payload, site và giới hạn request. Không sửa Post đã Publish không thuộc đúng Mã bài và không tạo bản trùng.
5. Sau request phải GET readback xác minh `status=publish`, ngày, title, slug, category, content, Media, Featured Image, binding Agent 1 và Focus Keyword. Timeout/response không rõ chỉ GET, không retry POST.
6. Cần opt-in theo tiến trình, ví dụ `PRODUCTION_PUBLISH_PAST_DUE_ONLY`, đúng site, workbook/manifest, danh sách Mã bài quá hạn và giới hạn request. Không lưu quyền Publish thường trực và không nới lỏng `assert_write_allowed()` cho các operation khác.

## PHỤ LỤC BẮT BUỘC — TRIỂN KHAI BATCH WRITER → BATCH PUBLISHER

1. Khi nhận một lệnh cho toàn Content Plan, Batch Writer phải tự tạo toàn bộ package còn thiếu cho từng Mã bài: nghiên cứu, Outline, DRAFT, duplicate check, claims/sources, image brief/manifest, QA và handoff. Không yêu cầu chủ dự án cung cấp từng bài hoặc tự chạy từng mã.
2. Batch Writer phải chạy Quality Gate và tự sửa mọi bài FAIL trước handoff. Thiếu source/asset/quyền thực sự là lỗi `BLOCKED` theo Mã bài; không thay bằng nội dung suy đoán hoặc asset giả.
3. Batch Publisher chỉ chạy sau preflight của toàn danh sách. Thứ tự bắt buộc: identity/duplicate/category → Draft create/update → Media upload/attach/readback → Rank Math write/readback → Publish quá hạn hoặc Schedule tương lai → final GET readback.
4. Batch Draft, Batch Media, Batch Rank Math, Batch Schedule và Batch Publish quá hạn đều cần Gate riêng nhưng phải cùng ràng buộc site, manifest hash, danh sách Mã bài, số request tối đa, `DRY_RUN=true` và không retry POST mơ hồ.
5. Không báo hoàn tất hoặc yêu cầu người dùng thao tác thủ công từng Mã bài khi một module Agent còn thiếu. Agent phải hoàn thiện module thiếu, kiểm thử cục bộ rồi mới bắt đầu batch Production.

## PHỤ LỤC KHÔNG HỎI LẠI — TỰ HOÀN TẤT TOÀN CONTENT PLAN

1. Sau khi đã có ủy quyền xử lý toàn Content Plan, Mã bài thiếu DRAFT/QA/ảnh/Post là task nội bộ của Agent. Agent phải tự viết, kiểm tra, chuẩn bị và upload theo thứ tự workflow, không yêu cầu chủ dự án gửi từng bài hoặc xác nhận lặp lại.
2. Agent chỉ được dừng batch khi một điều kiện nằm ngoài phạm vi tự xử lý đã được kiểm tra đầy đủ, gồm quyền WordPress, endpoint, credential, dữ liệu nguồn bắt buộc hoặc lỗi Safety. Khi đó phải ghi đúng Mã bài, bước, bằng chứng và lỗi; không chuyển phần việc Writer/QA/Media/Publisher thông thường cho người dùng.
3. Khi một module chưa tồn tại, Agent phải bổ sung, kiểm thử cục bộ rồi tiếp tục workflow. Không báo thiếu module như một kết quả cuối cùng nếu module đó có thể triển khai trong dự án.

## PHỤ LỤC VẬN HÀNH — KIỂM SOÁT BỐN ẢNH H2, ẢNH ĐẠI DIỆN VÀ THƯƠNG HIỆU

1. Ở bước Image Pipeline, Writer lập `IMAGE_MANIFEST.md` có đúng bốn dòng `READY` cho `H2.1`–`H2.4`. Batch Publisher chỉ nhận Media plan có đủ bốn placement này và phải chèn ảnh ngay sau đúng H2 tương ứng. Ảnh `H2.1` được dùng làm Featured Image.
2. Trước Media write, Batch Writer/Pipeline kiểm tra Featured asset của mọi bài cùng danh mục trong phạm vi batch và các binding đã biết. Nếu trùng nguồn ảnh hoặc trùng nội dung hình ảnh, dừng bài sau với `FEATURED_IMAGE_DUPLICATE_IN_CATEGORY`; không lách bằng filename hoặc Media ID mới.
3. Sau Media write, GET readback phải xác nhận bốn figure, placement, ALT, Caption, Featured Image và content. Nếu chỉ có một ảnh, thiếu H2, hoặc Featured Image không khớp `H2.1`, trạng thái là `MEDIA_NOT_VERIFIED`, không đủ điều kiện bước kế tiếp.
4. Quality Gate quét phần nội dung hiển thị để bảo đảm tên thương hiệu là `FUWA3E`; bỏ qua URL, slug, tên file và canonical Focus Keyword metadata. Dạng `Fuwa3e`/`fuwa3e` trong nội dung hiển thị là lỗi `BRAND_CAPITALIZATION_MUST_BE_FUWA3E`; Writer phải sửa và QA lại.
5. Các Post đã lên lịch hoặc đã Publish không được sửa ảnh/nội dung chỉ vì quy tắc mới. Mọi sửa chữa Production cần một operation update riêng, Safety opt-in hẹp, identity/readback và phê duyệt đúng phạm vi.

## PHỤ LỤC QUY TRÌNH — SCHEDULED MEDIA UPDATE

1. Khi phát hiện bài `future` thiếu ảnh, tạo manifest riêng cho operation `Scheduled Media Update`, bao gồm đúng các Mã bài cần sửa, hash Content Plan và giới hạn request. Không tạo Post mới.
2. Preflight GET toàn bộ danh sách: xác minh Post ID, mã bài binding, post type, title, slug, category, status `future`, ngày/giờ Content Plan và content hiện tại. Nếu một bài không đạt, dừng toàn operation trước khi ghi.
3. Lấy content hiện tại từ WordPress làm nền để bảo toàn phần chữ. Chỉ thay figure ảnh do Agent 1 quản lý và chèn đủ ảnh theo `IMAGE_MANIFEST.md`; không tự ghi đè bản thảo mới vào Post đã lên lịch.
4. Dùng gate riêng `PRODUCTION_SCHEDULED_MEDIA_ONLY`, chỉ cho phép các operation `upload`, `content`, `attach` tới HTTPS `fuwa.com.vn`, đúng danh sách Mã bài và đúng Post ID đã preflight. Không cho phép `status`, `date`, title, slug, category, Rank Math hoặc Delete.
5. Giới hạn tối đa sáu write/Post cho upload, content và attach; timeout hoặc kết quả không rõ chỉ GET xác minh, không retry POST. Sau mỗi Post phải GET xác nhận status, ngày, số figure, Featured Image và nội dung ảnh.
6. Báo cáo phải phân biệt `LOCAL_PACKAGE_VERIFIED` với `PRODUCTION_READBACK_VERIFIED`. Chỉ trạng thái thứ hai mới được nói rằng ảnh đã được sửa trên website.

## PHỤ LỤC QUY TRÌNH — AUDIT VÀ SỬA INTERNAL LINK

1. Sau khi có Post ID/category mapping, Writer/Publisher phải GET content của toàn bộ danh sách trong phạm vi. Trích tất cả anchor cùng domain, phân biệt anchor TOC `#...` với Internal Link tới URL thật.
2. Với mỗi URL thật, GET/đối chiếu target Post và category ID. Link không phải Post Agent 1, link khác category, link tự trỏ, link không thuộc relationship map hoặc link lặp trong cùng bài đều là lỗi chặn.
3. Khi tạo bài mới, relationship map lấy từ các Post cùng category đã xác minh; không dùng URL Product/Page để thay thế khi thiếu Post phù hợp. Internal Link không đủ điều kiện thì bỏ, không bịa thêm.
4. Khi sửa Production, chạy toàn bộ preflight trước request ghi đầu tiên. Operation chỉ gửi `content`, giữ nguyên status/ngày/title/slug/category/Media/Rank Math; timeout hoặc phản hồi không rõ chỉ GET kiểm tra, không retry POST.
5. Sau ghi, GET readback từng Post và kiểm tra lại toàn bộ policy. Chỉ báo `INTERNAL_LINK_REPAIR_VERIFIED` khi không còn lỗi cùng danh mục, liên quan và trùng URL; báo cáo phải tách rõ lỗi trước sửa và kết quả sau sửa.
