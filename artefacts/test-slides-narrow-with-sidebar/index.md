# Test: the Slides view with the side bar open

The bug: in the Slides view the filmstrip and the tools rail kept their full width when the side bar was open,
squeezing the slide. The owner saw it in some slide shows "when docs are open".

**Cause:** the Slides view's narrow layouts (rail compacted at 900px; filmstrip and rail along the bottom at
720px) were `@media` queries, so they followed the *window's* width. With the side bar open on a 1000px
window the view is only 720px wide, and the layout never adapted.

**Fix** (branch `fix/slides-narrow-with-sidebar`): the view is a size container
(`container: slides / inline-size`) and both layouts are `@container slides` queries. They now follow the
space the view really has, and change as the side bar opens and closes.

## How it was run

`make dev` + `make dev-share`, the Lantern review show on slide 4 (the release notes, a Markdown doc), the side
bar open, in the headless shell at five window widths. Measured the view, the filmstrip, the slide and the rail.

## Results

| Window | View | Before: filmstrip / slide / rail | After: filmstrip / slide / rail | |
|---|---|---|---|---|
| 1400 | 1120 | 199 / 844 / 76 | 200 / 844 / 76 | unchanged, as it should be |
| 1100 | 820 | 199 / 576 / 76 | 200 / 576 / 44 | rail compacted |
| 1000 | 720 | 199 / **444** / 76 | along the bottom; slide **720** | fixed |
| 820 (side bar slides over) | 820 | 199 / 576 / 44 | 200 / 576 / 44 | unchanged |
| 420 (phone) | 420 | along the bottom | along the bottom | unchanged |

No console errors. `tests/test_artefacts_slides.py` passed.

| Before (1000px, side bar open) | After |
|---|---|
| ![before](before-1000.png) | ![after](after-1000.png) |
