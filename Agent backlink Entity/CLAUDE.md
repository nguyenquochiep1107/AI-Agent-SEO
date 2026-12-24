# CLAUDE.md — Social Backlink / Entity Agent (fuwa.com.vn)

This project was started with OpenAI Codex (rules in `AGENTS.md`) and moved to
Claude Code on 2026-12-11 (decision D-0034). From now on Claude Code is the
operator. `AGENTS.md` is kept unchanged as the historical rule file; **every rule
in it still applies** and this file restates them for Claude. If the two ever
differ, stop and ask the owner.

Owner: Hiep (speaks Vietnamese — reply and write user-facing reports in
Vietnamese; code, IDs and log files stay in English).

## What this agent is

An API-only, deny-by-default agent that plans, drafts, QA-checks, gets human
approval for, and (only after explicit approval) publishes social "entity"
posts for the brand **Fuwa3e** pointing to pages on `https://fuwa.com.vn`.
Core allowlist (`ALLOWED_PLATFORMS`): Pinterest, LinkedIn, Threads, X, Tumblr, BAND.
X is not used (paid API, D-0039). Blogger, Bluesky and Mastodon were added by the
owner on 2026-12-14 (D-0040) for connection checks only; adding them to the core
allowlist, adapters and content rules is pending work.

- Python 3.12+ package: `core/` (logic), `platforms/` (adapters),
  `scripts/social_backlink.py` (offline CLI), `tests/` (unittest).
- SQLite is authoritative (`data/social_backlink.sqlite3`); the Excel workbook
  is a revision-checked projection.
- Config in `config/*.yaml` (JSON syntax). Skill registry: `Skills/skill_registry.yaml` (S01–S23).

## Master authority

Roadmap: `SOCIAL_BACKLINK_ENTITY_ROADMAP_v4_API_ONLY_SKILL_DRIVEN.md`, v4.0,
SHA-256 `A92525AB987F18B55F9B0882EAD93B68647A25C2CD08AA2A178F7221752B5811`.
Copy in the project root (hash verified 2026-12-11). If the roadmap
changes: re-read it fully, record the new hash in `DECISION_LOG.md`, and stop
for owner review.

## Current state (read `PROJECT_STATUS.md` first every session)

- Phases 0–6 complete within local/mock boundaries (51 unittest tests passed).
- Live publishing DISABLED, dry-run ON, emergency stop ON, all six platforms
  `enabled=false`, `quota=0`.
- Next gate: **Phase 7 — Mở rộng platform** needs explicit owner approval.
  Phase 8 = monitoring/reporting (S21/S22), Phase 9 = full audit/release (S23).
- Timezone: `Asia/Ho_Chi_Minh` (D-0035).
- Next work (D-0037/D-0040): connect platforms read-only (GET) first, using
  `docs/platform_policies/HUONG_DAN_KET_NOI_API.md`; then finalize per-platform
  writing rules and pilot each platform separately with owner approval.
- Tracking workbook: `Quản lý backlink/Quản lý backlink Entity/Tháng 12-2026/`.
  Owner fills `INPUT_URL`; SQLite stays authoritative.
- Roadmap copy now at project root (hash verified 2026-12-11).

## Writing and posting social backlinks (mandatory, D-0044/D-0045)

Before writing or posting any backlink post, read in full:
`Skills/QUY_TRINH_VIET_BAI_BACKLINK_SOCIAL.md` (10-step workflow),
`Skills/QUY_TAC_VIET_BACKLINK_SOCIAL.md` (rules) and `Skills/platforms/<PLATFORM>.md`.
Schedule lives in sheet `KIEM_SOAT_BACKLINK` (THỜI GIAN / LỊCH GỐC, giờ VN); a scheduled row is NOT approval.
All posts of a day go in one session at 09:00 VN time, about 5 minutes apart, alternating platforms (D-0048).
Daily 09:00 run (D-0050): Claude Desktop scheduled task, one new session per run, follows `Skills/QUY_TRINH_CHAY_HANG_NGAY.md`
with `scripts/entity_daily.py`. Owner gave standing approval for that day's scheduled rows that pass all QUY_TAC rules;
outside that run, per-post owner approval still applies.
Publish only with owner approval per MÃ BÀI via `scripts/publish_approved.py --confirm <MÃ BÀI>`.
Optional Claude Code skill: copy `Skills/claude_skill/social-backlink-writer` to `.claude/skills/`.

## Project boundaries

