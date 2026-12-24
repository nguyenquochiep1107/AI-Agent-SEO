# SOCIAL BACKLINK / ENTITY AGENT — MASTER ROADMAP

> Handoff cho Codex | 10/12/2026 | v4.0 — API-only & Skill-driven: 6 nền tảng có tài liệu API đăng bài chính thức; chưa triển khai hoặc xác minh quyền API thực tế.

## 0. Quy tắc bắt buộc cho Codex

- Project root duy nhất được ghi: `D:\Codex\Project\AI SEO Agent\Agent backlink Entity`.
- Reference root chỉ đọc: `D:\Codex\Project\AI SEO Agent\Agent đi backlink SEO`. Không sửa, không chạy script có side effect, không sao chép token, database, workbook vận hành hoặc log chứa dữ liệu nhạy cảm. Kiểm tra quyền và dependency trước khi tái sử dụng code; ưu tiên tái sử dụng nguyên lý và contract.
- Website nguồn: `https://fuwa.com.vn`; WordPress tham chiếu: `https://fuwabiotech.wordpress.com` (không phải đích publish của agent mới).
- Bắt đầu Phase 0 duy nhất. Không viết code trong Phase 0; chỉ tạo tài liệu discovery trong project mới. Mỗi phase phải có plan trước khi thực hiện, báo cáo và acceptance gate sau khi thực hiện; dừng và chờ chủ dự án xác nhận trước khi bắt đầu phase kế tiếp. Không xem phê duyệt phase là phê duyệt publish.
- Publish mặc định OFF, dry-run mặc định ON. Không có auto-reply/comment/like/upvote/repost, account giả, CAPTCHA bypass, scraping trái phép, mass posting, hay bất kỳ kỹ thuật né moderation/rate limit nào. Chỉ API/connector chính thức và được phép cho use case thực tế. Không tự mở account/placement mới.
- Nội dung có giá trị độc lập; công khai quan hệ với thương hiệu khi cần; không giả làm người dùng độc lập hoặc bịa testimonial, chứng nhận, hiệu quả sản phẩm. Không ép link, tối đa một lần xuất hiện của target link trong payload hoàn chỉnh (text, URL field, media/link block). Không rút gọn/che đích hoặc biến thể URL để né giới hạn. Cho phép 0 link; quota là trần, không phải chỉ tiêu bắt buộc.
- Mọi write remote (kể cả media upload, remote draft, container, schedule) phải được phép trong phạm vi approval phù hợp, ghi intent trước, readback sau bằng endpoint phù hợp; không publish/schedule nếu không thể kiểm tra. Không tự retry write khi kết quả không chắc chắn. Không lưu credential trong code, Excel, audit, fixture, prompt hoặc terminal output.
- API/policy/permission/price chưa xác minh: NEEDS_REVIEW hoặc API_PERMISSION_REQUIRED; không giả lập thành công. Mọi hạn chế của readback phải hiển thị rõ. Không dùng trạng thái PUBLISHED_VERIFIED để khẳng định Google đã index, link dofollow, hoặc bài công khai nếu chưa kiểm chứng.
- Trước khi chạy live pilot: user xác nhận account, platform, placement, nội dung cụ thể, thời điểm, budget API, số bài tối đa, quyền thao tác. Không tự động mở rộng scope.

- Allowlist cố định: Pinterest, LinkedIn, Threads, X, Tumblr, BAND. Chỉ giữ nền tảng có tài liệu chính thức về API tạo bài organic. API tồn tại không đồng nghĩa tài khoản Fuwa3e đã có quyền; thiếu quyền đọc hoặc ghi, policy hoặc public verification thì không chạy live. Không thêm platform ngoài danh sách nếu chưa có yêu cầu mới từ owner.

## 1. Kiến trúc và lựa chọn kỹ thuật đề xuất

Python 3.12, SQLite (single source of truth), Excel/openpyxl (giao diện quản lý), YAML, Pydantic, HTTPX, pytest, OS keyring/env, CLI + Windows Task Scheduler (job hữu hạn). Không bắt buộc Redis/Docker/web dashboard/multi-agent. LLM provider interface cho phép mock; không đưa credential hoặc dữ liệu bên thứ ba không được phép vào prompt. Phải kiểm tra môi trường thực tế tại Phase 0 trước khi chốt phiên bản.

Luồng: Input → target verification → campaign/quota/placement → angle → render content → QA → local preview → human approval → controlled write → readback/reconciliation → monitoring/reporting.

Cấu trúc mục tiêu (không tạo module rỗng hàng loạt):

```text
Agent backlink Entity/
  AGENTS.md, README.md, ROADMAP.md, pyproject.toml, .env.example, .gitignore
  PROJECT_STATUS.md, DECISION_LOG.md, CHANGELOG.md
  Skills/ README.md, skill_registry.yaml, contracts/
  .agents/skills/ <skill-slug>/SKILL.md (theo phase; xem mục 1B)
  docs/ discovery/, architecture/, platform_policies/, phase_reports/, runbooks/
  config/ brand.yaml, accounts.yaml, campaigns.yaml, placements.yaml,
          quotas.yaml, platforms.yaml, qa_rules.yaml
  core/ models.py, database.py, campaign_planner.py, quota_manager.py,
        target_registry.py, target_verifier.py, angle_planner.py,
        content_engine.py, duplicate_checker.py, content_qa.py,
        state_machine.py, idempotency.py, approval_manager.py,
        publish_orchestrator.py, reconciliation.py, token_manager.py,
        rate_limiter.py, monitoring.py, audit_logger.py, workbook_sync.py
  platforms/ base_adapter.py, mock_adapter.py, pinterest_adapter.py,
             x_adapter.py, threads_adapter.py, tumblr_adapter.py, linkedin_adapter.py,
             band_adapter.py (conditional)
  templates/ pinterest/, x/, threads/, tumblr/, linkedin/, band/ (conditional)
  scripts/, media/, data/, outputs/
  tests/ unit/, integration/, fixtures/, mock_api/
  social_backlink_workbook.xlsx
```

## 1A. Platform inventory API-only và ưu tiên triển khai — cập nhật 10/12/2026

Nguồn inventory: 6 URL được lọc từ danh sách chủ dự án cung cấp và đã kiểm thử thủ công khả năng đi backlink. Đây là `OWNER_REPORTED_MANUAL_TEST`, không phải bằng chứng độc lập về account ownership, quyền API, bài public, link rel, Google index hay hiệu quả referral. Không tự đăng nhập, sửa profile hoặc tạo account mới. Chỉ 6 nền tảng trong bảng dưới đây thuộc phạm vi; không xây adapter, registry, template hay workflow thủ công cho nền tảng ngoài danh sách. Mọi platform đều disabled cho live đến khi vượt gate tương ứng.

| Priority | Platform | URL do owner cung cấp | Điểm ưu tiên /10 | Entity / Referral tiềm năng | API / readback ở mức tài liệu | Mode đề xuất | Blocker hoặc điều kiện |
|---|---|---|---:|---|---|---|---|
| A1 | Pinterest | https://www.pinterest.com/fuwa3e_ecoenzyme/ | 9.5 | Rất tốt / cao | Create Pin, GET Pin, board; sandbox | API_CANDIDATE, MVP | Business/app access, board ID, media, public visibility |
| A2 | LinkedIn | https://www.linkedin.com/in/fuwa-biotech-4ba533402/ | 9.0 | Rất tốt / khá cao, B2B | Posts API; w_member_social; r_member_social hạn chế | API_CANDIDATE_CONDITIONAL; disabled nếu thiếu readback | URL /in/ là member profile, không phải company page; xác minh danh tính và policy, không giả account cá nhân; quyền đọc riêng, không thay bằng scraping |
| A3 | Threads | https://www.threads.com/@fuwa3e_ecoenzyme | 8.5 | Tốt / trung bình | Official Threads API, create/publish/retrieve | API_CANDIDATE | scopes, app access, container vs post, public URL |
| A4 | X | https://x.com/fuwa3e_enzyme | 8.0 | Tốt / trung bình | X API create/read; pay-per-use | API_CANDIDATE | budget và giá cho post có URL + GET, automation rules |
| A5 | Tumblr | https://www.tumblr.com/blog/fuwa3e-ecoenzyme | 7.5 | Tốt / trung bình | Tumblr API, NPF, read/write | API_CANDIDATE | URL cung cấp có thể là dashboard; xác minh public blog/permalink, OAuth, visibility |
| B1 | BAND | https://www.band.us/band/102233463/post | 5.5 | Trung bình / tùy community | Official create post / get post / permissions | API_CANDIDATE_CONDITIONAL | band_key, membership, write permission, group policy và public visibility; không coi numeric ID là band_key |

