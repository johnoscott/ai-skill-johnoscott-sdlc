# Test 027: sharing slide shows

Feature 027 (backlog 026.B1, issue #41): a slide show shared as a link or with named people, live or a snapshot, opened
view-only by the recipient; **Pin this version**; `artefacts.py slides list|show` and `share --slides`.

Run on 2026-12-10, on the feature branch, before going live. Nothing here touched the live site.

## How it was run

1. **Automated tests** (`uv run pytest -q`): the real Worker (`tests/worker_run.mjs`) over a folder bucket, and the
   CLI against it. Nine new tests in `tests/test_artefacts_slides.py`.
2. **In a browser**: `make dev` (the preview, with the viewer from `src/`) and `make dev-share` (the real Worker on
   :8796 over it), driven in the headless shell through the Chrome DevTools Protocol. The owner signed in with the
   local owner link. The recipient was a fresh browser profile opening the share link. The slide show was made from
   the five Lantern demo artefacts (`artefacts/demo/`).

## Results

| Check | How | Result |
|---|---|---|
| A live share shows the show's slides in its order, follows edits at once | Worker test: an owner PUT between two `_info` reads in one run | pass |
| Snapshot keeps the list as it was, ignoring edits and the show's deletion | Worker test | pass |
| Unpublished slides and other shows stay out (index, feed, `_info`, pages) | Worker test | pass |
| A pinned slide opens that version under `_v/`, only that one; moving the pin moves it | Worker test | pass |
| Deleting the show ends its live shares; restoring brings them back; snapshots go on | Worker test | pass |
| Refused: unknown, malformed or deleted show; no published slide; hide on a show share | Worker test | pass |
| A people share of a show: `/_for/_/?view=slides&show=…`, its `_info`, a pin, others 403 | Worker test | pass |
| `slides list`, `slides show` (states, pins, shares), `--json` before or after | CLI test | pass |
| `share --slides` (by id or title), `--dry-run`, `--snapshot`; the panel's shares listed and relinked by the CLI | CLI test | pass |
| The whole suite, and ruff | `uv run pytest -q`, `uv run ruff check .` | 291 passed; clean |
| The owner's head has **Share** right of Slideshow | headless, signed in as the owner | pass ([screenshot](owner-head.png)) |
| **Pin**: a pin on the thumbnail, "pinned 581f6c6" in the caption, a toast with Undo | headless | pass |
| Share opens the panel on the show; "See what it shows" lists 5 slides in order, the pin marked; "Make the link" | headless | pass ([screenshot](owner-panel.png)) |
| The link lands on the show in Slides, "Shared with you" banner, "shared with you · view only" | fresh profile | pass ([screenshot](recipient.png)) |
| Recipient: no Add, Undo, Redo, Remove, Pin, Star, Share or Delete; the title is plain text; Delete does nothing | fresh profile | pass |
| Recipient: Picture/Live kept in their own browser only; another artefact's page is 404 | fresh profile | pass |
| Recipient presents: 1 / 5, → to 2 / 5 | fresh profile | pass |
| Revoked while presenting (`make share ARGS='shares revoke …'`): the presentation closes, "This share has ended" | fresh profile, revoked 8 s in | pass |
| Owner deletes a shared show: the toast says its live shares end too; the panel says "show deleted"; Undo restores it | headless, owner | pass |
| No console errors in any run | the driver's log | none |

**Found and fixed along the way:** the Shares panel showed its "Emails" row while "Anyone with the link" was chosen
(a `hidden` row kept its grid layout; an older bug, from 025).

## Not yet checked

- The live site, after the Worker and viewer are updated there on the owner's word, opened on another device.
- A people share in the browser through the stand-in Access (covered by a Worker test only).

## Live (2026-12-10, on the owner's word)

| Step | Result |
|---|---|
| `artefacts.py worker --yes` | deployed |
| `artefacts.py viewer` | already current: the trial record's publish had uploaded the 027 viewer (built from commit 950060c) |
| The live viewer has 027's code | yes |
| `setup smoke --yes` | ok |
| `/_owner/collections` without a sign-in | 302 to the sign-in |
| The catalog's indexes | 3 groups, 10 projects, 55 artefacts in this project: all there |

Still to check by the owner: a show shared from the Mac, opened read-only on another device and presented there, and
a pinned slide holding its version after a republish.
