# Test: publishing survives a hung browser, a failed thumbnail and a stop (042)

**Reported** by Cheto (a switchboard bot) publishing from a Linux box with a scoped R2 token, relayed at the
owner's request: seven bugs, from a hung Chrome killing the publish to a rerun that repaired nothing.

## How it was run

The full suite and ruff on this Mac; three new tests; a real publish (`publish … --dry-run --preview --into`,
which runs the whole publish into a local folder, thumbnails on, with the headless shell).

## Results

| Check | Got | |
|---|---|---|
| A hanging "browser" (`sh` with a child `sleep 60`), 1 s timeout | the timeout raised, the child gone too | pass |
| A thumbnail failing with Errno 39 during a publish | published, no thumbnail | pass |
| The folder page and the log removed after the record was written (the old order's leftovers), then a rerun | `published`, `repaired`: folder lists it at the same commit, one log entry, a second feed event | pass |
| A third run | `unchanged` | pass |
| Version objects already written, the lock refusing rewrites | same bytes left as they are; different bytes still fail | pass |
| The sso test without a wrangler login | passes (stubs `wrangler_ok`) | pass |
| A real publish into a local folder, thumbnails on | the record, its thumbnail, the folder page listing it, the feed | pass |
| The full suite, ruff | 338 passed, clean | pass |

## Still to run

On the Linux box: a publish with thumbnails on (it should finish, or skip the thumbnail), and a stopped publish
run again.
