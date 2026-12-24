# HƯỚNG DẪN KẾT NỐI API CÁC NỀN TẢNG — TỪNG BƯỚC

Dự án: Social Backlink Entity FUWA3E · Cập nhật: 14/12/2026 (thêm Blogger, Bluesky, Mastodon; bỏ X)

Mục tiêu: lấy token API cho Tumblr, Threads, Pinterest, LinkedIn, BAND, Blogger, Bluesky và Mastodon, rồi
**đọc thử** từng tài khoản để biết nền tảng nào dùng được. Không bước nào trong tài
liệu này đăng bài.

Thứ tự nên làm (dễ → khó): **Tumblr → BAND → Threads → LinkedIn → Pinterest → Bluesky → Mastodon → Blogger**.

**X đã bỏ** (chủ dự án quyết định 14/12/2026 vì API có phí, D-0039). Phần 5 chỉ giữ để tham khảo, không làm.

---

## PHẦN 0 — CHUẨN BỊ (làm 1 lần)

### 0.1. Mở PowerShell đúng thư mục dự án

1. Mở File Explorer, vào `D:\Codex\Project\AI SEO Agent\Agent backlink Entity`.
2. Bấm vào thanh địa chỉ phía trên, xóa hết, gõ `powershell` rồi Enter.
3. Cửa sổ PowerShell mở ra, dòng nhắc kết thúc bằng `...\Agent backlink Entity>`.

### 0.2. Kiểm tra Python

Gõ:

```powershell
python --version
```

- Nếu hiện `Python 3.12` trở lên → dùng lệnh `python` như trong tài liệu.
- Nếu báo lỗi không tìm thấy, dùng Python có sẵn của dự án viết bài. Gõ dòng này
  **mỗi lần mở PowerShell mới**, rồi thay mọi chữ `python` trong tài liệu bằng `& $py`:

  ```powershell
  $py = "D:\Codex\Project\AI SEO Agent\Agent viết bài SEO\.venv\Scripts\python.exe"
  ```

### 0.3. Ba điều dùng chung cho mọi nền tảng

| Mục | Giá trị |
|---|---|
| Redirect URI / Callback URL khai trong app | `https://localhost:8765/callback` |
| Website | `https://fuwa.com.vn` |
| Link chính sách bảo mật (nếu nền tảng hỏi) | URL trang chính sách bảo mật thật trên fuwa.com.vn |

### 0.4. Cách script lấy token hoạt động

Lệnh `python scripts/connect_platform.py <tên nền tảng>` sẽ:

1. Hỏi **Client ID** (hiện chữ) và **Client Secret** (gõ/dán vào sẽ **không hiện chữ**, đó là bình thường — dán bằng chuột phải rồi Enter).
2. Tự mở trình duyệt tới trang xin quyền của nền tảng. Anh đăng nhập **đúng tài khoản FUWA3E** và bấm **Allow / Cho phép**.
3. Trình duyệt chuyển tới trang báo lỗi *"Không thể truy cập trang web này / localhost từ chối kết nối"*. **Đây là bình thường.**
4. Anh bấm vào thanh địa chỉ trình duyệt, **copy toàn bộ địa chỉ** (bắt đầu bằng `https://localhost:8765/callback?code=...`), quay lại PowerShell, **dán** rồi Enter.
5. Script đổi mã lấy token và lưu vào biến môi trường Windows (dạng `SB_TUMBLR_TOKEN`). Token **không hiện ra màn hình** và **không ghi vào file dự án**.
6. **Đóng PowerShell, mở cửa sổ mới** (biến môi trường mới chỉ có hiệu lực ở cửa sổ mới), rồi kiểm tra:

   ```powershell
   python scripts/check_connections.py tumblr
   ```

   Kết quả `DOC_DUOC` = kết nối thành công, đúng tài khoản.

> Không chụp màn hình, không gửi Client Secret hay token qua chat cho ai, kể cả Claude.

---

## PHẦN 1 — TUMBLR (khoảng 10 phút)

**A. Tạo app**