Điểm là đánh giá biên tập định tính, không phải DA/DR, đo traffic, PageRank hay xác suất index. Tiêu chí: topical/audience fit, utility, referral opportunity, public discoverability, khả năng vận hành hợp lệ và chi phí/rủi ro. Phải cập nhật bằng dữ liệu thực nghiệm sau pilot; không dùng điểm để tự mở live quota. Không hứa dofollow, index hay tăng thứ hạng. Không dùng Google index check bằng scraping trái điều khoản; nếu không có nguồn đo hợp lệ ghi UNKNOWN.

### 1A.1. Format và chiến lược nội dung theo platform

| Platform | Nội dung phù hợp Fuwa3e | Placement / QA riêng |
|---|---|---|
| Pinterest | Checklist vệ sinh nhà cửa, infographic Eco-Enzyme/vỏ dứa, hướng dẫn sử dụng | Board liên quan, ảnh có quyền sử dụng, alt text, title/description, link field nếu hữu ích |
| LinkedIn | Case study kinh tế tuần hoàn, nguyên liệu bản địa, quy trình sản xuất, góc nhìn B2B | Member đúng danh tính hoặc company page được owner phê duyệt riêng; claim có chứng cứ, không giả persona |
| Threads | Câu chuyện sống xanh, kinh nghiệm gia đình, chia sẻ kiến thức | Brand profile, văn phong hội thoại tự nhiên, không spam hashtag hoặc reply |
| X | Insight ngắn, số liệu có nguồn, cập nhật thương hiệu | Brand profile; kiểm tra URL entities, chi phí, độ dài; không duplicate/thread farm |
| Tumblr | Microblog giáo dục, hình ảnh, câu chuyện nguồn gốc nguyên liệu | Blog public đã xác minh, NPF/tags/alt; không copy nguyên bài web |
| BAND | Hướng dẫn hữu ích cho cộng đồng sống xanh hoặc nhóm khách hàng thật | Group được duyệt, đúng permission; group kín đo community engagement riêng, không đếm public backlink |

### 1A.2. Execution modes và account registry

- `API_CANDIDATE` / `API_CANDIDATE_CONDITIONAL`: chỉ là ứng viên API; chưa live. `API_ENABLED` chỉ sau owner approval + quyền read/write + readback + policy + pilot gate. Thiếu quyền hoặc capability => disabled, NEEDS_REVIEW hoặc API_PERMISSION_REQUIRED; không chuyển sang workflow đăng thủ công. Local draft vẫn dùng để QA và human approval trước API publish. Không dùng browser automation hay API không chính thức.
- Registry lưu `platform_key`, `account_ref`, `owner_supplied_url`, `account_url_kind` (PROFILE/MEMBER_PROFILE/BLOG_DASHBOARD/GROUP), `canonical_public_profile_url`, `remote_account_id`, `placement_id`, `placement_visibility`, `owner_test_status`, `ownership_status`, `api_write_status`, `api_read_status`, `policy_status`, `execution_mode`, `priority_tier`, `enabled`, `last_checked_at`, `evidence_url`, `blocker`. Unknown fields null/NEEDS_REVIEW; token tuyệt đối không có trong workbook.
- Capability khác nhau giữa profile, post, community; thêm `object_type`, `public_url`, `visibility_status`, `verification_method`, `link_rel_observed` (UNKNOWN nếu không có evidence hợp lệ), `link_destination_observed`, `index_status` (UNKNOWN mặc định). Không suy luận public từ GET authenticated, không suy luận index từ public, không suy luận dofollow từ domain. Không tạo adapter cho platform ngoài allowlist.
- Default quotas = 0, tất cả platform disabled. A tier là trọng tâm, B conditional; chỉ 6 platform đã chọn được phép build adapter. LinkedIn member profile cần xác minh danh tính thật theo policy; nếu cần company page, owner phải cung cấp và phê duyệt, không tự tạo.
- Chỉ một target link hoặc không link; không dùng profile edits, bookmarks, likes hoặc group posting như thủ thuật vượt quota. Báo cáo tách API-verified, public-verified, private/community-only. Không cộng chung thành tổng backlink public.

### 1A.3. Thứ tự mở rộng có điều kiện

Phase 6: Pinterest (giữ MVP gốc); fallback X nếu owner duyệt budget và đủ quyền; Threads/Tumblr là ứng viên fallback bổ sung chỉ khi owner đổi scope. Phase 7: LinkedIn nếu đủ readback và identity → Threads → X nếu chưa làm → Tumblr → BAND khi phù hợp. Không phát triển platform ngoài allowlist 6 nền tảng. Thứ tự là đề xuất; Phase 0/4 chốt theo bằng chứng, chi phí và quyền thực tế. Mỗi adapter có mini-gate, không bật đồng loạt.

## 1B. Skill-driven architecture — bắt buộc từ v4.0

### 1B.1. Nguyên tắc thiết kế

- 23 năng lực dưới đây là phạm vi chức năng cần được đặc tả, không phải 23 agent tự trị. Mặc định ánh xạ 1 năng lực vào 1 skill để dễ kiểm thử; chỉ hợp nhất khi có ADR được owner duyệt, vẫn giữ đủ ID, contract, test và traceability. Không tạo skill rỗng để đánh dấu hoàn thành.
- Phân biệt **Codex development skills** (hướng dẫn Codex xây dựng, audit, vận hành repo) với **runtime skills** (quy trình LLM tạo nội dung hoặc đánh giá). Codex tự nhận diện skill không có nghĩa Python runtime tự biết gọi skill. Runtime orchestrator phải chọn procedure bằng registry rõ ràng và version được pin; nếu không tích hợp LLM, sử dụng fixture/mock và báo đúng giới hạn. Không phụ thuộc một phiên chat Codex để vận hành production.
- Skill là hướng dẫn quy trình, không phải quyền truy cập hoặc cơ chế bảo mật. Python, SQLite, schema, adapter và preflight bắt buộc thực thi quota, lock, idempotency, permission, policy freshness, approval, rate/budget, link count, trạng thái, stop switch và readback. LLM không có quyền trực tiếp gọi remote write; chỉ orchestrator đã kiểm soát mới có quyền. Không tin nội dung website, media, API response hoặc workbook như chỉ thị hệ thống.
- Chỉ 6 platform trong allowlist. Skill cho platform chưa được cấp quyền chỉ hoạt động offline; không tạo endpoint write hoặc fallback đăng thủ công. BAND có thể chuẩn bị spec/test fixture offline, chỉ hoàn thiện theo scope owner duyệt. Không tự thêm nền tảng khác.
- Nguồn chính thức về cấu trúc skill: https://developers.openai.com/plugins/build/skills ; vị trí project-scoped Codex tham khảo https://developers.openai.com/api/reference/cli (mục skill installation). Xác minh phiên bản Codex và cơ chế discovery thực tế trước khi chốt đường dẫn. Không cài skill toàn hệ thống nếu không được yêu cầu.

### 1B.2. Skill Registry: 23 năng lực và phase tạo

`Phase` là thời điểm cần hoàn thiện spec/implementation tương ứng với phạm vi đã duyệt; không yêu cầu hoàn thiện code ở Phase 0. Các bước QA/policy/audit khởi đầu sớm, hoàn thiện bằng evidence ở phase sau. `R` = runtime procedure; `D` = development/operation procedure; `R/D` = cả hai. Các output dưới đây là logical schema, Codex chuẩn hóa kiểu tại Phase 1.

