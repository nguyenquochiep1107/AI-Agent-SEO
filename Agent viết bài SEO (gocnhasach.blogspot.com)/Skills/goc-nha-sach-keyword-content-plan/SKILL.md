---
name: goc-nha-sach-keyword-content-plan
description: Chia bảng từ khóa thành từng bài và lập hoặc bổ sung Content Plan SEO + GEO cho Góc Nhà Sạch. Dùng khi người dùng đưa bảng từ khóa mới, bảng từ khóa tháng sau, hoặc hỏi cách chia từ khóa chính, từ khóa phụ, long-tail. Không dùng để viết bài.
---

# Góc Nhà Sạch: chia từ khóa theo bài và lập Content Plan

Skill này riêng cho dự án Góc Nhà Sạch. Quy tắc rút ra từ Content Plan 93 bài của Nếp Sống Xanh.

| Dữ liệu | Đường dẫn trong thư mục dự án |
|---|---|
| Bảng từ khóa (chỉ đọc) | `Bảng từ khóa\GOCNHASACH_AGENT1_BANG_TU_KHOA.xlsx` |
| Content Plan (ghi) | `Content plant\GOCNHASACH_AGENT1_CONTENT_PLAN_SEO_GEO.xlsx` |
| Script kiểm tra (chỉ đọc) | `Skills\goc-nha-sach-keyword-content-plan\scripts\check_content_plan.py` |

Người dùng có thể đưa bảng tháng sau bằng file khác. Khi đó dùng file người dùng chỉ định.

## 1. Quy tắc chia từ khóa

1. **Một bài có nhiều từ khóa:** đúng 1 từ khóa chính, 0 đến 5 từ khóa phụ, 0 đến 4 long-tail. Đây là mức đã dùng, không phải chỉ tiêu; đừng nhồi thêm cho đủ số.
2. **Một từ khóa chỉ gán cho một bài.** Không để cùng một từ ở hai bài, dù khác vai trò.
3. **Gom theo nhu cầu tìm kiếm, không gom theo chữ giống nhau.** Câu hỏi quyết định: một bài có trả lời trọn vẹn cho người gõ từ A và người gõ từ B không? Có thì chung bài, không thì tách.
4. **Từ khóa chính** là từ nói đúng nhất chủ đề của cả bài và có volume. Hai từ cùng nghĩa thì ưu tiên từ có volume cao hơn. Không chọn từ volume cao nếu nó chỉ là một ý nhỏ của bài.
5. **Từ khóa phụ** lấy từ sheet `01_TU_KHOA_POST`: từ đồng nghĩa, biến thể, hoặc ý con cùng bài.
6. **Long-tail** lấy từ sheet `02_LONG_TAIL_POST`, gán vào bài trả lời được câu đó.
7. **Volume 0 hoặc trống:** không dùng làm từ khóa chính, vì Hiep yêu cầu từ khóa phải có volume. Có bài cùng nhu cầu thì làm từ khóa phụ, không có thì để `Dự phòng`. Long-tail không cần volume.
8. Không sửa chữ, volume, Difficulty của từ gốc. Không tự nghĩ thêm từ khóa hoặc số liệu. Volume dạng chữ thì đổi sang số (`1.900` thành 1900).

### Gom chung hay tách riêng

| Trường hợp | Cách làm | Ví dụ |
|---|---|---|
| Đồng nghĩa, cùng câu trả lời | Chung bài | `cách tẩy ố kính ô tô` và `tẩy ố kính ô tô` |
| Khái niệm và cách làm của cùng một thứ | Chung bài | `thực phẩm sạch là gì` và `thực phẩm sạch` |
| Từ rộng và một ý con nhỏ | Chung bài, ý con là từ phụ | `cách vệ sinh tủ lạnh` và `cách khử mùi tủ lạnh` |
| Cùng chủ đề nhưng khác đối tượng hoặc khác cách làm | Tách bài | `cách vệ sinh máy giặt` và `cách vệ sinh máy giặt cửa trước` |
| Một bên muốn học cách làm, một bên muốn chọn mua | Tách bài | `cách rửa bình sữa` và `nước rửa bình sữa` |

Nếu phân vân, tìm cả hai từ trên Google Việt Nam. Hai trang kết quả phần lớn giống nhau thì gom, khác hẳn thì tách. Chưa kiểm tra được thì ghi vào cột `Lưu ý kiểm tra`, bắt đầu bằng `Lưu ý SERP:`.

## 2. Quy trình

1. Đọc cả hai sheet của bảng từ khóa. Báo người dùng nếu volume trông bất thường, chẳng hạn từ rất phổ biến lại bằng 0; không tự sửa.
2. Đọc `01_CONTENT_PLAN` và `03_KEYWORD_MAPPING` hiện có. Từ đã có ở mapping là từ cũ, phần còn lại là từ mới.
3. Chia từ theo danh mục, rồi gom theo mục 1. Mỗi từ mới phải vào một bài hoặc vào `Dự phòng`.
4. Sao lưu Content Plan, rồi điền theo mục 3.
5. Chạy script kiểm tra ở mục 5. Còn dòng LỖI thì sửa rồi chạy lại.
6. Báo người dùng: số bài mỗi danh mục, từ để dự phòng, từ có volume bất thường, các cặp gom còn phân vân.

### Bảng từ khóa tháng sau

