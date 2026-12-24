---
name: social-backlink-writer
description: Viết, kiểm tra và đăng backlink social cho FUWA3E (Tumblr, Threads, LinkedIn, Pinterest, BAND) theo lịch trong sheet KIEM_SOAT_BACKLINK. Dùng mỗi khi viết hoặc đăng bài backlink social.
---

# Social backlink writer — FUWA3E

Trước khi làm bất cứ việc gì, đọc đầy đủ theo thứ tự:

1. `Skills/QUY_TRINH_VIET_BAI_BACKLINK_SOCIAL.md` — 10 bước bắt buộc.
2. `Skills/QUY_TAC_VIET_BACKLINK_SOCIAL.md` — quy tắc góc nhìn, anchor (A 30% / B 40% / C 30%), thương hiệu, câu cấm, nhịp đăng.
3. `Skills/platforms/<NỀN TẢNG>.md` của nền tảng đang viết.
4. `CLAUDE.md` và `AGENTS.md` — quy tắc an toàn của dự án.

Bắt buộc:
- Chỉ viết bài của hôm nay theo cột NGÀY GIỜ DỰ KIẾN trong `KIEM_SOAT_BACKLINK`.
- Mỗi bài đúng 1 link tới URL `URL_VERIFIED`; đọc bài gốc trước khi viết.
- Không đăng khi anh Hiệp chưa duyệt đúng MÃ BÀI; đăng bằng `scripts/publish_approved.py --confirm <MÃ BÀI>`, chạy 1 lần, không thử lại mù.
- Không ghi dofollow, đã index hay lên top khi chưa có bằng chứng.
- Sau khi đăng, ghi sổ theo bước 9.
