# Phase 0 — Reuse matrix

Legend: **REUSE SAFELY** means reuse the principle/contract after redesign;
**ADAPT** means preserve the idea but change the implementation; **REWRITE**
means build a new platform-agnostic implementation; **EXCLUDE** means do not
carry the WP behavior into this project.

| Reference module/area | Treatment | What is useful | What must not be carried over |
|---|---|---|---|
| `monthly_campaign.py` | ADAPT | Deterministic quota allocation, date distribution, target eligibility, stable instance IDs. | WordPress site/category constants; WP target assumptions; no universal platform capability model. |
| `batch_writer.py` | EXCLUDE most / ADAPT package concept | Local package, angle rotation, manifest and no external write boundary. | WP 2,000-word template, fixed internal link, WP categories, Featured Image assumptions, filler text and unconditional `qa_status=PASS`. |
| `wordpress_campaign_publisher.py` | REWRITE as adapter contract | Typed package, explicit confirmation, target gate, no-blind-retry, POST then GET readback, exact idempotency matching. | WP endpoints, Draft/Future/Publish statuses, category/media fields and WP-specific content parser. |
| `run_campaign_instance.py` | ADAPT | One-instance execution, local media preflight, result/readback artifact. | WP-only mode names and workbook fields; hardcoded WP path; approval fields that are not proven from the real approval source. |
| `schedule_missing_campaign.py` | ADAPT | Sequential execution, stop-on-failure, redacted audit and readback validation. | Assumption that all platforms support native schedule; current `batch-size` behavior must be redesigned and tested. |
| `daily_qa_guard.py` | ADAPT | Fail-closed GET audit, content/links/media checks, quarantine instead of blind repair. | HTML/heading/figure/category checks that only make sense for WordPress articles. |
| `sync_backlink_workbook.py` | ADAPT | Stable IDs, writeback status, grouping, backup/writeback-pending concept. | Excel as sole source of truth; WP column model; automatic approval defaults; WP permalink rules. |
| `wordpress_publisher.py` | EXCLUDE implementation | Safe error redaction, request/readback separation, explicit allowed operations. | Legacy POST-001 allowlist, WP REST routes, WP media/category/Featured Image logic. |
| `wordpress_oauth.py` | ADAPT principles only | DPAPI-protected local secret handling, OAuth separation, redacted output, read-only verification. | WP client/site IDs, WP scope assumptions and any existing token/config. |
| Agent 2 Skill/workflow | ADAPT editorial governance | User-supplied source authority, canonical target verification, independent angle, link optionality, QA gate, approval/readback, no spam. | 1,900–2,100-word WP structure, 4 H2 × 2 H3, WP category/media rules, WP schedule semantics. |
| Reference tests | REUSE SAFELY as test ideas | Determinism, confirmation mismatch, duplicate prevention, readback and workbook invariants. | Test fixtures that encode WordPress IDs, URLs or statuses as social behavior. |

## Core design conclusion

The new agent should share a platform-neutral core and use six capability-driven
adapters. A platform adapter must explicitly return `UNSUPPORTED` or
`NEEDS_REVIEW`; it must never fake a successful draft, schedule, public URL or
readback.