- **Chỉ thêm, không xóa và không sắp xếp lại bài cũ.** Không đổi mã bài, trạng thái, ngày đăng, tiêu đề, link của bài đã có.
- So từ mới với **mọi** bài cũ trước khi tạo bài mới:
  - Bài cũ còn `CHỜ DUYỆT` và cùng nhu cầu: thêm từ mới làm từ khóa phụ hoặc long-tail của bài đó.
  - Bài cũ đã viết hoặc đã đăng và cùng nhu cầu: không tạo bài mới. Ghi vào `Lưu ý kiểm tra` của bài cũ là cần bổ sung từ nào, và báo người dùng.
  - Không bài cũ nào đáp ứng: tạo bài mới, mã nối tiếp số lớn nhất của danh mục.
- Từ cũ có volume mới thì báo người dùng trước khi cập nhật; không tự đổi từ khóa chính của bài cũ.
- Từ `Dự phòng` nay có volume thì đem ra xét lại như từ mới.
- Mapping cũng nối thêm dòng ở cuối.

## 3. Cách điền Content Plan

**Mã bài:** `BB` Bếp & Chén bát, `GG` Giặt giũ, `NT` Nhà tắm & Sàn nhà, `MB` Mẹ & Bé, `TP` Thực phẩm sạch, `XH` Xe hơi, đánh số từ 01 trong từng danh mục.

| Cột `01_CONTENT_PLAN` | Cách điền |
|---|---|
| Ngày đăng | Để trống. Chỉ người dùng quyết định ngày |
| Từ khóa phụ, Long-tail Keywords | Mỗi từ một dòng trong cùng ô |
| Search Intent | `Informational`, `Commercial investigation` (chọn mua, so sánh sản phẩm), hoặc `Informational + Commercial` |
| Câu hỏi GEO trọng tâm | Một câu hỏi về từ khóa chính theo mẫu dưới, thêm `Nhu cầu cần giải quyết: ...` |
| Câu hỏi GEO bổ trợ | Đổi long-tail và từ khóa phụ thành câu hỏi, tối đa khoảng 4 câu |
| Hướng nội dung, Dạng trình bày, Nguồn cần xác minh | Theo mẫu của bài cùng danh mục đã có trong file. Nguồn phải kết thúc bằng `Cluster cần giữ nhất quán: ...` |
| Outline 4 H2 (đề xuất) và sheet `02_OUTLINE_H2_H3` | Để trống; Skill viết bài lập khi nghiên cứu SERP |
| Difficulty, Volume từ khóa chính | Chép từ bảng từ khóa |
| Tiêu đề | Tiêu đề đề xuất, có nguyên cụm từ khóa chính, khoảng 35 đến 70 ký tự |
| Meta, Ảnh, ALT, Link | Để trống, điền sau khi viết bài |
| Trạng thái | `CHỜ DUYỆT` |
| Lưu ý kiểm tra | `Nhu cầu: ...`, thêm `Lưu ý SERP: ...` nếu có. Bài có long-tail thì thêm câu `Các long-tail ở cột F là đề xuất chưa kiểm tra; cần rà soát trước khi dùng.` |

Mẫu câu hỏi GEO trọng tâm:

- Từ dạng "X là gì": `X là gì và người đọc cần hiểu đúng điều gì trước khi áp dụng?`
- Từ dạng "cách làm X": `Cách làm X nên thực hiện theo những bước nào, cần chuẩn bị gì và có giới hạn nào?`
- Sản phẩm hoặc chủ đề: `X phù hợp với ai, giải quyết nhu cầu nào và cần lưu ý gì?`
- Sự cố: `X do đâu, xử lý theo thứ tự nào và khi nào nên thay hoặc gọi thợ?`

`03_KEYWORD_MAPPING` có mỗi từ một dòng. Cột `Vai trò trong Post` nhận `Focus Keyword`, `Secondary Keyword`, `Long-tail Candidate` hoặc `Dự phòng` (để trống Mã bài). Cột `STT gốc` là số thứ tự trong sheet từ khóa, long-tail để trống.

Trong `05_TONG_QUAN`, các công thức phải phủ hết dòng dữ liệu. Giữ định dạng, độ rộng cột và danh sách chọn có sẵn.

## 4. Ví dụ đã làm

| Mã bài | Từ khóa chính | Từ khóa phụ | Long-tail |
|---|---|---|---|
| BB-19 | cách thông bồn rửa chén | bồn rửa chén bị nghẹt; cách khử mùi hôi bồn rửa chén | cách thông bồn rửa chén bằng baking soda; cách khử mùi cống bồn rửa chén |
| NT-05 | nhà vệ sinh bị hôi | cách khử mùi hôi nhà vệ sinh; cách khử mùi hôi cống | nhà vệ sinh bị hôi mùi cống; nhà vệ sinh bị hôi phải làm sao |
| GG-20 | cách giặt áo phao | (không có) | (không có) |

## 5. Kiểm tra trước khi giao

```powershell
.venv\Scripts\python.exe Skills\goc-nha-sach-keyword-content-plan\scripts\check_content_plan.py --keywords "Bảng từ khóa\GOCNHASACH_AGENT1_BANG_TU_KHOA.xlsx" --plan "Content plant\GOCNHASACH_AGENT1_CONTENT_PLAN_SEO_GEO.xlsx"
```

Script báo LỖI khi một từ nằm ở hai bài, bài không có đúng 1 từ khóa chính, mã bài lặp, còn từ chưa gán, hoặc volume và Difficulty khác bảng gốc. Script không đánh giá được việc gom có hợp ý người tìm hay không, nên vẫn phải đọc lại từng bài.

Nếu bảng tháng sau là file riêng, bài cũ sẽ không được đối chiếu volume với file đó; các kiểm tra còn lại vẫn chạy.
