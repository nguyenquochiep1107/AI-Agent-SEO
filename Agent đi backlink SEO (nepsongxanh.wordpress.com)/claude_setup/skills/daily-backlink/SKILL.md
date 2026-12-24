---
name: daily-backlink
description: Chạy phiên backlink hằng ngày cho nepsongxanh.wordpress.com — viết, QA và lên lịch đúng các bài của hôm nay theo MONTHLY_ALLOCATION, cập nhật sổ Excel và ghi báo cáo ngày. Dùng khi người dùng hoặc Task Scheduler yêu cầu chạy backlink hôm nay.
---

# Phiên backlink hằng ngày

Làm đúng thứ tự, chỉ cho **ngày hôm nay** (giờ Việt Nam, +07:00).

1. Đọc `CLAUDE.md`, `Skills/FUWA3E_AGENT2_WP_BACKLINK_WRITER_SKILL.md` và `Skills/QUY_TRINH_VIET_BAI_BACKLINK_AGENT2_WP.md`.
2. Kiểm tra kết nối: `python wordpress_oauth.py verify-read`. Nếu lỗi quyền/token: dừng, ghi báo cáo `AUTH_BLOCKED` và nhắc người dùng chạy `python wordpress_oauth.py authorize`.
3. Xác định tháng đang chạy: `outputs/agent-2/monthly/<YYYYMM>/MONTHLY_ALLOCATION.json`. Nếu chưa có allocation cho tháng này: dừng, báo cần người dùng gửi danh sách bài đích và số backlink của tháng.
4. `python verify_published.py`: GET xác nhận các bài của những ngày trước đã public, cập nhật permalink và thời gian thật vào sổ Excel. Bài chưa public thì ghi vào báo cáo, không ghi gì lên WordPress.
5. `python schedule_missing_campaign.py --dry-run` → danh sách instance của hôm nay. Nếu rỗng: ghi báo cáo `NO_WORK_TODAY` và kết thúc.
6. Với mỗi instance chưa có package: viết bài theo Skill (góc nhìn riêng, 1.900–2.100 từ, 4 H2 × 2 H3 + Kết luận, 1 link fuwa.com.vn với anchor = Từ khóa chính, ít nhất 1 internal link tới bài trên nepsongxanh, danh mục theo bảng ánh xạ). Ảnh:
   - Tạo 4 ảnh mới: `python cf_generate_image.py --prompt "<tiếng Anh, khớp H2.N>" --seed <số> --out "outputs/agent-2/monthly/<YYYYMM>/packages/<Mã bài>/<run-id>/media_prepared/image-N.jpg"`. Không dùng ảnh thư mục Asset.
   - Mở xem từng ảnh; có chữ, logo, nhãn, vật thể dị dạng hoặc `near_duplicates` khác rỗng thì tạo lại với prompt/seed khác (tối đa 3 lần/ảnh).
   - Upload 4 ảnh lên nepsongxanh (theo luồng của `publish_test_post.py`: `wordpress_publisher._post_multipart` tới `MEDIA_ENDPOINT` với title/ALT/caption), lấy URL + media ID, ảnh 1 làm Featured.
   Lưu `article_package.json` + `IMAGE_MANIFEST.md` trong thư mục package với `schedule_at` = `planned_schedule_at` của instance. Chạy QA (`daily_qa_guard._audit_payload`), tự sửa đến khi PASS hoặc ghi trạng thái chặn.
7. `python schedule_missing_campaign.py` để lên lịch các package PASS của hôm nay (`status=future`, GET readback, ghi Excel sau mỗi bài). Sau đó có thể chạy `daily_qa_guard.py --allocation ... --packages-root ... --planned-date <hôm nay> --audit-output ...` để QA lại bài đã lên lịch (bài lỗi được đưa về Draft).
8. Ghi `outputs/agent-2/monthly/<YYYYMM>/DAILY_RUN_REPORT_<YYYYMMDD>.md`: quota hôm nay, số đã lên lịch, Post ID + giờ đăng, instance lỗi và lý do, kết luận `DAY_COMPLETE` hoặc `DAY_INCOMPLETE`.

Không bao giờ:
- lên lịch bài của ngày mai trở đi, hoặc dồn bài thiếu của hôm qua vào hôm nay;
- gửi `status=publish` trực tiếp;
- đọc hay in nội dung `.secrets\`.