1. Đăng nhập tumblr.com bằng tài khoản quản lý blog **fuwa3e-ecoenzyme**.
2. Mở https://www.tumblr.com/oauth/apps → bấm **Register application**.
3. Điền form:
   - **Application Name:** `FUWA3E Social Entity Agent`
   - **Application Website:** `https://fuwa.com.vn`
   - **Application Description:** `Đăng bài thương hiệu FUWA3E qua API, có duyệt thủ công từng bài.`
   - **Administrative contact email:** email của anh
   - **Default callback URL:** `https://localhost:8765/callback`
   - **OAuth2 redirect URLs:** `https://localhost:8765/callback`
   - Các ô khác (icon, Twitter…) để trống.
4. Tích ô đồng ý điều khoản, làm captcha, bấm **Register**.
5. Trong danh sách app, ở app vừa tạo:
   - **OAuth Consumer Key** = Client ID
   - Bấm **Show secret key** → **Secret Key** = Client Secret

**B. Lấy token**

```powershell
python scripts/connect_platform.py tumblr
```

Dán Consumer Key, Secret Key → trình duyệt mở → **Allow** → copy URL lỗi localhost → dán vào PowerShell.

**C. Kiểm tra** (cửa sổ PowerShell mới)

```powershell
python scripts/check_connections.py tumblr
```

Kỳ vọng: `DOC_DUOC`, danh sách blog có `fuwa3e-ecoenzyme`.

Ghi chú: token Tumblr chỉ sống ~42 phút, nhưng script đã lưu refresh token nên sẽ **tự làm mới** khi kiểm tra/đăng.

---

## PHẦN 2 — BAND (khoảng 10 phút, không cần dán URL)

**A. Đăng ký dịch vụ**

1. Mở https://developers.band.us → **Log in** bằng tài khoản BAND đang là thành viên nhóm
   `https://www.band.us/band/102233463` (và có quyền đăng bài trong nhóm).
2. Vào **My Apps** → **Register** (đăng ký dịch vụ mới).
3. Điền: **Service name** `FUWA3E Social Entity Agent`, mô tả ngắn, danh mục bất kỳ phù hợp,
   **Redirect URI**: `https://fuwa.com.vn` → đồng ý điều khoản → **Register**.

**B. Lấy token (cách đơn giản BAND hỗ trợ sẵn)**

4. Trong **My Apps**, ở dịch vụ vừa tạo bấm **Connect BAND account** → đồng ý.
5. Trang hiện **Access Token** → bấm copy.
6. Trong PowerShell:

   ```powershell
   python scripts/connect_platform.py band --paste-token
   ```

   Dán token (không hiện chữ) → Enter.

**C. Kiểm tra** (cửa sổ mới)

```powershell
python scripts/check_connections.py band
```

- Kết quả liệt kê các nhóm anh tham gia kèm `band_key`.
- Nếu anh ở **nhiều hơn 1 nhóm**: copy `band_key` của nhóm FUWA3E rồi chạy
  (band_key không phải mật khẩu):

  ```powershell
  setx SB_BAND_KEY "dán_band_key_vào_đây"
  ```

  Mở cửa sổ mới, chạy lại lệnh kiểm tra. Kỳ vọng `permissions` có `posting`.

Ghi chú: bài BAND chỉ hiện trong nhóm → báo cáo là `COMMUNITY_ONLY`, không tính là backlink công khai.

---

## PHẦN 3 — THREADS (khoảng 20 phút)

**A. Tạo app trên Meta**

1. Mở https://developers.facebook.com → đăng nhập Facebook của người quản lý.
   Nếu lần đầu: bấm **Get Started**, xác minh số điện thoại/email để thành tài khoản developer.
2. Bấm **My Apps** → **Create App**.
3. **App details:** tên `FUWA3E Social Entity Agent`, email liên hệ → **Next**.
4. **Use cases:** chọn **Access the Threads API** → **Next**.
5. **Business:** chọn *I don't want to connect a business portfolio yet* (chưa cần) → **Next** → **Create app** (nhập lại mật khẩu Facebook nếu được hỏi).

**B. Bật quyền và khai Redirect URL**

