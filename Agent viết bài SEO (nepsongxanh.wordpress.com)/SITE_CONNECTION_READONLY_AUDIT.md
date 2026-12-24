# Read-only connection audit — Nếp Sống Xanh

**Website:** https://nepsongxanh.wordpress.com/  
**Ngày kiểm tra:** 2026-12-02  
**Chế độ:** Chỉ đọc; không tạo, sửa, tải lên hoặc xuất bản nội dung.

## Kết luận

**Trạng thái:** `READ_ONLY_AUTHENTICATED`

Kết nối công khai tới WordPress.com hoạt động qua Public API. Website được xác nhận là site công khai, đã launch và có site ID số `259284117`.

Endpoint `wp-json` trực tiếp trên domain trả `404`, vì vậy agent không được mặc định dùng `https://nepsongxanh.wordpress.com/wp-json/` như với một WordPress tự host. Endpoint WordPress.com Public API theo site ID là đường kết nối phù hợp để tiếp tục kiểm tra.

## Các kiểm tra đã thực hiện

| Hạng mục | Endpoint/phương thức | Kết quả |
|---|---|---|
| Site metadata | `GET https://public-api.wordpress.com/rest/v1.1/sites/259284117/` | `200 OK` |
| Danh sách post | `GET /wp/v2/sites/259284117/posts` | `200 OK`, 0 bài |
| Danh sách page | `GET /wp/v2/sites/259284117/pages` | `200 OK`, 1 trang |
| Danh mục | `GET /wp/v2/sites/259284117/categories` | `200 OK`, 6 category |
| Tag | `GET /wp/v2/sites/259284117/tags` | `200 OK`, 0 tag |
| Media | `GET /wp/v2/sites/259284117/media` | `401 Unauthorized`, cần xác thực |
| REST root trực tiếp | `GET https://nepsongxanh.wordpress.com/wp-json/` | `404 Not Found` |

## Kiểm tra sau khi xác thực OAuth2

OAuth2 đã được cấp thành công cho ứng dụng local. Token được lưu cục bộ trong `.wpcom_oauth_token.json`, file này đã nằm trong `.gitignore` và không được ghi vào tài liệu hoặc log.

Các request chỉ đọc sau đã thành công bằng Bearer token qua REST API v1.1:

- `GET /rest/v1.1/sites/259284117/posts/?number=1`
- `GET /rest/v1.1/sites/259284117/categories/`
- `GET /rest/v1.1/sites/259284117/media/?number=1`

Endpoint `/wp/v2/sites/259284117/posts?context=edit` yêu cầu scope `global` trên tài khoản này, nên agent không xin quyền `global`. Luồng hiện tại dùng REST API v1.1 theo site ID, phù hợp với quyền site-level đã cấp.

## Thông tin site đã đọc được

- **Tên:** Nếp Sống Xanh
- **Mô tả:** Sống lành, chọn hiểu biết.
- **URL:** https://nepsongxanh.wordpress.com
- **Trạng thái:** public, launched
- **Subscriber count tại thời điểm kiểm tra:** 1
- **Trang đã có:** `Về Nếp Sống Xanh` — `/gioi-thieu/`
- **Bài post:** chưa có bài post công khai tại thời điểm kiểm tra
- **Tag:** chưa có tag

## Trang Giới thiệu — định vị đã đọc

Trang Giới thiệu cho biết website là không gian đọc cho người muốn sống lành mạnh hơn và lựa chọn có hiểu biết hơn. Định vị nhấn mạnh:

- sống xanh không phải tiêu chuẩn hoàn hảo;
- cân nhắc tác động của lựa chọn trong đời sống thực tế;
- ưu tiên nguồn đáng tin cậy;
- phân biệt dữ liệu và ý kiến;
- không đồng nhất “tự nhiên” với “an toàn tuyệt đối”;
- minh bạch về tài trợ hoặc liên kết thương mại;
- nội dung sức khỏe chỉ mang tính tham khảo, không thay thế tư vấn y tế.

## Category hiện có

| ID | Tên | Slug | Mô tả |
|---:|---|---|---|
| 793724876 | Nhà cửa xanh | `nha-cua-xanh` | Không gian sống, vệ sinh nhà cửa và sử dụng tài nguyên hợp lý. |
| 24128792 | Sống khỏe | `song-khoe` | Thói quen sinh hoạt lành mạnh, vận động và chăm sóc bản thân. |
| 52185190 | Sống xanh | `song-xanh` | Thói quen bền vững, giảm lãng phí và sống hài hòa với môi trường. |
| 30123717 | Tiêu dùng thông minh | `tieu-dung-thong-minh` | Đọc nhãn, hiểu thành phần và cân nhắc lựa chọn sản phẩm. |
| 110182550 | Ăn uống lành mạnh | `an-uong-lanh-manh` | Kiến thức và thói quen ăn uống cân bằng. |
| 1 | Uncategorized | `uncategorized` | Category mặc định, không dùng cho bài mới nếu không có lý do rõ ràng. |

## Giới hạn hiện tại

1. Chưa kiểm tra user/capability qua endpoint `/me`; endpoint này cần scope `auth`, không cần thiết cho luồng site-level hiện tại.
2. Chưa kiểm tra cấu hình SEO plugin hoặc custom fields.
3. Chưa thực hiện bất kỳ request ghi dữ liệu nào.

## Bước kỹ thuật tiếp theo

1. Dùng token OAuth2 hiện có với REST API v1.1 theo site ID.
2. Kiểm tra endpoint tạo Draft nhưng vẫn giữ safety gate không cho publish.
4. Tạo `site_profile` cho Nếp Sống Xanh từ dữ liệu website đã xác minh.
5. Không sử dụng lại category ID, media, nguồn, brand claim hoặc Content Plan của FUWA3E.

## Tài liệu API tham khảo

- https://developer.wordpress.com/docs/api/getting-started/
- https://developer.wordpress.com/docs/api/oauth2/
- https://developer.wordpress.com/docs/rest-api-urls-by-site-type/
