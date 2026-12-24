# Phase 1–5 Retest — Owner inputs 2026-12-10

## 1. Scope

Retest the existing Phase 1–5 implementation after the owner supplied six
account/placement URLs, a Tumblr pilot preference, Vietnamese language and
Vietnam timezone intent. This is an additive audit/regression run; no accepted
phase was reset and no live phase was reopened.

## 2. Owner inputs recorded

- Pinterest: `https://www.pinterest.com/fuwa3e_ecoenzyme/`
- LinkedIn: `https://www.linkedin.com/in/fuwa-biotech-4ba533402`
- Threads: `https://www.threads.com/@fuwa3e_ecoenzyme`
- X: `https://x.com/fuwa3e_enzyme`
- Tumblr: `https://www.tumblr.com/fuwa3e-ecoenzyme`
- BAND: `https://www.band.us/band/102233463/post`
- Pilot preference: Tumblr
- Language: Vietnamese
- Timezone intent: Vietnam; project canonical timezone remains `Asia/Bangkok`
  until an explicit config decision changes it.
- Objective: rule-compliant posting; a more specific content topic/angle is
  still needed for a real draft.

The Tumblr account and placement owner URL were updated to the supplied URL.
All six remain disabled with `permission_status=NEEDS_REVIEW`,
`approval=NEEDS_REVIEW` and `visibility=UNKNOWN`.

## 3. Phase results

| Phase | Result | Evidence / remaining input |
|---|---|---|
| Phase 1 | `PASS` local | Six-platform allowlist, config/schema and deny defaults pass. No live identity or permission is proven. |
| Phase 2 | `PASS` local | Planner, quota, target, angle, duplicate, state, idempotency and audit regression pass. Real campaign dates/quota are not configured. |
| Phase 3 | `PASS_WITH_LIMITATIONS` | Six renderers/templates and QA pass with fixtures. Real brand facts, claims, media and topic are not supplied. |
| Phase 4 | `PASS_WITH_LIMITATIONS` local / `BLOCKED` live | Read-only mock contracts pass. No token reference, scopes, account identity evidence, readback evidence, cost or current policy snapshot. |
| Phase 5 | `PASS_WITH_LIMITATIONS` local | Draft/approval/workbook guards pass with fixtures. No real draft/reviewer approval was supplied. |

## 4. Actual commands and results

```text
python -m unittest tests.test_adapter_contract tests.test_config tests.test_database tests.test_models tests.test_workbook_fixture tests.test_phase2_core tests.test_phase3_content tests.test_phase4_readonly tests.test_phase5_approval tests.skill_evals.test_registry -v
Ran 45 tests in 0.350s
OK
```

Also passed:

- compileall for `core`, `platforms`, `scripts` and `tests`;
- config validation;
- Skill registry validation: 23 IDs, no dependency cycle;
- all six platform contracts and deny-by-default checks;
- local target guard check.

## 5. Blocker found

The supplied pilot target `https://www.tumblr.com/fuwa3e-ecoenzyme` is a
Tumblr profile/blog placement URL, not an approved canonical target domain. The
local `TargetRegistry` correctly returns:

```text
TARGET_BLOCKED
target host 'www.tumblr.com' is outside the approved domain allowlist
```

The project does not silently add Tumblr or any social platform domain to the
target allowlist. A real backlink campaign needs an approved HTTPS destination,
normally a page on `fuwa.com.vn`; the Tumblr profile remains the placement, not
the backlink target.

## 6. Still required before real Tumblr pilot

1. Canonical target URL on an approved domain, or an explicit owner decision to
   change the target-domain policy.
2. Specific content topic/angle and any brand claims/evidence.
3. Tumblr API app/scope/readback/cost evidence and secure token reference.
4. Reviewer identity and explicit one-post live-action approval.
5. Confirmation of the project timezone if `Asia/Ho_Chi_Minh` should replace
   the current canonical `Asia/Bangkok` setting.

## 7. Side-effect audit

- Live API reads: **0**.
- Remote writes/publishes/uploads/schedules: **0**.
- Credentials accessed or stored: **0**.
- Reference project modified: **0**.
- Existing operational data reset: **0**.
