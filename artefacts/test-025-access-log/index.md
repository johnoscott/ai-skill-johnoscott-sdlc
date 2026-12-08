# Test: proof of access for shares (025, phase 2)

The owner asked for sharing with "record proof of access by shared" (022). Phase 2 of 025 adds it: the site logs
each share's use, and `shares log <id>` shows it.

## How it was run

1. **Tests** (`tests/test_artefacts_shares.py`): the CLI publishes and shares into a folder bucket, and the real
   Worker serves it under node, with browser and Cloudflare headers set per request.
2. **Locally, end to end:** `make dev-share` (the real Worker on :8796 over the preview), `make share ARGS='share
   user-guide --ttl 1h'`, the link opened in the headless shell as a Mac and as an iPhone, then
   `make share ARGS='shares log <id>'`. The share was revoked and deleted with its log afterwards.

## Results

| Check | Expected | Got |
|---|---|---|
| Opening the link | one `open-link` entry | yes |
| Viewing a page | one `view` entry, with its artefact | yes |
| The same viewer, the same page, at once | no new entry | none |
| A second viewer (another browser and IP) | a new entry | yes |
| Indexes, the viewer's files, thumbnails | not logged | not logged |
| A hidden artefact (404) | not logged | not logged |
| What's stored | IP cut to /24 or /48, country, "Safari 18 · iPhone", request id | as expected; the full IP and browser string appear nowhere in the log |
| The log itself | never served, to the recipient or anyone | 404 both ways |
| `shares log` | newest first, local times, `--limit`, the "not tamper-proof" note | yes |
| `shares` and `shares show` | each share's count and last opening | yes |
| The cap | the newest 2,000 within 180 days, the running total kept | trimmed to 2,000; total 2,002 |
| `shares delete --purge-log` | the log goes too | gone |
| Locally, two real browsers | 4 entries: Chrome · macOS and Safari · iPhone, each opening and viewing | as expected (no IP locally: the local server has none) |

**All pass**, with the full suite at 243 and lint clean. Not tested: two viewers writing at the same instant (the
Worker retries a conflicting write up to four times; a write lost under load is possible, which is why it's a
record, not proof).

## Live check (2026-12-08, after "deploy 025")

The Worker and viewer were deployed from the 025 branch. A throwaway one-hour share of the user guide, opened
with curl as an iPhone browser with no sign-in:

| Check | Got |
|---|---|
| The link, then the page | 302 into a cookie, then 200 |
| `shares log` | 2 entries (opened the link, viewed the page), "Safari 18 · iPhone", AU, the IP cut to /24 |
| The log fetched through the share | 404 |
| `/_owner/me` with no sign-in, and with only the share's cookie | 302 to Cloudflare's sign-in |
| Revoked, then the page again | 401 |

The share was then deleted with its log.

