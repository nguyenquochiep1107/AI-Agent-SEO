# Agent 2 — Backlink WordPress.com (nepsongxanh.wordpress.com)

Agent này viết bài hỗ trợ khoảng 2.000 từ trên blog **https://nepsongxanh.wordpress.com** (Site ID `259284117`), mỗi bài có tối đa 1 link trỏ về bài đích trên **https://fuwa.com.vn**. Trước đây agent chạy bằng Codex trên blog `fuwabiotech.wordpress.com`; blog cũ không còn dùng.

## Đọc trước mọi lần làm việc
1. `Skills/FUWA3E_AGENT2_WP_BACKLINK_WRITER_SKILL.md` — quy tắc viết, QA, ảnh, anchor, danh mục.
2. `Skills/QUY_TRINH_VIET_BAI_BACKLINK_AGENT2_WP.md` — quy trình từng bước.
Hai file này là nguồn quy tắc duy nhất. Tài liệu Agent 1 (`..\Agent viết bài SEO\`) chỉ đọc, không sửa.

## Dữ liệu người dùng cung cấp mỗi tháng
- Danh sách bài đích trên fuwa.com.vn (Mã bài, Từ khóa chính, Danh mục, URL bài đích, brief) và **tổng số backlink của tháng**.
- Nhập vào sheet `INPUT_KEYWORDS` của sổ `Quản lý backlink\Quản lý backlink WP\Tháng MM-YYYY\Quản lý backlink WP.xlsx`.
- Lập kế hoạch tháng (không ghi gì lên WordPress):
  `python monthly_campaign.py --targets <registry.json> --campaign-id <YYYY-MM-nepsongxanh-N> --total N --start YYYY-MM-DD --end YYYY-MM-DD --output outputs\agent-2\monthly\<YYYYMM>\MONTHLY_ALLOCATION.json`
  Mặc định rải giờ 10:00–21:00 (lịch chạy hằng ngày lúc 9:00) và từ chối kế hoạch > 10 bài/ngày (`--max-per-day`).

## Chạy hằng ngày (chế độ mặc định)
Dùng skill `daily-backlink` (`/daily-backlink`). Mỗi lần chỉ xử lý các bài có `planned_date` = hôm nay. **Không bao giờ lên lịch trước bài của các ngày sau** — người dùng đã bỏ cách nạp cả tháng một lần vì dễ bị đánh spam.

## Lệnh hay dùng
- Python: ưu tiên `D:\Codex\Project\AI SEO Agent\Agent viết bài SEO\.venv\Scripts\python.exe` nếu tồn tại, nếu không dùng `python`.
- Xem bài của hôm nay: `python schedule_missing_campaign.py --dry-run`
- Lên lịch bài của hôm nay: `python schedule_missing_campaign.py`
- Xác nhận bài các ngày trước đã public + cập nhật Excel: `python verify_published.py`
- QA lại bài đã lên lịch của một ngày (bài lỗi về Draft): `python daily_qa_guard.py --allocation ... --packages-root ... --planned-date YYYY-MM-DD --audit-output ...`
- Kiểm tra OAuth: `python wordpress_oauth.py status` / `python wordpress_oauth.py verify-read`
- Tạo 1 ảnh (Cloudflare Workers AI, 1:1, ≤100 KB): `python cf_generate_image.py --prompt "..." --seed N --out "...\image-1.jpg"`; kiểm tra credential: `python cf_generate_image.py --check-credentials`
- Test: `python -m unittest`

## Quy tắc an toàn
- Ảnh bài viết luôn tạo mới bằng Cloudflare (không lấy từ thư mục Asset); không logo, chữ, nhãn, thương hiệu, chứng nhận giả.
- Không đọc, in hoặc sửa `.secrets\`, token hay client secret. OAuth chỉ chạy qua `wordpress_oauth.py`; bước `authorize` do người dùng tự bấm trên trình duyệt.
- Không gửi `status=publish` trực tiếp; chỉ `status=future` trong ngày chạy, sau QA PASS và GET readback.
- Timeout hoặc phản hồi mơ hồ: chỉ GET reconcile, không retry mù để tránh bài trùng.
- Không ghi vào website fuwa.com.vn và không sửa file của Agent 1.