6. Trong app: menu trái **Use cases** → ở *Access the Threads API* bấm **Customize**.
7. Tab **Permissions**: bấm **Add** cho `threads_content_publish` (`threads_basic` đã có sẵn).
8. Tab **Settings**:
   - **Redirect Callback URLs:** `https://localhost:8765/callback`
   - **Uninstall Callback URL:** `https://fuwa.com.vn`
   - **Delete Callback URL:** `https://fuwa.com.vn`
   - Bấm **Save**.
   - Cũng tại trang này ghi lại **Threads App ID** (= Client ID) và **Threads App Secret**
     (bấm **Show**) (= Client Secret). Lưu ý: dùng ID/Secret **của Threads**, không phải Facebook App ID.

**C. Thêm tài khoản Threads làm tester** (để dùng ngay, chưa cần Meta duyệt app)

9. Menu trái **App roles** → **Roles** → **Add People** → chọn **Threads Tester** →
   nhập `fuwa3e_ecoenzyme` → **Add**.
10. Mở https://www.threads.com đăng nhập @fuwa3e_ecoenzyme → **Settings** → **Account** →
    **Website permissions** → **Invites** → **Accept** lời mời.

**D. Lấy token**

```powershell
python scripts/connect_platform.py threads
```

Dán App ID, App Secret → trình duyệt mở → **Allow** → copy URL lỗi localhost → dán.

> Nếu Meta báo *redirect URI không hợp lệ* vì là localhost: ở bước 8 thêm
> `https://fuwa.com.vn/` vào Redirect Callback URLs, rồi chạy
> `python scripts/connect_platform.py threads --redirect-uri https://fuwa.com.vn/`.
> Trình duyệt sẽ về trang chủ fuwa.com.vn kèm `?code=...` — copy địa chỉ đó dán vào.

**E. Kiểm tra** (cửa sổ mới): `python scripts/check_connections.py threads` → kỳ vọng `DOC_DUOC`, username `fuwa3e_ecoenzyme`, có hạn mức đăng (250 bài/24h).

Token Threads sống 60 ngày; script tự làm mới khi còn hạn.

---

## PHẦN 4 — LINKEDIN (khoảng 20 phút)

**A. Cần có Company Page**

LinkedIn bắt buộc mọi app gắn với 1 trang công ty.

1. Nếu FUWA3E **chưa có** Company Page: trên LinkedIn bấm **For Business** (góc trên phải)
   → **Create a Company Page** → **Company** → điền tên, URL `fuwa.com.vn`, ngành, quy mô, logo → **Create page**.
   Tài khoản tạo page phải là admin (nên dùng chính profile fuwa-biotech).

**B. Tạo app**

2. Mở https://www.linkedin.com/developers/apps → **Create app**.
3. Điền: **App name** `FUWA3E Social Entity Agent`; **LinkedIn Page** chọn page FUWA3E;
   **Privacy policy URL** link chính sách bảo mật trên fuwa.com.vn; **App logo** (bắt buộc, dùng logo FUWA3E);
   tích đồng ý → **Create app**.
4. Tab **Settings** → mục *App settings* bấm **Verify** → **Generate URL** → mở URL đó bằng tài khoản admin page → **Verify**.
5. Tab **Products**: bấm **Request access** cho
   - **Share on LinkedIn**
   - **Sign In with LinkedIn using OpenID Connect**
   (tích đồng ý điều khoản; thường được duyệt ngay).
6. Tab **Auth**:
   - Ghi lại **Client ID** và **Primary Client Secret**.
   - Mục **Authorized redirect URLs for your app** → bấm bút chì → **Add redirect URL** →
     `https://localhost:8765/callback` → **Update**.

**C. Lấy token** — đăng nhập LinkedIn bằng **profile fuwa-biotech** (bài sẽ đăng dưới profile người cho phép)

```powershell
python scripts/connect_platform.py linkedin
```

Cách thay thế nếu gặp lỗi: mở https://www.linkedin.com/developers/tools/oauth/token-generator →
chọn app → tích `openid`, `profile`, `w_member_social` → **Request access token** → đăng nhập, **Allow** →
**Copy token** → chạy `python scripts/connect_platform.py linkedin --paste-token` và dán.

