# Technical Audit – AI SEO Agent FUWA3E

Ngày audit: 2026-11-04 (Asia/Saigon)

Phạm vi: chỉ đọc file cục bộ và gửi `GET`/`OPTIONS`. Không gửi `POST`, `PUT`, `PATCH` hoặc `DELETE`. Không tạo bài viết mới, không sửa WordPress, không sửa sản phẩm, không upload media, không thay đổi API key và không ghi credential vào báo cáo.

## 1. Tóm tắt trạng thái

| Hạng mục | Trạng thái | Bằng chứng chính |
|---|---|---|
| Môi trường Python | PASS | Python 3.15.2; `.venv` tồn tại; `requests 2.34.2`; `python-dotenv` import được |
| File `.env` | PASS | File tại thư mục dự án; WP và WC variables đều được nạp; giá trị secret không được hiển thị/lưu |
| WordPress Authentication | PASS | `GET /wp-json/wp/v2/users/me?context=edit` trả HTTP 200; User ID 10095; role `author` |
| Agent 1 đọc Post | PASS | `GET /wp-json/wp/v2/posts?context=edit&status=any&per_page=1` trả HTTP 200 |
| Agent 1 đọc draft test 21109 | PASS | GET bài ID 21109 trả HTTP 200; trạng thái `draft` |
| Agent 1 tạo Post | PREVIOUSLY_TESTED | Lần kiểm thử trước đã tạo draft ID 21109 với HTTP 201; audit hiện tại không gửi POST |
| Agent 1 quyền xuất bản | PASS | `publish_posts=true` trong capabilities; route Posts quảng cáo `GET` và `POST`; không thực hiện publish |
| Agent 1 đọc Media | PASS | `GET /wp-json/wp/v2/media?context=edit&per_page=1` trả HTTP 200; 0 media hiển thị |
| Agent 1 Media Upload | NOT_TESTED | `upload_files=true` và route Media quảng cáo `POST`, nhưng không gửi upload chỉ để kiểm thử |
| Agent 2 đọc Product | PASS | WooCommerce v3 collection và detail đều HTTP 200; Product ID 20631 |
| Agent 2 cập nhật Product | NOT_TESTED | Không gửi PUT/POST/PATCH/DELETE |
| Agent 1 Rank Math Metadata | NOT_ACCESSIBLE | Posts REST không trả `rank_math_focus_keyword`, `rank_math_title`, `rank_math_description` |
| Agent 2 Rank Math Metadata | PASS – partial | Product `meta_data` có `rank_math_focus_keyword`; `rank_math_title` và `rank_math_description` không được trả về |

## 2. Môi trường

- Python launcher: `Python 3.15.2`.
- Python dùng để audit: `.venv\Scripts\python.exe`, phiên bản `3.15.2`.
- Thư viện: `requests 2.34.2`, `python-dotenv` import thành công.
- `.env` được đọc từ thư mục dự án hiện tại. Sáu biến yêu cầu cho WP/WC đều có trạng thái `loaded`; không ghi giá trị vào log hoặc báo cáo.
- `.gitignore` đã loại trừ `.env` và `.venv/`.
- WP và WC base URL đều là HTTPS.

## 3. Agent 1 – WordPress REST API

### Authentication và quyền đọc

Request xác thực tới `users/me?context=edit` trả HTTP 200. Tài khoản có User ID `10095` và role `author`.

Các kiểm tra chỉ đọc:

- Đọc collection Posts: HTTP 200, 1 record hiển thị cho credential hiện tại.
- Đọc bài nháp test ID `21109`: HTTP 200, trạng thái cuối cùng `draft`.
- Đọc Media: HTTP 200, không có media hiển thị trong request `per_page=1`.
- Root REST API: HTTP 200.
- `OPTIONS` cho Posts và Media: HTTP 200. Root REST discovery cho hai route đều quảng cáo `GET` và `POST`.

### Quyền tạo và xuất bản

Capabilities đọc được:

- `edit_posts=true`.
- `publish_posts=true`.
- `upload_files=true`.

Do đó quyền tạo Post và quyền xuất bản được xác nhận bằng dữ liệu capability/route discovery. Không thực hiện thao tác POST hoặc publish trong audit này. Khả năng tạo Post trước đó đã được kiểm chứng bằng draft ID `21109` và HTTP 201.

Quyền upload Media chưa được test bằng upload thật. Trạng thái đúng là `NOT_TESTED` dù capability `upload_files` đang là `true`.

## 4. Agent 2 – WooCommerce REST API v3

Request đã dùng:

```text
GET /wp-json/wc/v3/products?per_page=1
GET /wp-json/wc/v3/products/20631
```

Kết quả:

- Collection: HTTP 200.
- Product detail: HTTP 200.
- Product ID đọc được: `20631`.
- Các trường được trả về:
  - `id`: integer
  - `name`: string
  - `slug`: string
  - `status`: string
  - `description`: string
  - `short_description`: string
  - `categories`: list
  - `images`: list
  - `meta_data`: list

Không gửi bất kỳ request cập nhật nào. `Agent 2 cập nhật Product` giữ trạng thái `NOT_TESTED`.

## 5. SEO Metadata Rank Math

### Posts

Trong phản hồi Posts REST, các trường sau không được trả về:

- `rank_math_focus_keyword`: `NOT_RETURNED`
- `rank_math_title`: `NOT_RETURNED`
- `rank_math_description`: `NOT_RETURNED`

Object `meta` được trả về nhưng chỉ có field `footnotes`, không có ba field Rank Math. Vì vậy không thể xác nhận Focus Keyword của Posts bằng REST API hiện tại.

REST index có namespace `rankmath/v1`, nhưng các route GET analytics đã thử nghiệm trong audit trả HTTP 404 và không cung cấp nguồn đọc metadata dùng được cho kiểm tra này.

### Products

Trong phản hồi WooCommerce Product:

- `rank_math_focus_keyword`: `READABLE` trong `meta_data`.
- `rank_math_title`: `NOT_RETURNED`.
- `rank_math_description`: `NOT_RETURNED`.

Vì vậy Agent 2 đọc được Focus Keyword của Product ở mức field presence, nhưng chưa đọc được Rank Math title/description qua response hiện tại.

## 6. Hạn chế và hạng mục còn thiếu

1. Role hiện tại là `author`. API chỉ xác nhận các record mà credential này được phép nhìn thấy. Không thể khẳng định inventory đầy đủ của private, draft, scheduled hoặc record thuộc user khác.
2. Posts REST không expose ba metadata Rank Math cần cho audit.
3. Media upload và Product update chưa được thực thi vì đây là thao tác ghi.
4. `OPTIONS`/route discovery cho biết method được đăng ký, nhưng không thay thế hoàn toàn một write test có kiểm soát.
5. Chưa có kết luận về khả năng cập nhật Rank Math metadata.

## 7. Khuyến nghị kỹ thuật chưa thực hiện

- Dùng một file export chỉ đọc từ Rank Math hoặc WordPress admin để đối chiếu `rank_math_focus_keyword`, `rank_math_title` và `rank_math_description` của Posts.
- Nếu cần audit toàn site qua REST, cấp một tài khoản audit có quyền đọc đầy đủ Posts, Pages, Products và các trạng thái cần thiết. Không cần dùng tài khoản đó để ghi dữ liệu.
- Giữ WC Consumer Key/Secret trong `.env`, tiếp tục loại trừ `.env` và `.venv/` khỏi Git.
- Chỉ kiểm thử upload hoặc publish trên staging khi có phê duyệt riêng và quy trình rollback rõ ràng.
