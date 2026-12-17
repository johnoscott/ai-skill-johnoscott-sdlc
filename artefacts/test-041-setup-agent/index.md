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

## Still to run

- Whether Cloudflare's token page ticks Workers R2 Storage: Edit from the key `workers_r2` (the owner's eyes when
  making the token).
- **The trial:** Grok Bot publishing with only that token. To be added here when it has run.
