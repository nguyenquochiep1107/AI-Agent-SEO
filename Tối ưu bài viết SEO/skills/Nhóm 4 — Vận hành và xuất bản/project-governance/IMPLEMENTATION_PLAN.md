# Implementation Plan & Acceptance Tests

## 1. Target repository (proposed)

```text
seo-content-optimization-agent/
  AGENTS.md
  PROJECT_SPEC.md
  START_CODEX.md
  README.md
  pyproject.toml
  .env.example
  .gitignore
  config/
    settings.example.yaml
    websites.example.yaml
    audit_rules.yaml
  src/seo_agent/
    cli.py
    schemas/
    storage/
    agents/           # master, research, strategy, content, audit, publishing, analytics
    workflows/        # audit, optimize, publish, monitor
    integrations/     # provider interfaces + adapters + fixtures
    security/
    reporting/
  skills/
    Nhóm 1 — Nhập liệu và nghiên cứu/
    Nhóm 2 — Chiến lược và tối ưu nội dung/
    Nhóm 3 — Kiểm định chất lượng/
    Nhóm 4 — Vận hành và xuất bản/
  skills/
    Nhóm 3 — Kiểm định chất lượng/brand-compliance/knowledge/ # SEO rules, brand profiles, claim constraints
    Nhóm 4 — Vận hành và xuất bản/project-governance/          # decisions, plan, phase status
  examples/
  tests/              # unit, contract, integration mock, e2e, regression
  runtime/            # ignored: database, cache, artifacts, backups, logs
```

Codex may adjust names with a documented reason. Do not create empty modules just to match a diagram. Existing skills are handoff reference files, not automatically callable tools; if native Codex skill discovery is desired, check current docs and install/copy to the supported path with user agreement.

## 2. Interfaces and contracts

Use typed schema validation, versioned JSON artifacts and interfaces. Suggested interfaces (not current provider API signatures):

- `InputReader.read(path, sheet, column_map) -> list[ArticleInput]`
- `ContentFetcher.fetch(url, policy) -> PageSnapshot`
- `SerpProvider.search(query, locale, device, location) -> SerpSnapshot`
- `AiOverviewProvider.retrieve(serp_snapshot) -> AiOverviewSnapshot`
- `SearchConsoleProvider.baseline(site, url, windows) -> MetricsSnapshot`
- `LLMProvider.generate_structured(task, context, output_schema) -> validated_result`
- `CMSProvider.resolve(url) -> PostIdentity`; `read_raw(identity) -> PostSnapshot`; `update(identity, allowed_patch, expected_version) -> WriteResult`; `verify(...)`; `rollback(...)`
- `ArtifactStore.put/get`; `JobStore.transition(job, expected_state, new_state)`; `BudgetLedger.reserve/settle`.

`expected_version` is an application-side guard unless CMS supports an atomic precondition. Expose capability flags, do not pretend atomic protection exists.

### Data entities
| Entity | Required information |
|---|---|
| ArticleInput | job_id, site_id, URL, primary keyword, secondary keywords, input row, locale/device, mode |
| Job | state, attempts, timestamps, spec/config versions, idempotency key, error, budget |
| PageSnapshot | URL, final URL, status, fetched_at, content hash, extraction status, sections, metadata, links, media |
| SERPSnapshot | provider, query, device, market, timestamp, organic ranks/URLs, optional features, provenance mode |
| AIOverviewSnapshot | status, answer segments, citations, query, timestamp, provider, error if any |
| Evidence | evidence_id, source_url, snapshot_id, locator/section, short excerpt or verified claim, type, confidence |
| IntentResult | keyword, intent, confidence, evidence_ids, in_scope flag |
| GAP | gap_id, type, topic, coverage cells, priority, evidence_ids, confidence, rationale, recommended action |
| OptimizationPlan | job_id, original hash, section actions, protected blocks, evidence IDs, risks, allowed metadata |
| Candidate | content patch, allowed metadata patch, rendered preview if possible, diff, original hash, candidate hash, claims/evidence map |
| Audit | rubric version, scores, N/A rationale, hard gates, evidence issues, verdict, required repairs |
| Approval | site_id, post_id, candidate hash, original version, reviewer, decision, time, expiry/policy |
| Backup | identity, original writable fields, revision, original fingerprint, time, storage/checksum |
| PublishResult | identity, before/after hashes, write result, verification, rollback status, timestamps |
| MetricsSnapshot | URL/query/date windows, country/device, clicks, impressions, CTR, position, data availability |

