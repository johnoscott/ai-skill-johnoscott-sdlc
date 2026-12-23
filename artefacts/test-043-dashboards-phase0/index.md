# Test: progress dashboards, phase 0 (043)

Phase 0: the `sdlc.dashboard/1` data shape, the six templates as data, `dashboard.py check / render / gallery`, and
the one HTML renderer. The gallery is its own artefact: `043-test-043-dashboard-gallery` (every template at S, M and
L, light and dark, over sample data).

## How it was run

`dashboard.py check` over the templates and the sample data; `dashboard.py gallery` into a folder served on
localhost; screenshots in the pinned headless shell (1300 wide); the new tests (10) and the full suite.

## Results

| Check | Got | |
|---|---|---|
| `check`: six templates, six sample data files | no problems | pass |
| `check` with a bad template (unknown part, path, option, `when`) | each one reported | pass |
| Every page self-contained | no `src`/`href` to the network; the summary line in the page for no-JS and thumbnails | pass |
| Data over 256 KB (4,000 log lines) | trimmed under the limit, `trimmed.log` says how many | pass |
| The gallery | 6 pages + an index with 36 frames (6 templates × S/M/L × light/dark) | pass |
| Loop at L (below) | metrics, steps (shipped, active, waiting), needs-you, milestone lanes, iteration log | pass |
| Ship at L, dark (below) | a timeline with one lane per product, the release list | pass |
| The full suite, ruff | 345 passed, clean | pass |

Found and fixed on the way: the milestone lanes printed `[object HTMLDivElement]` (one level of flattening too few),
and the step strip let the last step stretch across a row.

![Loop at L](loop-L.png)

![Ship at L, dark](ship-L-dark.png)

## For the owner

Open the gallery and judge the look: phase 0's first acceptance item is yours.
