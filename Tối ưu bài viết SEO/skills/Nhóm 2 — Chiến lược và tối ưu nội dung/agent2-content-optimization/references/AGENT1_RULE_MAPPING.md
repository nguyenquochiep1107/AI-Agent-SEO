# Agent 1 → Agent 2 Rule Mapping

Nguồn tham chiếu: `D:\Codex\Project\AI SEO Agent\Agent viết bài SEO`.
Bridge được triển khai tại `src/seo_agent/agent1_bridge.py` và chạy bằng:

```powershell
& ".venv\Scripts\seo-agent.exe" import-agent1-rules `
  --agent1-dir "D:\Codex\Project\AI SEO Agent\Agent viết bài SEO" `
  --out-dir knowledge --replace
```

Bridge chỉ tạo policy/knowledge và `agent1_source_manifest.json`; không sao
chép Agent 1, không đọc `.env`, không lấy credential và không ghi WordPress.

| Nguồn Agent 1 | Được kế thừa vào Agent 2 |
|---|---|
| `AGENT.md`, `README.md` | site scope `https://fuwa.com.vn`, brand/provenance của Agent 1; Agent 2 áp dụng policy viết cho toàn domain, không trộn agent khác |
| `QUY_TRINH_VA_QUY_TAC.md` | evidence-first, 3.000–4.000 từ cho Writer, 5C, answer-first/GEO, claim/source, conclusion 70–110 từ, không CTA trong conclusion |
| `FUWA3E_SEO_WRITER_SKILL.md` | giọng tiếng Việt có dấu, SEO title/meta, không keyword stuffing, internal link cùng danh mục, không cam kết Top/AIO |
| `agent1_quality_gate.py`, `conclusion_quality.py` | kiểm tra heading chứa Focus Keyword, đoạn tối đa 3 câu/~100 từ, brand casing, conclusion final section |
| `internal_link_policy.py` | chỉ Post thật, đúng category, liên quan, không self-link/duplicate URL, không bịa URL |
| `safety.py`, Publisher docs | preserve URL/identity/status/media; write phải có allowlist, dry-run, readback và operation riêng |
| Content Plan/keyword workbook Agent 1 | **Không nhập làm input Agent 2**; chỉ dùng cho Agent 1 viết Post mới |

## Phạm vi owner đã duyệt

Agent 1 là Writer/QA/Publisher cho Post mới. Agent 2 tối ưu Post đã tồn tại.
Ngày 2026-12-07, owner đã duyệt phạm vi kế thừa sau:

- giọng văn và quy tắc viết bài của Agent 1 áp dụng cho toàn bộ
  `https://fuwa.com.vn/`, không chỉ FUWA3E Home Care;
- không thêm hạn chế riêng về CTA, allowed claims hoặc protected editorial
  fields; các hard rule kỹ thuật và field allowlist vẫn bắt buộc;
- cấm sử dụng các cụm `cam kết` và `an toàn tuyệt đối`;
- mỗi candidate phải có tối thiểu hai dẫn chứng định lượng từ hai URL độc lập
  bên ngoài FUWA, có report/URL, giá trị, đơn vị, scope và captured-at.

Phạm vi URL của Agent 2 là toàn domain `https://fuwa.com.vn/`, không giới hạn
theo category. Chỉ xử lý URL và query có trong Sheet1; giữ nguyên taxonomy
WordPress. Không lấy URL/keyword tự động từ Content Plan Agent 1.

Rule Pack hiện tại là `APPROVED`, vì vậy không phát sinh gate
`RULE_PACK_NOT_APPROVED` trong run hiện hành. Tuy nhiên fixture vẫn luôn
`publish_ready=false` với gate `FIXTURE_NOT_PUBLISHABLE`, và live write vẫn
cần approval/audit/backup/readback theo candidate. Bridge luôn tạo pack mới ở
`DRAFT` sau khi Agent 1 thay đổi để buộc review lại.

