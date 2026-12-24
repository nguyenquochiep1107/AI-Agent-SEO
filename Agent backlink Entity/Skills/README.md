# Skill registry and bundles

This directory is the project-level index for the v4.0 Skill-driven roadmap.
`skill_registry.yaml` is the single registry draft created during the v4 gap
analysis. It describes all 23 required capabilities; it does not claim that a
Skill is implemented or that Codex/runtime discovery has been verified.

Canonical runtime/development bundles are planned at:

```text
.agents/skills/<skill-slug>/SKILL.md
```

No `SKILL.md` bundle is created by the roadmap migration itself. Bundles are
created only in the phase that owns their scope, with front matter, typed
input/output contract, dependency checks, side-effect declaration, tests and
evidence. The registry status must remain `PLANNED`, `SPEC_READY` or `BLOCKED`
until that evidence exists.

The reference project's WordPress Skill/workflow documents are source material
for principles only. They are not copied here and do not become runtime Skills
for this six-platform social agent.

## Social backlink writer (D-0044, D-0045)

Owner-approved operating documents that the agent must follow when writing and posting:

- `QUY_TRINH_VIET_BAI_BACKLINK_SOCIAL.md` — 10-step workflow (sheet → source → angle → anchor → write → QA → approval → publish → log → index check).
- `QUY_TAC_VIET_BACKLINK_SOCIAL.md` — shared writing rules.
- `platforms/TUMBLR.md`, `THREADS.md`, `LINKEDIN.md`, `PINTEREST.md`, `BAND.md` — per-platform rules, mirrored in `.agents/skills/<slug>/SKILL.md`.
- `QUY_TRINH_CHAY_HANG_NGAY.md` — lượt chạy tự động 09:00 hằng ngày (D-0050), dùng `scripts/entity_daily.py`; skill `/entity-daily` ở `claude_skill/entity-daily/`.
- `claude_skill/social-backlink-writer/SKILL.md` — Claude Code skill; copy to `.claude/skills/` to enable `/social-backlink-writer`.
