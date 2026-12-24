# V4 Skill contract and loader boundary

## Registry

`Skills/skill_registry.yaml` is a JSON-compatible YAML document loaded without
executing YAML tags. It must contain exactly S01–S23, unique slugs, valid phase
numbers, allowlisted platform scopes, valid side-effect classes and an acyclic
dependency graph.

`core/skill_registry.py` performs static validation. It does not discover or
install system-wide Skills and does not grant remote permissions.

## Bundle contract

Every deployed `.agents/skills/<slug>/SKILL.md` must begin with front matter
containing `name` and `description`, then document objective/non-goals,
triggers/exclusions, inputs/prerequisites, procedure, mandatory rules, core
validators, output/status codes, failure/stop conditions, acceptance evidence,
examples and tests/references.

## Runtime output

The logical result envelope is:

```json
{
  "skill_id": "S03",
  "skill_version": "0.1.0",
  "instance_id": null,
  "input_hash": "sha256",
  "outcome": "PASS|BLOCKED|NEEDS_REVIEW",
  "reason_codes": [],
  "evidence_refs": [],
  "timestamp": "UTC"
}
```

The core validates the output before a state transition. A Skill cannot invoke
a remote write directly; it can only return a request to a guarded
orchestrator. Side effects are declared in the registry and must be no broader
than the core operation.

## Version and invalidation

Pin Skill version, input/revision hash, policy snapshot and output schema to the
result. A policy/config/Skill change that affects content or safety invalidates
the QA/approval revision. Missing input, unknown capability or dependency error
stops the flow.

## Discovery limitation

Project-scoped Codex Skill discovery has not been verified in the actual client
environment. The registry and bundle path are therefore project artifacts only;
they are not claimed to be automatically discovered by Codex or Python runtime.
