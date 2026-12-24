# QUY TẮC VIẾT BACKLINK SOCIAL — FUWA3E

**Phiên bản:** 1.0 — 15/12/2026 · **Quyết định:** D-0044 (anh Hiệp duyệt 6 điểm ngày 15/12/2026)
**Áp dụng cho:** Tumblr, Threads, LinkedIn (đang dùng); Pinterest, BAND (khi được duyệt app).
**Skill dùng tài liệu này:** S05 `content-angle-planning`, S06 `pinterest-content`, S07 `linkedin-content`,
S08 `threads-content`, S10 `tumblr-content`, S11 `band-content`, S14 `backlink-entity-qa`.

## 0. Hiểu đúng về backlink social

- Phần lớn link trên mạng xã hội là `nofollow`/`ugc`. Google nói các link này "thường không được theo",
  nên backlink social **không truyền sức mạnh xếp hạng trực tiếp**.
- Giá trị thật: (1) tín hiệu **thực thể thương hiệu** FUWA3E xuất hiện nhất quán ở nhiều nơi,
  (2) giúp Google **phát hiện** URL trên fuwa.com.vn, (3) **traffic thật** từ người đọc.
- Không bao giờ ghi/hứa trong bài, sheet hay báo cáo rằng link là dofollow, đã index hay giúp lên top
  khi chưa có bằng chứng kiểm tra thật.

Nguồn Google: Link best practices, Spam policies (Link spam, Scaled content abuse),
Qualify outbound links, Organization structured data (`sameAs`).

## 1. Đầu vào bắt buộc trước khi viết

1. Một dòng trong sheet `GOP_URL`: MÃ BÀI, URL đã `URL_VERIFIED`, danh sách từ khóa cùng URL (volume · TOP).
2. **Đọc bài gốc** trên fuwa.com.vn (GET/đọc trang) và ghi 3–5 ý chính của bài gốc vào ghi chú.
   Không đọc được bài gốc thì dừng, trạng thái `BLOCKED_SOURCE_NOT_READ`.
3. Dữ kiện thương hiệu/sản phẩm chỉ lấy từ trang fuwa.com.vn đã đọc (tên, thành phần, công dụng mô tả,
   nơi sản xuất). Không tự thêm số liệu.
4. Lịch sử: các dòng đã đăng cùng MÃ BÀI trong `KIEM_SOAT_BACKLINK` (góc nhìn, anchor đã dùng).

## 2. Góc nhìn riêng so với bài gốc (bắt buộc)

- Bài backlink phải **có giá trị riêng nếu bỏ link đi**. Không tóm tắt, diễn đạt lại hay cắt ngắn bài gốc.
- Không dùng lại tiêu đề bài gốc; không lặp lại dàn ý của bài gốc.
- Chọn 1 trong các kiểu góc nhìn, khác với ý chính bài gốc đã ghi ở bước 1:
  1. Checklist / các bước làm thực tế
  2. Sai lầm thường gặp và cách tránh
  3. Tình huống cụ thể (đối tượng, mùa, chất liệu, không gian sống)
  4. Hỏi đáp nhanh 3–5 câu người dùng hay hỏi
  5. So sánh lựa chọn (không chê thương hiệu khác, không "số 1")
  6. Câu chuyện thương hiệu / quy trình làm sản phẩm (chỉ dùng dữ kiện đã xác minh)
  7. Mẹo tiết kiệm, bảo quản, dùng lâu bền
- **Góc nhìn phải bám chủ đề chính của bài đích và ý định tìm kiếm của từ khóa** (D-0052). "Khác bài gốc"
  nghĩa là khác **cách trình bày** (checklist, sai lầm, hỏi đáp, tình huống...) trên **cùng chủ đề**, không phải
  lấy một ý phụ của trang làm chủ đề bài. Trước khi viết, ghi 1 dòng: "Chủ đề chính: ... · Từ khóa muốn tìm: ...";
  câu mở, các ý và câu dẫn link đều phải phục vụ chủ đề đó, để người bấm link thấy đúng thứ bài hứa.
  Ví dụ sai: ENT-008 (tự làm nước rửa chén thiên nhiên, không hại da tay) lại viết về máy rửa chén — đã xóa, đăng lại 17/12/2026.
