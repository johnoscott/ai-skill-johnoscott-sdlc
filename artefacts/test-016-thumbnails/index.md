# Test: thumbnails in three sizes, light and dark (016, phase 1), locally

Phase 1 of 016: every thumbnail is made in three sizes (small 300, medium 600, large 1200 wide, WebP), and
pages with a dark look get a dark copy too. The viewer shows the copy for its theme and picks the size from the
width it draws each thumbnail at, small first. Built and tested locally; the live site is unchanged.

## How it was run

1. **Tests**: `uv run pytest -q` (272 pass), `uv run ruff check .` clean, `node --check` on the viewer and
   Worker files. New tests:
   - thumbnails made without Chrome: the sizes, the dark copies, and the record's `thumbs` and `thumbs_dark`;
   - a page with no dark look is recorded once and not checked again;
   - older thumbnails are filled in by `publish --changed`, and by `thumb fill --versions`, with no new
     version and no feed event;
   - two that use the real headless shell: the sizes, and dark pixels only for a themed page.
2. **The local preview** (`make dev`): every artefact in this repo built with the new code.
3. **The headless shell** loaded that preview in light mode and in dark mode (Blink's preferred colour scheme).
   It saved each page's DOM and took a screenshot.

## Results

| Check | Expected | Got |
|---|---|---|
| Dark flag | `preferredColorScheme=0` renders a themed page dark | background (17,17,17) dark, (255,255,255) light |
| Sizes | 300×200, 600×400, 1200×800, WebP | yes |
| Plain page | no dark copy (`thumbs_dark: false`), one Chrome run | yes |
| Page mentioning a theme but drawn the same | no dark copy (pixels compared) | yes |
| Preview build | sizes for all 46 artefacts; dark copies where they have a dark look | 273 WebP files; 45 with dark copies |
| Size per light thumbnail | well under the old PNG | small about 5 KB, medium 15 KB, large 39 KB on average |
| Viewer in light mode | no dark images asked for | 51 thumbnails, 0 dark |
| Viewer in dark mode | dark images where they exist | 51 thumbnails, 49 dark |
| Size picked by width | `sizes` follows the width each is drawn at | 54px and 64px in the lists, 558px for the hero |
| Backfill | no new version, no feed event | yes (tests) |

**All pass.**

![Home in dark mode: the hero and the lists show dark thumbnails](cards-dark.png)

![Home in light mode](cards-light.png)

## Still to do (needs the owner)

- In the local preview, press the theme button and check every thumbnail on screen swaps at once. Check Cards,
  List, Carousel, Home, Timeline, the Feed and an artefact's version rows.
- Hover a small thumbnail, and check the hover copy is sharp (the large size).
- With the size slider up on Cards, check the network panel shows larger images being loaded.
- Live, on the owner's word: update the viewer and Worker, `publish --all` to fill in the current versions, then
  `thumb fill --all --versions` for older ones.
