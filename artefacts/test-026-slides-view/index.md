# Test: the Slides view (026), built locally

Phase 1 of feature 026 (issue #40): collect artefacts into slide shows and present them, in a view laid out like
Google Slides. These are the builder's own checks, run on 2026-12-10 before the owner's review.

## How it was run

- **Worker endpoint:** pytest against the real Worker over a folder bucket (`tests/test_artefacts_slides.py`).
- **Viewer:** a headless Chrome shell, driven through the DevTools protocol:
  - against `make dev` (`http://localhost:8790/`), which has no Worker, so slide shows are kept in the browser;
  - against `make dev-share` (the real Worker on `:8796`), signed in as the owner through its owner link, in two
    separate browser profiles.
- **Screens:** 1400×900, light and dark, plus 390×800 as a phone.
- **Steps (the viewer):**
  - make a slide show, name it, and add slides from the picker and from a card's button;
  - reorder by dragging and by keys; delete, undo and redo;
  - switch Picture, grid and 16:9;
  - present, and step with keys (including keys pressed inside the slide's page), a number then Enter, B and Esc;
  - open a link to slide 2 with `&present`, on a show that has a missing slide;
  - make a show in one browser and open it in the other.

## Results

| Check | Expected | Seen |
|---|---|---|
| `/_owner/collections`: who gets in | the owner only; none of: no sign-in, a share link, a people share, another Access email | as expected (5 Worker tests pass) |
| Writes | need the site's Origin, JSON and `x-sdlc-owner: 1`; POST is refused | 403, 415, 403, 405 |
| Merging | the later change wins per show; a delete beats an older edit; a later re-make wins | as expected |
| Cleaning | `..` and `_x` addresses and one-part addresses dropped; a bad id or kind refused; more than 500 slides refused | as expected; 413 for the slide limit |
| The store file | never served: not directly, not through a share, not as a folder | 404 / 401 |
| `node --check` | the viewer and every Worker script parse | pass |
| Gallery, new show | "New slide show" makes one, with its name selected for typing | as expected |
| Add slides (picker) | 6 chosen and added after the current slide; an Undo toast | as expected |
| Add to a slide show (card ▭) | a menu of shows; typing a name makes one; a later click shows it ticked | as expected |
| ↓ ↓ then ⌘↑ | slide 3 becomes slide 2; the stored order follows | as expected |
| Drag slide 1 below slide 3 | the order becomes 2, 3, 1, 4 | as expected, after stopping an image's own drag from taking the pointer |
| Delete, ⌘Z, ⌘⇧Z | removed, back, removed again | as expected |
| Picture and grid | the large thumbnail on the slide; every slide as a numbered grid | as expected (below) |
| Presenting | "1 / 4"; → to 2; → pressed inside the page to 3; 1 then Enter to 1; B black; Esc leaves; the address keeps `show` and `slide` | as expected |
| A missing slide and `&present` | its strip slide dimmed "Not found"; the slide says so and offers "Remove the missing slides"; "Start slide show" plays only the published slides, noting 2 skipped | as expected (below) |
| Dark mode | the frame and the thumbnails dark | as expected |
| Phone width | the slides strip along the bottom, the tools in a row under it | as expected; the toolbar wraps onto two lines |
| Syncing (`make dev-share`) | made and named in browser A (status says "saved to the site"); browser B lists it with its 3 slides; the store refuses a visitor who isn't signed in | as expected |
| Full suite | `uv run pytest -q`, `ruff` | 282 passed; clean |

![Every slide as a grid](grid.png)

![A show with a slide that's no longer on the site, opened by a link with &present](missing-slide.png)

## Fixed along the way

- The tools rail printed "null" when a slide had no artefact.
- The address lost the `show` parameter when presenting, and kept `view=grid` after opening a show from another
  view.
- The side bar's Slide shows section was only painted after a change.
- In the grid, an empty strip column was left beside it.

## Still to check (the owner)

The acceptance items in `026.02-INITIAL-PLAN.md`, Phase 1. These need the owner's eyes:
- the layout against the reference;
- real full screen, which the headless browser can't enter, so presenting ran in the whole-window fallback;
- a long press on a real phone;
- the live site, which waits for the owner's word to update the Worker and the viewer.

## Live (2026-12-10, on the owner's word)

| Step | Result |
|---|---|
| `artefacts.py worker --yes` | deployed, keeping the Access sign-in and the signing key |
| `artefacts.py viewer` | updated: 2026.12.09-2105 → 2026.12.09-2311 (commit 9292f66) |
| `/_owner/collections` without a sign-in | sent to Access's sign-in (302) |
| `setup smoke --yes` | write, read and delete ok; the site refuses a request without a sign-in |

Still for the owner: a slide show made on the Mac appears on the iPad and can be presented there (the last Phase 1 item).
