# Staging Connection Audit – FUWA3E AI SEO Agent

Ngày thực hiện: 2026-11-04 (Asia/Saigon)

Staging target đã kiểm tra: `https://fuwa.com.vn/seo-staging/`

Phạm vi: chỉ `GET` và `OPTIONS`, không dùng credential Production, không gửi `POST`, `PUT`, `PATCH` hoặc `DELETE`. Không tắt Directory Privacy, không sửa `.htaccess`, không cài plugin, không tạo Post, không upload ảnh, không sửa Product hoặc Rank Math.

## 1. Kết luận trạng thái

| Hạng mục | Trạng thái | Kết quả thực tế |
|---|---|---|
| WordPress Staging API | FAIL | `/seo-staging/wp-json/` trả HTTP 401 trước khi trả REST JSON |
| WooCommerce Staging API v3 | FAIL | `/seo-staging/wp-json/wc/v3/products?per_page=1` trả HTTP 401 |
| Agent 1 Authentication | NOT_VERIFIED | Chưa có staging WP Application Password riêng; request gặp HTTP Basic gate |
| Agent 2 Authentication | NOT_VERIFIED | Chưa có staging WooCommerce key riêng; request gặp HTTP Basic gate |
| Directory Privacy detection | PASS | Root, `/wp-json/` và các endpoint đều trả HTTP 401 với `WWW-Authenticate: Basic` |
| Directory Privacy compatibility với app auth | NOT_VERIFIED | Chưa thể đi qua lớp Basic; một request không thể mang đồng thời hai Basic Authorization credential |
| Posts list | NOT_VERIFIED | Bị chặn HTTP 401 |
| Products list | NOT_VERIFIED | Bị chặn HTTP 401 |
| Media list | NOT_VERIFIED | Bị chặn HTTP 401 |
| Rank Math endpoint | NOT_VERIFIED | Bị chặn HTTP 401 |
| Active plugins list | NOT_VERIFIED | Bị chặn HTTP 401; chưa thể dùng `/wp/v2/plugins` |
| Mức độ cô lập Staging | NOT_VERIFIED | Có lớp bảo vệ ngoài, nhưng chưa xác minh được database, plugin, cron và kết nối ngoài |

## 2. Chi tiết kiểm tra HTTP

Không có `.env.staging` tại thời điểm audit. Runner không đọc hoặc dùng các biến credential Production trong `.env`.

| Request | HTTP status | Nhận định |
|---|---:|---|
| `GET /seo-staging/` | 401 | HTTP Basic challenge ở lớp ngoài |
| `OPTIONS /seo-staging/` | 401 | HTTP Basic challenge ở lớp ngoài |
| `GET /seo-staging/wp-json/` | 401 | WordPress REST chưa được chạm tới |
| `OPTIONS /seo-staging/wp-json/` | 401 | WordPress REST chưa được chạm tới |
| `GET /seo-staging/wp-json/wp/v2/users/me?context=edit` | 401 | Chưa xác minh Agent 1 staging auth |
| `GET /seo-staging/wp-json/wp/v2/posts?per_page=1` | 401 | Chưa đọc được Posts |
| `GET /seo-staging/wp-json/wp/v2/media?per_page=1` | 401 | Chưa đọc được Media |
| `GET /seo-staging/wp-json/wp/v2/plugins?context=edit&per_page=1` | 401 | Chưa đọc được active plugins |
| `GET /seo-staging/wp-json/wc/v3/products?per_page=1` | 401 | Chưa xác minh Agent 2 staging auth |
| `OPTIONS /seo-staging/wp-json/wc/v3/products` | 401 | Chưa đọc được Woo schema/methods |
| `GET /seo-staging/wp-json/rankmath/v1/` | 401 | Chưa kiểm tra Rank Math staging |

Không có redirect được theo dõi. Không có token, password, consumer key hoặc secret nào được đưa vào URL hoặc báo cáo.

## 3. Phân tích Directory Privacy

Root website và mọi API path đều trả HTTP 401 kèm HTTP Basic challenge. Điều này là bằng chứng mạnh rằng request đang bị chặn ở lớp HTTP Basic bên ngoài WordPress, phù hợp với Directory Privacy/cPanel protection.

WordPress Application Password và cPanel Directory Privacy đều thường dùng header `Authorization: Basic ...`. Một HTTP request chỉ có một `Authorization` header, nên việc gửi đồng thời credential Directory Privacy và WordPress Application Password bằng Basic Auth sẽ có rủi ro xung đột. Audit hiện tại chưa dùng credential nào nên chưa thử qua lớp ngoài.

Không tự tắt Directory Privacy và không tự sửa `.htaccess`.

Phương án an toàn cần chủ động chọn một trong các hướng:

