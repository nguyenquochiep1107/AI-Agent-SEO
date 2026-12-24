# Technical Next Steps – AI SEO Agent FUWA3E

Ngày thực hiện: 2026-11-04 (Asia/Saigon)

Phạm vi lần này: kiểm tra bổ sung bằng `GET`/`OPTIONS`, thiết kế mã thử nghiệm và tạo quy trình an toàn. Không gửi `POST`, `PUT`, `PATCH` hoặc `DELETE` lên production. Không cài plugin, không upload ảnh, không cập nhật sản phẩm, không tạo bài viết và không thay đổi API key.

## 1. Hạng mục còn thiếu

| Hạng mục | Trạng thái hiện tại | Kết luận |
|---|---|---|
| WooCommerce Product read | PASS từ audit trước | Đọc được collection/detail và các trường sản phẩm yêu cầu |
| WooCommerce field schema | PASS một phần | REST index có `description`, `short_description`, `meta_data`; `OPTIONS` trả HTTP 200 nhưng không trả JSON schema |
| WooCommerce key Read/Write scope | NOT_VERIFIED | GET thành công không chứng minh được quyền ghi; chưa gửi PUT/POST |
| Agent 1 Rank Math metadata | NOT_ACCESSIBLE qua core REST | Posts không trả ba field Rank Math trong response `meta` |
| Agent 2 Rank Math metadata | PASS một phần | Product `meta_data` đọc được `rank_math_focus_keyword`; title/description chưa được trả |
| Media upload | NOT_TESTED | Chỉ mới xác nhận capability `upload_files=true` và route discovery |
| Product update | NOT_TESTED | Chưa có staging/test product/backup được xác nhận |
| Private Rank Math bridge | NOT_INSTALLED | Chỉ có mã skeleton trong dự án |

## 2. Kiểm tra WooCommerce chỉ đọc đã thực hiện

### Kết quả thực tế

- `GET /wp-json/wc/v3/products?per_page=1`: HTTP 200 trong audit trước.
- `GET /wp-json/wc/v3/products/20631`: HTTP 200.
- Product ID đọc được: `20631`.
- Product response có các trường: `id`, `name`, `slug`, `status`, `description`, `short_description`, `categories`, `images`, `meta_data`.
- `OPTIONS /wp-json/wc/v3/products`: HTTP 200, nhưng response không phải JSON schema.
- `OPTIONS /wp-json/wc/v3/products/20631`: HTTP 200, nhưng response không phải JSON schema.
- REST index quảng cáo route `/wc/v3/products` với `GET` và `POST`, đồng thời có các argument `description`, `short_description`, `meta_data`.

### Quyền Read/Write của key

Quyền Read đã được xác nhận bằng HTTP 200 và dữ liệu Product thực tế. Quyền Write không thể xác định chắc chắn bằng GET/OPTIONS hoặc schema route. Route quảng cáo method ghi chỉ chứng minh endpoint hỗ trợ method đó, không chứng minh consumer key hiện tại được cấp Write access.

Trạng thái chính thức: `WRITE_PERMISSION = NOT_VERIFIED`.

Không thử PUT hoặc POST Product.

## 3. Giải pháp Rank Math đề xuất

### Nguyên tắc

1. Giữ nguyên các meta key Rank Math:
   - `rank_math_focus_keyword`
   - `rank_math_title`
   - `rank_math_description`
2. Không sửa Rank Math plugin hoặc WordPress core.
3. Không dùng `show_in_rest=true` trên core Posts/Products nếu chưa xác nhận phạm vi visibility, vì mục tiêu là không làm SEO metadata thành dữ liệu public ngoài ý muốn.
4. Dùng một plugin bridge nhỏ, tách biệt, có thể deactivate, với REST namespace riêng:

```text
GET  /wp-json/fuwa3e/v1/seo-meta/{post_id}
POST /wp-json/fuwa3e/v1/seo-meta/{post_id}
```

5. `permission_callback` chỉ cho phép `current_user_can('edit_post', $post_id)` và chỉ nhận post type `post` hoặc `product`.
6. Update chỉ nhận allowlist ba field Rank Math, kiểm tra kiểu string, loại control character, chuẩn hóa khoảng trắng và giới hạn độ dài.
7. GET phân biệt rõ:
   - `set`: metadata tồn tại và có giá trị.
   - `not_set`: người gọi có quyền đọc nhưng metadata chưa lưu.
   - `not_exposed`: endpoint core/WooCommerce không expose field; không được suy diễn thành “chưa lưu”.
8. Agent 1 và Agent 2 dùng cùng adapter. Product hiện vẫn đọc được Focus Keyword từ WooCommerce `meta_data`; bridge là đường ghi/đọc riêng có kiểm soát khi cần title/description.

### Vì sao chọn bridge riêng

Core WordPress REST chỉ trả các meta đã được đăng ký cho REST. WordPress hỗ trợ `register_meta`/`register_post_meta` với `show_in_rest`, `sanitize_callback` và `auth_callback`, nhưng bridge riêng giúp kiểm soát quyền đọc rõ ràng hơn và không expose metadata cho anonymous/public REST response. Bridge sử dụng cùng meta key mà Rank Math đang dùng nên không sửa code của Rank Math.

Rank Math có route `/rankmath/v1/updateMeta` được REST index quảng cáo với method `POST`, nhưng route này là internal/plugin-specific và chưa được gọi trong audit. Không nên phụ thuộc trực tiếp vào route nội bộ khi một bridge nhỏ có thể kiểm soát allowlist, permission và DRY_RUN tốt hơn.

Tài liệu tham chiếu:

