# AGENTS.md — Social Backlink / Entity Agent

## Master authority

The official master roadmap for this project is:

`C:\Users\hiep8\Downloads\SOCIAL_BACKLINK_ENTITY_ROADMAP_v4_API_ONLY_SKILL_DRIVEN.md`

Roadmap version: `v4.0 — API-only & Skill-driven`  
Read date: `2026-12-10`  
SHA-256 at discovery: `A92525AB987F18B55F9B0882EAD93B68647A25C2CD08AA2A178F7221752B5811`

The v3 roadmap and Phase 0/1 reports remain historical evidence. They are not
re-run or silently rewritten when v4 is adopted.

If the roadmap changes, re-read the whole file, record the new hash in
`DECISION_LOG.md`, and stop for owner review before applying the change.

## Project boundaries

- Writable project root: `D:\Codex\Project\AI SEO Agent\Agent backlink Entity`.
- Reference root is read-only: `D:\Codex\Project\AI SEO Agent\Agent đi backlink SEO`.
- The reference project is used for principles, contracts and evidence only. Do not
  modify it, run side-effecting scripts in it, copy credentials, databases,
  operational workbooks or sensitive logs.
- The only allowed platforms are Pinterest, LinkedIn, Threads, X, Tumblr and BAND.
  Do not add another platform without a new owner request and roadmap decision.

## Safety and publication rules

- Publish is OFF by default; dry-run is ON by default.
- Phase approval is not publish approval.
- No live write, media upload, draft, container, schedule or publish without the
  matching explicit approval and a pre-write intent record.
- Every permitted remote write requires an authoritative readback or is classified
  as unknown/blocked. Never blind-retry an uncertain write.
- No browser automation, CAPTCHA bypass, scraping that violates platform rules,
  fake accounts, mass posting, auto-like/upvote/repost, unsolicited automated
  replies or moderation evasion.
- Do not claim dofollow, Google indexing, ranking impact or public visibility unless
  the required evidence exists. Unknown remains `NEEDS_REVIEW` or `UNKNOWN`.
- Never store credentials in source, Excel, audit files, fixtures, prompts or
  terminal output. Use aliases and redacted evidence only.

## Skill rules (v4)

- `Skills/skill_registry.yaml` is the single registry for S01–S23. Registry
  status is evidence-based; no Skill is `IMPLEMENTED` or `TESTED` without a
  real canonical `SKILL.md` and recorded tests/evals.
- A Skill is a procedure and contract, not a permission boundary. Python,
  SQLite, adapter preflight, quota, approval, idempotency, policy, rate/budget,
  stop switch and readback guards remain authoritative.
- Runtime/development Skills must be version-pinned and return skill ID/version,
  instance/revision hash, outcome/reason codes, evidence references and
  timestamp. Missing input or uncertain evidence means `BLOCKED` or
  `NEEDS_REVIEW`, never fabricated output.
- A Skill must not contain raw credentials, direct remote-write commands,
  browser fallback, or instructions that bypass the controlled orchestrator.
- Create Skill bundles only in the phase that owns them. Do not create 23 empty
  `SKILL.md` files. Codex Skill discovery remains `NEEDS_REVIEW` until verified
  in the project environment.

## Phase protocol

Work one roadmap phase at a time. Before a phase: state objectives, scope,
files, acceptance criteria, risks, decisions and permitted side effects. After a
phase: write the phase report, update `PROJECT_STATUS.md`, `DECISION_LOG.md` and
`CHANGELOG.md`, record real tests only, and stop for owner approval.

Phase 1 — Architecture and data model was approved and completed under v3 on
2026-12-10. The v4 migration gap analysis and migration plan were approved on
2026-12-10. Phase 2 and Phase 3 are complete within their local boundaries.
Phase 4, Phase 5 and Phase 6 are approved and complete within local/mock
boundaries. No accepted phase was restarted. All six entities have local
content/template, read-only adapter, draft/approval and controlled-pilot guard
coverage; the live pilot remains blocked until separately supplied authorized
evidence and explicit real-pilot approval. The project is stopped pending
Phase 7 approval.