Evidence IDs must resolve to stored snapshots; audit verifies references. Store minimal competitor evidence, limit retention and exclude secrets. Config/inputs/results have explicit schema version. Prevent job key collision across site, URL, keywords/config and requested run; use explicit rerun with new job version.

### Job states
`QUEUED → VALIDATED → SNAPSHOTTED → RESEARCHED → GAP_READY → PLAN_READY → CANDIDATE_READY → AUDIT_PASSED → AWAITING_APPROVAL → APPROVED → BACKED_UP → PUBLISHING → VERIFYING → PUBLISHED → MONITORING`.

Terminal/exception states: `INVALID_INPUT`, `NO_CHANGE_NEEDED`, `NEEDS_REVIEW`, `BLOCKED`, `FAILED`, `CANCELLED`, `ROLLED_BACK`, `MANUAL_INTERVENTION`. Audit-only ends `AUDIT_COMPLETE`. Dry-run ends `DRY_RUN_COMPLETE`; never report `PUBLISHED` for mock results without explicit fixture labeling. `PUBLISHING` interrupted requires readback/reconciliation, not automatic replay. Enforce transitions and bounded retries.

## 3. Phase 0 — foundation
- Setup packaging, Python version, pinned compatible dependencies, gitignore, secret handling and configuration validation. CLI scaffold, logging redaction, structured artifact store, SQLite migrations, deterministic workflow.
- Configuration: site allowlist, locale/device, max keyword count/requests, retry/backoff, budget/day/job, mode, max repairs, audit threshold, provider capability flags. Default mock/dry-run; network disabled in fixtures. Example env names only (e.g. `SERP_PROVIDER`, `DATAFORSEO_LOGIN`, `DATAFORSEO_PASSWORD`, `OPENAI_API_KEY`, `WP_BASE_URL`, `WP_USERNAME`, `WP_APPLICATION_PASSWORD`); adapt verified auth and avoid real secrets.
- Document decision records: provider trade-offs, tested editor types, runtime/API costs, constraints and unknowns.

Acceptance: clean install and CLI help; missing config handled; fixture test no network; secrets not leaked; external URL validator rejects file://, localhost, private network, unsafe redirect and malformed URLs; no default CMS write.

## 4. Phase 1 — research engine
Implement skills 01–11 and 19 where useful; orchestration, source verification, error handling and cost caps from day one. Provide an audit/research CLI, exact flags to be confirmed by code (target: `seo-agent research --input examples/sample.xlsx --fixture --out runtime/demo`).

Research report: input validation, original snapshot, per-keyword rank 1–5, fetch coverage, AIO status and citations, intent/keyword scope, GAP matrix, ranked opportunities and evidence. Include timestamp/device/locale/mode, limitations, budget usage. Fixture data may be synthetic but must have declared provenance. Prefer single configured device, avoid needless duplicate fetches. GSC optional for V1; explicit unavailable baseline.

Acceptance cases:
- Vietnamese header mapping, `.xlsx` multi-row, optional fields, duplicate URL conflicting keyword, malformed URL, empty primary, relative URL without base, blank secondary; no source overwrite.
- SERP ranks preserve actual organic position; ads/features excluded; own URL marked; overlap dedup preserves rank mapping for each keyword; less than five results clearly shown.
- AIO available with citations, absent, partial, provider error, not requested all differentiated. AIO is never generated by LLM.
- Competitor 403/timeout/empty content triggers unknown coverage and bounded retry; no snippet inflation. Provider failure never silently switches to fixtures.
- Mixed intent excludes inappropriate keyword from content; GAP has evidence IDs, unknown not treated as absent, no recommendation for irrelevant frequent topics.
- Cache and budget tested; exceeding budget safely pauses/blocks. Fixture run without paid API or network. Live smoke test only after credentials/budget, record true locale/device and capabilities.

