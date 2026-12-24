# Phase 0 — Platform feasibility and capability evidence

Checked: `2026-12-10`  
Rule: official documentation is evidence of documented capability only. It is not
proof that the Fuwa3e account owns the profile, has the required app access, can
write, can read back, or produces a public URL.

All six platforms remain `enabled=false`, `quota=0`, `live=BLOCKED` until the
account/permission/placement/policy/readback gates pass.

| Platform | Owner-supplied placement | Official API evidence checked | Documented capability | Account-specific status | Phase 0 decision |
|---|---|---|---|---|---|
| Pinterest | `https://www.pinterest.com/fuwa3e_ecoenzyme/` | [Create boards and Pins](https://developers.pinterest.com/docs/work-with-organic-content-and-users/create-boards-and-pins/); [Get Pin](https://developers.pinterest.com/docs/api/v5/pins-get/) | Board/Pin GET and create; scopes include `boards:read/write`, `pins:read/write`. | App, token, board ID, owned board and public visibility not verified. | `API_CANDIDATE`, proposed MVP. |
| LinkedIn | `https://www.linkedin.com/in/fuwa-biotech-4ba533402/` | [Share on LinkedIn](https://learn.microsoft.com/linkedin/consumer/integrations/self-serve/share-on-linkedin); [Posts API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api) | Organic Posts API; `w_member_social` can create member posts; `r_member_social` is restricted. Posts API is versioned and current docs include a deprecation notice for Marketing Version 202601. | Identity, member/company choice, write/read scopes, GET readback and public permalink not verified. | `API_CANDIDATE_CONDITIONAL`, disabled. |
| Threads | `https://www.threads.com/@fuwa3e_ecoenzyme` | [Threads posts](https://developers.facebook.com/documentation/threads/posts) | Text/image/video/carousel; single post uses create container then publish; requires `threads_basic` and `threads_content_publish`; text limit documented as 500 characters. | App access, user ID, scopes, public URL and readback not verified. | `API_CANDIDATE`, disabled. |
| X | `https://x.com/fuwa3e_enzyme` | [Create or Edit Post](https://docs.x.com/x-api/posts/create-post); [Automation rules](https://help.x.com/en/rules-and-policies/x-automation) | Create/edit post via API; documented write/read scopes and media flow. | App tier, cost, token, owned account, URL entity readback and budget not verified. | `API_CANDIDATE`, disabled; no automated reply/mention route. |
| Tumblr | `https://www.tumblr.com/blog/fuwa3e-ecoenzyme` | [Tumblr public docs repository](https://github.com/tumblr/docs) | Official documentation source exists; exact current post/NPF/OAuth/readback contract requires a separate evidence pass. | Supplied URL may be dashboard/blog form; public blog, OAuth, write/readback and permalink not verified. | `API_CANDIDATE`, disabled. |
| BAND | `https://www.band.us/band/102233463/post` | [Write Post](https://developers.band.us/develop/guide/api/write_post); [Get Specific Post](https://developers.band.us/develop/guide/api/get_post); [Check permissions](https://developers.band.us/develop/guide/api/get_post_permission) | Write requires access token and `band_key`; GET uses `band_key` and `post_key`; permission API must be checked first. | `band_key`, membership, write permission, group policy and public/private visibility not verified; numeric URL ID is not treated as band_key. | `API_CANDIDATE_CONDITIONAL`, disabled. |

## Account and placement registry status

The roadmap supplies six URLs, but no verified remote account IDs, placement IDs,
ownership proof, API tokens, read/write evidence, policy acceptance or public
visibility evidence. Therefore:

- `owner_test_status = OWNER_REPORTED_MANUAL_TEST` only where stated by the roadmap.
- `ownership_status = NEEDS_REVIEW`.
- `api_read_status = NEEDS_REVIEW`.
- `api_write_status = NEEDS_REVIEW`.
- `policy_status = NEEDS_REVIEW`.
- `enabled = false`.
- `quota = 0`.

## Capability conclusions

- The docs support building read-only capability probes and mocks for all six
  platforms.
- Pinterest has the clearest proposed first pilot contract, but no live access is
  proven.
- LinkedIn must not treat the supplied member URL as a company page; identity and
  restricted read access are separate gates.
- Threads has a multi-step remote write; it must preserve container ID and final
  post ID for reconciliation.
- X policy explicitly prohibits non-API automation, spam, duplicate posts and
  unsolicited automated replies; the new agent must not implement those routes.
- BAND requires a permission check before a write and must distinguish private
  community visibility from public backlink evidence.
- Tumblr remains a documentation/API evidence gap for Phase 0; no adapter write
  contract is approved yet.

