# Phase 0 — Scope decision

## In scope

- A new, platform-neutral Social Backlink / Entity Agent in the new project root.
- Exactly six allowlisted platforms: Pinterest, LinkedIn, Threads, X, Tumblr and
  BAND.
- Official API/connector-only execution.
- Local content package, preview, QA, approval, idempotency, controlled write,
  readback, reconciliation, monitoring and reporting.
- Brand/entity source of truth for `fuwa.com.vn` and owner-approved target URLs.
- Optional target link: quota is a cap, not an obligation to place a link.
- Separate reporting for API-verified, public-verified, private/community-only,
  pending moderation, removed and unknown outcomes.

## Explicitly out of scope

- Any platform outside the six allowlist.
- Browser automation, scraping, CAPTCHA bypass, account creation or account
  warm-up automation.
- Automated comments, replies, mentions, likes, upvotes, follows or reposts as a
  link-building tactic.
- Profile edits, bookmarks or group actions as a quota workaround.
- Guaranteed dofollow links, Google indexing, ranking impact or PageRank claims.
- Bulk live publishing, native schedule assumptions or production quota before
  capability and approval gates pass.
- Copying the WordPress operational workbook, database, token or output history.

## Proposed MVP — not approved

- One owner-controlled official account.
- One owner-approved owned placement/profile/board.
- Pinterest first, because the official docs expose a clear board/Pin model and
  readback endpoints. X is a fallback only if the owner explicitly selects it and
  approves current API cost and permissions.
- One local draft and one live post maximum for the first pilot. At most two more
  distinct approved posts only after the first result passes review.
- No comments/replies/community outreach.
- One owner-approved Fuwa3e target URL, with a genuinely useful link or a no-link
  content fixture.
- Default quota remains zero until the owner supplies a campaign cap and budget.

## Owner decisions required

1. Select the pilot platform and account.
2. Confirm the placement/board/profile and its public visibility.
3. Provide API app/access evidence, not just a public URL.
4. Set the maximum live post count and API budget.
5. Supply the first target URL and approve the content objective/language.
6. Confirm disclosure/brand-affiliation wording.
7. Confirm the Phase 1 approval. This approval will not authorize publishing.

## Phase 0 gate interpretation

The offline discovery deliverables are complete. Live execution is not enabled.
The correct gate is:

`PASS_WITH_LIMITATIONS — offline discovery only; owner decisions and Phase 1 approval pending.`

