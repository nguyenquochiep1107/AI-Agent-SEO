# Ranh giới Agent 1 và Agent 2

## Agent 1 — SEO Writer

Agent 1 viết **bài Post mới** cho FUWA3E Home Care từ Content Plan/keyword
đã được duyệt. Agent 1 chịu trách nhiệm nghiên cứu, viết, QA, chuẩn bị ảnh và
bàn giao Publisher theo quy trình riêng.

Agent 1 không phải nguồn giao việc cho Agent 2. Content Plan và bảng keyword
của Agent 1 không được tự động dùng để chọn URL cần tối ưu trong Agent 2.

## Agent 2 — Existing Article Optimizer

Agent 2 tối ưu **bài đã tồn tại trên toàn website `fuwa.com.vn`**. Không giới
hạn URL theo category. Một URL chỉ đủ điều kiện khi có trong Sheet1 và được
xác minh là bài hiện có trên đúng domain. WordPress taxonomy/category vẫn được
bảo vệ và không bị thay đổi.

`https://fuwa.com.vn/`

Đầu vào bắt buộc của Agent 2 là:

1. Bảng keyword do người dùng cung cấp, gồm keyword chính/phụ.
2. Danh sách URL bài viết hiện có do người dùng cung cấp.
3. Rule Pack kế thừa brand/editorial rules từ Agent 1.

Agent 2 thực hiện:

- đọc bài hiện tại;
- nghiên cứu SERP/AIO và đối thủ theo keyword được giao;
- lập content-gap;
- đề xuất/soạn patch vào bài hiện tại;
- giữ nguyên URL, identity, media, CTA, block CMS và metadata ngoài allowlist;
- chỉ cập nhật URL cũ sau khi có staging/approval/safety gate riêng.

Agent 2 không được:

- tạo Post mới;
- lấy keyword của Agent 1 thay cho workbook người dùng;
- tự chọn URL khác hoặc tự đổi URL;
- coi bài mới trong Content Plan Agent 1 là bài cần tối ưu;
- publish/schedule/cập nhật CMS ở Phase 2 fixture/dry-run.

## Tách credential và runtime

- Agent 1 và Agent 2 dùng WordPress user/Application Password riêng.
- Agent 1 giữ `.env` riêng trong thư mục Agent 1; Agent 2 dùng `.env.agent2` ở
  thư mục Agent 2.
- Agent 2 không đọc, kế thừa hoặc fallback sang credential của Agent 1.
- Agent 1 chỉ cung cấp Rule Pack/editorial policy đã nhập có provenance; không
  cung cấp live CMS connection cho Agent 2.

