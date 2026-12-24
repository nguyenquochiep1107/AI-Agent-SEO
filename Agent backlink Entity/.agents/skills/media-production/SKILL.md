---
name: media-production
description: Validate local media provenance, license, file integrity and accessibility before content QA.
---
# Objective and non-goals

Produce a local media manifest from authorized assets. Do not invent logos,
certifications, product effects or image claims.

# Triggers and exclusions

Trigger when a platform package uses media. Exclude missing files, unknown
license, path traversal and remote upload.

# Required inputs and prerequisite checks

Require asset path, provenance, authorization, MIME/file bytes and alt text.

# Step-by-step procedure

1. Resolve and validate the local file.
2. Check size, MIME/magic bytes, SHA-256 and license status.
3. Check non-empty accessibility alt text.
4. Return manifest or fail closed.

# Mandatory rules and prohibited actions

Do not substitute a generated asset for missing authorized media.

# Core validators / permitted tools / side effects

Use `MediaValidator`; side effect class `LOCAL`.

# Output schema and status codes

Return `skill_id=S12`, version, media ID/path/hash/MIME/size/alt, reason codes
and timestamp.

# Failure handling and stop conditions

Missing/unauthorized/bad MIME/empty/too-large/alt-missing assets are `FAIL`.

# Acceptance criteria and evidence

Golden fixtures cover valid image, missing file, bad license, bad magic and
missing alt; no upload is attempted.

# Examples (positive, negative, blocked)

Positive authorized PNG; negative renamed text file; blocked unverified license.

# Tests / evals / source references

Use `core/media_production.py`, `core/content_qa.py` and S12 fixtures.
