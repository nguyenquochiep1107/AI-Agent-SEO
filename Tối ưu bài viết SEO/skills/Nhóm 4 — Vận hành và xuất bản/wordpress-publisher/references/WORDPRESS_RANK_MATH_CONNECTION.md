# Kết nối WordPress/Rank Math cho Agent 2

## Mục tiêu

Agent 2 tự đọc Focus Keyword hiện đang lưu trong Rank Math của từng bài Post
trước khi nghiên cứu content gap. Agent 2 chỉ gửi `GET`; không tạo, sửa, đăng,
schedule hoặc xóa bài.

Khi một Post có nhiều Focus Keyword, bridge read-only hiện chỉ cung cấp chuỗi
đang lưu. Nó **không** được coi là score của từng ứng viên. Rank Math lưu
`rank_math_seo_score` cho cấu hình hiện tại; việc so sánh các ứng viên phải có
score capture riêng từ Rank Math Editor trên cùng snapshot content. Agent 2 có
thể đọc capture đó qua `agent2-focus-select`, nhưng selection vẫn chưa ghi
WordPress.

## Trạng thái đã kiểm tra

- Kết nối WordPress của Agent 1 đã được xác minh riêng; Agent 2 không dùng lại
  credential đó.
- Agent 2 sẽ có một WordPress user và Application Password riêng trong
  `.env.agent2`.
- Core WordPress REST không trả `rank_math_focus_keyword`.
- Endpoint Agent 2 hiện trả `404` vì bridge chưa được cài/activate.
- Vì vậy chưa có Focus Keyword nào được coi là đã xác minh.

## Việc người dùng cần làm trên WordPress

1. Tạo một WordPress user riêng cho Agent 2 và Application Password riêng trong
   Users → Profile → Application Passwords. Không dùng user/token của Agent 1.
2. Tạo file `.env.agent2` từ `.env.agent2.example` tại thư mục gốc Agent 2 và
   điền credential của Agent 2. File này đã được gitignore; không gửi secret qua
   chat.
3. Lấy file
   `experimental/fuwa3e_agent2_rank_math_read_bridge.php` trong repository.
4. Cài file này thành một plugin riêng trên WordPress. Nếu WordPress yêu cầu
   file ZIP, nén file PHP vào ZIP rồi upload qua Plugins → Add New → Upload
   Plugin.
5. Activate plugin. Plugin này chỉ đăng ký route GET:

   `GET /wp-json/fuwa3e-agent2/v1/seo-meta/{post_id}`

6. Không cài nhầm bridge Agent 1 draft-only cho Agent 2. Hai bridge có mục đích
   khác nhau.

## Kiểm tra sau khi activate

Chạy từ thư mục Agent 2:

```powershell
.venv\Scripts\seo-agent.exe agent2-select `
  --input "Bảng từ khóa cần tối ưu\bảng từ khóa cần tối ưu.xlsx" `
  --url "https://fuwa.com.vn/nuoc-tay-rua-dau-mo-nha-bep/" `
  --wp-env-file ".env.agent2" `
  --knowledge-dir knowledge `
  --out runtime/agent2-live-check
```

Kết quả đạt cho bước này phải có:

- `rank_math_resolution.status = VERIFIED`
- `rank_math_resolution.focus_keyword` là giá trị đọc trực tiếp từ Rank Math
- `rank_math_resolution.source = WORDPRESS_RANK_MATH_BRIDGE`
- `no_cms_write = true`

Nếu Focus Keyword trong Rank Math đang trống, kết quả phải là `NOT_SET` và
Agent 2 dừng bài đó để review; không được tự chọn keyword theo Volume, thứ tự
dòng hoặc tên URL.

## Sau khi một URL đạt

Agent 2 sẽ chạy batch trên toàn bộ 24 URL duy nhất trong workbook, kiểm tra
thiếu URL/quyền đọc trước, rồi mới chuyển sang content gap, kế hoạch chỉnh sửa
và bản diff reviewable. CMS write vẫn bị khóa cho tới khi có approval riêng.
