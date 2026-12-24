---
name: duplicate-detection
description: Detect exact and near-duplicate social payloads using deterministic local comparison across platform history.
---
# Objective and non-goals

Classify a candidate payload as distinct, exact duplicate or near-review. This
Skill does not rewrite content to bypass moderation or treat a shared brand/URL
alone as a duplicate.

# Triggers and exclusions

Trigger before content QA and before a revision is approved. Exclude external
scraping, heuristic auto-publishing and unbounded semantic similarity.

# Required inputs and prerequisite checks

Require complete text/structured payload and local campaign/platform history.
Normalize hashes using the same revision contract as the core.

# Step-by-step procedure

1. Hash the canonical structured payload for exact comparison.
2. Tokenize substantive text while excluding URL fields.
3. Compare lexical similarity against a configured threshold.
4. Return exact block, near duplicate review or distinct.
5. Preserve matched instance ID and similarity for audit.

# Mandatory rules and prohibited actions

Exact duplicates are blocked. Near duplicates require review. Brand names and
URLs shared by normal social posts are not sufficient by themselves.

# Core validators / permitted tools / side effects

Use `DuplicateChecker` and local history only. Side effect class: `NONE`.

# Output schema and status codes

Output `skill_id`, `skill_version`, `payload_hash`, `status`, `matched_id`,
`similarity`, `reason_codes` and `timestamp`. Statuses: `DISTINCT`, `EXACT`,
`NEAR_REVIEW`.

# Failure handling and stop conditions

Stop on malformed payload or missing history contract. Never downgrade an exact
match to near review.

# Acceptance criteria and evidence

Exact canonical payloads block; high lexical similarity reviews; URL/brand-only
overlap remains distinct; cross-platform history is considered.

# Examples (positive, negative, blocked)

- Positive: a genuinely different platform angle is distinct.
- Negative: same structured payload is `EXACT`.
- Blocked: malformed payload cannot be compared.

# Tests / evals / source references

Use `core/duplicate_checker.py`, `core/models.py` and S14 fixtures.
