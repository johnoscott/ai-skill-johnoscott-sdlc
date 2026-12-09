# Test: macOS banners and auto-refresh (023)

The owner, 2026-12-08: "web app notifications are not working. Also, the app should update itself if a new settings
section with an auto-refresh setting is on", then "yes i want macOS banners".

## The diagnosis first

In-page notifications were checked locally before any change: the viewer was opened, an event added to the feed
while it was open, and a card arrived with the bell counting 1. They work. What was missing had never been built:
system (macOS) notifications when the viewer isn't in front.

## How the new parts were run

In the local preview (`make dev`, the viewer linked to `src/`), with the pinned headless shell. The headless browser
can't show real system notifications, so a stand-in for `Notification` recorded each one the viewer made, and the
page was told it wasn't in front.

1. Opened ⚙ Settings.
2. Banners and auto-refresh on. While the page was open, a new artefact and its publish event were added to the
   preview's project index and feed, and the minute's check was triggered.
3. Auto-refresh off, then a new viewer version (its `app.js` changed) and the check.
4. Auto-refresh on, the same new viewer version, and no input for over a minute.

## Results

| Check | Expected | Got |
|---|---|---|
| ⚙ opens Settings | macOS banners and Auto-refresh | both, with their explanations |
| Permission shown | blocked in headless, with how to allow it | "Blocked: allow notifications for this site…" |
| A publish, viewer not in front | one banner: title, what, by whom, thumbnail | "Published: Brand-new artefact", "v1 · added while the page was open · by Johno Scott", its thumbnail |
| The same publish, in the page | a card, and the new artefact without a reload | 1 card; 39 → 40 artefacts |
| Auto-refresh off, new viewer | a status-bar note | "A new version of the viewer: reload" |
| Auto-refresh on, new viewer, idle | the page reloads itself | reloaded on the minute's check |

**All 6 pass.** Still for the owner: a real macOS banner from the installed app on the live site (it needs the
browser's permission, which only a person can give).

## Re-run: iPhone and iPad (2026-12-08)

The owner: "BUG: the notifications dont work in ios safari". The cause is a limit of iOS: a Safari tab can't ask
for notifications, and a Home Screen app shows them only from a service worker for a push. 023's banners can't
reach iOS, so the fix is Web Push (024). Meanwhile the switch is renamed and explains itself there.

| Check | Expected | Got |
|---|---|---|
| iPhone user agent, ⚙ | "Notification banners", switched off and greyed out, with the Home Screen and Web Push explanation | as expected |
| Mac, ⚙ | "Notification banners", usable | usable, with the permission state |
