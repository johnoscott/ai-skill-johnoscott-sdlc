# Test 031: a notification click on an artefact's page

The bug (the owner, 2026-12-11): an artefact's own page was open, and a notification was clicked. The whole viewer
then appeared inside that page's preview frame.

**The cause:** the service worker's `notificationclick` looked for a window on the site to show the change in.
An artefact page's `<iframe>` is on the same origin, so `clients.matchAll` returns it as a window client too, and
`navigate()` loaded the viewer into it.

**The fix** (031, commit eba1395): only whole tabs and windows are used (`frameType !== "nested"`). It picks the
one in front, else one showing the viewer, else it opens a new window.

## How to test

1. Reload the Artefacts app once (⌘R), so it picks up the new service worker (viewer of 2026-12-11, 08:54).
2. Open any artefact's own page, so its preview frame shows.
3. Wait for the banner about this artefact, published for this test, and click it.
4. Expected: the whole window shows the viewer's Feed at this artefact. The preview frame is never replaced.

## Results

| Run | Result |
|---|---|
| A text check that the click ignores nested frames (`tests/test_artefacts.py`) | pass |
| The owner clicks the banner with an artefact page open (live viewer of 2026-12-11 08:54) | pass: "it works now" |