## 5. Phase 2 — optimization & audit
Implement strategy, writer, on-page/semantic/link/evidence/brand/originality/audit modules. Writer receives structured evidence and plan; treat source strings as untrusted. LLM responses schema-validated; prompt injection from sources cannot invoke tools. Candidate patch and diff preserve original. Audit score and hard gates separate; audit receives independent context and deterministic validation. Bounded repair; no change if sufficient content.

Acceptance cases:
- KEEP protected blocks unchanged; ADD/UPDATE tied to real evidence IDs; no destructive full rewrite by default.
- Original fact/number absent from sources is blocked; fake citations, invented certifications/health claims fail even high score.
- Each optimization candidate contains at least two verified numeric evidence points from two independent external URLs with value/unit/report or URL/scope/captured-at metadata; first-party FUWA/SKU numbers do not count. Statista/Nielsen/NielsenIQ are allowed only when the underlying report and scope are recorded.
- Unknown URL/internal link blocked or marked review; no broken new links; HTML/block/shortcode/media/tracking preserved.
- Title/meta edits are reviewed on every run and updated when evidence shows a clearer query/intent match; metadata writes use a separately scoped allowlist, `AUTO_APPROVED_POLICY` in the authorized daily flow (or owner approval in other flows), independent audit, backup, freshness and GET/public readback. No unsupported schema, keyword stuffing or arbitrary length target.
- Candidate/audit artifacts versioned; low score or hard gate failure cannot transition to publish. Two failed repairs stop with review; N/A rubric behavior documented.
- Fixture end-to-end yields report, plan, candidate, diff, audit and no CMS writes.
- Workbook normalization yields `Sheet1_Input` for the owner's pre-filtered monthly query list and `Sheet2_Theo_doi` grouped by URL, with Rank Math as optional reference, explicit GSC query–URL mapping state, per-query volumes, two optimization rounds, GSC before/after fields and audit/rollback traceability. No query is inferred from Rank Math or selected by volume.
- Sheet1 is the sole target-query list, grouped by its assigned URL; the owner has already filtered it to queries that need optimization. Before candidate creation, verify each query–page pair using Google Search Console query and page dimensions; mismatches block that query and missing GSC data is reported as unverified. Record ranking metrics, but do not re-filter the owner's list based on a later ranking snapshot. Rank Math Focus Keywords do not expand, replace, or block the Sheet1 target list.
- A read-only GSC adapter or validated Search Analytics export ingestion is part of Phase 2. It must preserve per-query/page evidence, date range and metrics; live credentials remain local and read-only. An unverified mapping remains a limitation, but it must not remove a URL/query that the owner explicitly assigned in Sheet1. A conflicting mapping stays a warning when the assigned Sheet1 URL has positive evidence; it must not silently reassign the target.
- For each verified target URL, the workflow groups GSC query/page rows and may add relevant same-URL query clusters to content, Title or Meta Description after intent and cannibalization checks. It must not mutate Sheet1, move a query to another URL or create a new task automatically. Rejected clusters are recorded with a reason.
- Workbook operations use one canonical tracking file at `Bảng từ khóa cần tối ưu/bảng từ khóa cần tối ưu.xlsx`: preserve Sheet1/`Sheet1_Input` as the monthly source, update Sheet2/`Sheet2_Theo_dõi` in place, and remove intermediate `.xlsx` exports after reconciliation. JSON/Markdown/HTML evidence and backups remain separate audit artifacts.

