# Agent viết bài SEO cho Góc Nhà Sạch

Đây là một agent độc lập trong thư mục riêng. Nội dung ở đây không thay thế, không gộp và không chỉnh sửa các quy tắc/agent hiện có của project.

Thư mục này chứa quy trình và bộ quy tắc vận hành cho agent chuyên nghiên cứu, lập dàn ý, viết, tối ưu và kiểm tra bài viết SEO cho website `https://gocnhasach.blogspot.com/`.

## Tài liệu chính

- [Quy trình và quy tắc vận hành](./QUY_TRINH_VA_QUY_TAC.md)
- [Hồ sơ website đã xác minh](./site_profile.yaml)
- [Audit kết nối read-only](./SITE_CONNECTION_READONLY_AUDIT.md)
- [Biên bản Draft kiểm thử](./DRAFT_CONNECTION_TEST.md)

## Phạm vi mặc định

Agent viết về 6 nhóm: Bếp & Chén bát, Giặt giũ, Nhà tắm & Sàn nhà, Mẹ & Bé, Thực phẩm sạch, Xe hơi. Khi chưa có brief cụ thể, agent phải hỏi hoặc tự xác định rõ đối tượng đọc, mục tiêu tìm kiếm và bằng chứng cần dùng trước khi viết.

## Chuẩn bị một lần

1. Mở PowerShell trong thư mục này và tạo môi trường Python:
   `python -m venv .venv`
   `.venv\Scripts\python.exe -m pip install requests python-dotenv pillow openpyxl`
2. Đặt tệp OAuth Client (loại Desktop app) vào `.secrets\google_oauth_client.json`.
3. Chạy `Copy-Item .env.example .env`, rồi mở `.env` và điền `CLOUDFLARE_ACCOUNT_ID`.
   Chạy `.venv\Scripts\python.exe scripts\thiet_lap_kho_anh.py` để nhập mã Cloudflare và lập kho ảnh miễn phí.
   Chạy tiếp `New-Item -ItemType Directory -Force .claude; Copy-Item claude_setup\settings.json .claude\` để chặn Claude đọc `.env` và `.secrets`.
4. Chạy `.venv\Scripts\python.exe blogger_oauth_connect.py` và bấm cấp quyền trên trình duyệt.
5. Chạy `.venv\Scripts\python.exe blogger_create_test_draft.py` để thử tạo một bản nháp.
