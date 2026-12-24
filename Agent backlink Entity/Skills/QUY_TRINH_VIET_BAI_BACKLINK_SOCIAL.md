# QUY TRÌNH VIẾT VÀ ĐĂNG BACKLINK SOCIAL — FUWA3E

**Phiên bản:** 1.0 — 15/12/2026 · **Quyết định:** D-0044, D-0045
**Bắt buộc đọc trước mỗi lần viết:** file này, `QUY_TAC_VIET_BACKLINK_SOCIAL.md` và file nền tảng trong
`Skills/platforms/` (TUMBLR, THREADS, LINKEDIN, PINTEREST, BAND).
**Sổ điều khiển:** `Quản lý backlink/Quản lý backlink Entity/Tháng 12-2026/Quản lý backlink Entity.xlsx`

```
Skills/
├── QUY_TRINH_VIET_BAI_BACKLINK_SOCIAL.md   ← file này (các bước)
├── QUY_TAC_VIET_BACKLINK_SOCIAL.md         ← quy tắc chung (góc nhìn, anchor, thương hiệu, cấm)
├── platforms/                              ← quy tắc riêng từng nền tảng
├── claude_skill/social-backlink-writer/    ← bản skill cho Claude Code (.claude/skills)
└── skill_registry.yaml
```

## BƯỚC 1 — Chọn việc của ngày

1. Mở sheet `KIEM_SOAT_BACKLINK`, lọc các dòng có **NGÀY GIỜ DỰ KIẾN** là hôm nay và **TRẠNG THÁI** = `Chờ viết`.
2. Không làm trước bài của ngày sau, trừ khi anh Hiệp yêu cầu rõ.
3. Với mỗi dòng: lấy MÃ BÀI, NỀN TẢNG, URL, TỪ KHÓA, LOẠI ANCHOR.

## BƯỚC 2 — Kiểm tra bài đích

1. Tìm MÃ BÀI trong `GOP_URL`: URL phải `URL_VERIFIED`, lấy danh sách từ khóa cùng URL (volume · TOP).
2. Đọc lại trang trên fuwa.com.vn (trang phải mở được, canonical khớp). Lỗi thì ghi `Lỗi` + lý do ở GHI CHÚ, dừng dòng đó.
3. Ghi 3–5 ý chính của bài gốc (nháp, không đưa vào bài).

## BƯỚC 3 — Chọn góc nhìn

1. Theo mục 2 của `QUY_TAC`: chọn 1 trong 7 kiểu, khác cách trình bày của bài gốc nhưng bám đúng chủ đề chính
   của bài đích và ý định của từ khóa (D-0052).
2. Xem các dòng cùng MÃ BÀI đã viết/đăng: không lặp góc nhìn, câu mở, ví dụ.

## BƯỚC 4 — Chọn anchor

1. Loại anchor lấy từ cột LOẠI ANCHOR (mặc định Tumblr A, Threads B, LinkedIn C, Pinterest A, BAND B).
2. Loại A: dùng TỪ KHÓA của dòng (từ khóa cùng URL, xoay vòng). Loại B: thương hiệu + sản phẩm. Loại C: mô tả tự nhiên.
3. Ghi anchor dự kiến vào cột ANCHOR THỰC TẾ sau khi viết xong.

## BƯỚC 5 — Viết bài

1. Theo file nền tảng trong `Skills/platforms/` (độ dài, cấu trúc, vị trí link, giọng văn).
2. Dữ kiện sản phẩm chỉ lấy từ trang fuwa.com.vn đã đọc. Không dùng câu bị cấm (mục 5 `QUY_TAC`).
3. Tạo file gói bài `outputs/approved_posts/<MÃ BÀI>.json` theo mẫu ở cuối file này
   (mỗi MÃ BÀI một file; nền tảng nào chưa tới lịch thì chưa đưa vào file).

## BƯỚC 6 — QA

1. Chạy xem trước: `python scripts/publish_approved.py outputs/approved_posts/<MÃ BÀI>.json`
   (kiểm tra giới hạn ký tự, đúng 1 link, link chỉ trỏ bài đích).
2. Tự kiểm checklist mục 9 của `QUY_TAC`. Lỗi sửa được thì sửa và chạy lại; không sửa được thì `Lỗi` + lý do.
3. Đạt: đổi TRẠNG THÁI thành `Chờ duyệt`, ghi góc nhìn vào GHI CHÚ.

## BƯỚC 7 — Gửi anh Hiệp duyệt

1. Gửi nội dung từng bài (nền tảng, giờ dự kiến, anchor, số ký tự).
2. Chỉ khi anh Hiệp đồng ý rõ cho đúng MÃ BÀI đó mới sang bước 8. Lịch trong sheet **không** phải là phê duyệt.
3. Anh yêu cầu sửa thì sửa, chạy lại bước 6, gửi lại.

## BƯỚC 8 — Đăng

1. `python scripts/publish_approved.py outputs/approved_posts/<MÃ BÀI>.json --confirm <MÃ BÀI>` (chạy trên máy anh Hiệp, nơi có token).
2. Chỉ chạy 1 lần. Lỗi thì không chạy lại mù: đọc biên nhận `outputs/publish_receipts/`, báo anh Hiệp.
3. Muốn đăng riêng 1 nền tảng: thêm `--only tumblr` (hoặc threads, linkedin).

## BƯỚC 9 — Ghi sổ

1. Từ biên nhận `DA_DANG`: điền THỜI GIAN (ngày đăng thật), BACKLINK (link công khai), TRẠNG THÁI `Đã đăng`,
   ANCHOR THỰC TẾ, ĐÃ INDEX? = `Chưa kiểm tra`.
2. Tumblr: dùng link dạng `https://www.tumblr.com/fuwa3e-ecoenzyme/<post id>`.
3. LinkedIn: API không đọc lại được; ghi chú "chờ anh Hiệp xác nhận bằng link".
4. DẠNG BACKLINK để `Chưa xác minh` cho tới khi đọc được thuộc tính rel thật.

## BƯỚC 10 — Theo dõi index

1. Sau 7 và 14 ngày: tìm `site:<nền tảng> "<câu đặc trưng>"` trên Google.
2. Cập nhật ĐÃ INDEX?: `Đã index (dd/mm)` hoặc `Chưa index (dd/mm)`.

## Mẫu file gói bài `outputs/approved_posts/<MÃ BÀI>.json`

```json
{
  "code": "ENT-002",
  "target_url": "https://fuwa.com.vn/...",
  "target_title": "Tên sản phẩm / bài",
  "anchor_keyword": "từ khóa của dòng",
  "approved_by": "Hiệp (chat dd/mm/yyyy hh:mm: '...')",
  "facts_source": "Trang fuwa.com.vn đọc dd/mm/yyyy",
  "posts": {
    "tumblr":   {"blog": "fuwa3e-ecoenzyme", "anchor": "<anchor loại A>", "tags": ["..."],
                 "blocks": [{"subtype": "heading1", "text": "Tiêu đề"},
                            {"text": "Đoạn có anchor ...", "link_here": true}]},
    "threads":  {"text": "... câu dẫn chứa anchor B: https://fuwa.com.vn/...", "link_url": "https://fuwa.com.vn/..."},
    "linkedin": {"text": "... câu dẫn chứa anchor C: https://fuwa.com.vn/...", "article_title": "...", "article_description": "..."}
  }
}
```
