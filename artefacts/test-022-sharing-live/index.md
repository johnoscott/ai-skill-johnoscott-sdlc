# Test: sharing goes live (022, phases 0–1)

The owner, 2026-12-08: "push the share features live". The Worker from `feature/022-i26-ARTEFACT-SHARING`
(shares as records, checked on every request) was deployed to the live target with `artefacts.py worker --yes`.
The pack in `~/.claude` was installed from the same branch, so `share` and `shares` work in the owner's sessions.

## How it was run

From this repo, against the live target, with `curl` as an outsider (no Cloudflare Access sign-in):

1. `share user-guide --ttl 1h --label "smoke test (022 live)"`, then opened the link with a cookie jar.
2. Fetched the shared page, the project's index, another artefact, the share registry and the share's `_info`.
3. Fetched the shared page without the cookie, and the site's root without signing in.
4. `share --everything --dry-run`.
5. `shares revoke <id>`, fetched the page again with the cookie, then `shares delete <id>`.

## Results

| Check | Expected | Got |
|---|---|---|
| The link (token in the address) | 302 to the clean address, cookie set | 302, cookie set |
| The shared page | 200 | 200 |
| The project's index | only the shared artefact | 200, children: `user-guide` only |
| Another artefact | refused | 404 |
| `_shares/shares.json` | refused | 404 |
| `_info` | the share's details | 200 |
| The shared page, no cookie | refused | 401 |
| The site's root, not signed in | Access sign-in | 302 (Access) |
| `share --everything --dry-run` | a list, nothing shared | would share 323 artefacts |
| After `shares revoke` | refused on the next request | 401 |
| `shares delete` | no shares left | 0 shares |

**All 11 checks pass.** The share made for the test was revoked and deleted. Share links made before 022 no longer
work (the owner's decision: "i dont care about existing links").

## Also

- Automated: 240 tests pass, including the real Worker run against a folder bucket (`tests/test_artefacts_shares.py`).
- Locally: `make dev-share` runs the real Worker over the preview copy; a folder share there showed exactly its 30
  artefacts, with the hidden one gone from the folders, tags and counts.
- Not yet: the owner's Shares panel, the access log (phases 2–3), and shares for named people (phase 4).