**D. Kiểm tra:** `python scripts/check_connections.py linkedin` → kỳ vọng `DOC_DUOC`, tên profile.

Token LinkedIn sống 60 ngày và **không tự làm mới** được → khoảng 2 tháng làm lại bước C một lần
(Claude sẽ nhắc trước khi hết hạn).

---

## PHẦN 5 — X / TWITTER (ĐÃ BỎ — KHÔNG LÀM, chỉ để tham khảo)

**Chi phí:** trả theo lượt — $0,015/bài, **$0,20/bài có link**, $0,005/lượt đọc bài.
Lệnh kiểm tra đọc 1 lượt thông tin tài khoản (chi phí rất nhỏ).

**A. Tài khoản developer**

1. Đăng nhập x.com bằng **@fuwa3e_enzyme**.
2. Mở https://console.x.com → đăng nhập → đồng ý **Developer Agreement**. Nếu được hỏi mô tả mục đích, dán:
   `We publish a small number of human-reviewed brand posts for FUWA3E (eco enzyme products) via the official API. No automated replies, likes, follows or bulk posting.`
3. Mục **Billing / Credits**: thêm thẻ và mua credit (ví dụ $5). *Phần thanh toán anh tự làm.*
   Nếu có ô giới hạn chi tiêu (spending limit), đặt mức anh muốn.

**B. Tạo app**

4. **Apps** (hoặc Projects & Apps) → **Create App** → đặt tên `FUWA3E Social Entity Agent`.
5. Trong app → **User authentication settings** → **Set up**:
   - **App permissions:** `Read and write`
   - **Type of App:** `Web App, Automated App or Bot`
   - **Callback URI / Redirect URL:** `https://localhost:8765/callback`
   - **Website URL:** `https://fuwa.com.vn`
   - **Save**.
6. Tab **Keys and tokens** → mục **OAuth 2.0 Client ID and Client Secret** → copy **Client ID**;
   bấm **Generate/Regenerate** Client Secret và copy ngay (chỉ hiện 1 lần).

**C. Lấy token**

```powershell
python scripts/connect_platform.py x
```

Đăng nhập @fuwa3e_enzyme → **Authorize app** → copy URL lỗi localhost → dán.

**D. Kiểm tra:** `python scripts/check_connections.py x` → kỳ vọng `DOC_DUOC`, username `fuwa3e_enzyme`.

Token X sống 2 giờ; script tự làm mới bằng refresh token.

---

## PHẦN 6 — PINTEREST (có bước chờ Pinterest duyệt)

**A. Chuyển tài khoản sang Business** (miễn phí)

1. Đăng nhập pinterest.com bằng **fuwa3e_ecoenzyme** → ảnh đại diện → **Settings** →
   **Account management** → mục *Account changes* → **Convert to a business account** → làm theo hướng dẫn.

**B. Tạo app**

2. Mở https://developers.pinterest.com → **Log in** → **My apps** → **Connect app** (tạo app).
3. Điền: tên app, mô tả (dùng câu ở Tumblr), **Company website** `https://fuwa.com.vn`,
   **Privacy policy** link fuwa.com.vn → gửi.
4. Pinterest xét **Trial access** (có thể mất vài ngày, có email báo).
5. Khi được duyệt, mở app trong **My apps**:
   - Ghi lại **App id** và **App secret key** (bấm Show).
   - Mục **Redirect URIs** → thêm `https://localhost:8765/callback` → lưu.

**C. Lấy token**

```powershell
python scripts/connect_platform.py pinterest
```

Đăng nhập fuwa3e_ecoenzyme → **Give access** → copy URL lỗi localhost → dán.

**D. Kiểm tra:** `python scripts/check_connections.py pinterest` → kỳ vọng `DOC_DUOC`, `account_type = BUSINESS`, danh sách board.

**E. Lưu ý quan trọng:** với **Trial access**, Pin tạo qua API chỉ là bản sandbox, chỉ anh nhìn thấy.
Muốn Pin công khai phải xin **Standard access**: My apps → **Upgrade** → nộp **video demo** quay
luồng đăng nhập OAuth và tạo Pin. Claude sẽ chuẩn bị luồng demo khi tới bước này.

