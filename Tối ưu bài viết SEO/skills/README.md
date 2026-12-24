# Skills theo 4 nhóm

Đây là mục lục để đọc và theo dõi 35 skill theo trách nhiệm. Bốn thư mục nhóm bên dưới là vị trí canonical hiện tại của các skill.

- [Nhóm 1 — Nhập liệu và nghiên cứu](<Nhóm 1 — Nhập liệu và nghiên cứu/README.md>)
- [Nhóm 2 — Chiến lược và tối ưu nội dung](<Nhóm 2 — Chiến lược và tối ưu nội dung/README.md>)
- [Nhóm 3 — Kiểm định chất lượng](<Nhóm 3 — Kiểm định chất lượng/README.md>)
- [Nhóm 4 — Vận hành và xuất bản](<Nhóm 4 — Vận hành và xuất bản/README.md>)

Mỗi thư mục nhóm chứa skill canonical tại `skills/<tên nhóm>/<skill-name>/SKILL.md`. Không còn thư mục skill rời ở cấp gốc.

Ngoài 35 skill nền tảng, Nhóm 2 có thêm `agent2-content-optimization` là skill
điều phối riêng của dự án cho Agent 2. Đây là lớp workflow kế thừa các skill
nền tảng và quy tắc Agent 1, không phải một skill gốc thứ 36 thay thế các skill
đã có.

## Kho quy tắc và quy trình

- `SKILL_REGISTRY.md`: danh mục 35 skill nền tảng.
- `Nhóm 2 — Chiến lược và tối ưu nội dung/agent2-content-optimization/references/`: mapping quy tắc Agent 1 cho Agent 2.
- `Nhóm 3 — Kiểm định chất lượng/brand-compliance/knowledge/`: Rule Pack, brand profile, claim policy và content constraints dùng khi chạy.
- `Nhóm 4 — Vận hành và xuất bản/project-governance/`: implementation plan, quyết định kiến trúc, ranh giới agent và trạng thái phase.
- `Nhóm 4 — Vận hành và xuất bản/runbooks/`: quy trình thao tác Phase 2, 4 và 5.
- `Nhóm 4 — Vận hành và xuất bản/wordpress-publisher/references/`: hướng dẫn kết nối WordPress/Rank Math.

`AGENTS.md`, `PROJECT_SPEC.md` và `START_CODEX.md` vẫn nằm ở root vì là entrypoint
chính của repository; `schemas/` vẫn nằm ở root vì chứa contract dữ liệu, không phải
quy tắc hay quy trình.

