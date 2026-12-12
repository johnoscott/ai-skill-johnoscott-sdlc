# Test: fixes (034), locally

Small viewer fixes after 033. Checked on the local preview (`make dev`) in the headless shell, which is closed after
each run.

## 1. No width grabbers in the top bar while the preview is full width

The owner: "dont show the with grabbers in the top navigation strip if the page width toggle is turned off".
The bar's grabbers now show only while the preview is at the document width.

| Step (1600×700, an artefact's page) | The bar's grabbers | |
|---|---|---|
| Opened with the preview at full width | not shown (`display: none`) | pass |
| The width button: document width | shown on hover again | pass |
| The width button: full width | not shown | pass |
| The viewer tests | 41 pass | pass |

Not live yet: the viewer goes to the site when the owner asks.
