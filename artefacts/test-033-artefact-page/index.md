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

## Round 2: the owner's tweaks

The title at the left of a centred document column, the tabs and expand in the top bar, no flash on ‹ ›, and the
preview's own light/dark and width. Checked the same way (1400×900 dark, 1200 and 1100 light, 390 phone).

| Check | Got | |
|---|---|---|
| The title and Details' text line up | the title's left edge 306px and Details' 306px at 1400; 81 and 81 at 1100 | pass |
| ‹ › swaps in place | a marker set on the page survived the step (no reload); the address and 6 / 55 updated | pass |
| No flash | the new preview is hidden until its page is themed, then shown | pass |
| The preview in the other mode | the viewer light, the preview's page dark (background 22,22,20); its `prefers-color-scheme` inside is dark | pass |
| The width at the document column | the preview 786px wide at 306px, the title's edge; kept across a step | pass |
| Tests | 328 pass, ruff clean | pass |

Note: with dark mode emulated for the whole browser, Chrome's headless shell forces every frame dark, so the preview's
own light mode can only be checked with the system in light mode, as above.

A test flake found on the way, not from this change: with uncommitted edits under the viewer folder, a build stamps
the viewer with the time to the second, so two installs a second apart differ and two install tests fail at random.
It stops once the change is committed.

![Details lined up with the title](5-details-aligned.png)

![The preview at the document's width](6-preview-doc-width.png)

![The viewer light, the preview dark](7-preview-own-dark.png)

## Round 3: one break for the document width

The owner: the preview at the document width had too many breaks; it needs one, centring at the maximum width when
the window is wider. Now it is at most 900px and centred, and the whole window below that, whatever the top bar does.

| Window | The preview (left, width) | |
|---|---|---|
| 1600px | 350, 900 | pass |
| 1200px | 150, 900 | pass |
| 800px | 0, 800 | pass |

## Round 4: grabbers and preset widths

| Check | Got | |
|---|---|---|
| The bar's grabbers | hidden (opacity 0) until the pointer is over the bar; the right one just outside the column's edge | pass |
| Drag the bar's right grabber 50px out | the column 900 → 1000px (both edges), saved; after a reload 1000; Details 1000 | pass |
| Drag the preview's left edge 50px out (at 1600 wide) | the preview 900 → 1000px, saved 1000; the bar's column shows 986, all it has room for | pass |
| The preview's grabbers at full width | hidden | pass |
| ⌥-click the width button, from 1000 | 1200 (the bar shows 1186, its room at 1800 wide), then 720, then 900 | pass |
| Double-click a grabber | the next preset | pass |
| The viewer tests | 41 pass | pass |

## Round 5: the preview's grabbers wait 300 ms

| Check | Got | |
|---|---|---|
| The pointer arrives on the preview's left edge | hidden at once and after 150 ms; shown after 300 ms | pass |
| It leaves | hidden again | pass |
| Drag that edge 50px out | the preview 900 → 1000px | pass |

## What it led to

Ready for the owner's look on the local preview. Not live: the viewer goes to the site only when the owner asks.
