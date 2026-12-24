# Draft connection test — Nếp Sống Xanh

**Ngày kiểm tra:** 2026-12-02  
**Mục đích:** Xác nhận agent có thể tạo và đọc lại một WordPress.com Draft qua REST API v1.1.

## Kết quả

- **Trạng thái:** Thành công
- **Post ID:** `46`
- **Status:** `draft`
- **Slug:** `kiem-tra-ket-noi-api-nep-song-xanh`
- **URL:** https://nepsongxanh.wordpress.com/?p=46
- **Media:** Không tải
- **Publish:** Không thực hiện

## Chốt an toàn đã kiểm tra

- `WP_PUBLISH_MODE=draft_only` được yêu cầu trước khi chạy.
- Kiểm tra slug trước khi tạo để không tạo trùng Draft test.
- Bài được tạo qua `POST /rest/v1.1/sites/259284117/posts/new/`.
- Đọc lại bài theo Post ID sau khi tạo.
- Xác nhận lại `status=draft` và slug đúng.

## Script

- `wpcom_create_test_draft.py`

Đây là Draft kiểm tra kết nối, không phải bài SEO chính thức. Có thể xóa thủ công trong WordPress.com sau khi hoàn tất kiểm thử tổng thể.