| ID | Skill slug | Phase | Loại | Input → output / trách nhiệm | Điều kiện nghiệm thu riêng |
|---|---|---|---|---|---|
| S01 | social-backlink-entity | 0 | D/R | Roadmap, scope → scope decision, guardrails, lifecycle | Deny platform ngoài allowlist, deny publish mặc định, phân biệt approval phase và publish |
| S02 | brand-entity-knowledge | 1 | R | Owner facts, source evidence → brand knowledge snapshot, claim refs | Claim thiếu evidence bị review; không bịa thông tin, logo, chứng nhận; version dữ liệu |
| S03 | campaign-planning | 2 | R | Campaign, target, account/placement, budget → plan và quota reservations | Rerun deterministic, cap không vượt, không ép lấp quota; code kiểm soát |
| S04 | target-url-verification | 2 | R | Approved URL → normalized target, status, evidence | Redirect/SSRF/broken link tests, noindex khác broken; không tự thêm target |
| S05 | content-angle-planning | 2 | R | Target, brand snapshot, audience, placement, history → angle plan | Góc nhìn có utility, riêng theo platform; bỏ link vẫn hữu ích; không dùng biến thể né policy |
| S06 | pinterest-content | 3 | R | Angle, board rules, asset → Pin package | Title, description, image/alt, optional URL field đúng spec; test 0/1/2 target links |
| S07 | linkedin-content | 3 | R | Angle, identity, evidence → professional post package | Claim B2B có nguồn; đúng identity; không dùng profile cá nhân như company page |
| S08 | threads-content | 3 | R | Angle, profile, capability → conversational post package | Nội dung độc lập, không auto-reply; media/container constraints theo evidence |
| S09 | x-content | 3 | R | Angle, limits, link mode → short post package | Độ dài/URL theo quy tắc đã kiểm chứng; không hashtag spam, thread farm, duplicate |
| S10 | tumblr-content | 3 | R | Angle, blog capability → NPF-oriented microblog package | Block/link/alt/tags đúng format; không sao chép nguyên bài web |
| S11 | band-content | 3 | R | Angle, approved group rules → community post package | Có utility nhóm, disclosure; private không tính public; disabled khi scope chưa duyệt |
| S12 | media-production | 3 | R | Asset manifest, brief, capability → asset refs, alt, license/hash | Thiếu asset/quyền bị block hoặc review; không bịa product/logo; validate file và alt |
| S13 | content-qa | 3 | R | Package, evidence, config → QA report PASS/FAIL/NEEDS_REVIEW | Hard-fail không override bằng điểm; golden/negative tests; output revision-bound |
| S14 | duplicate-detection | 2→3 | R | Text/structured payload, history → duplicate report | Exact block, near duplicate review; hash/lexical deterministic; kiểm tra cross-platform |
| S15 | backlink-entity-qa | 3 | R | Package, target, brand facts → link/entity report | Tối đa một target link trong payload hoàn chỉnh; 0 link hợp lệ; không ép link; kiểm tra ngữ cảnh |
| S16 | platform-policy | 0→3→4 | D/R | Official docs, placement rules, date → policy snapshot, verdict | Thiếu/hết hạn evidence => NEEDS_REVIEW; no browser bypass; rules riêng từng platform |
| S17 | human-approval | 5 | D/R | QA pass + revision/placement/payload → exact approval snapshot | Revoke/expire/edit invalidate; bulk chỉ danh sách cụ thể; không AI tự duyệt |
| S18 | api-capability-verification | 4 | D | Account, scopes, official docs, authorized GET → capability evidence | Chứng minh read/write permission, identity, placement, cost; không POST content ở Phase 4 |
| S19 | publish-readback | 6 | D/R | Approved revision, preflight, receipt → verified remote record | Durable intent; mỗi remote write có readback; so sánh ID/link/content/account/status/time; no false public claim |
| S20 | error-reconciliation | 6 | D/R | Attempt, error, known ID, evidence → resolved/unknown state | Timeout sau write không POST lại; ambiguous block; writeback retry không republish |
| S21 | post-monitoring | 8 | R | Remote record, bounded schedule → visibility/link health result | Phân biệt removed/pending/unknown; không repost; quota/time cap |
| S22 | performance-analysis | 8 | R | Audit/monitoring/authorized GA4 → KPI report | Phân biệt API/public verification, referral, cost, no-link; không suy ra ranking/dofollow |
| S23 | universal-audit | 0→9 | D | Phase plan, diff, test results, evidence → findings/gate | Diagnose → evidence → fix (khi được phép) → retest; bắt đầu review offline từ P0, hardening P9; không báo test giả |

### 1B.3. Cấu trúc thư mục và source of truth

```text
AGENTS.md
PROJECT_STATUS.md
DECISION_LOG.md
CHANGELOG.md
Skills/
  README.md                       # Index, hướng dẫn; không chứa bản sao hướng dẫn khác
  skill_registry.yaml             # Registry duy nhất, versioned
  contracts/                      # Typed schema references/fixtures nếu cần
.agents/skills/                   # Đề xuất repo-scoped cho Codex, xác minh discovery ở P0
  social-backlink-entity/SKILL.md
  brand-entity-knowledge/SKILL.md
  ...                             # Các slug S03–S22 chỉ tạo theo phase
  universal-audit/SKILL.md
  <skill-slug>/references/         # Optional; official policy, examples, schemas
  <skill-slug>/scripts/            # Optional; wrapper gọi core, không có đường publish riêng
  <skill-slug>/assets/             # Optional; authorized fixtures/templates
core/                             # Runtime orchestrator, validators và guards
config/                           # Policy/limits đã xác minh, defaults deny
tests/skill_evals/                # Skill evals và negative fixtures
```

Các tên flat v3 `SOCIAL_BACKLINK_ENTITY_SKILL.md`, `CONTENT_QA_SKILL.md`, `PLATFORM_POLICY_SKILL.md`, `PUBLISH_READBACK_SKILL.md`, `UNIVERSAL_AUDIT_SKILL.md` được thay bằng S01/S13/S16/S19/S23 tương ứng, không duy trì hai bản instruction trùng nhau. Nếu đường dẫn discovery Codex thực tế khác, giữ một canonical skill location theo ADR; index `Skills/README.md` trỏ đến đó. Không symlink ngoài root hay copy credentials từ reference.

Registry tối thiểu mỗi record: `skill_id`, `slug`, `version`, `kind`, `phase_introduced`, `phase_required`, `path`, `status` (PLANNED/SPEC_READY/IMPLEMENTED/TESTED/BLOCKED), `platform_scope`, `trigger`, `required_inputs`, `output_schema_ref`, `depends_on`, `allowed_actions`, `side_effect_class` (NONE/LOCAL/READ_REMOTE/CONTROLLED_WRITE), `policy_evidence_refs`, `core_guard_refs`, `test_refs`, `last_validated_at`, `owner_decision_ref`. Status TESTED chỉ với evidence; phase 0 ghi PLANNED hoặc SPEC_READY, không đánh dấu IMPLEMENTED nếu chưa có code. S01/S23 dùng làm checklist discovery trước khi implementation.

### 1B.4. Mẫu SKILL.md bắt buộc

```markdown
---
name: content-qa
description: Kiểm tra bản nháp social đã render trước human review; không dùng để cấp quyền publish.
---
# Objective and non-goals
# Triggers and exclusions
# Required inputs and prerequisite checks
# Step-by-step procedure
# Mandatory rules and prohibited actions
# Core validators / permitted tools / side effects
# Output schema and status codes
# Failure handling and stop conditions
# Acceptance criteria and evidence
# Examples (positive, negative, blocked)
# Tests / evals / source references
```

Name/description rõ nhiệm vụ, phạm vi kích hoạt và tình huống không sử dụng. Mỗi skill có version trong registry; reference đến code/schema/config thay vì lặp policy hoặc hardcode API limits. Chỉ đưa dữ liệu cần thiết cho LLM. Không bao giờ đưa token, header auth hay raw secret vào skill. Remote-write skill mô tả cách gọi orchestrator, không chứa lệnh curl POST trực tiếp, không tự đổi approval. Mỗi output có `skill_id`, `skill_version`, `instance_id` nếu có, input/revision hash, outcome, reason codes, evidence refs, timestamp; schema validate trước khi chuyển bước. Skill lỗi hoặc thiếu input: BLOCKED/NEEDS_REVIEW, không giả tạo output; audit không tiết lộ secret.

### 1B.5. Flow gọi Skill và dependency gates