---

## PHẦN 7 — BLOGGER (khoảng 25 phút)

Blogger là blog miễn phí của Google. Kết nối qua Google Cloud (miễn phí, không cần thẻ).

**A. Tạo blog (nếu chưa có)**

1. Vào https://www.blogger.com, đăng nhập **tài khoản Google của FUWA3E**.
2. Bấm **Tạo blog mới** (*Create blog*).
3. Tên blog: `FUWA3E Eco Enzyme` (hoặc tên thương hiệu anh muốn) → **Tiếp theo**.
4. Địa chỉ: thử `fuwa3e.blogspot.com` (nếu bị trùng thì thêm chữ, vd `fuwa3e-ecoenzyme`) → **Tiếp theo**.
5. Tên hiển thị: `FUWA3E` → **Hoàn tất**.
6. Vào **Cài đặt** của blog → mục **Giới thiệu** ghi ngắn về FUWA3E và link `https://fuwa.com.vn`.

**B. Tạo dự án Google Cloud và bật Blogger API**

1. Vào https://console.cloud.google.com, đăng nhập **cùng tài khoản Google** ở bước A.
   Lần đầu sẽ hỏi quốc gia và đồng ý điều khoản → tick → **Agree and continue**.
2. Trên thanh trên cùng bấm ô chọn dự án → **New project** (*Dự án mới*).
   Project name: `FUWA3E Social Entity` → **Create**. Đợi vài giây rồi chọn đúng dự án vừa tạo.
3. Ô tìm kiếm trên cùng gõ **Blogger API v3** → bấm kết quả → bấm **Enable** (*Bật*).

**C. Màn hình đồng ý OAuth (Google Auth Platform)**

1. Ô tìm kiếm gõ **Google Auth Platform** (hoặc menu ☰ → *APIs & Services* → *OAuth consent screen*) → **Get started**.
2. **App information:** App name `FUWA3E Social Entity Agent`, User support email = email của anh → **Next**.
3. **Audience:** chọn **External** → **Next**.
4. **Contact information:** email của anh → **Next**.
5. Tick đồng ý chính sách → **Continue** → **Create**.
6. Vào mục **Audience** (cột trái) → bấm **Publish app** → **Confirm**.
   Trạng thái phải là **In production**. (Nếu để *Testing*, Google xóa quyền sau 7 ngày, phải kết nối lại liên tục.)

**D. Tạo Client ID**

1. Cột trái bấm **Clients** → **+ Create client**.
2. **Application type:** chọn **Desktop app** (*Ứng dụng dành cho máy tính*).
3. Name: `FUWA3E Agent Desktop` → **Create**.
4. Hiện hộp thoại có **Client ID** và **Client secret**. Để nguyên hộp thoại này, sang bước E.
   *Không bấm Download JSON vào thư mục dự án, không gửi Secret cho Claude.*

**E. Chạy lệnh lấy token**

```powershell
python scripts/connect_platform.py blogger
```

1. "Nhập Client ID": copy **Client ID** dán vào (chuột phải hoặc Ctrl+V) → Enter.
2. "Copy Client Secret ...": copy **Client secret** trên trình duyệt → quay lại PowerShell bấm Enter.
   Script báo *đã nhận ... ký tự*.
3. Trình duyệt mở trang Google → chọn **đúng tài khoản Google có blog**.
4. Hiện **"Google hasn't verified this app"** (*Google chưa xác minh ứng dụng này*): đây là app của chính anh,
   bấm **Advanced** (*Nâng cao*) → **Go to FUWA3E Social Entity Agent (unsafe)**.
5. Màn hình xin quyền "Quản lý tài khoản Blogger" → **Continue** / **Cho phép**.
6. Trình duyệt chuyển sang trang lỗi **localhost** (*không thể truy cập trang web này*). Bình thường.
   Copy **toàn bộ địa chỉ** trên thanh địa chỉ (bắt đầu bằng `http://localhost:8765/?state=...&code=...`) → dán vào "Dán URL:" → Enter.
