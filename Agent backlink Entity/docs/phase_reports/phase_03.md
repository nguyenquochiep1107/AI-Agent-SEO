# Phase 3 — Content and QA engine

## 1. Gate summary

- **Roadmap:** v4.0 API-only & Skill-driven
- **Roadmap SHA-256:** `A92525AB987F18B55F9B0882EAD93B68647A25C2CD08AA2A178F7221752B5811`
- **Owner approval:** 2026-12-10
- **Gate result:** `PASS_WITH_LIMITATIONS`
- **Boundary:** local/dry-run content rendering and QA only
- **Next action:** stop and wait for explicit Phase 4 approval

The limitation is intentional: Phase 3 does not verify live accounts, API
scopes, current platform policy through authenticated access, remote drafts,
media uploads or publishing. No phase approval is treated as publish approval.

## 2. Objective and scope

Implemented the v4 Phase 3 content and QA slice for all six approved platforms:
Pinterest, LinkedIn, Threads, X, Tumblr and BAND.

In scope:

- evidence-backed brand snapshot and claim blocking;
- one common content contract with distinct structured payloads per platform;
- six local templates and platform Skill bundles;
- local asset authorization, file, MIME, size, hash and alt-text checks;
- deterministic content, link/entity, duplicate, disclosure, forbidden-action
  and policy-verdict QA;
- Vietnamese fixture content and Markdown human-review preview;
- Skill registry, static checks and Phase 3 evals.

Out of scope:

- credentials, OAuth, live capability verification and remote policy probing;
- API POST/PUT, remote draft/container/schedule, upload or publish;
- browser automation, scraping, auto-reply, auto-like, upvote or CAPTCHA bypass;
- LLM generation or an assumption that policy limits are current without
  evidence;
- enabling BAND: it remains conditional until approved group/permission and
  visibility evidence exists.

## 3. Completed roadmap tasks

| Task | Evidence | Result |
|---|---|---|
| P3.01 | `core/brand_knowledge.py` | Versioned snapshot; unsupported claims block. |
| P3.02 | `core/content_engine.py` | Stable package with instance/revision/input/content hashes and Skill trace. |
| P3.03 | `templates/*/template.yaml`, S06–S11 | Six distinct platform templates; BAND is conditional. |
| P3.04 | `core/content_engine.py`, `tests/test_phase3_content.py` | Platform-specific payloads and target-link counting, including structured fields. |
| P3.05 | `core/content_qa.py`, S13/S14/S15/S16 | Deterministic hard-fail/review/pass gates for links, claims, media, duplicates and policy verdict. |
| P3.06 | `core/content_qa.py` | Utility-without-link, disclosure, forbidden-action and policy review checks. |
| P3.07 | `core/media_production.py`, S12 | Local authorization, MIME/magic, size, SHA-256 and alt-text validation. |
| P3.08 | `core/content_engine.py`, Phase 3 tests | Vietnamese fixture and local Markdown preview; content revision remains explicit. |
| P3.09 | `.agents/skills/*`, `Skills/skill_registry.yaml`, `tests/skill_evals/` | S06–S16 coverage, registry update and eval coverage. |

## 4. Files changed

Core implementation:

- `core/brand_knowledge.py`
- `core/media_production.py`
- `core/content_engine.py`
- `core/content_qa.py`

Templates:

- `templates/pinterest/template.yaml`
- `templates/linkedin/template.yaml`
- `templates/threads/template.yaml`
- `templates/x/template.yaml`
- `templates/tumblr/template.yaml`
- `templates/band/template.yaml`

Canonical Skills added for this phase:

- S06 `pinterest-content`
- S07 `linkedin-content`
- S08 `threads-content`
- S09 `x-content`
- S10 `tumblr-content`
- S11 `band-content` — `BLOCKED` pending evidence
- S12 `media-production`
- S13 `content-qa`
- S15 `backlink-entity-qa`

S14 `duplicate-detection` and S16 `platform-policy` were already present and
are used by the Phase 3 flow. Total canonical bundles after the phase: 17.

Governance/evals:

