# HƯỚNG DẪN KHAI BÁO sameAs TRONG RANK MATH — fuwa.com.vn

Cập nhật: 15/12/2026 · Liên quan: `Skills/QUY_TAC_VIET_BACKLINK_SOCIAL.md` mục 4

**Mục đích:** để schema Organization của fuwa.com.vn liệt kê các tài khoản mạng xã hội chính thức của FUWA3E
(thuộc tính `sameAs`). Google định nghĩa `sameAs` là URL trang trên website khác có thêm thông tin về tổ chức,
ví dụ trang hồ sơ mạng xã hội. Đây là cách website "xác nhận" các tài khoản là của mình.

## Bước làm (khoảng 10 phút, trong WordPress admin)

1. Đăng nhập WordPress fuwa.com.vn → menu trái **Rank Math SEO** → **Titles & Meta**.
2. Tab **Local SEO**:
   - **Person or Company:** chọn **Organization** (Company).
   - **Name:** `FUWA3E` (hoặc tên đang dùng thống nhất; giữ nguyên nếu đã điền).
   - **Logo:** logo FUWA3E. Kiểm tra URL website là `https://fuwa.com.vn`.
3. Tab **Social Meta**:
   - **Facebook Page URL:** URL fanpage FUWA3E (nếu có).
   - **Twitter Username:** `fuwa3e_enzyme` (nếu ô này có).
   - Kéo xuống cuối, ô **Additional Profiles**: dán mỗi URL **một dòng**:
     ```
     https://www.tumblr.com/fuwa3e-ecoenzyme
     https://www.threads.com/@fuwa3e_ecoenzyme
     https://www.pinterest.com/fuwa3e_ecoenzyme/
     https://x.com/fuwa3e_enzyme
     https://www.linkedin.com/in/fuwa-biotech-4ba533402/
     ```
     Thêm các tài khoản đang có ở chân trang website (Instagram, TikTok, YouTube, Zalo OA) bằng URL thật của từng tài khoản.
     Nếu có **LinkedIn Company Page** thì dùng URL trang công ty thay cho trang cá nhân.
     Không thêm BAND (nhóm kín) và không thêm tài khoản đã bỏ (Bluesky, Mastodon).
4. Bấm **Save Changes**. Nếu có plugin cache (LiteSpeed, WP Rocket...), xóa cache.

## Kiểm tra

1. Mở https://search.google.com/test/rich-results → dán `https://fuwa.com.vn/` → **TEST URL**.
2. Trong kết quả, mở mục **Organization** → kiểm tra có các dòng `sameAs` với đủ URL ở trên.
3. Chụp màn hình gửi Claude để ghi nhận vào sheet và nhật ký quyết định.

## Lưu ý

- Chỉ khai báo tài khoản **thật sự thuộc FUWA3E** và đang hoạt động.
- Khi tạo tài khoản mới hoặc bỏ tài khoản, nhớ cập nhật lại ô Additional Profiles.
- Thay đổi này nằm trên website thật (production), nên do anh Hiệp thực hiện; Claude không đăng nhập WordPress admin.

Nguồn: Google — Organization structured data (`sameAs`); Rank Math KB — How to Implement sameAs Schema.