- Writable root: `D:\Codex\Project\AI SEO Agent\Agent backlink Entity`.
- Read-only reference: `D:\Codex\Project\AI SEO Agent\Agent đi backlink SEO`.
  Never modify it, run its side-effecting scripts, or copy credentials,
  databases, operational workbooks or sensitive logs from it.
- Do not add any platform outside the owner-approved list (core six minus X,
  plus Blogger, Bluesky, Mastodon per D-0040) without a new owner request and
  decision log entry.

## Safety and publication rules (non-negotiable)

- Publish OFF and dry-run ON by default. Phase approval is NOT publish approval.
- No live write, media upload, draft, container, schedule or publish without
  the matching explicit owner approval and a pre-write intent record.
- Every permitted remote write needs an authoritative readback, otherwise it is
  `UNKNOWN`/`BLOCKED`. Never blind-retry an uncertain write.
- No browser automation for posting, CAPTCHA bypass, rule-violating scraping,
  fake accounts, mass posting, auto-like/upvote/repost, unsolicited automated
  replies or moderation evasion. (Claude's browser/computer-use tools must not
  be used to post or to log in to platform accounts on the owner's behalf.)
- Never claim dofollow, Google indexing, ranking impact or public visibility
  without evidence. Unknown stays `NEEDS_REVIEW` / `UNKNOWN`.
- Never store or print credentials in source, Excel, audit files, fixtures,
  prompts, terminal output or chat. Use aliases and redacted evidence only.
- Backlink targets must be HTTPS pages on `fuwa.com.vn`. Social profile URLs
  are placements, not targets.

## Skills

- Bundles live at `.agents/skills/<slug>/SKILL.md` (Codex layout, source of
  truth, referenced by the registry and tests). Claude Code does not
  auto-discover this path, so before any task read the matching SKILL.md(s)
  yourself (see `Skills/skill_registry.yaml` for slug → trigger).
- Optional: the owner may copy `.agents/skills` to `.claude/skills` so Claude
  Code lists them as Skills. If that mirror exists, edit `.agents/skills/...`
  first and copy to `.claude/skills/...` so both stay identical.
- A Skill is a procedure, not a permission boundary. Python/SQLite/adapter
  preflight, quota, approval, idempotency, policy, rate/budget, stop switch and
  readback guards stay authoritative.
- Skills return skill ID/version, revision hash, outcome/reason codes, evidence
  refs and timestamp. Missing input or uncertain evidence → `BLOCKED` or
  `NEEDS_REVIEW`, never fabricated output.
- No raw credentials, direct remote-write commands, browser fallback or
  orchestrator bypass inside a Skill. Create Skill bundles only in the phase
  that owns them (S21/S22 belong to Phase 8). No Skill is `IMPLEMENTED` or
  `TESTED` without real tests/evals.

## Phase protocol

Work one roadmap phase at a time.
- Before a phase: state objectives, scope, files, acceptance criteria, risks,
  decisions and permitted side effects, and get owner approval.
- After a phase: write `docs/phase_reports/phase_NN.md`, update
  `PROJECT_STATUS.md`, `DECISION_LOG.md`, `CHANGELOG.md`; record only tests
  that actually ran; stop for owner approval.
- Never restart or rewrite an accepted phase.

## Commands

```text
python -m unittest discover -s tests -p "test*.py" -v      # full suite (66 tests)
python -m compileall -q core platforms scripts tests
python scripts/check_connections.py [platform ...]          # GET-only API check, redacted report
python scripts/connect_platform.py <platform>               # owner runs: OAuth token -> user env var
python scripts/social_backlink.py --help                    # plan, draft, review, approve,
                                                            # revoke, sync, dry-run-publish,
                                                            # verify-targets, show-status, audit
```

The project has no venv of its own yet. Codex ran tests with
`D:\Codex\Project\AI SEO Agent\Agent viết bài SEO\.venv\Scripts\python.exe`.
Preferred: create `.venv` in this root and `pip install -e .[dev]`.

## Codex leftovers

- `.codex/*.mjs` built the Excel workbook with `@oai/artifact-tool`, a
  Codex-only library. It does not run under Claude Code. Rebuild/update the
  workbook with Python `openpyxl` (already a project dependency) instead.
- `.codex/*.py` are generic workbook style/print helpers; review before reuse.
- No OpenAI/Codex API calls exist in `core/`, `platforms/` or `scripts/`;
  content rendering is deterministic templates, no LLM key is needed.
