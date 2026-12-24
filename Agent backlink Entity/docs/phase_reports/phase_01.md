# Phase 01 Report — Architecture and data model

Date: `2026-12-10`  
Owner approval received: `2026-12-10`  
Requested scope: architecture/registry coverage for all six allowlisted
platforms — Pinterest, LinkedIn, Threads, X, Tumblr and BAND.  
Gate: **PASS_WITH_LIMITATIONS — foundation complete; live API remains blocked**

## 1. Before-phase contract

### Objective

Create a strict contract and schema so the platform-neutral core and six
platform adapters can be developed independently, with deny-by-default safety.

### In scope

- ADRs and data model for all roadmap entities.
- SQLite migration and integrity constraints.
- Deny-by-default config and six-platform account/placement registry.
- Typed adapter contract and capability manifest.
- State machine, workbook mapping and threat model.
- Offline validation tests and workbook fixture round-trip.

### Out of scope

- Credentials, OAuth flows or token creation.
- API/connector calls, remote reads, drafts, schedules, media uploads or
  publishing.
- Platform-specific HTTP adapters; those begin in Phase 4.
- Content generation, target verification and campaign planning logic.

### Permitted side effects

Only files inside the new project root and temporary local test fixtures. The
reference project remains read-only. No network write or account action is
permitted.

## 2. Completed tasks

| Roadmap task | Result | Evidence |
|---|---|---|
| P1.01 | ADRs cover SQLite authority, Excel sync, local drafts, approval boundary, retry/reconciliation and plugin capability. | `docs/architecture/adr.md` |
| P1.02 | All requested domain models are defined: entity, evidence, campaign, target, account, placement, angle, plan, revision, media, approval, attempt, remote object/readback, audit, quota, monitoring and sync. | `core/models.py`, `docs/architecture/data_model.md` |
| P1.03 | Foreign keys, unique constraints, migration version, hashes, UTC timestamps, enums and validation rules are defined and tested. | `core/database.py`, `core/models.py`, `tests/test_database.py`, `tests/test_models.py` |
| P1.04 | Token-free config samples use publish/platform disabled, quota zero and emergency stop defaults. | `config/*.yaml`, `.env.example`, `core/config.py` |
| P1.04a | All six platforms are present in the allowlist, registry and seeded account/placement config; unknown/unverified entries remain disabled. | `config/platforms.yaml`, `config/accounts.yaml`, `config/placements.yaml` |
| P1.05 | Workbook sheet schema, editable/system-owned boundary, revision/hash conflict checks, atomic replacement and lock handling are documented; fixture round-trip passes. | `docs/architecture/workbook_schema.md`, `.json`, `tests/test_workbook_fixture.py` |
| P1.06 | Typed adapter contract and capability manifest return explicit `SUPPORTED`, `UNSUPPORTED` or `NEEDS_REVIEW`; all six contract-only adapters are registered. | `platforms/base_adapter.py`, `tests/test_adapter_contract.py` |
| P1.07 | Workflow, remote write, verification, visibility and writeback dimensions are separated; approval binding, expiry, lock and unknown outcome handling are documented. | `docs/architecture/state_machine.md` |
| P1.08 | Threat model covers SSRF, credential leakage, prompt injection, path traversal, malicious media, formula injection, duplicate writes and concurrency. | `docs/architecture/security_model.md` |

## 3. Files changed or added

- `AGENTS.md`, `PROJECT_STATUS.md`, `DECISION_LOG.md`, `CHANGELOG.md`
- `pyproject.toml`, `.env.example`, `.gitignore`
- `core/__init__.py`, `core/models.py`, `core/database.py`, `core/config.py`
- `platforms/__init__.py`, `platforms/base_adapter.py`
- `config/brand.yaml`, `platforms.yaml`, `accounts.yaml`, `placements.yaml`,
  `campaigns.yaml`, `quotas.yaml`, `qa_rules.yaml`
- `docs/architecture/adr.md`, `data_model.md`, `adapter_contract.md`,
  `state_machine.md`, `workbook_schema.md`, `workbook_schema.json`,
  `security_model.md`
- `tests/test_models.py`, `test_database.py`, `test_config.py`,
  `test_adapter_contract.py`, `test_workbook_fixture.py`

## 4. Tests and commands actually run

Executed with the existing Python 3.15.2 reference virtual environment because
the new project virtual environment has not been created yet:

```text
python -m unittest discover -s tests -p test_*.py -v
Ran 11 tests in 0.044s
OK
```

Also executed:

- `python -m compileall -q core platforms tests` — PASS.
- Config loader audit — PASS; seven config files parsed, six accounts found and
  the exact six-platform allowlist validated.
- Live network import audit for `core` and `platforms` — no HTTP/network import
  found.
- File artifact audit — no `.pyc`, SQLite, workbook or log artifact retained.
- Roadmap hash recheck — unchanged: `12AE26A8DAFEB1B2A5C1D42C77D60534E07C983DE4DDDA1139E3D62209AC102B`.
- Reference hash recheck for key source/Skill files — unchanged from Phase 0.

Not run by design:

- `pytest` command, because it is not installed in the available reference
  environment; equivalent tests were run through `unittest`.
- Any live API GET, OAuth/token flow, remote write, publisher, scheduler or
  reference-project script.

## 5. Acceptance checklist

- [x] Schema validation exists and rejects invalid platform/secret/default data.
- [x] Foreign keys and unique constraints are active.
- [x] Clean SQLite migration is repeatable and versioned.
- [x] Workbook fixture round-trip preserves stable IDs and editable values.
- [x] Unsupported/needs-review capability results are explicit.
- [x] All six requested platforms are registered and remain disabled by default.
- [x] No live adapter write exists.
- [x] Reference project integrity preserved.
- [x] Actual test results are recorded; no unrun test is reported as passed.

## 6. Limitations and blockers

1. The new project venv and declared dependencies are not installed. The
   foundation therefore uses standard-library models/database and a safe
   JSON-compatible YAML subset; Pydantic/PyYAML/HTTPX integration remains open.
2. Account ownership, remote IDs, scopes, app products, cost, rate limits,
   readback and public visibility remain `NEEDS_REVIEW` for all six platforms.
3. Phase 4 read-only verification is required before any adapter can be enabled.
4. Phase 1 approval does not authorize publishing. A separate explicit live
   pilot approval remains required in Phase 6/7.

## 7. Reference integrity and live-write count

- Reference files modified: **0**.
- Reference side-effecting scripts executed: **0**.
- Remote API writes: **0**.
- Remote API reads with credentials: **0**.
- Credentials/tokens created or stored: **0**.

## 8. Exit decision

Phase 1 architecture and data-model work is complete within the approved
offline boundary. The project is waiting for owner approval of **Phase 2 — Core
campaign engine**. The request to cover all six entities is recorded as an
architecture/registry requirement; it does not bypass the roadmap's per-
platform read-only and live-pilot gates.
