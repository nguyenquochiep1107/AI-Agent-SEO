# Phase 0 — Reference inventory

## Scope and baseline

Discovery date: `2026-12-10`  
New root: `D:\Codex\Project\AI SEO Agent\Agent backlink Entity`  
Reference root: `D:\Codex\Project\AI SEO Agent\Agent đi backlink SEO`

The new root was empty at the start of Phase 0: zero files, zero directories and
no `.git` directory. Only discovery documentation was added in this phase.

The reference root contains Python source, Skills, tests, monthly workbooks,
campaign outputs and a `.secrets` directory. The `.secrets` directory and
operational outputs were not read or copied.

## Reference documentation read

- `Skills/FUWA3E_AGENT2_WP_BACKLINK_WRITER_SKILL.md` — Agent 2 editorial,
  content, image, category, link, quota, QA and publisher rules.
- `Skills/QUY_TRINH_VIET_BAI_BACKLINK_AGENT2_WP.md` — end-to-end WP workflow,
  phase-like states, workbook handoff, schedule/publish/readback rules.
- `README_WORDPRESS_OAUTH.md` — DPAPI storage, read verification and credential
  boundaries.

## Source modules inspected

| Module | Lines | Discovery observation |
|---|---:|---|
| `monthly_campaign.py` | 327 | Deterministic quota/date allocation, target status gate, instance IDs; WP-specific constants and category map. |
| `batch_writer.py` | 461 | Local package builder; hardcoded WP internal link/category/media assumptions and template-driven content. |
| `wordpress_campaign_publisher.py` | 429 | Genericized WP campaign package, explicit confirmation, POST/GET readback, schedule/publish paths. |
| `run_campaign_instance.py` | 137 | One-instance runner, local media gate, publisher call and workbook sync. |
| `schedule_missing_campaign.py` | 236 | Sequential scheduled campaign runner, failure stop and readback audit. |
| `daily_qa_guard.py` | 345 | Authenticated GET content audit and fail-closed move-to-Draft behavior. |
| `sync_backlink_workbook.py` | 323 | Workbook writeback, allocation sheet recreation, row grouping and status mapping. |
| `wordpress_publisher.py` | 1,185 | Legacy WP API client with WP endpoint, media/category/Featured Image validation and a POST-001 allowlist. |
| `wordpress_oauth.py` | 768 | WP-specific OAuth2, DPAPI-protected token/config handling and read-only verification. |

## Tests inventoried

- `test_monthly_campaign.py` — deterministic allocation and target status rules.
- `test_run_campaign_instance.py` — instance confirmation guard.
- `test_sync_backlink_workbook.py` — workbook row grouping.
- `test_wordpress_campaign_publisher.py` — draft/schedule/readback and no-blind-retry behavior.
- `test_wordpress_oauth.py` — OAuth/config/secret handling.
- `test_wordpress_publisher.py` — legacy publisher behavior.

No tests were executed in Phase 0 because no implementation was authorized and
the roadmap explicitly limits this phase to discovery. No reference script with
side effects was executed.

## Reference hashes

SHA-256 was recorded for the key documents, source and test files before project
documentation was written. The full evidence list is preserved in the Phase 0
report; examples:

- `monthly_campaign.py`: `F03D433A59C9C1ACAB8E4C0EDAEC568F886903843A3A3189A58A591C0159CF28`
- `batch_writer.py`: `B7EE81F7D59133165EF36CA2EC2A3F0206C63A1695FBE3A7277D1B201BF2ECAC`
- `wordpress_campaign_publisher.py`: `5290AB27487730C6E702688706387F6FDAE08A958EEEBBC63584D1E63F73D87E`
- `FUWA3E_AGENT2_WP_BACKLINK_WRITER_SKILL.md`: `639C715B29C91B7E9F6483C89BCF4CCA80D62EA590FA42FD8449ECA4C6E30984`
- `QUY_TRINH_VIET_BAI_BACKLINK_AGENT2_WP.md`: `8A8958BE5CC4F6028F15FE0F4CE0B3D032511EB203C848B1B5124B42DF302994`

## Environment evidence

- Git executable is available.
- The shell `python`/`py` entries resolve to WindowsApps aliases and were not
  treated as a verified runtime.
- A reference venv exists at `D:\Codex\Project\AI SEO Agent\Agent viết bài SEO\.venv`.
- That venv reports Python `3.15.2`; `openpyxl` and `PIL` are available, while
  `pydantic`, `httpx`, `yaml` and `pytest` were not available during discovery.
- No dependency manifest was present at the reference root.

