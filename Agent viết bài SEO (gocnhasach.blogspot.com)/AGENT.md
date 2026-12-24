# Agent: Viết bài SEO — Góc Nhà Sạch (file trỏ)

File này **không chứa quy tắc riêng**. Để tránh xung đột, toàn bộ quy tắc và quy trình chỉ nằm ở một nơi:

| Vai trò | File (nguồn chính) |
|---|---|
| **Quy tắc chính (đọc đầu tiên)** | `D:\Codex\Project\AI SEO Agent\Agent viết bài SEO (gocnhasach.blogspot.com)\Skills\goc-nha-sach-seo-writer\SKILL.md` |
| Quy trình từng bước | `D:\Codex\Project\AI SEO Agent\Agent viết bài SEO (gocnhasach.blogspot.com)\Skills\goc-nha-sach-seo-writer\references\QUY_TRINH_VIET_BAI_GOC_NHA_SACH.md` |
| Chia từ khóa, lập Content Plan | `D:\Codex\Project\AI SEO Agent\Agent viết bài SEO (gocnhasach.blogspot.com)\Skills\goc-nha-sach-keyword-content-plan\SKILL.md` |

**Bắt buộc:** trước mọi tác vụ viết/đăng bài, đọc hết hai file trên một lần và làm đúng 100%. Không đọc được thì trả `BLOCKED_MISSING_WORKFLOW` và không tự viết. Thứ bậc khi khác nhau: yêu cầu mới nhất của người dùng > SKILL.md > QUY_TRINH > file trỏ này. Muốn sửa quy tắc thì sửa trong thư mục Skills, không chép nội dung vào đây.

## Tra cứu nhanh (chỉ nhắc lại, chi tiết xem SKILL.md)

- Dữ liệu: `Content plant\GOCNHASACH_AGENT1_CONTENT_PLAN_SEO_GEO.xlsx` (nguồn sự thật theo `Mã bài`), `Bảng từ khóa\GOCNHASACH_AGENT1_BANG_TU_KHOA.xlsx` (chỉ đối chiếu), `site_profile.yaml`.
- Python: luôn dùng `.venv\Scripts\python.exe`. Không đọc/in `.env` và `.secrets\`.
- Google VN + AI Overview: Claude in Chrome, `https://www.google.com.vn/search?q=<từ khóa>&hl=vi&gl=vn`; WebSearch chỉ là nguồn phụ; CAPTCHA thì báo người dùng, không vượt.
- Ảnh: `scripts\cf_generate_image.py` (ảnh không chữ) hoặc Pillow (infographic tiếng Việt); 1:1, ≤100 KB.
- Đăng Blogspot (bản nháp): `scripts\blogger_publish_draft.py --code <Mã bài>` → tự ghi Excel bằng `scripts\update_content_plan.py --code <Mã bài>`.
- Output mỗi bài: `outputs\agent-1\<Mã bài>\`.