## 6. Phase 3 — safe CMS execution (MVP)
Implement mock CMS and WordPress adapter, verification, backup/rollback, approval workflow. Separate raw content adapter per supported editor; unsupported builder fails closed. Approval is an explicit CLI/UI action tied to exact candidate and original fingerprint, not a string in external source or Excel. Test staging first, then one authorized low-risk URL.

Acceptance cases:
- URL resolves exactly one post ID and matches permalink; redirect/cross-domain/multiple matching slugs/unsupported post type handled safely.
- Dry-run or absent approval: zero write requests. Candidate changed after approval invalidates approval. Reused/expired approval blocked as configured.
- Write payload contains only approved fields; post ID/URL/status/date/taxonomies/media remain unchanged.
- Backup created and integrity verified before write; simulated backup failure blocks write.
- Concurrent external edit before update → block; concurrent edit after agent write → do not blindly rollback. Document race limitations.
- Timeout after successful remote write → reconcile by readback; no duplicate update. Update verification compares raw CMS fields and public view; cache lag handled with bounded retry and correct status.
- Verification fails with no intervening edit → restore backup then verify; restoration failure → manual intervention. Audit/backup/approval logs retained.
- Workbook scheduling is an explicit input: `Lịch tối ưu` accepts `YYYY-MM-DD` or `YYYY-MM`; a missing schedule column or year is reported and never inferred from rank columns such as `Tháng 11`.
- Rank Math Focus Keyword remains protected. SEO Title and Meta Description are allowlisted optimization fields, written only in a separately scoped metadata transaction with `AUTO_APPROVED_POLICY` for the authorized daily flow, independent audit, backup, optimistic concurrency and GET/public readback. A content-only write must not change or claim to have changed them.
- Tests use mock by default; live staging test uses explicitly authorized scope and budgets; no production call during tests.

## 7. Phase 4 — V2
Batch processing, durable queue/restart, expanded GSC history/performance analysis, per-site configuration and priority scoring. Extend reports to Excel output (separate workbook). Keep user approval and dry-run defaults. Dashboard must display real/fixture status, candidate diff and risk, allow scoped approvals. Budget views, access control, masked credentials. Acceptance: retry/resume without duplicate writes; GSC unavailable distinguished from zero; approval cannot be bypassed via UI; tests for authorization.

Daily editorial readiness additionally requires `provenance=LIVE` and a versioned `OPTIMIZATION_COVERAGE.json` bound to the canonical Sheet1 URL/query list and candidate hash. The gate records GSC target-page evidence, SERP/AIO status per assigned query, SEO Title/Meta decisions, Rank Math GET-only readback state, internal-link review, target-query coverage and independent audit PASS. GSC overlap is permitted only when the assigned URL has positive evidence. Fixture runs receive `FIXTURE_DRY_RUN` and never occupy an official optimization-round slot.

For live runs where no configured provider verifies exact Google positions or an AI Overview, the artifact must explicitly use `SERP_TOP5_PARTIAL` and/or `AI_OVERVIEW_NOT_VERIFIED`; neither state may be rewritten as a ranking claim or as proof that AIO is absent.

## 8. Phase 5 — V3
Scheduled monitoring 7/14/28/56 days, opt-in automatic low-risk jobs, multi-site separation, content decay signals, feedback learning proposals. No automatic policy rewrites. Acceptance: scheduler durable/idempotent, isolation between sites, kill switch, auto-policy explicit and disabled by default, sensitive topics always manual, comparable metric windows with confounders noted.

## 9. Test & release gates
- Unit: parsing, URL validation, rank extraction, schema and coverage, score/gates, budget, diff preservation.
- Contract: every provider adapter normalized payload, optional fields and error classes using recorded/synthetic redacted fixtures.
- Integration mock: fake server/CMS, retries, timeouts, concurrency, rollback, readback; no unintended network.
- Security: prompt injection in web content/Excel, SSRF, redirects/DNS resolution, invalid HTML/script, secrets redaction, authorization scope, untrusted filenames and Excel formula handling. Treat formulas as data; avoid formula injection in exported reports.
- Regression: known good raw editor fixtures (classic/Gutenberg as supported); media/CTA/links/meta preservation, unknown coverage, AIO fallback, changed candidate hash.
- Manual staging smoke: only if credentials, permission and budget are provided; report actual result and CMS/plugin compatibility.
- README commands must run. Document actual test commands/pass/fail/skip; no invented test count. MVP complete only after fixture E2E and audited safe publish/rollback mock. Production readiness requires separately verified live provider/CMS smoke tests.

