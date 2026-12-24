# Phase 0 — Risk register

| ID | Risk | Impact | Current control | Status / next action |
|---|---|---|---|---|
| R-01 | API scope or app access is missing. | No legal/valid write or readback. | Default disabled; capability matrix; `API_PERMISSION_REQUIRED`. | Open; owner supplies account/app evidence in Phase 1/4. |
| R-02 | Wrong account, identity or placement. | Brand misuse, policy violation, wrong entity. | Account/placement registry with owner and remote IDs; no inferred IDs. | Open; confirm Pinterest account and placement first. |
| R-03 | Public visibility cannot be verified. | False `PUBLISHED_VERIFIED` report. | Separate API/public/community visibility states. | Open; define public verification for pilot. |
| R-04 | Remote write times out after creation. | Duplicate post on retry. | Durable intent, idempotency, GET reconcile, no blind retry. | Design requirement for Phase 1. |
| R-05 | Social platform policy treats activity as spam. | Removal, account restriction or suspension. | No mass posting, duplicate content, auto-replies or rate-limit evasion. | Open; record current policy evidence per adapter. |
| R-06 | Social link value is overstated. | Misleading SEO reporting. | Report referral/entity/public evidence separately; no dofollow/index claim. | Controlled by roadmap and reporting schema. |
| R-07 | AI invents product/brand claims. | Factual, legal and reputational risk. | Evidence-backed entity source; missing evidence blocks/reviews. | Open; content QA in Phase 3. |
| R-08 | Structured URL/media fields create a second target link. | Violates one-link rule or platform policy. | Count text, URL fields, media/link blocks in renderer QA. | Open; implement in Phase 3. |
| R-09 | LinkedIn member identity is not the intended brand account. | Impersonation or policy violation. | No company/member assumption; identity gate. | Open; owner decision required. |
| R-10 | BAND group is private. | Cannot report public backlink. | Separate `COMMUNITY_ONLY`/private visibility class. | Open; owner decides whether to include. |
| R-11 | Tumblr docs/API contract is incomplete. | Wrong payload/readback implementation. | Adapter disabled; evidence gap documented. | Open; dedicated Phase 4 research. |
| R-12 | Environment/dependency mismatch. | Reproducibility and test failure. | No install in Phase 0; record Python/dependency evidence. | Open; Phase 1 environment decision. |
| R-13 | Excel becomes a conflicting second source of truth. | Stale approval or duplicate write. | Roadmap proposes SQLite authority, revision/hash and atomic sync. | Open; Phase 1 architecture gate. |
| R-14 | Secrets leak through logs/fixtures/workbooks. | Account compromise. | No secret read/copy; aliases and redaction required. | Controlled; security model required in Phase 1. |

