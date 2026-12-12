# Test: the artefact page's bar fixes (037), locally

Two faults the owner saw on the live site: "nullnullnullnull" in the top bar of an unpublished artefact's page, and
‹ 131 / 279 › wrapping onto two lines over the preview buttons.

## How it was run

The local preview (`make dev`) in the headless shell, closed after each run; an artefact's page opened from the List,
at 1700 and 1300 wide, and at 1700 with Share shown (as for the owner). The viewer tests (44 pass, one new; one older check updated for the new line).

## Results

| Check | Got | |
|---|---|---|
| The tab strip's text | no "null" (the absent preview buttons are left out, not written as "null") | pass |
| 1700 wide, Share shown | the right end needs 361px, so both sides keep 361; the column ends at 1299, the right end starts at 1342 | pass |
| 1700 and 1300, no Share | sides 300px, as before | pass |
| ‹ n / N › | one line (17px high) | pass |

![The bar at 1700 with Share](bar.png)

The unpublished case is checked by the test and the code: the local preview has no unpublished artefact.
Not live yet: the viewer goes to the site when the owner asks.