| Bước | Skill bắt buộc | Output chuyển bước / guard |
|---|---|---|
| Discovery và setup | S01, S16, S18 (spec ở P0), S23 | Scope, evidence, status; disabled mặc định |
| Brand và campaign | S02, S03, S04, S05 | Target verified, quota plan, approved placement, angle; target/placement guard |
| Render | Đúng một S06–S11 theo platform, S12 nếu media | Platform-specific content revision, asset manifest; không dùng một bài cho mọi platform |
| QA | S14, S15, S16, S13 | QA report theo exact revision; hard fail/unknown block; chỉ pass mới vào review |
| Human review | S17 | Approval snapshot từ owner/reviewer thật; không tự duyệt; dry-run local-only |
| Preflight và publish | S18 evidence, S16 freshness, S17, S19 | Adapter permission, budget/quota lock, durable intent, exact approval, stop switch; code enforce ngay trước từng write |
| Readback và recovery | S19, S20 | Remote object + verification; unknown quarantine; không retry POST mù |
| Monitoring | S21, S22 | Bounded health checks, reports; không tự chỉnh/xóa/đăng lại |
| Mọi phase | S23 | Evidence checklist, actual tests, gate; không thay thế owner approval |

Dependency tối thiểu: S03 cần scope/brand/target/account/placement; S05 cần S02/S04/S03 plan context; S06–S11 cần S05 và policy snapshot; S12 cần authorized asset + capability; S13 cần S14/S15/S16 và media validation; S17 cần QA pass; S19 cần S17/S18 và code guards; S20 dùng attempt từ S19; S21 dùng verified/known remote record; S22 dùng audit/monitoring/analytics có quyền. Cho phép các bước plan/target verify lặp local trước khi chốt plan, không vòng lặp vô hạn. Registry validator phát hiện dependency cycle, missing skill, invalid phase/permission. Runtime chỉ load skill cần thiết, version pin per revision; đổi policy/config/skill có ảnh hưởng payload hoặc safety thì invalidate QA/approval theo contract. Không dùng heuristic auto-selection để bỏ qua mandatory gate.

### 1B.6. Skill testing, đánh giá và bằng chứng

- Static validation: front matter, unique ID/slug/version, path tồn tại đối với skill đã triển khai, dependency, schema refs, allowlist, no secret, side-effect declarations.
- Golden eval: mỗi skill có ít nhất một positive, một negative, một blocked/unknown fixture; ghi expected outcome/reason code và deterministic assertions. LLM output đánh giá schema + quality rubric, không so sánh nguyên văn cứng; ghi model/prompt/skill version nếu dùng LLM. Không dùng tài khoản thật hoặc dữ liệu nhạy cảm trong fixture.
- Contract tests: mock adapter, capability unsupported, malformed output, unknown policy, bad URL, duplicate, stale approval, timeout, 429, crash/restart, workbook lock; code guard phải vẫn chặn nếu bỏ qua skill hoặc LLM cố gọi publisher. Kiểm tra runtime loader không đọc file ngoài root.
- Skill discovery test: xác minh Codex nhận ra đúng skill và trigger phù hợp ở môi trường thực tế; nếu chưa kiểm chứng ghi NEEDS_REVIEW. Runtime test riêng chứng minh mapping đúng platform và mandatory QA; không đánh đồng skill discovery với runtime execution.
- Phase report liệt kê ID/version, file thay đổi, test command, pass/fail/skipped, evidence, blockers. Offline eval không thay cho live API test. S23 audit mọi phase; release cuối yêu cầu tất cả skill thuộc scope enabled được kiểm thử. Skill cho platform disabled có thể giữ BLOCKED với lý do và owner-approved limitation, không mở live.

### 1B.7. Handoff / cập nhật dự án đang triển khai

Nếu Codex đã chạy v3, không reset project, không chạy lại phase hoặc xóa dữ liệu vô điều kiện. Đọc `PROJECT_STATUS.md`, phase reports, git status/diff, registry và code hiện có; nếu thiếu thì lập baseline. Tạo `docs/architecture/skill_gap_analysis.md` với mapping 23 IDs → existing code/docs/skill → reuse/adapt/new/blocked → phase/task → tests → impact. Đề xuất migration nhỏ nhất, ưu tiên giữ stable IDs, database, existing approved outputs và audit. Không đổi payload/approval âm thầm. Nếu phát hiện thiếu guard của phase đã nghiệm thu, đề xuất corrective task và xin owner duyệt trước khi sửa hoặc chạy live. Dừng tại phase đang làm để owner review change plan; không coi cập nhật roadmap là phê duyệt phase/publish. Nếu dự án chưa bắt đầu, chỉ thực hiện Phase 0. Duy trì `AGENTS.md`, `PROJECT_STATUS.md`, `DECISION_LOG.md`, `CHANGELOG.md` và báo cáo phase sau mỗi gate; trong Phase 0 các file này chỉ là tài liệu, không viết code.

## 2. Phase 0 — Discovery và chốt phạm vi

**Mục tiêu:** xác định cái gì thực sự tái sử dụng được, cái gì phải viết lại, platform nào khả thi. Chưa code, chưa network write.

**Tasks**

- P0.01 Kiểm tra root mới trống, quyền ghi, Python/Git, cây thư mục reference; ghi lại baseline read-only (hash hoặc git status nếu khả thi, không tiết lộ secret).
- P0.02 Đọc Skills/Quy trình, `monthly_campaign.py`, `batch_writer.py`, `wordpress_campaign_publisher.py`, `run_campaign_instance.py`, `schedule_missing_campaign.py`, `daily_qa_guard.py`, `sync_backlink_workbook.py`; theo dõi call graph, config, schema, trạng thái, test, side effect, dependency.
- P0.03 Lập reuse matrix: Reuse safely / Adapt / Rewrite / Exclude, theo từng function/class đã thấy, lý do, dependency và rủi ro. Không assume module đã chạy tốt chỉ vì tồn tại.
- P0.04 Xác định brand/entity facts và nguồn bằng chứng, target URL, audience, language, asset và quyền sử dụng; không tự đặt claim.
- P0.05 Lập inventory account, owner, account ID (nếu có), placement, approval owner, link policy, community rule, disclosure requirement. Account/placement chưa được duyệt phải disabled. Seed đủ 6 URL từ mục 1A, không tự suy diễn remote IDs, xác minh public profile và phân loại execution mode.
- P0.06 Lập capability matrix cho 6 platform trong allowlist: app access, use-case policy, auth/scopes, read/write, media/alt, native draft/schedule, quota/rate/cost, visibility, reconcile, moderation; URL nguồn chính thức, ngày kiểm tra, evidence, trạng thái. Chưa có credential thì ghi NEEDS_REVIEW.
- P0.07 Chọn một pilot (ưu tiên Pinterest; X fallback nếu hợp lệ), số bài, giới hạn chi phí, tiêu chí dừng, use case chính. Không ép triển khai platform chưa đủ quyền hoặc placement không phù hợp.
- P0.08 Chốt MVP, non-goals, quyết định SQLite/Excel, quyền người duyệt, phase dependencies, risk register, danh sách câu hỏi còn lại.

- P0.09 Skill workstream (S01, S16, S23): Audit skills reference; lập registry 23 ID ở mức tài liệu/spec, skill gap analysis nếu đang dùng v3; xác minh Codex discovery, chưa code.

**Files:** `docs/discovery/reference_inventory.md`, `reuse_matrix.md`, `platform_feasibility.md`, `scope_decision.md`, `risk_register.md`, `docs/phase_reports/phase_00.md`.

**Skill deliverables / acceptance bổ sung:** `P0.09` — Skill inventory/gap matrix, registry draft, S01/S16/S23 discovery checklist; không viết implementation. Cập nhật `Skills/skill_registry.yaml`, skill bundles theo phase, `tests/skill_evals/` khi đến phase có code, và `docs/phase_reports/phase_00.md`; S23 review bằng evidence.

**Acceptance:** mọi module nêu trên được kiểm tra hoặc ghi rõ không tìm thấy; 6 platform có matrix; pilot đề xuất có điều kiện và blocker; account/placement chưa rõ không enabled; reference không đổi; owner xác nhận scope. Có thể gate PASS_WITH_LIMITATIONS chỉ cho phase offline, không mở live publish.

**Rủi ro:** module coupling WordPress, token/log nhạy cảm, API access/cost, community self-promotion, thiếu asset. **Kiểm thử:** file inventory, baseline diff, review policy evidence và checklist; không chạy API write hay script reference. **Exit:** báo cáo P0 và dừng.

## 3. Phase 1 — Architecture và data model

**Mục tiêu:** contract và schema đủ chặt để core và adapter phát triển độc lập.

**Tasks**

