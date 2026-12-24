# FUWA3E Agent 2 — WordPress.com OAuth2 chuẩn bị kết nối

Mô-đun này chỉ chuẩn bị kết nối OAuth2 cho Agent 2. Nó không có chức năng tạo, sửa, xóa, tạo Draft hoặc Publish bài viết.

## Redirect URI cần đăng ký

Đăng ký chính xác, giữ nguyên chữ thường, port và path:

```text
http://localhost:8765/oauth/wordpress/callback
```

Callback server thực tế chỉ bind trên `127.0.0.1`, không mở ra mạng LAN. WordPress.com yêu cầu `redirect_uri` trong request phải khớp tuyệt đối với URI đã đăng ký.

## Cấu hình OAuth2

Mô-đun dùng Authorization Code Flow chuẩn của WordPress.com:

- Authorize: `https://public-api.wordpress.com/oauth2/authorize`
- Token exchange: `https://public-api.wordpress.com/oauth2/token`
- Site metadata verification: `https://public-api.wordpress.com/rest/v1.1/sites/259284117`
- Authenticated draft-read verification: `https://public-api.wordpress.com/rest/v1.1/sites/259284117/posts/`

Scope tối thiểu đã khóa trong mã:

- `sites`: đọc metadata/capabilities của site được chỉ định.
- `posts`: đọc và sau này quản lý bài viết; `verify-read` dùng quyền này để đọc danh sách Draft với `context=edit`.

Không yêu cầu `global`, `media`, `comments` hoặc các scope khác. Request authorize luôn gắn `blog=259284117` để giới hạn vào site FUWA3E đã định trước. Scope `media` chỉ nên bổ sung sau khi có yêu cầu upload ảnh riêng và được duyệt.

## Cách bạn chuẩn bị ứng dụng WordPress.com

1. Mở WordPress.com Applications Manager và tạo ứng dụng OAuth2 loại server/local.
2. Điền Redirect URI chính xác như phần trên.
3. Lấy `Client ID` và `Client Secret`.
4. Không gửi Client Secret trong chat và không ghi vào Excel.

## Cách lưu credential riêng cho Agent 2

Mở PowerShell tại thư mục này và chạy:

```powershell
python .\wordpress_oauth.py configure --client-id YOUR_CLIENT_ID
```

Lệnh sẽ mở cửa sổ Tkinter cục bộ với ô Client Secret được che bằng dấu `*`. Có thể nhập bằng bàn phím, `Ctrl+V` hoặc nút `Dán`; nút `Lưu` kiểm tra ô không rỗng và nút `Hủy` thoát mà không lưu. Secret được mã hóa bằng Windows DPAPI theo user Windows hiện tại. Token sau này cũng được lưu trong `.secrets` dưới dạng DPAPI.

Không tạo hoặc sửa `Agent viết bài SEO\.env` của Agent 1.

## Các lệnh đã chuẩn bị

Xem trạng thái cục bộ, không in secret/token:

```powershell
python .\wordpress_oauth.py status
```

Sau khi bạn chủ động yêu cầu kết nối, chạy Authorization Code Flow:

```powershell
python .\wordpress_oauth.py authorize
```

Sau khi có token, lệnh kiểm tra dùng hai GET không ghi dữ liệu: site metadata theo Site ID `259284117`, sau đó Posts API với `status=draft&context=edit`. Site metadata có thể là dữ liệu công khai; chỉ khi Draft GET thành công và Site ID/URL cùng `blog_id` khớp thì mới in `CONNECTED_READ`:

```powershell
python .\wordpress_oauth.py verify-read
```

Lệnh `verify-read` không gọi POST/PUT/PATCH/DELETE và không tạo nội dung.

## Kiểm soát an toàn

- Authorization code không được ghi log.
- Access token và refresh token không được in ra terminal hoặc báo cáo.
- Client Secret không nằm trong JSON cấu hình thường, URL hay command line.
- Callback kiểm tra `state` bằng so sánh chống timing attack.
- Callback gửi header `Cache-Control: no-store`.
- Mã nguồn không chứa endpoint ghi bài.
- `verify-read` chỉ thực hiện GET site metadata và GET Draft; không tạo, sửa, xóa hoặc Publish nội dung.

## Nguồn chính thức

- [WordPress.com OAuth2 Authentication](https://developer.wordpress.com/docs/api/oauth2/)
- [WordPress.com REST API Getting Started](https://developer.wordpress.com/docs/api/getting-started/)
- [WordPress.com REST API Reference](https://developer.wordpress.com/docs/api/rest-api-reference/)
