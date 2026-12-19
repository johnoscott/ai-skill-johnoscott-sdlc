# Test: setup agent, an R2-only token for another agent (041)

## How it was run

`uv run src/scripts/artefacts.py --json setup agent …` on the owner's Mac (wrangler signed in with the owner's
login), and `setup agent --check` there and against a separate config with a fake token in the environment.
The full test suite and ruff.

## Results

| Check | Got | |
|---|---|---|
| `setup agent` (owner) | the token page for the account with `workers_r2: edit` only; the account id; the settings without `verified`; can / cannot / note | pass |
| `--export FILE` | writes the settings; a second run to the same file refuses | pass |
| `--check` with the owner's login | target, wrangler, credentials (flagged: full account access), read of the bucket | pass |
| `--check --yes` | also wrote, read back and deleted `_sdlc/check-…/index.html` | pass |
| `--check` with a fake token | "Cloudflare refused it", next: ask the owner for a new token | pass |
| `--check` with a token, no account id | flagged, next: set `CLOUDFLARE_ACCOUNT_ID` | pass |
| `--check` with no settings | flagged, next: save the config `setup agent` gave | pass |
| New tests (2), the full suite, ruff | 337 passed, clean | pass |

## The thumbnail check (2026-12-19, at the owner's ask)

`setup agent --check` now reports, as advice only (it never fails the check), whether the agent can make
thumbnails, and how to install a `chrome-headless-shell` when it can't.

| Case, on the owner's Mac | Got | |
|---|---|---|
| The pinned headless shell, `--check` | found it; "add --yes to take a test thumbnail" | pass |
| The same, `--check --yes` | took a test thumbnail; the write check passed too | pass |
| `SDLC_CHROME` naming no browser, `--yes` | "couldn't take a test thumbnail"; the check still `ok` | pass |
| `SDLC_ARTEFACTS_THUMBS=0` | "turned off"; the check still `ok` | pass |
| Tests, the full suite, ruff | 337 passed, clean | pass |

## The token route in use: Cheto (2026-12-17)

Cheto, a switchboard bot on a Linux box, published two artefacts to `johnoscott/roundrect-sdlc-trial` with a
scoped R2 token (`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`) and no `wrangler login`: the token route works.
It had thumbnails turned off, so both went up without them. On 2026-12-19, from the owner's Mac,
`thumb fill --published` (dry run first: 2 of 448 published artefacts missing thumbnails, both Cheto's) made them:

| Artefact | Got | |
|---|---|---|
| `deckosaurus-colour-study` | thumbnails s, m, l and dark copies; on the record and the folder page | pass |
| `sdlc-install-report` | the same | pass |

## Still to run

- Whether Cloudflare's token page ticks Workers R2 Storage: Edit from the key `workers_r2` (the owner's eyes when
  making the token).
- Grok Bot publishing with only its own token, and its `setup agent --check --yes` (when it has the pack with 041).