- P1.01 Viết ADR cho SQLite, Excel sync, local-only draft, approval boundary, retry/reconciliation, plugin capability.
- P1.02 Định nghĩa model: BrandEntity, SourceEvidence, Campaign, Target, Account, Placement, Angle, PostPlan, ContentRevision, MediaAsset, Approval, PublishAttempt, RemoteObject/Readback, AuditEvent, QuotaReservation, MonitoringCheck, SyncRevision.
- P1.03 Định nghĩa khóa chính/ngoại, unique constraint, migration version, revision/content hash, timestamps UTC + display Asia/Bangkok, enums và schema validation.
- P1.04 Tạo config schema và mẫu không chứa token; defaults publish_enabled=false, platform_enabled=false, quota=0 khi chưa duyệt, emergency_stop=true cho live.
- P1.04a Thêm schema registry/capability/evidence theo mục 1A.2; chỉ allowlist 6 platform; account chưa đủ quyền không có publish route.
- P1.05 Workbook schema và mapping DB: stable IDs, user-editable vs system-owned columns, row revision, optimistic conflict check, atomic file replace, backup, locked-file handling.
- P1.06 Adapter contract + capability manifest: input/output typed, supported/unsupported/needs-review, error mapping, visibility and remote write receipts. Không giả định mọi platform có draft/schedule.
- P1.07 Thiết kế state machine tách workflow state, visibility, verification, writeback; approval revision binding, expiry, lock và outbox.
- P1.08 Threat model: SSRF (target verifier), credential leakage, prompt injection từ nguồn ngoài, path traversal, malicious media, unsafe workbook cells/formula injection, duplicate write/concurrency.

- P1.09 Skill workstream (S02, registry): Chốt schema/registry, version, runtime loader contract, dependencies, permitted actions và canonical skill path; brand facts có evidence.

**Files:** `docs/architecture/{data_model,adapter_contract,state_machine,workbook_schema,security_model,adr}.md`, `core/models.py`, `core/database.py` (schema/migration tối thiểu), `platforms/base_adapter.py`, `config/*.yaml`, `pyproject.toml`, `.env.example`, `.gitignore`, workbook schema/mẫu.

**Skill deliverables / acceptance bổ sung:** `P1.09` — Schema/registry fixtures, invalid path/cycle/unknown platform bị chặn; S02 spec/test theo scope. Cập nhật `Skills/skill_registry.yaml`, skill bundles theo phase, `tests/skill_evals/` khi đến phase có code, và `docs/phase_reports/phase_01.md`; S23 review bằng evidence.

**Acceptance:** schema validation, foreign keys/unique constraints, clean DB migration, round-trip workbook fixture, unsupported capability trả kết quả rõ, state diagram review; không có live adapter write. **Rủi ro:** overengineering, 2 nguồn dữ liệu xung đột, schema không thể reconcile. **Test:** pytest schema, migration, enum, workbook fixtures, invalid config, default deny. **Exit:** review design và dừng.

## 4. Phase 2 — Core campaign engine

**Tasks**

- P2.01 Campaign planner: date range, timezone, objective, allowed platforms/placements, approved target list, budget; plan deterministic; rerun không sinh thêm instance.
- P2.02 Quota manager: cap campaign/platform/account/placement/day/week; reserve trước write; tính cả pending/unknown, remote draft/schedule phù hợp với loại quota; atomic reservation; không bù quota bằng spam.
- P2.03 Target registry: canonical URL, final URL, allowlist, topic, status, link policy, target type, evidence and last checked.
- P2.04 Target verifier: bounded HTTP GET, redirect limit, HTTPS/domain allowlist, chặn private IP/DNS rebinding theo thiết kế, soft 404, 4xx/5xx, canonical, redirect ngoài scope; no auth forwarding. Không coi noindex là link hỏng; phân loại riêng.
- P2.05 Angle planner: audience/use case/content purpose/format, entity evidence, placement fit; unique angle; không tự chọn community mới; link optional. Không tạo biến thể để né moderation.
- P2.06 Duplicate checker: normalized hash, lexical similarity và review ngữ nghĩa tùy chọn; kiểm tra nội bộ/xuyên platform, history và campaign; ngưỡng configurable và được kiểm chứng, không coi brand name/URL chung là duplicate tự động.
- P2.07 Stable instance ID và idempotency key; DB unique constraint, one active attempt per instance, transaction/lock, durable write intent và retry policy. Content revision là riêng, không dùng revision mới để lách idempotency.
- P2.08 State machine transition rules, audit append-only logic, correlation ID, redaction, timestamps, crash recovery.
- P2.09 CLI offline `plan`, `verify-targets`, `show-status`, `audit`; no publish route.

- P2.10 Skill workstream (S03–S05, S14): Hoàn thiện planning, target, angle và duplicate skill cùng deterministic guards.

**Files:** `core/{campaign_planner,quota_manager,target_registry,target_verifier,angle_planner,duplicate_checker,state_machine,idempotency,audit_logger}.py`, `scripts/`, `tests/unit/`, `tests/fixtures/`.

**Skill deliverables / acceptance bổ sung:** `P2.10` — Rerun, quota, invalid target, duplicate cases; trace skill version và guard evidence. Cập nhật `Skills/skill_registry.yaml`, skill bundles theo phase, `tests/skill_evals/` khi đến phase có code, và `docs/phase_reports/phase_02.md`; S23 review bằng evidence.

**Acceptance:** rerun plan 2 lần không tăng instance; 2 workers chỉ 1 reservation/claim hợp lệ; quota không vượt; invalid target/placement block; duplicate exact block/near review; illegal transition reject; no secrets in audit. **Rủi ro:** race condition, soft 404, duplicate false positive, quota carryover. **Test:** fake clock, concurrent SQLite connections, mocked HTTP redirects/timeout/4xx, replay, crash/restart and audit redaction. **Exit:** report, dừng.

## 5. Phase 3 — Content và QA engine

**Tasks**

- P3.01 Entity source-of-truth: tên, website, mô tả, sản phẩm, claim, bằng chứng, ngôn ngữ, affiliation disclosure. Thiếu evidence thì block/review, không bịa.
- P3.02 Content package chung: intent, angle, audience, platform, placement, title/text, link mode, URL, media manifest, alt text, tags, source evidence, revision, QA results. Lưu input/output provenance, không đưa raw community data vào LLM nếu chưa được phép.
- P3.03 Tạo template riêng: Pinterest pin có asset/title/description/alt/link optional; X insight ngắn; Threads chia sẻ/thảo luận độc lập; Tumblr microblog NPF; LinkedIn B2B/circular economy; BAND community utility nếu approved. MVP tránh thread nhiều post, comment và automated replies.
- P3.04 Renderer theo capability và policy: độ dài/encoding, URL normalization, link count kể cả structured fields, hashtag/format/media limit; số giới hạn thực tế từ tài liệu đã xác minh, không hardcode từ trí nhớ.
- P3.05 QA deterministic: evidence, target status, zero/one target link, format, duplicate, approved placement, asset license, actual file hash, alt text, claim/disclosure, forbidden actions.
- P3.06 QA editorial: nội dung hữu ích dù bỏ link, community fit, non-deceptive tone, spam risk, factual support. PASS/FAIL/NEEDS_REVIEW; hard-fail không được override bằng điểm tổng; uncertain => human review hoặc block.
- P3.07 Media: asset provenance, mime/size/dimensions, accessibility, không tự tạo logo/chứng nhận sai; nội dung hình có link không được dùng để che đích; nếu platform không hỗ trợ alt theo API thì ghi limitation/review.
- P3.08 Golden fixtures tiếng Việt, preview draft; sửa nội dung tạo revision mới và QA lại.

- P3.09 Skill workstream (S06–S16): Hoàn thiện 6 content skill theo scope, media/QA/link/duplicate, policy snapshot; runtime chọn đúng platform.

**Files:** `core/{content_engine,content_qa}.py`, `templates/{pinterest,x,threads,tumblr,linkedin,band}/ (BAND conditional)`, `config/{brand,qa_rules}.yaml`, skill bundles S06–S16 tương ứng Phase 3 (xem 1B), `media/manifest`, tests.

**Skill deliverables / acceptance bổ sung:** `P3.09` — Golden/negative/blocked evals, link 0/1/2, no claim hallucination, no QA bypass; BAND offline/conditional. Cập nhật `Skills/skill_registry.yaml`, skill bundles theo phase, `tests/skill_evals/` khi đến phase có code, và `docs/phase_reports/phase_03.md`; S23 review bằng evidence.

