---
name: universal-audit
description: Audit a phase or release using actual diffs, tests, evidence and gate criteria without fabricating results.
---
# Objective and non-goals

Produce an evidence-backed audit and gate recommendation. This Skill diagnoses
and reports; it does not silently fix code, approve a phase or publish.

# Triggers and exclusions

Trigger at each phase report, roadmap migration, release review or owner audit.
Exclude invented test results, unverified live success and destructive resets.

# Required inputs and prerequisite checks

Require phase objective/scope, file diff, acceptance criteria, actual command
results, reference integrity and side-effect count.

# Step-by-step procedure

1. Compare the requested scope with the active roadmap and status.
2. Inventory changed files and classify code/docs/config/secret risk.
3. Map each acceptance criterion to actual evidence.
4. Check reference hashes and live-write count.
5. Record findings, blockers, corrective tasks and gate status.

# Mandatory rules and prohibited actions

Never mark skipped tests passed. Never call a phase approval a publish approval.
Never downgrade unknown, blocked or mismatched results to success.

# Core validators / permitted tools / side effects

Use local file inventory, hashes, test output and phase reports. Side effect
class: `NONE`.

# Output schema and status codes

Output `skill_id`, `skill_version`, `audit_id`, `phase`, `gate_status`,
`criteria_evidence`, `commands`, `actual_results`, `blockers`, `reference_hashes`,
`live_write_count` and `timestamp`. Statuses: `PASS`, `PASS_WITH_LIMITATIONS`,
`FAIL`, `BLOCKED`.

# Failure handling and stop conditions

Stop and report when evidence is missing, the reference changed unexpectedly,
or a critical safety/approval gap is found.

# Acceptance criteria and evidence

Positive: every criterion maps to a real command/result. Negative: a fabricated
test count is rejected. Blocked: unresolved critical guard prevents phase exit.

# Examples (positive, negative, blocked)

- Positive: registry audit maps 23 IDs and reports actual static checks.
- Negative: “tests pass” without command output is rejected.
- Blocked: reference hash differs from baseline.

# Tests / evals / source references

Use the phase gate template in the v4 roadmap, `AGENTS.md`, `PROJECT_STATUS.md`,
`DECISION_LOG.md` and existing phase reports. Preserve historical reports.
