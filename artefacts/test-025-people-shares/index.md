# Test: shares for named people (025, phase 4), locally

Phase 4 of 025: a share for named people instead of anyone holding a link. Each person signs in at `/_for/…` with
a code emailed to them (Cloudflare Access, its own application), and the Worker shows them every share naming their
email. Built and tested locally, then put live on the owner's word and checked there with a second email (below).

## How it was run

1. **Tests** (`tests/test_artefacts_shares.py`, 6 new): the real Worker under node, with a stand-in Access team
   (signed tokens for the owner's application and the people shares'), and `setup people` against a mocked
   Cloudflare API.
2. **In a browser, locally:** `make dev-share`. Its tool (`tools/worker_dev.mjs`, never deployed) stands in for
   Access on `/_for`: a page asks for an email (no code is sent) and each request then carries a signed token, which
   the real Worker checks. As the owner, a people share was made from an artefact's page in the panel; then it was
   opened as alice@example.com and as bob@example.com. The share was deleted afterwards.

## Results

| Check | Expected | Got |
|---|---|---|
| `share rollout --to Alice@Example.com` | a people share, an address with no secret in it, 30 days by default | as expected, email kept in lower case |
| Alice opens it | the artefact, the index cut to it, a banner with her email | yes |
| Bob signs in | "Not shared with you" | 403, naming his email |
| Alice with a token for the owner's application | refused on `/_for` | 401 |
| Alice's token on the main site or `/_owner/me` | not the owner | 401, 401 |
| Two shares naming Alice | both, together; earlier versions only through the share that allows them | yes; 200 for Alice, 404 for Carol |
| Revoke one, uninvite her from the other | the first drops out, then "not shared" | yes |
| `invite`, `uninvite` the last person, `relink` | added; refused ("revoke it instead"); refused (no secret link) | as expected |
| `--ttl never` | for people only | people: no end; a link: refused with why |
| `--to` before `setup people` | refused, naming `setup people` | yes |
| The access log | by email | `{"type": "email", "email": "alice@example.com"}` |
| `OWNER_EMAILS` set | only that email is the owner | 200 for it, 401 for another |
| The panel | "Only these people", emails, "until I revoke it"; a Who list with add and take off | made the share; detail shows Who, "Until you revoke it", Alice's visits |
| `setup people` (mocked API) | says what it would do first; then One-time PIN on, a policy, `host/_for`, the owner's email, a redeploy carrying both settings; again: nothing new | yes |
| `setup sso` run again later | keeps the people shares' settings | kept |

**All pass**, with the full suite at 252 and lint clean. Found and fixed on the way:

- An artefact's page and the artefact it frames were logged as two views; now one.
- The suite's occasional failure was a feed test comparing two times written a moment apart; it now allows the
  gap.

![Alice, signed in, sees only what's shared with her](people-alice.png)

## Live (2026-12-09)

The owner said "setup people - get that done". The email it records as the owner was checked first: it's the one
the site's owner sign-in already lets in. The first two runs of `setup people --yes` failed on Cloudflare's side (its
API returned 500 for every Worker deploy, even a plain redeploy). The retry deployed.

| Check | Got |
|---|---|
| `/_for/` without a sign-in | sent to Cloudflare's sign-in (emailed code) |
| The site, the owner's panel and the fun share | unchanged |
| A people share of this record for a second email of the owner's, 1 day | made from the CLI |
| The owner opens it in another browser, signs in with the emailed code | sees this record with the "Shared with you" banner ("that works") |
| The access log | `view`, `{"type": "email", "email": "<the second address>"}`, AU, Chrome 158 · macOS |
| Revoked afterwards | the address sends visitors back to sign-in |

Each person who signs in uses one of Zero Trust's 50 free seats.