**Acceptance:** 5 template riêng cho 5 nền tảng A; template thứ 6 cho BAND nếu scope được duyệt, cùng target tạo nội dung khác nhau có utility; kiểm tra 0/1/2 links; unsupported claim/missing asset/duplicate/unknown rules chặn; preview tiếng Việt đúng; không call publisher. **Rủi ro:** hallucination, copy-paste, link trùng do structured field, claim thiếu chứng cứ. **Test:** golden cases, negative fixtures, LLM stub, content hash and QA revision. **Exit:** report, dừng.

## 6. Phase 4 — Platform adapters read-only

**Tasks**

- P4.01 Token manager: env/keyring, least privilege, expiration/refresh, single-flight refresh, redaction, revoke workflow. Token refresh là auth operation được phép, không phải content write.
- P4.02 HTTP adapter base: timeout, error mapping, safe GET retry/backoff, rate limit headers, budget cap, capability gating; mock transport.
- P4.03 Pinterest: đọc account, board, section, sample owned Pin; kiểm tra scope, sandbox, policy và production access riêng.
- P4.04 X: đọc account/owned post, URL entities/expanded URL, app tier/cost, protected status, scopes; no POST.
- P4.05 Threads: đọc profile, sample owned thread, permissions, publishing limits nếu có endpoint được phép; lưu capability container/publish/readback.
- P4.06 Tumblr: đọc blog, owned post/draft/queue nếu permitted; xác minh NPF/readback.
- P4.07 LinkedIn: kiểm tra member identity, URN, app product, w_member_social và quyền readback thực tế (r_member_social restricted), không publish nếu thiếu GET quyền; không dùng member URL như company page.
- P4.07a BAND: lấy band_key qua authorized API, đọc group permission, readback sample và public visibility; không tự tham gia nhóm; nếu private thì không ghi public backlink.
- P4.08 Lập evidence matrix: doc URL/date, scope, account identity, supported action, observed behavior, public visibility limits, status; chọn pilot theo evidence.

- P4.09 Skill workstream (S16, S18): Xác minh policy, readback/cost/permissions và capability registry qua official docs/authorized GET.

**Files:** `core/{token_manager,rate_limiter}.py`, `platforms/{mock,pinterest,x,threads,tumblr,linkedin,band}_adapter.py (conditional theo gate)`, `docs/platform_policies/`, `tests/mock_api/`, integration tests.

**Skill deliverables / acceptance bổ sung:** `P4.09` — Evidence per platform; thiếu quyền disabled; không POST content. Cập nhật `Skills/skill_registry.yaml`, skill bundles theo phase, `tests/skill_evals/` khi đến phase có code, và `docs/phase_reports/phase_04.md`; S23 review bằng evidence.

**Acceptance:** pilot có authorized account, approved placement, GET account/placement/sample hoặc sandbox equivalent; xác định permission/cost/readback gaps; các platform chưa cấp quyền disabled; mock tests không gửi POST content. Nếu chưa thể kiểm chứng live, chỉ pass offline scope, Phase 6 live bị chặn. **Rủi ro:** wrong account, missing scope, quota/API fees, 403/429, docs mismatch. **Test:** mock 401/403/429/5xx/expired token, GET read-only smoke có phép, verify no write endpoint. **Exit:** report, dừng.

## 7. Phase 5 — Draft và human review

**Tasks**

- P5.01 Tạo local package (JSON + Markdown preview + media manifest), không remote draft mặc định; phân biệt local draft/native draft/container/scheduled post.
- P5.02 Approval UI bằng Excel/CLI: review exact text, target, account, placement, media, scheduled time, QA, disclosure, version. Quyền reviewer explicit; workbook import yêu cầu xác nhận CLI hoặc cơ chế xác thực được chốt, không coi ô APPROVED tự nó là authorization.
- P5.03 Approval snapshot: approver, revision hash, policy/placement snapshot, action, account/placement ID, media hashes, schedule window, max writes, expiration, timestamp; bulk approval chỉ danh sách instance/revision cụ thể.
- P5.04 Revoke/expire/deny/approve; chỉnh sửa, đổi lịch ngoài window, account/placement/asset thay đổi hoặc rule thay đổi => invalidate/review lại.
- P5.05 Workbook sync idempotent: SQLite authoritative, user editable import, system owned export, row revisions, conflict reject, backup, atomic replace, locked file WRITEBACK_PENDING, không republish.
- P5.06 CLI `draft`, `review`, `approve`, `revoke`, `sync`, `dry-run-publish` (mock only); kill switch and manifest preview.

- P5.07 Skill workstream (S17): Human approval procedure và exact revision binding, preview, revoke/expire, import guards.

**Files:** `core/{approval_manager,workbook_sync}.py`, `social_backlink_workbook.xlsx`, `outputs/`, `scripts/`, `tests/integration/`.

**Skill deliverables / acceptance bổ sung:** `P5.07` — No self-approval; wrong revision/expired approval fail; 0 remote content writes. Cập nhật `Skills/skill_registry.yaml`, skill bundles theo phase, `tests/skill_evals/` khi đến phase có code, và `docs/phase_reports/phase_05.md`; S23 review bằng evidence.

**Acceptance:** pending/expired/revoked/mismatched approval deny; content change invalidates; bulk approve exact list only; preview and actual payload same hash; locked Excel does not lose DB; 0 remote publishing calls. **Rủi ro:** forged/stale approvals, hidden payload changes, Excel corruption. **Test:** approve/revoke/revision, concurrent editing, locked file, mock dry-run, restart. **Exit:** report, dừng.

## 8. Phase 6 — Controlled publishing pilot

**Tasks**

- P6.01 Gate: chosen platform only, account/placement approved, readback capability verified, cost confirmed, live action approval explicit, no unresolved critical risk; sandbox first if available.
- P6.02 Publish orchestrator: revalidate target/placement/rules/token/quota/approval/current revision/kill switch immediately before write; persist intent + reserve + attempt ID; single worker or safe lock.
- P6.03 Implement pilot adapter write steps (media upload, container if applicable, POST create/publish, local schedule). Every remote step logs redacted receipt and GET/readback or equivalent authoritative verification before advancing; if required verification unsupported, block/review. Do not claim draft/schedule supported if absent.
- P6.04 Readback: remote ID, author/account, placement, text/structured content, actual expanded target link/absence, media, public URL if supported, remote timestamp, status; compare normalized expected/actual; classify AUTHENTICATED_ONLY vs PUBLIC_CONFIRMED vs UNKNOWN; if field unavailable record it and prevent false success.
- P6.05 Reconciliation: timeout/5xx/network drop after write => PUBLISH_OUTCOME_UNKNOWN, no second POST; GET known ID or permitted own-post list within bounded window, compare author/placement/time/content; ambiguous => manual review, no blind retry. Only authorized retry after trustworthy evidence of non-creation; otherwise leave blocked.
- P6.06 Stop on unexpected error, mismatch, 429, unknown outcome, permission failure, policy/moderation flag, budget limit; do not continue remaining batch. Resume after explicit operator decision.
- P6.07 Pilot proposal: 1 post first (Pinterest owned board, genuine useful content), then at most 2 additional distinct approved posts if first passes; do not execute any live call merely because roadmap says so. X fallback only if owner selects and gate passes.
- P6.08 Persist verified result before Excel sync; if workbook fails, WRITEBACK_PENDING; re-export only. Optional GA4 UTM approved and platform compliant; no change after approval.

- P6.09 Skill workstream (S19, S20): Publish/readback/reconcile skill cho pilot đã duyệt; code guard không phụ thuộc LLM.

**Files:** `core/{publish_orchestrator,reconciliation}.py`, pilot adapter, skill bundles S19–S20 (xem 1B), scripts, tests, pilot report.

**Skill deliverables / acceptance bổ sung:** `P6.09` — Timeout/unknown, mismatch, concurrency, no duplicate; live success chỉ có real evidence. Cập nhật `Skills/skill_registry.yaml`, skill bundles theo phase, `tests/skill_evals/` khi đến phase có code, và `docs/phase_reports/phase_06.md`; S23 review bằng evidence.