7. Thấy `ĐÃ LƯU: SB_BLOGGER_TOKEN, SB_BLOGGER_REFRESH_TOKEN, ...` là xong.

**F. Kiểm tra** (mở PowerShell **mới**):

```powershell
python scripts/check_connections.py blogger
```

Kết quả `DOC_DUOC` kèm địa chỉ blog là được. Token tự làm mới bằng refresh token.

---

## PHẦN 8 — BLUESKY (khoảng 10 phút, dễ nhất)

Bluesky không cần tạo app. Chỉ cần tạo **App Password** (mật khẩu riêng cho ứng dụng, thu hồi được bất cứ lúc nào).

**A. Tạo tài khoản (nếu chưa có)**

1. Vào https://bsky.app → **Create account** (*Tạo tài khoản*).
2. Hosting provider để mặc định **Bluesky Social**.
3. Nhập email của FUWA3E, mật khẩu, ngày sinh → **Next**.
4. Handle (tên tài khoản): gõ `fuwa3e` → sẽ thành `fuwa3e.bsky.social` (nếu trùng thì `fuwa3e-ecoenzyme`) → **Next**.
5. Làm bước xác minh nếu Bluesky yêu cầu (anh tự làm, Claude không làm hộ), hoàn tất đăng ký.
6. Mở email, bấm link **xác minh email** của Bluesky (chưa xác minh email thì sau này không đăng bài qua API được).
7. Vào **Profile** → **Edit profile**: ảnh đại diện logo FUWA3E, tên hiển thị `FUWA3E`, mô tả ngắn có `fuwa.com.vn` → **Save**.

**B. Tạo App Password**

