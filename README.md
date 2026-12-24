# AI Agent SEO

Bộ 5 agent SEO chạy cùng Claude Code (hoặc Codex) trên Windows, phục vụ viết bài, tối ưu bài và đi backlink cho các site Fuwa3e, Nếp Sống Xanh và Góc Nhà Sạch.

## Các agent

| Thư mục | Việc agent làm | Nền tảng |
|---|---|---|
| `Agent viết bài SEO (gocnhasach.blogspot.com)` | Viết bài SEO theo Content Plan, đăng bản nháp lên Blogger | Blogger API (OAuth Google) |
| `Agent viết bài SEO (nepsongxanh.wordpress.com)` | Viết bài SEO theo Content Plan, đăng bản nháp lên WordPress.com | WordPress.com API (OAuth) |
| `Agent đi backlink SEO (nepsongxanh.wordpress.com)` | Viết và lên lịch bài backlink trỏ về site chính, ghi sổ quản lý backlink | WordPress.com API (OAuth) |
| `Agent backlink Entity` | Viết bài social (Tumblr, Threads, LinkedIn, Pinterest...) để xây entity cho thương hiệu, cần người duyệt trước khi đăng | API từng mạng xã hội |
| `Tối ưu bài viết SEO` | Kiểm tra và tối ưu lại bài cũ trên site WordPress (Rank Math), theo dõi Search Console | WordPress REST + Rank Math, Google Search Console |

Hai thư mục đi kèm **bắt buộc phải giữ nguyên vị trí**, vì các agent trên đọc quy tắc từ đây:

- `Skills/` — bộ quy tắc viết bài chung (`nep-song-xanh-seo-writer`, `Viết bài SEO Agent 1`).
- `Agent viết bài SEO` — Agent 1 viết bài cho fuwa.com.vn. Agent "Tối ưu bài viết SEO" lấy quy tắc từ đây, Agent đi backlink dùng môi trường Python của nó.

## Cài đặt (làm một lần)

> Cách nhanh nhất: gửi file **`HUONG DAN CAI DAT AI Agent SEO.docx`** (ở thư mục gốc repo) cho trợ lý AI và nói "hãy hướng dẫn tôi cài agent số ...". File có hướng dẫn đầy đủ cho cả 5 agent.

**Cần có:** Windows 10/11, [Python 3.12+](https://www.python.org/downloads/), [Git](https://git-scm.com/download/win), Claude Code hoặc Codex.

1. **Tải về đúng đường dẫn.** Các file hướng dẫn của agent ghi đường dẫn tuyệt đối `D:\Codex\Project\AI SEO Agent\...`, nên cách đơn giản nhất là đặt repo đúng chỗ đó:

   ```powershell
   git clone https://github.com/nguyenquochiep1107/AI-Agent-SEO.git "D:\Codex\Project\AI SEO Agent"
   ```

   Nếu đặt ở chỗ khác, hãy tìm và thay chuỗi `D:\Codex\Project\AI SEO Agent` trong các file `.md`, `.json`, `.claude/settings.json` và trong `Agent đi backlink SEO (nepsongxanh.wordpress.com)/schedule_missing_campaign.py` (biến `LEGACY_PYTHON`).

2. **Tạo môi trường Python cho từng agent.** Mở PowerShell trong thư mục của agent rồi chạy:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

   Riêng hai agent có file `pyproject.toml` thì cài bằng lệnh khác:

   ```powershell
   # Agent backlink Entity
   .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
   # Tối ưu bài viết SEO (thêm ,gsc nếu dùng Search Console)
   .\.venv\Scripts\python.exe -m pip install -e ".[dev,gsc]"
   ```

3. **Điền thông tin kết nối.** Mỗi agent có file mẫu `.env.example` (một số agent có thêm `.env.agent2.example`, `.env.serp.example`, `agent2_wordpress_oauth.json.example`). Sao chép mỗi file mẫu thành file thật (bỏ chữ `.example`) rồi điền thông tin site và tài khoản **của bạn**.

4. **Kết nối tài khoản (OAuth).** Chạy script kết nối của từng agent và đăng nhập trên trình duyệt. Token sẽ được lưu trong `.secrets/` trên máy bạn:
   - Góc Nhà Sạch: `python blogger_oauth_connect.py`
   - Nếp Sống Xanh (viết bài): `python wpcom_oauth_connect.py`
   - Nếp Sống Xanh (backlink): xem `README_WORDPRESS_OAUTH.md`
   - Backlink Entity: `python scripts/connect_platform.py <tên nền tảng>` (chi tiết trong `docs/platform_policies/HUONG_DAN_KET_NOI_API.md`)
   - Tối ưu bài viết: xem `README.md` trong thư mục agent

5. **Kiểm tra.** Chạy `.\.venv\Scripts\python.exe -m pytest -q` trong thư mục agent. Agent backlink Entity, Tối ưu bài viết SEO và Agent đi backlink đều chạy được test ngay. Agent viết bài SEO (fuwa) cần file `.env` trước khi chạy test.

## Cách dùng hằng ngày

Mở thư mục của agent trong Claude Code. Agent sẽ tự đọc `CLAUDE.md` / `AGENT.md` và bộ quy tắc trong `Skills/`. Bạn chỉ cần ra lệnh, ví dụ: "viết bài mã GNS-001", "chạy backlink hôm nay", "tối ưu các bài trong bảng từ khóa".

Dữ liệu đầu vào nằm trong thư mục của từng agent: `Bảng từ khóa`, `Content plant`, `Quản lý backlink`. Hãy thay bằng dữ liệu của site bạn nếu dùng cho site khác.

## Không có trong repo (cố ý)

- Mật khẩu, token, file `.env`, thư mục `.secrets/`: mỗi người tự tạo khi kết nối tài khoản của mình.
- `.venv/`: tạo lại ở bước 2.
- `outputs/`, `runtime/` và các file `.bak`: đây là kết quả chạy và bản sao lưu trên máy gốc, agent sẽ tự tạo lại khi chạy.
