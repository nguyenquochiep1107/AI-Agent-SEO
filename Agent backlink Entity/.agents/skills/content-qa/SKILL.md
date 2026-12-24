---
name: content-qa
description: Run deterministic evidence, link, media, duplicate, policy and utility QA on an exact content revision before human review.
---
# Objective and non-goals

Return PASS, FAIL or NEEDS_REVIEW for a local package. This Skill cannot
override a hard fail or grant publish permission.

# Triggers and exclusions

Trigger after platform rendering and before S17 review. Exclude content with
unknown evidence, duplicate exact payload, forbidden automation or more than
one target link.

# Required inputs and prerequisite checks

Require content package/revision hash, brand evidence, target/link mode, media
results, duplicate result and dated policy verdict.

# Step-by-step procedure

1. Validate platform and complete payload link count.
2. Check standalone utility, claims/disclosure and forbidden actions.
3. Validate platform-specific fields and media.
4. Apply duplicate and policy verdicts.
5. Emit revision-bound report and stop if FAIL/NEEDS_REVIEW.

# Mandatory rules and prohibited actions

Hard failures cannot be overridden by a score or LLM. Zero links is valid;
links are optional. Never call a publisher.

# Core validators / permitted tools / side effects

Use `ContentQA`, `MediaValidator`, `DuplicateChecker` and policy snapshot.
Side effect class `NONE`.

# Output schema and status codes

Return `skill_id=S13`, version, instance/revision, content/input hash,
hard failures, review items, passed checks, guard refs and timestamp.

# Failure handling and stop conditions

FAIL blocks review; NEEDS_REVIEW requires human decision; only PASS can enter
S17. Unknown evidence never becomes PASS.

# Acceptance criteria and evidence

Golden/negative/blocked fixtures cover 0/1/2 links, claim evidence, media,
duplicates, policy and useful-without-link content.

# Examples (positive, negative, blocked)

Positive useful post with zero link; negative two target links; blocked stale
policy or unsupported claim.

# Tests / evals / source references

Use `core/content_qa.py`, `config/qa_rules.yaml`, S13 fixtures and S14–S16.