- `Skills/skill_registry.yaml`
- `tests/test_phase3_content.py`
- `tests/skill_evals/test_registry.py`
- `docs/architecture/skill_gap_analysis.md`
- `AGENTS.md`, `PROJECT_STATUS.md`, `DECISION_LOG.md`, `CHANGELOG.md`

## 5. Tests and audits actually run

Executed with the existing external Python 3.15.2 environment because the
project-local environment and optional dependencies remain a later setup gate:

```text
& 'D:\Codex\Project\AI SEO Agent\Agent viết bài SEO\.venv\Scripts\python.exe' -m unittest discover -s tests -p 'test*.py' -v
Ran 31 tests in 0.193s
OK
```

Also executed successfully:

- `python -m compileall -q core platforms scripts tests`;
- registry validation: 23 IDs, no dependency cycle,
  `SPEC_READY=20`, `PLANNED=2`, `BLOCKED=1`;
- canonical Skill inventory: 17 `SKILL.md` files;
- template inventory: exactly six allowlisted platform templates;
- roadmap hash audit: unchanged from v4 master hash above;
- reference integrity hash audit: unchanged from the recorded baseline.

Reference hashes verified:

```text
monthly_campaign.py              F03D433A59C9C1ACAB8E4C0EDAEC568F886903843A3A3189A58A591C0159CF28
batch_writer.py                  B7EE81F7D59133165EF36CA2EC2A3F0206C63A1695FBE3A7277D1B201BF2ECAC
wordpress_campaign_publisher.py 5290AB27487730C6E702688706387F6FDAE08A958EEEBBC63584D1E63F73D87E
```

Not run by design:

- no live API GET with credentials;
- no OAuth/token flow;
- no API write, remote draft, container, schedule, upload or publish;
- no live policy/capability test;
- no `pytest` command because it is not installed in the available environment.

## 6. Acceptance checklist

- [x] Six platform renderers/templates exist and use distinct structured shapes.
- [x] Brand claims without evidence are blocked.
- [x] Pinterest title/alt/media requirements are checked.
- [x] Tumblr block structure is checked.
- [x] BAND requires explicit approved rules and remains conditional.
- [x] Target-link cases cover 0, 1 and 2 occurrences; more than one is a hard
      failure, and zero links remains valid.
- [x] Exact duplicate blocks; near duplicate is review; distinct content passes.
- [x] Missing/unauthorized/mismatched media blocks.
- [x] Unknown/non-PASS policy becomes `NEEDS_REVIEW`.
- [x] Vietnamese local preview exists and never invokes a publisher.
- [x] S06–S16 registry/bundle coverage is present; S11 is honestly blocked.
- [x] No publisher/API call was made by the Phase 3 implementation or tests.
- [x] Actual test results are recorded without claiming skipped live checks as
      passed.

## 7. Limitations and follow-up

1. Media validation currently covers local file provenance/authorization, MIME
   magic, size, hash and alt text; platform-specific image dimensions and
   current remote media limits remain evidence-gated.
2. Policy input is an explicit snapshot/verdict contract. Missing or stale
   evidence is review, but this phase does not fetch or certify current policy.
3. Content quality is deterministic fixture/contract QA; no LLM provider or
   production generation path is enabled.
4. Project-scoped Codex Skill discovery remains `NEEDS_REVIEW` until verified
   by the actual client environment.
5. S11 BAND remains `BLOCKED`; private/community visibility must not be counted
   as a public backlink.
6. Phase 4 is required for authorized read-only account, placement, permission,
   cost and capability evidence for all six platforms.

## 8. Side-effect audit

- Reference files modified: **0**.
- Reference side-effecting scripts executed: **0**.
- Live API reads with credentials: **0**.
- Remote writes/publishes/schedules/media uploads: **0**.
- Credentials/tokens created, stored or printed: **0**.
- Operational database/workbook/output data copied or reset: **0**.

## 9. Exit decision

Phase 3 is complete for the approved local/offline scope with
`PASS_WITH_LIMITATIONS`. The project is stopped at the **Phase 4 — Platform
adapters read-only** approval gate. No Phase 4 work should begin until the
owner explicitly approves it.
