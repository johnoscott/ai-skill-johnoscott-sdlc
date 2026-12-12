# Test: scope pills in the search box (035), locally

**Why:** on another machine the viewer had opened inside this project (from a notification or link into its Feed).
It looked like a partial catalog with no stars. Nothing was lost: the site still lists all 11 projects, and the
owner's 23 stars are kept with their sign-in (17 in deck-factory, 5 in fun, 1 in private-iso-studies), none in this
project, so this project's page showed none. 035 makes the scope obvious.

## How it was run

The local preview (`make dev`), driven in the headless shell (closed after each run), at 1400×800. The viewer tests
(42 pass, one new).

## Results

| Check | Got | |
|---|---|---|
| This project's page, folder `artefacts / demo` chosen | two orange pills: `ai-skill-johnoscott-sdlc`, `artefacts / demo` | pass |
| The tree's first row there | "Everything in ai-skill-johnoscott-sdlc" | pass |
| × on the folder pill | the pill goes, `?in=` leaves the address | pass |
| × on the project pill | the site's root, still the List; no pills; the first row "Everything" | pass |
| The root with `?starred` | a "Starred" pill; × removes it and `?starred` | pass |
| Stars only in other projects | "2 starred elsewhere on the site" under Starred | pass |
| Errors in the console | none | pass |

![The pills](pills.png)

Not live yet: the viewer goes to the site when the owner asks.