- **Cùng MÃ BÀI, mỗi nền tảng một góc khác nhau.** Cùng MÃ BÀI ở tháng sau không lặp góc đã dùng.
- Ghi góc đã chọn vào cột GHI CHÚ của dòng trong `KIEM_SOAT_BACKLINK`.

## 3. Anchor text và vị trí link

**Mục tiêu:** Google hiểu bài đích nói về từ khóa nào, nhưng hồ sơ anchor tự nhiên, không bị coi là
nhồi từ khóa (vi phạm Link spam).

| Loại | Tỷ lệ mục tiêu | Ví dụ (ENT-001) |
|---|---|---|
| **A — Từ khóa** (đúng hoặc biến thể gần, lấy từ `GOP_URL`) | ~30% | "nước giặt đồ lót" |
| **B — Thương hiệu / sản phẩm** | ~40% | "nước giặt đồ lót FUWA3E", "FUWA3E" |
| **C — Tự nhiên / mô tả / URL** | ~30% | "cách chọn nước giặt cho đồ ren", "fuwa.com.vn" |

Quy tắc:
1. Mỗi bài **đúng 1 link** tới URL bài đích. Không link ngoài khác, không link rút gọn.
2. Phân loại anchor theo nền tảng (mặc định, ghi ở cột LOẠI ANCHOR):
   - **Tumblr = A** (nền tảng duy nhất cho gắn link vào chữ). Dùng từ khóa có volume cao nhất của URL
     ở lần đầu; các lần sau xoay vòng các từ khóa còn lại.
   - **Threads = B**, **LinkedIn = C**, **Pinterest = A** (tiêu đề Pin), **BAND = B**.
   - Khi một URL có nhiều backlink hơn, tiếp tục xoay vòng A → B → C để giữ tỷ lệ chung.
3. Nền tảng không gắn link vào chữ (Threads, LinkedIn, Pinterest, BAND): "anchor" là **câu dẫn ngay trước
   URL**, chứa cụm anchor theo loại đã chọn, rồi mới tới URL. Ví dụ:
   "Thông tin chi tiết về nước giặt đồ lót FUWA3E: https://fuwa.com.vn/...".
4. Link phải có **ngữ cảnh**: câu xung quanh nói rõ người đọc nhận được gì khi bấm.
5. Không dùng anchor chung chung ("bấm vào đây", "xem thêm") và không để trống.
6. Mật độ từ khóa chính: bài ngắn (Threads, Pinterest) tối đa 2 lần; LinkedIn, BAND tối đa 3 lần;
   Tumblr tối đa 4 lần, trong đó có 1 lần ở tiêu đề. Biến thể tự nhiên được khuyến khích.

## 4. Đồng nhất thương hiệu (thực thể)

- Viết **FUWA3E** (in hoa) khi nói về thương hiệu; công ty là **Fuwa Biotech**; nhà máy ở **Thanh Hóa**.
- Mỗi bài nhắc thương hiệu ít nhất 1 lần một cách tự nhiên (không cần lặp ở mọi câu).
- Giọng: Tumblr, Threads, BAND xưng "mình"/"bạn"; LinkedIn xưng "chúng tôi" (Fuwa Biotech).
- Website khai báo các tài khoản mạng xã hội trong schema Organization (`sameAs`) qua Rank Math —
  xem `docs/platform_policies/HUONG_DAN_SAMEAS_RANK_MATH.md`.

## 5. Nội dung bị cấm

- Tuyên bố y tế/kháng khuẩn theo % ("diệt 99% vi khuẩn"), chữa bệnh, "an toàn tuyệt đối", "không hóa chất",
  chứng nhận chưa xác minh, "số 1", chê hoặc so sánh hạ thấp thương hiệu khác.
