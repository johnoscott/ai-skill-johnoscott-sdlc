# Test: the carousel's start and place (036), locally

**Why:** the carousel always opened on the same artefact. It wasn't filtered (1 / 388): it opened at item 1 in
folder order (folders sort Z to A, so `roundrect / private-agent-projects` came first) and forgot its place.

## How it was run

The local preview (`make dev`, this repo's 55 artefacts) in the headless shell, closed after each run, 1400×800.
The viewer tests (43 pass, one new).

## Results

| Step | Got | |
|---|---|---|
| Open the carousel, no folder | 51 / 55, "Lantern: ridership in motion" (the newest by created date), `?at=` set to it | pass |
| → | 52 / 55, `?at=` follows | pass |
| Reload | 52 / 55, the same artefact | pass |
| Choose the folder `board / out` | 1 / 1, its newest (the board); `?in=` and `?at=` set | pass |
| Clear the folder pill | back to 51 / 55, the newest of everything | pass |
| Switch to the List | `?at=` dropped | pass |
| Errors in the console | none | pass |

Not live yet: the viewer goes to the site when the owner asks.