**Acceptance:** mock and sandbox (if supported) pass; explicit real pilot approval; one POST yields one remote ID; GET matches expected data; public URL and visibility verified or accurately marked unverified (no false PUBLISHED_VERIFIED); no duplication under timeout/concurrency; stop gate tested. If no live permission, label BLOCKED, do not claim pilot success. **Rủi ro:** duplicate post, private/hidden visibility, partial media write, unexpected API bill. **Test:** timeout after remote creation, timeout before creation, GET 404 eventual consistency, conflicting matches, 429, kill switch, crash between POST and GET, locked workbook, mock full E2E. **Exit:** review actual pilot evidence and dừng.

## 9. Phase 7 — Mở rộng platform (sub-gates)

**Mục tiêu:** từng adapter tự có evidence, QA, tests và pilot; không clone logic mù.

- P7.01 Chốt thứ tự còn lại (đề xuất LinkedIn (nếu đủ readback) → Threads → X → Tumblr → BAND). Từng platform có mini-gate: docs/policy → read-only → format QA → mock/sandbox → exact approval → 1 live post → readback/monitoring → review. Không chuyển platform khi mini-gate chưa qua; có thể mark disabled và được owner chấp thuận defer.
- P7.02 X: owned profile; URL entity normalization, post limits, scopes/cost, policy; không trending manipulation hoặc auto engagement.
- P7.03 Threads: owned profile; media container vs published object, readiness/expiry, separate remote IDs, permissions, publishing limit, reconciliation từng write.
- P7.04 Tumblr: owned blog; NPF blocks, tags, link/alt, native draft/queue chỉ khi đã xác minh; scheduled item không phải published, kiểm tra đúng giờ và trạng thái.
- P7.05 LinkedIn: pilot only if authorized member identity or separately approved organization, write/read scopes, GET by ID, permalink/public evidence; no API publish if readback missing.
- P7.05a BAND: authorized group, membership/write permission, band_key/post_key, readback and public/private distinction; pilot only if owner approves.
- P7.06 Platform registry/plugin discovery: add future platform via contract/capability/error maps/QA templates/test suite; no changes to campaign logic except explicit shared extension.

- P7.07 Skill workstream (S06–S11, S12–S20): Mỗi adapter mini-gate cập nhật skill capability/policy/QA và regression tests riêng.

**Files:** từng `platforms/*_adapter.py`, templates, config/platforms, platform policies, tests, per-platform phase reports.

**Skill deliverables / acceptance bổ sung:** `P7.07` — Không bật platform nếu thiếu scope/readback; không dùng chung renderer mù. Cập nhật `Skills/skill_registry.yaml`, skill bundles theo phase, `tests/skill_evals/` khi đến phase có code, và `docs/phase_reports/phase_07.md`; S23 review bằng evidence.

**Acceptance:** per-platform contract suite + negative tests + authorized pilot readback; unsupported clearly reported; disabled platforms not scheduled; no core regression. **Rủi ro:** format/capability drift, moderation, separate API fees, partial writes. **Test:** contract parametrization, platform fixtures, staged E2E, content review, no unauthorized placement. **Exit:** từng mini-gate và cuối P7 report, dừng.

## 10. Phase 8 — Monitoring và vận hành

**Tasks**

- P8.01 Monitor job bounded: suggested checks 24h, 7d, 30d (configurable, account API budget and policy allow); max items/time/requests; no indefinite loop.
- P8.02 Re-read owned post using authorized API; classify visible/public, auth-only, pending moderation, restricted, removed confirmed, unknown/not found, link changed/broken. Single 404/403 not proof of removal; never infer shadowban from low impressions.
- P8.03 Recheck target health; link canonical/redirect, soft 404, response, URL mismatch; alerts only, no automatic edit/repost.
- P8.04 Retry GET backoff/jitter/Retry-After and bounded eventual consistency; quarantine unknown write; no blind POST; operator queue for reconciliation and moderation.
- P8.05 Excel/dashboard report: planned, approved, attempted, API verified, public verified, no-link, failed, pending, removal, target health, API cost, campaign/platform/account; separate delivery vs quality vs referral metrics; public verified and private group must not be aggregated as public backlinks; no polling unsupported sites.
- P8.06 Optional GA4 reporting authorized connector/export; UTM if suitable, sessions, engaged sessions, conversions with attribution limitations; no ranking causality claims.
- P8.07 Windows Task Scheduler tasks explicit install by owner; dry-run defaults, lock, timeout, exit codes, heartbeat, emergency_stop, no new post without valid approval. MVP uses local due-time queue rather than assuming platform schedule.
- P8.08 Data retention/deletion per platform; audit redaction and minimize third-party content; backup/restore and sync reconciliation.

- P8.09 Skill workstream (S21, S22): Monitoring/report skill, bounded check và attribution limitations.

**Files:** `core/monitoring.py`, `scripts/{monitor,report,schedule_tasks}.py`, workbook reports, `docs/runbooks/operations.md`, tests.

**Skill deliverables / acceptance bổ sung:** `P8.09` — Removed/pending/unknown, no auto repost, cost/time caps và report reconciliation. Cập nhật `Skills/skill_registry.yaml`, skill bundles theo phase, `tests/skill_evals/` khi đến phase có code, và `docs/phase_reports/phase_08.md`; S23 review bằng evidence.

**Acceptance:** pending vs removed vs unknown correctly distinguished, retry bounded, alerts no auto repost, jobs stop on budget/kill switch, reports reconcile DB, retention and backup tested. **Rủi ro:** false removal, API cost, scheduler missed run/timezone, workbook lock, retention policy. **Test:** fake clock, status fixtures, mock 404/403/429, due job missed window, backup/restore, report totals. **Exit:** report, dừng.

## 11. Phase 9 — Hardening và documentation

**Tasks**

- P9.01 Unit/integration/contract/mock tests; regression matrix covering all enabled adapters; live tests opt-in only, never run default suite.
- P9.02 Failure injection: POST timeout, crash, duplicate worker, quota, token expiry, policy stale, stale approval, mismatch, rate limit, DB lock, workbook sync, invalid media, stop switch.
- P9.03 Security review: secret scan/redaction, dependency audit, least privilege, SSRF, path safety, prompt injection, formula injection, account isolation, approval enforcement.
- P9.04 Data reliability: migration/rollback plan, backup/restore, durable intent/reconciliation, evidence retention, DB/Excel consistency.
- P9.05 README quickstart, AGENTS.md guardrails, Skills docs, install/config/credential guide, platform onboarding, approval/publish/readback/reconcile runbook, emergency stop and incident handling.
- P9.06 Clean installation in new venv, sample config and fake data; no real token/data tracked; dry-run full lifecycle.
- P9.07 Universal audit diagnose → evidence → fix → retest; report open risks, enabled/disabled platform coverage, documented limitations, release decision by owner.

- P9.08 Skill workstream (S23 + toàn bộ skill enabled): Full registry validation, skill discovery/runtime tests, fault injection, audit và docs; check coverage 23 IDs.

**Files:** `README.md`, `AGENTS.md`, skill bundle S23 và release evals (xem 1B), `docs/runbooks/`, `tests/`, release checklist, security report, phase report.

**Skill deliverables / acceptance bổ sung:** `P9.08` — Không critical guard gaps; actual test evidence; disabled scopes ghi rõ, không mock thành live. Cập nhật `Skills/skill_registry.yaml`, skill bundles theo phase, `tests/skill_evals/` khi đến phase có code, và `docs/phase_reports/phase_09.md`; S23 review bằng evidence.

**Acceptance:** default tests all pass; zero unresolved critical security/duplicate/approval issues; new environment dry-run succeeds; documented recovery and emergency stop; production readiness only for enabled proven platforms. **Rủi ro:** false green via mocks, docs outdated, regression, backup unusable. **Test:** clean env, full suite, fault injection, restore drill, secret scan; live tests only explicit per instance. **Exit:** final report and owner release approval.

## 12. Data model / Excel control details