- Số liệu không có nguồn; câu chuyện hay lời chứng thực khách hàng tự bịa.
- Văn mẫu sáo rỗng kiểu AI ("Trong thế giới hiện đại ngày nay...", "Hãy cùng khám phá..."),
  đoạn chỉ để nhồi từ khóa.
- Đăng hàng loạt bài na ná nhau (Scaled content abuse). Hai bài cùng MÃ BÀI không được trùng câu mở,
  dàn ý hay ví dụ.

## 6. Nhịp đăng

- Tối đa mỗi ngày: Tumblr 2 bài, Threads 2 bài, LinkedIn 1 bài (Pinterest, BAND chốt khi kết nối).
- Đăng trong 1 phiên mỗi ngày lúc 9:00 sáng giờ VN (D-0048). Trong phiên, các bài cách nhau khoảng 5 phút và xen kẽ nền tảng (Tumblr → Threads → LinkedIn → Tumblr → Threads), để một tài khoản không đăng 2 bài liền nhau.
- Các bài cùng MÃ BÀI không đăng cùng ngày.
- Không tự động like, follow, reply, repost. Không đăng lại bài đã xóa.
- Từ 16/12/2026 (D-0050): lượt chạy tự động 09:00 được đăng các dòng đến lịch trong ngày mà không cần duyệt từng bài, với điều kiện đạt đủ mọi quy tắc trong file này (quy trình: `QUY_TRINH_CHAY_HANG_NGAY.md`). Ngoài lượt đó, bài vẫn phải qua duyệt của anh Hiệp.

## 7. Theo dõi index

- Sau 7 ngày và 14 ngày kể từ ngày đăng: tìm `site:<nền tảng> "<câu đặc trưng trong bài>"` trên Google.
- Ghi vào cột **ĐÃ INDEX?**: `Chưa kiểm tra` → `Đã index (dd/mm)` / `Chưa index (dd/mm)`.
- Không coi "chưa index" là lỗi của bài; ghi nhận để rút kinh nghiệm theo nền tảng.

## 8. Tóm tắt theo nền tảng (chi tiết trong từng skill)

| Nền tảng | Độ dài | Cấu trúc | Link | Anchor mặc định |
|---|---|---|---|---|
| Tumblr | 450–800 từ | Tiêu đề chứa từ khóa, 3–5 mục H2, kết bằng câu hỏi; 4–6 tag | Link trong đoạn 2–4, gắn vào chữ | A |
| Threads | 300–480/500 ký tự | Dòng mở ≤ 80 ký tự, 2–4 ý ngắn, câu dẫn + URL cuối | URL cuối + thẻ xem trước | B |
| LinkedIn | 900–1.500 ký tự | 2 dòng đầu là "móc" (trước "xem thêm"), vấn đề → kinh nghiệm → 3 ý → CTA | 1 URL cuối + thẻ bài viết | C |
| Pinterest | Tiêu đề ≤ 100, mô tả 250–500 ký tự | Ảnh dọc 2:3 có ALT, board theo danh mục | Trường link của Pin | A |
| BAND | 800–1.500 ký tự | Mở bằng câu hỏi cho cộng đồng, chia sẻ kinh nghiệm | 1 URL cuối | B |

## 9. Checklist QA trước khi gửi duyệt

- [ ] Đã đọc bài gốc, ghi 3–5 ý chính; góc nhìn khác bài gốc và khác các bài cùng MÃ BÀI.
- [ ] Góc nhìn bám chủ đề chính của bài đích và ý định của từ khóa, không lấy ý phụ làm chủ đề.
- [ ] Bài vẫn hữu ích nếu bỏ link.
- [ ] Đúng 1 link tới URL `URL_VERIFIED`; loại anchor đúng theo nền tảng; có câu ngữ cảnh.
- [ ] Mật độ từ khóa trong giới hạn; không câu cấm; FUWA3E viết đúng.
- [ ] Đúng giới hạn ký tự/độ dài của nền tảng (script đếm thật).
- [ ] Dữ kiện sản phẩm khớp trang fuwa.com.vn.
- [ ] Ghi góc nhìn, loại anchor, anchor thực tế vào sheet.
