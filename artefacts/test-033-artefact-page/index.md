# Test: the artefact page redesign (033), locally

Feature 033 redesigns an artefact's own page: the artefact in a full-height **Preview** tab, everything else in a
**Details** tab, the title centred in the top bar, and ‹ › to step through the view the page was opened from.
These are the builder's checks before the owner's review, on the local preview (`make dev`, this repo's artefacts).

## How it was run

1. **Tests:** `uv run pytest -q` (327 pass, one new: the tabs, the centred title, the trail kept per tab and the
   step replacing the page in the history), `uv run ruff check .` clean, `node --check` on the viewer.
2. **The headless shell** (chrome-headless-shell, closed after each run), through the DevTools protocol, at
   1400×900 light and dark, and at 390×844 as a phone:
   - opened the List, clicked its fifth artefact, read the page, pressed →, switched to Details;
   - opened Cards, clicked its first artefact, checked ‹ was off, switched to Details;
   - opened an artefact's page directly.

## Results

| Check | Got | |
|---|---|---|
| Opens on Preview, full height | the frame 810px tall in a 900px window (the rest is the two bars and the status bar) | pass |
| From the List's 5th item | ‹ 5 / 55 ›, the title centred | pass |
| → | the 6th artefact, 6 / 55; the history grew by one step, not two (the page was replaced) | pass |
| Details tab | the address gains `#details`; description, files, versions, compare, inspector shown, preview hidden | pass |
| From Cards' first item | 1 / 55, ‹ off | pass |
| Opened directly | no ‹ ›, opens on Preview | pass |
| Phone | Back, the title, the star, ‹ ›, the slide-show button as an icon; breadcrumbs hidden | pass |
| Errors in the console | none | pass |

![Preview, dark](1-preview.png)

![Details, dark, after →](2-details.png)

![Details, light, from Cards](3-details-light.png)

![A phone](4-phone.png)

## What it led to

Ready for the owner's look on the local preview. Not live: the viewer goes to the site only when the owner asks.