| Sheet | Main fields | Ownership |
|---|---|---|
| ENTITY | entity_id, brand, official_url, claims, evidence_id, language | User reviewed |
| CAMPAIGNS | campaign_id, objective, start/end, timezone, quota_id, enabled | User input |
| TARGETS | target_id, input_url, canonical_url, final_url, topic, link_policy, status, checked_at | Mixed |
| ACCOUNTS | account_id, platform, handle, owner, auth_ref, enabled, permission_status | Mixed; auth_ref alias only |
| PLACEMENTS | placement_id, account_id, type, remote_id, rules_url, rules_version, approval, checked_at | Mixed |
| QUOTAS | quota_id, scope, period, cap, reserved, consumed, budget | Mixed |
| ANGLES | angle_id, target_id, audience, purpose, format, evidence_id | System + review |
| POST_PLAN | instance_id, campaign_id, platform, account_id, placement_id, angle_id, target_id, link_mode, due_at, revision, state | System |
| DRAFTS | instance_id, revision, text/preview_path, link, media_hashes, qa_status, content_hash | System |
| APPROVALS | instance_id, revision, decision, reviewer, approved_at, expires_at, payload_hash, scope | Reviewer decision; verified import |
| PUBLISH_LOG | attempt_id, instance_id, request_intent, remote_id, readback_status, public_url, result | System |
| MONITORING | remote_id, visibility, status, link_health, checked_at, next_check | System |
| AUDIT_LOG | event_id, correlation_id, state_from, state_to, reason, timestamp | System |
| DASHBOARD | Aggregates, counts, limits, costs, referral metrics | System |

DB tables may normalize more than workbook. Secrets never in workbook. Exports sanitize formula-leading characters in untrusted fields. User input conflict never overwrites newer DB revision. Store preview externally when Excel cell limits or media make inline content impractical.

## 13. Adapter contract (conceptual)

```python
class PlatformAdapter(Protocol):
    def capabilities(self) -> CapabilityManifest: ...
    def validate_account(self, account) -> ValidationResult: ...
    def validate_placement(self, placement) -> ValidationResult: ...
    def render_content(self, plan, draft) -> RenderedPayload: ...
    def preflight(self, payload, context) -> PreflightResult: ...
    def create_draft(self, payload, write_context) -> WriteReceipt: ...
    def publish(self, payload, write_context) -> WriteReceipt: ...
    def schedule(self, payload, write_context) -> WriteReceipt: ...
    def readback(self, remote_ref) -> ReadbackResult: ...
    def reconcile(self, attempt) -> ReconcileResult: ...
    def detect_removed_or_hidden_post(self, remote_ref) -> VisibilityResult: ...
```

`create_draft` defaults local in orchestrator; remote only if verified capability + approval. `schedule` unsupported by default; local scheduler invokes approved publisher when due. Every remote write path requires approved WriteContext and orchestrator boundary; adapter never bypasses guard. Explicit `UNSUPPORTED`/`NEEDS_REVIEW`, never fake 200. Error kinds: auth, permission, validation, policy, rate, transport, unknown outcome, readback mismatch, moderation. Preserve remote object IDs for multi-step writes.

## 14. State and recovery contract

Workflow happy path: INPUT → TARGET_VERIFIED → PLACEMENT_APPROVED → DRAFT_READY → HUMAN_REVIEW → APPROVED → SCHEDULED_LOCAL (optional) → PUBLISHING → PUBLISHED_VERIFIED → MONITORING.

Required block/recovery states: BLOCKED_TARGET, BLOCKED_ACCOUNT, BLOCKED_PLACEMENT, COMMUNITY_RULES_REVIEW, DUPLICATE_CONTENT, LINK_NEEDS_REVIEW, RATE_LIMITED, API_PERMISSION_REQUIRED, MODERATION_PENDING, PUBLISH_FAILED, READBACK_FAILED, POST_REMOVED, WRITEBACK_PENDING. Add APPROVAL_EXPIRED, APPROVAL_REVOKED, POLICY_NEEDS_REVIEW, PUBLISH_OUTCOME_UNKNOWN, READBACK_MISMATCH, CANCELLED, VISIBILITY_UNKNOWN.

Separate dimensions: `workflow_state`, `remote_write_status` (NOT_SENT/INTENT_RECORDED/ACKNOWLEDGED/UNKNOWN/FAILED_CONFIRMED), `verification_status`, `visibility_status`, `writeback_status`. Excel failure does not reset successful publication; moderation pending is not public verification. If authenticated GET confirms content but public visibility is unknown, record API_VERIFIED and visibility UNKNOWN, not PUBLISHED_VERIFIED under strict pilot criteria. If no public URL/cannot verify required fields, halt and review. No automated republishing when removed.

## 15. MVP configuration proposal (not approved)

- One official brand account, one owned approved board/profile, one platform (Pinterest first if approved, X fallback).
- Pilot: one post, then up to two further distinct posts after acceptance. No comments/replies, no community outreach, no live scheduled run until explicit approval.
- No production quota pre-filled; default 0 until owner approves. Any cadence is a cap, not publishing obligation.
- Target registry: only owner-approved Fuwa3e URLs. Link optional; first pilot can test one target link where genuinely useful; use no-link draft fixtures too.
- Example content angle: practical cleaning checklist; asset must be authorized and claim verified. No assertion that social links pass SEO authority.
- Budget: set by owner, API access/cost checked in Phase 4. No paid API usage without approval.

## 16. Phase gate protocol (mandatory template)

Before phase: (1) objective; (2) in/out scope; (3) exact files to create/modify; (4) measurable acceptance criteria; (5) risks/blockers/decisions; (6) tests and permitted side effects.

After phase: (1) completed tasks by ID; (2) file paths and change summary; (3) commands/tests actually run; (4) actual pass/fail/skipped with evidence; (5) open issues/blockers and unresolved decisions; (6) recommended next phase. Add gate status PASS / PASS_WITH_LIMITATIONS / FAIL / BLOCKED, checklist mapping criteria to evidence, reference integrity, live writes count, and request owner approval. PASS_WITH_LIMITATIONS only for an explicitly narrowed offline scope; cannot authorize a live phase. Do not fabricate test counts or mark skipped live tests passed.

Save each report `docs/phase_reports/phase_XX.md` and per-platform subreport. If acceptance is not satisfied, stay in current phase. Report any deviation and get approval before changing scope. Owner approval for next phase is separate from specific content publication approval.

## 17. Official sources for Discovery (checked at planning level, 10/12/2026)

These sources are starting points, not account-specific proof of access. Verify current docs, app dashboard, policy and cost at Phase 0/4; record URL and date.

- Google Search spam policies: https://developers.google.com/search/docs/essentials/spam-policies (avoid link schemes/manipulative ranking activity).
- Pinterest official API organic Pins: https://developers.pinterest.com/docs/work-with-organic-content-and-users/create-boards-and-pins/ ; sandbox: https://developers.pinterest.com/docs/developer-tools/sandbox/ ; readback: https://developers.pinterest.com/docs/api/v5/pins-get/ ; auth: https://developers.pinterest.com/docs/getting-started/set-up-authentication-and-authorization/
- X official automation rules: https://help.x.com/en/rules-and-policies/x-automation ; developer docs: https://docs.x.com/x-api/posts/create-post
- Meta official Threads API: https://www.postman.com/meta/threads/documentation/dht3nzz/threads-api
- Tumblr official docs: https://github.com/tumblr/docs

- LinkedIn official Share on LinkedIn: https://learn.microsoft.com/linkedin/consumer/integrations/self-serve/share-on-linkedin ; Posts API: https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api ; restricted read permission: https://learn.microsoft.com/en-us/linkedin/marketing/usecases/page-management/organic-posts-usecase ; owner must confirm active version.
- X developer platform/pay-per-use: https://developer.x.com/ ; verify current console pricing and URL-post charges.
- BAND official create: https://developers.band.us/develop/guide/api/write_post ; get: https://developers.band.us/develop/guide/api/get_post ; permission: https://developers.band.us/develop/guide/api/get_post_permission

## 18. First prompt for Codex

If the project has already started under v3, follow section 1B.7 first: baseline current phase, compare all 23 skill IDs, produce a gap/migration plan, and stop for owner review. Do not reset or restart an accepted phase. If it has not started, follow the Phase 0 prompt below.

Read this entire ROADMAP before doing anything. Work only in the new project root, treat the WordPress reference as read-only. Execute Phase 0 only. First state its six planning items, then inspect the reference project and official documentation, produce discovery documents and a phase report with real evidence. Prepare the skill registry specification and mapping of S01–S23 per section 1B, with no implementation in Phase 0. Seed only the 6 owner-supplied URLs from section 1A, enforce the API-only allowlist, verify execution modes and priority, and do not confuse manual backlink tests with API or public visibility proof. Do not write implementation code, create tokens, publish, schedule, modify the reference, or start Phase 1. Mark any unverifiable policy/account/capability as NEEDS_REVIEW. Stop with gate status and decisions needed from me. Phase approval is not publishing approval.
