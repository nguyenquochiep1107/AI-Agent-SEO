# Rule & Knowledge Pack

Đây là đầu vào bắt buộc để Phase 2 tối ưu nội dung thật. Pack hiện tại được
nhập từ Agent 1 bằng `src/seo_agent/agent1_bridge.py` và đã được chủ dự án
duyệt với `status: APPROVED` ngày 2026-12-07. Trạng thái này chỉ phê duyệt
policy/knowledge cho phạm vi Agent 2; quyền ghi CMS vẫn phải đi qua approval,
audit, backup, optimistic concurrency và GET readback của từng candidate.

Phạm vi Agent 2: tối ưu bài đã tồn tại trên toàn domain
`https://fuwa.com.vn/`, không giới hạn theo category. Chỉ xử lý URL và query
được ghi trong Sheet1; taxonomy WordPress được giữ nguyên. Content Plan Agent 1
không được dùng thay thế Sheet1.

Phạm vi đã được duyệt:

- Kế thừa giọng văn và quy tắc viết bài của Agent 1, nhưng áp dụng cho toàn bộ
  `https://fuwa.com.vn/`, không giới hạn ở FUWA3E Home Care.
- Không bổ sung hạn chế riêng về CTA, allowed claims hoặc protected editorial
  fields ngoài policy kế thừa; các bảo vệ kỹ thuật vẫn giữ nguyên.
- Từ cấm chính thức: `cam kết`, `an toàn tuyệt đối`.
- Mỗi candidate phải có tối thiểu hai dẫn chứng định lượng từ hai URL độc lập
  bên ngoài website FUWA, có giá trị, đơn vị, phạm vi, URL/report và thời điểm.
- `seo_policy.yaml`, `brand_profile.yaml`, `claim_policy.yaml`,
  `content_constraints.yaml` và `agent1_source_manifest.json` đều có provenance
  và được version hóa.

Nếu chạy lại bridge sau khi Agent 1 thay đổi, pack mới sẽ trở về `DRAFT` và
phải được review lại trước khi dùng cho live write. Không đặt API key hoặc mật
khẩu trong Rule Pack. Rule Pack chỉ chứa policy/knowledge, được version hóa và
review như code.


