# Test: the page count's strip of thumbnails (038), locally

## How it was run

The local preview (`make dev`, 55 artefacts) in the headless shell, closed after each run, 1400×700: the List,
its 21st artefact's page opened, the count hovered, the 4th thumbnail clicked. The viewer tests (45 pass, one new).

## Results

| Check | Got | |
|---|---|---|
| Hover the count | the strip under the bar: "List · 21 of 55", 55 thumbnails (55 images), the 21st outlined and centred | pass |
| Click the 4th | its page in place: 4 / 55, the strip gone | pass |
| Errors in the console | none | pass |

![The strip](strip.png)

Not live yet: the viewer goes to the site when the owner asks.
