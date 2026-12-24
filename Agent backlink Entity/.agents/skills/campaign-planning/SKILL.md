---
name: campaign-planning
description: Create deterministic local campaign instances and quota reservations without filling quota or publishing.
---
# Objective and non-goals

Turn an approved campaign, target, account and placement set into a stable local
plan. This Skill never publishes, creates remote drafts or invents targets.

# Triggers and exclusions

Trigger for an offline `plan` request. Exclude unapproved placements, missing
targets, platform expansion, quota padding and any remote write.

# Required inputs and prerequisite checks

Require campaign dates/timezone/objective, allowlisted platform choices,
approved target IDs, placement IDs, budget and quota cap.

# Step-by-step procedure

1. Validate all platform keys and dates.
2. Sort choices by stable identity, derive the instance ID and due time.
3. Enforce the cap without compensating with extra content.
4. Reserve local quota atomically when requested by the core.
5. Return a deterministic plan and trace the Skill version.

# Mandatory rules and prohibited actions

Rerunning the same input must not create new instance IDs. Pending/unknown
reservations count against caps. Quota is a ceiling, not a target.

# Core validators / permitted tools / side effects

Use `CampaignPlanner`, `QuotaManager`, SQLite transactions and idempotency
helpers. Side effect class: `LOCAL`.

# Output schema and status codes

Output `skill_id`, `skill_version`, `campaign_id`, `instances`,
`quota_reservations`, `plan_hash`, `reason_codes` and `timestamp`.
Outcomes: `PASS`, `BLOCKED`, `NEEDS_REVIEW`.

# Failure handling and stop conditions

Stop on an unallowlisted platform, invalid date, missing placement/target or
quota overflow. Do not create a partial live action.

# Acceptance criteria and evidence

Two identical runs produce identical instances. Two workers cannot reserve the
same instance twice. A zero cap produces no reservation.

# Examples (positive, negative, blocked)

- Positive: one approved Pinterest choice creates one local instance.
- Negative: Reddit choice is rejected.
- Blocked: quota cap 0 prevents reservation.

# Tests / evals / source references

Use `core/campaign_planner.py`, `core/quota_manager.py`,
`core/idempotency.py` and S03 eval fixtures. No publisher is callable here.