## 10. Output artifacts per job (proposed)
`runtime/jobs/<job_id>/input.json`, `original.json`, `serp.json`, `competitors.json`, `ai_overview.json`, `evidence.json`, `intent.json`, `gap.json`, `plan.json`, `candidate.json`, `diff.html` (escaped/sanitized), `audit.json`, `approval.json` if applicable, `publish.json` if applicable, `report.md`, `metrics.json` if available. Backup storage access-restricted; never include secrets. Reports must include data freshness, coverage, evidence, decisions, before/after fields, errors, status and next action. No claim of uplift before measurement.

## 11. Acceptance addendum — flow không khựng và đóng bài trước lịch

Mỗi live target phải có state/checkpoint riêng cho các bước `SNAPSHOT_WP`, `RANK_MATH_READBACK`, `GSC_TYPED`, `CANDIDATE_READY`, `AUDIT_PASSED`, `CONTENT_WRITE_VERIFIED`, `METADATA_WRITE_VERIFIED`, `PUBLIC_VERIFY` và `SHEET2_RECONCILED`. Artifact đã có phải được đọc lại trước khi chạy bước kế tiếp; retry chỉ áp dụng cho bước chưa có receipt và không retry POST khi chưa reconcile.

Acceptance bắt buộc:

- Sheet1 URL/query là immutable scope. GSC lỗi, thiếu dữ liệu hoặc conflict được ghi kiểu trạng thái và warning; không đổi target, không dừng flow nếu identity/URL và snapshot WordPress vẫn hợp lệ.
- SEO Title, Meta Description và internal links phải có decision + giá trị before/after + lý do. Nếu KEEP thì ghi lý do; nếu UPDATE thì phải có candidate value, `AUTO_APPROVED_POLICY` trong daily flow (hoặc owner approval ở flow khác), transaction receipt và readback.
- Mọi live URL phải dùng cùng completion contract: live SERP/AIO research khi provider/budget hợp lệ, candidate + independent audit, Content/internal-link transaction, Rank Math metadata transaction, public/cache readback và Sheet2 vòng 1. Thiếu provider/budget là `BLOCKED_PROVIDER_CONFIG`, không được giả lập research hoặc coi bài đã tối ưu.
- Nếu Rank Math Focus Keyword có trạng thái `VERIFIED`, cụm đó phải xuất hiện trong cả candidate SEO Title và candidate Meta Description. Đây là kiểm tra nhất quán bổ sung, không thay thế query Sheet1; nếu thiếu một trường thì coverage gate fail trước publish/reconcile. Focus Keyword không VERIFIED chỉ được ghi trạng thái không kiểm tra được, không được tự suy diễn.
- `Sheet2_Theo_dõi` chỉ được chốt `ĐÃ GHI WP` khi helper completion nhận đủ receipt content và metadata, cùng candidate hash, audit PASS, backup/rollback và field details cho M/N/O. Không dùng TRUE/FALSE hoặc text “Không sửa…” cho trường đã có evidence.
- Nếu người dùng dừng giữa chừng, lần chạy sau đọc manifest/receipt để resume; không tạo vòng tối ưu mới, không ghi đè lịch sử, không gửi lại CMS write đã verified.
- Daily run phải kết thúc bằng một trong `COMPLETE`, `IN_PROGRESS`, `NEEDS_REVIEW` hoặc `BLOCKED`, kèm `next_action`; không được kết thúc bằng `COMPLETED` fixture hoặc receipt content-only rồi để Title/Description chưa được đối soát.