- [WordPress register_meta](https://developer.wordpress.org/reference/functions/register_meta/)
- [WordPress REST response/meta extension](https://developer.wordpress.org/rest-api/extending-the-rest-api/modifying-responses/)
- [WooCommerce REST API v3](https://woocommerce.github.io/woocommerce-rest-api-docs/)
- [Rank Math Headless CMS REST API](https://rankmath.com/kb/headless-cms-support/)
- [Rank Math updateMeta/firewall route](https://rankmath.com/kb/whitelist-rank-math-in-cloudflare/)

## 4. Mã thử nghiệm đã chuẩn bị

Các file dưới đây chỉ là code/procedure, chưa được dùng để ghi production:

- `safety.py` – safety gate dùng chung. Mặc định `DRY_RUN=true`; yêu cầu staging, backup và confirmation trước write.
- `rank_math_metadata_client.py` – đọc metadata từ Posts/Product và chuẩn bị update plan. Write path yêu cầu private bridge và bị chặn bởi safety gate mặc định.
- `media_upload_test.py` – chuẩn bị quy trình upload → GET Media → gắn vào draft 21109 → GET xác minh. Không có ảnh nào được upload.
- `product_update_test.py` – chuẩn bị snapshot trước/sau, allowlist chỉ `description` hoặc `short_description`, protected-field comparison và rollback plan.
- `experimental/rank_math_rest_bridge.php` – plugin skeleton private cho staging. Chưa cài, chưa activate.
- `.env.example` – cấu hình an toàn mẫu, không chứa credential.

Các file Python đã compile thành công trong `.venv`. Máy hiện không có PHP runtime nên PHP skeleton chưa được lint bằng `php -l`.

## 5. Cấu hình an toàn

`.env.example` đã chuẩn bị các biến:

```text
DRY_RUN=true
WP_ENVIRONMENT=production
BACKUP_CONFIRMED=false
WRITE_CONFIRMATION=
TEST_PRODUCT_ID=
RANK_MATH_BRIDGE_BASE_URL=
```

Write phải bị từ chối nếu còn một trong các điều kiện sau:

- `DRY_RUN=true`.
- `WP_ENVIRONMENT` khác `staging`.
- `BACKUP_CONFIRMED` khác `true`.
- `WRITE_CONFIRMATION` khác `YES`.
- Field ngoài allowlist.
- Product ID chưa được xác nhận là test product không public.

Không đưa giá trị thật của API key/password vào `.env.example` hoặc log.

## 6. Thao tác thủ công cần thực hiện trong WordPress

Chưa thực hiện các thao tác này:

1. Tạo hoặc xác nhận staging clone và backup có thể phục hồi.
2. Xác nhận Product ID test không bán công khai.
3. Cài/activate `experimental/rank_math_rest_bridge.php` chỉ trên staging sau khi duyệt.
4. Kiểm tra unauthenticated GET bridge bị từ chối.
5. Kiểm tra user không có quyền edit bị từ chối.
6. Kiểm tra user có quyền edit đọc được `set` và `not_set` đúng trạng thái.
7. Xác nhận Rank Math vẫn đọc các meta key sau khi bridge được activate.
8. Kiểm tra WooCommerce REST key đang là Read-only hay Read/Write trong WooCommerce → Settings → Advanced → REST API. Không đổi key trong bước này.

## 7. Checklist nghiệm thu Agent 1

- [ ] Auth GET `users/me?context=edit` trả 200.
- [ ] GET Post test trả 200 và giữ đúng trạng thái.
- [ ] GET bridge cho Post trả ba field với state rõ ràng.
- [ ] Anonymous/unauthorized GET bridge bị 401/403.
- [ ] Write metadata bị chặn khi `DRY_RUN=true`.
- [ ] Trên staging, cập nhật một field allowlist duy nhất.
- [ ] GET lại xác nhận giá trị mới và hai field còn lại không đổi.
- [ ] Xác nhận title/content/status/author không bị thay đổi ngoài phạm vi.
- [ ] Media test chỉ chạy sau khi staging và backup được duyệt.
- [ ] Upload verify `media_id`, `source_url`, ALT, caption.
- [ ] Gắn ảnh vào draft và GET xác nhận, sau đó rollback nếu test yêu cầu.

## 8. Checklist nghiệm thu Agent 2

- [ ] WooCommerce collection/detail GET trả 200.
- [ ] `description`, `short_description`, `meta_data` tồn tại.
- [ ] Key permission Read/Write được xác nhận trong WooCommerce admin hoặc test staging được phê duyệt.
- [ ] Product test không public và có backup trước write.
- [ ] Snapshot trước update gồm name, giá, SKU, type, variations, images và field đích.
- [ ] Chỉ thay đổi `description` hoặc `short_description`.
- [ ] GET sau update và so sánh toàn bộ protected fields.
- [ ] Rollback bằng giá trị snapshot nếu có thay đổi ngoài phạm vi.
- [ ] Rank Math Focus Keyword đọc được từ `meta_data` hoặc private bridge.
- [ ] Rank Math title/description được kiểm tra riêng, không suy đoán từ tên/slug.
- [ ] Không gửi update khi `DRY_RUN=true`.

## 9. Bài test cần phê duyệt trước khi chạy

1. Cài và activate private Rank Math bridge trên staging.
2. Test GET/POST metadata cho một Post draft trên staging.
3. Test GET/POST metadata cho một Product test không public.
4. Test Media upload và gắn ảnh vào Post draft trên staging.
5. Test Product `description` hoặc `short_description` với snapshot/rollback.
6. Chỉ sau khi các test staging đạt mới cân nhắc quyền production riêng, field allowlist và quy trình backup.

Không có bài viết, ảnh hoặc sản phẩm nào được tạo/sửa trong lần chạy này.