1. Bấm **Settings** (*Cài đặt*, biểu tượng bánh răng) → **Privacy and security** (*Quyền riêng tư và bảo mật*) → **App passwords**.
   (Hoặc mở thẳng https://bsky.app/settings/app-passwords)
2. Bấm **Add App Password**.
3. Tên: `fuwa-agent`. **Không** tick "Allow access to your direct messages" → **Next** / **Create App Password**.
4. Hiện mật khẩu dạng `xxxx-xxxx-xxxx-xxxx`. **Để nguyên màn hình này** (chỉ hiện 1 lần), sang bước C.

**C. Chạy lệnh**

```powershell
python scripts/connect_platform.py bluesky
```

1. "Nhập handle Bluesky": gõ `fuwa3e.bsky.social` (đúng handle của anh, không có `@`) → Enter.
2. "Copy App Password ...": bấm nút **copy** cạnh App Password trên trình duyệt → quay lại PowerShell bấm Enter.
3. Thấy `ĐÃ LƯU: SB_BLUESKY_TOKEN, SB_BLUESKY_REFRESH_TOKEN, SB_BLUESKY_DID, SB_BLUESKY_HANDLE, SB_BLUESKY_PDS` là xong.
4. Quay lại trình duyệt bấm **Done**.

*Lưu ý:* dùng **App Password**, tuyệt đối không nhập mật khẩu đăng nhập Bluesky vào script.

**D. Kiểm tra** (PowerShell **mới**): `python scripts/check_connections.py bluesky` → `DOC_DUOC` + handle là được.

*Gợi ý thêm (làm sau, tăng tín hiệu thương hiệu):* Bluesky cho dùng **tên miền làm handle** (`@fuwa.com.vn`) bằng cách thêm 1 bản ghi DNS. Khi nào anh muốn Claude sẽ hướng dẫn riêng.

---

## PHẦN 9 — MASTODON (khoảng 15 phút)

Mastodon gồm nhiều máy chủ. Đề xuất dùng **mastodon.social** (máy chủ lớn nhất, mở đăng ký).

**A. Tạo tài khoản (nếu chưa có)**

1. Vào https://mastodon.social → **Create account** (*Tạo tài khoản*).
2. Đọc và đồng ý nội quy máy chủ → nhập tên hiển thị `FUWA3E`, username `fuwa3e` (nếu trùng thì `fuwa3e_ecoenzyme`), email, mật khẩu, ngày sinh → tick đồng ý → **Sign up**.
3. Mở email, bấm link xác nhận.
4. Vào **Edit profile** (*Sửa hồ sơ*): ảnh logo, mô tả ngắn; mục **Extra fields** (*Trường bổ sung*) thêm `Website` = `https://fuwa.com.vn` → **Save changes**.

**B. Tạo ứng dụng và lấy token**

1. Bấm **Preferences** (*Cài đặt*) → cột trái **Development** (*Phát triển*) → **New application** (*Ứng dụng mới*).
   (Hoặc mở thẳng https://mastodon.social/settings/applications/new)
2. **Application name:** `FUWA3E Agent`.
3. **Application website:** `https://fuwa.com.vn`.
4. **Redirect URI:** để nguyên mặc định (`urn:ietf:wg:oauth:2.0:oob`).
5. **Scopes** (*Phạm vi*): chỉ để tick 3 ô sau, bỏ tick các ô khác:
   - `read`
   - `write:statuses`
   - `write:media`
   (Bỏ tick `write` tổng, `follow`, `push`, `profile` nếu đang được tick.)
6. Kéo xuống bấm **Submit** (*Gửi*).
7. Trong danh sách bấm vào tên **FUWA3E Agent**. Thấy 3 dòng *Client key*, *Client secret*, **Your access token** (*Mã truy cập của bạn*).
   Chỉ cần **Your access token**.

**C. Chạy lệnh**

```powershell
python scripts/connect_platform.py mastodon
```

1. "Máy chủ Mastodon của bạn [mastodon.social]": bấm Enter (nếu dùng máy chủ khác thì gõ tên, vd `mastodon.online`).
2. "Copy access token Mastodon ...": bôi đen toàn bộ **Your access token** trên trình duyệt → Ctrl+C → quay lại PowerShell bấm Enter.
3. Thấy `ĐÃ LƯU: SB_MASTODON_INSTANCE, SB_MASTODON_TOKEN` là xong.

**D. Kiểm tra** (PowerShell **mới**): `python scripts/check_connections.py mastodon` → `DOC_DUOC` + username; báo cáo còn ghi giới hạn ký tự thật của máy chủ (thường 500).

*Lưu ý:* token Mastodon không hết hạn. Muốn thu hồi: vào lại trang ứng dụng → bấm **Delete** app hoặc **Regenerate access token**.

---

## PHẦN 10 — KIỂM TRA TẤT CẢ VÀ BÁO CLAUDE

Khi đã làm xong các nền tảng muốn dùng, mở PowerShell mới và chạy:

```powershell
python scripts/check_connections.py
```

Ví dụ kết quả:

```
NỀN TẢNG   KẾT QUẢ                 CHI TIẾT
tumblr     DOC_DUOC                fuwa3e
threads    DOC_DUOC                fuwa3e_ecoenzyme
...
Báo cáo: outputs\connection_checks\20261211_170000.json
```

Sau đó nhắn Claude: **"đã kiểm tra kết nối xong"**. Claude sẽ đọc file báo cáo (không chứa token),
cập nhật sheet `KET_NOI_API`, chốt quy tắc viết theo từng nền tảng và đề xuất bài đăng thử đầu tiên.

---

## XỬ LÝ LỖI THƯỜNG GẶP

| Lỗi | Nguyên nhân | Cách sửa |
|---|---|---|
| `redirect_uri_mismatch` / *redirect URI không hợp lệ* | Redirect URI trong app khác với lệnh | Khai đúng `https://localhost:8765/callback` (không thừa dấu `/` cuối), lưu app, chạy lại. Blogger: client phải là **Desktop app** |
| Blogger `access_denied` / *app chưa được xác minh* | Bấm Back ở màn hình cảnh báo | Bấm **Advanced → Go to ... (unsafe)** |
| Bluesky `HTTP 401 ... AuthenticationRequired` | Sai handle hoặc dùng mật khẩu đăng nhập | Dùng **App Password** mới, gõ đúng handle (vd `fuwa3e.bsky.social`) |
| `invalid_client` / `HTTP 401` khi đổi mã | Sai Client ID hoặc Secret | Chạy lại, trả lời `n` khi được hỏi "Dùng lại?" và dán lại cho đúng |
| `không tìm thấy 'code'` | Dán thiếu URL | Copy **toàn bộ** địa chỉ trên thanh địa chỉ |
| `state không khớp` | Dán URL của lần chạy cũ | Chạy lại lệnh từ đầu, dùng link mới |
| `KHONG_CO_TOKEN` ngay sau khi kết nối | Chưa mở cửa sổ PowerShell mới | Đóng và mở PowerShell mới |
| `SAI_TAI_KHOAN` | Đăng nhập nhầm tài khoản trong trình duyệt | Đăng xuất, đăng nhập đúng tài khoản FUWA3E, chạy lại bước lấy token |
| `THIEU_QUYEN` | Chưa bật quyền / chưa nhận lời mời tester | Threads: kiểm tra bước C; LinkedIn: kiểm tra tab Products |
| `TOKEN_HET_HAN_HOAC_SAI` | Token hết hạn | `python scripts/connect_platform.py <tên> --refresh`, hoặc lấy token lại |

## THU HỒI / XÓA TOKEN

Xóa token khỏi máy (ví dụ X):

```powershell
[Environment]::SetEnvironmentVariable("SB_X_TOKEN", $null, "User")
[Environment]::SetEnvironmentVariable("SB_X_REFRESH_TOKEN", $null, "User")
```

Và gỡ quyền app trong cài đặt bảo mật của nền tảng (mục *Connected apps / Apps and sessions*).

## BIẾN MÔI TRƯỜNG ĐƯỢC TẠO

| Nền tảng | Biến |
|---|---|
| Mỗi nền tảng | `SB_<TÊN>_CLIENT_ID`, `SB_<TÊN>_CLIENT_SECRET`, `SB_<TÊN>_TOKEN`, có thể có `SB_<TÊN>_REFRESH_TOKEN`, `SB_<TÊN>_TOKEN_EXPIRES_AT` |
| BAND | `SB_BAND_TOKEN`, `SB_BAND_KEY` |
| Bluesky | `SB_BLUESKY_IDENTIFIER`, `SB_BLUESKY_APP_PASSWORD`, `SB_BLUESKY_TOKEN`, `SB_BLUESKY_REFRESH_TOKEN`, `SB_BLUESKY_DID`, `SB_BLUESKY_HANDLE`, `SB_BLUESKY_PDS` |
| Mastodon | `SB_MASTODON_INSTANCE`, `SB_MASTODON_TOKEN` |

Các biến này nằm trong tài khoản Windows của anh. Ai dùng chung tài khoản Windows có thể đọc được, nên không đăng nhập máy này cho người khác dùng chung.

## NGUỒN TÀI LIỆU CHÍNH THỨC

- Tumblr API v2 (OAuth2): https://www.tumblr.com/docs/api/v2
- BAND OAuth & API: https://developers.band.us/develop/guide/api/get_authorization_code_from_user
- Threads access token: https://developers.facebook.com/documentation/threads/get-started/get-access-tokens-and-permissions
- Threads long-lived token: https://developers.facebook.com/documentation/threads/get-started/long-lived-tokens
- LinkedIn token generator: https://learn.microsoft.com/en-gb/linkedin/shared/authentication/developer-portal-tools
- X OAuth 2.0 PKCE: https://docs.x.com/fundamentals/authentication/oauth-2-0/user-access-token
- X pricing: https://docs.x.com/x-api/getting-started/pricing
- Pinterest access tiers: https://developers.pinterest.com/docs/key-concepts/access-tiers/
- Blogger API v3: https://developers.google.com/blogger/docs/3.0/using
- Google OAuth cho ứng dụng desktop: https://developers.google.com/identity/protocols/oauth2/native-app
- Bluesky API (tạo phiên, giới hạn): https://docs.bsky.app/docs/advanced-guides/rate-limits
- Mastodon API (ứng dụng, giới hạn): https://docs.joinmastodon.org/client/token/ , https://docs.joinmastodon.org/api/rate-limits/
