# Test: the preview cleans up its temp copy (040)

**Reported** by the DFA m1max session (deck-factory feature 881), for the owner: `publish --preview` leaves
`artefacts-preview-*` folders in the temp folder (about 200 there, 90 in 3 days). This Mac had 248.

## Before the fix

`uv run artefacts.py publish … --dry-run --preview` run in the background, then stopped:

| Stop | Copy |
|---|---|
| SIGTERM while serving | removed (already handled) |
| SIGTERM while still building | **left** |
| SIGKILL | **left** (no handler can run) |

## After

| Check | Got | |
|---|---|---|
| SIGTERM while serving | removed; exit as before | pass |
| SIGTERM while still building | removed; prints "stopped" | pass |
| A copy whose process id is dead | swept by the next preview | pass |
| A copy whose process is alive | kept | pass |
| Copies with no process id, over a day old (the old leftovers) | swept: this Mac went from 248 to 21 (the 21 under a day old are kept) | pass |
| New tests: the sweep (dead, live, old, new, other folders) and a stop while building | pass | pass |
| The full suite, ruff | 335 passed, clean | pass |