1. Giữ Directory Privacy nhưng whitelist riêng đường dẫn `/seo-staging/wp-json/` hoặc allowlist IP chạy agent, sau đó dùng staging WP Application Password/Woo key trên HTTPS.
2. Dùng staging subdomain/host riêng, bảo vệ admin bằng Directory Privacy nhưng để API automation dùng HTTPS + credential ứng dụng riêng.
3. Nếu hạ tầng bắt buộc phải giữ HTTP Basic trước toàn bộ site, cần một reverse proxy đã được thiết kế để xử lý hai lớp xác thực mà không đưa secret vào URL. Không tự triển khai cách này trong production.

## 4. Kết nối ngoài và mức độ cô lập

Danh sách plugin active chưa đọc được vì `/wp-json/wp/v2/plugins` cũng bị lớp Basic chặn. Do đó các mục dưới đây vẫn `NOT_VERIFIED`, dù người dùng đã cung cấp trạng thái cấu hình:

- WooCommerce Payments: người dùng báo `Disabled`, chưa xác minh qua API.
- WP Mail SMTP Do Not Send: người dùng báo `Enabled`, chưa xác minh qua API.
- WooCommerce Webhooks: người dùng báo đã tắt 4 webhook, chưa xác minh qua API.
- WP-Cron: người dùng báo `Disabled`, chưa xác minh qua API.
- Action Scheduler: người dùng báo đã có snippet tạm dừng, chưa xác minh qua API.
- Plugin tracking/ads, order sync, payment, SMTP/API email và các integration bên ngoài: chưa thể lập inventory.

Không thể kết luận Staging đã cô lập hoàn toàn khỏi Production chỉ từ HTTP Basic challenge. Cần kiểm tra thủ công document root, database/schema, WordPress constants, plugin settings và outbound firewall/API allowlist.

## 5. Bảo vệ Production đã áp dụng trong dự án

- Không dùng credential Production để gọi Staging.
- Không ghi đè `.env` hiện tại.
- Đã tạo template tách biệt: `staging.env.example`.
- Template có `DRY_RUN=true` mặc định.
- Safety layer trong `safety.py` yêu cầu `WP_ENVIRONMENT=staging`, backup, confirmation và allowlist field trước write.
- Đã thêm URL guard: write target phải là HTTPS và nằm dưới `STAGING_BASE_URL`; target Production sẽ bị chặn.

## 6. Cấu hình còn thiếu

Người vận hành cần cung cấp riêng, không copy từ Production:

- Credential HTTP Basic của Directory Privacy nếu muốn kiểm tra lớp ngoài.
- WP Username + Application Password dành riêng cho Staging.
- WooCommerce Consumer Key/Secret dành riêng cho Staging.
- `STAGING_BASE_URL` chính xác và xác nhận staging path/subdomain.
- Quyền đọc plugin list nếu cần audit active plugins.
- Xác nhận database, outbound API và scheduler isolation.

Template an toàn nằm trong `staging.env.example`. File `.env.staging` thật nếu được tạo phải tiếp tục nằm ngoài Git và không được đưa vào report.

## 7. Đề xuất bước tiếp theo trước khi test ghi

1. Xác định cách xử lý xung đột Directory Privacy và `Authorization: Basic` với hosting team. Ưu tiên whitelist path/IP hoặc subdomain riêng, không đưa credential vào URL.
2. Tạo staging-only credentials và lưu trong `.env.staging` riêng.
3. Chạy lại `staging_readonly_audit.py` cho tới khi WP/WC/Media/Posts trả JSON thành công.
4. Kiểm tra `/wp-json/wp/v2/plugins?context=edit` và lập inventory integration ngoài.
5. Xác nhận backup phục hồi được và Product test không public.
6. Chỉ sau đó mới cài/activate private Rank Math bridge trên Staging.
7. Chạy từng bài test ghi với `DRY_RUN=false` chỉ sau khi có phê duyệt riêng, staging URL guard, backup và rollback plan.

## 8. File đã chuẩn bị

- `staging.env.example` – biến Staging riêng, không chứa secret.
- `staging_readonly_audit.py` – runner chỉ GET/OPTIONS, không dùng credential Production.
- `safety.py` – DRY_RUN và staging URL guard.
- `rank_math_metadata_client.py` – adapter metadata có write gate.
- `media_upload_test.py` – quy trình upload/verify chuẩn bị, chưa upload.
- `product_update_test.py` – snapshot/update/compare/rollback plan, chưa cập nhật Product.
- `experimental/rank_math_rest_bridge.php` – plugin bridge thiết kế cho Staging, chưa cài.

Không có bài viết, ảnh, sản phẩm hoặc cấu hình WordPress nào bị thay đổi trong audit này.
