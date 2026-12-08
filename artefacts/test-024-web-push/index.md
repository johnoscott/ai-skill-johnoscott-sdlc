# Test: Web Push banners (024), built locally

Banners for new changes on the owner's devices, also with the viewer closed: the CLI queues what each command
records in the bucket's outbox, the Worker sends it once a minute (encrypted and signed, as Web Push requires), and
the viewer's service worker shows it. Built and tested locally, then put live on the owner's word ("go live with push", 2026-12-09): `setup push --yes` and the viewer uploaded, both read back.

## How it was run

1. **Tests** (`tests/test_artefacts_push.py`, 16, through `tests/push_run.mjs` and the real Worker under node).
2. **In the headless shell**, against `make dev-share` (the real Worker on localhost, with the cron run every
   minute) and `make dev` (no Worker). It can't subscribe to a real push service, so the banners themselves wait
   for the owner's browsers.

## Results

| Check | Expected | Got |
|---|---|---|
| Encryption | byte for byte RFC 8291's worked example | matches |
| A message sent to a device | decrypts with that device's keys | yes |
| VAPID signature | verifies with the site's public key, for the push service's origin | yes |
| Push addresses | only browsers' push services (Apple, Google, Mozilla, Microsoft), https | others refused |
| The minute's run | one push per device; a repeat sent once; day-old files dropped; "only publishes" skips a move; a gone device (410) removed; the outbox emptied | yes |
| `publish --all` of three | one outbox file, one summary push "3 published", opening the project's Feed | yes, end to end |
| A push that can't be queued | the publish succeeds, with a note | yes |
| No `push` on the target | nothing queued | nothing |
| `setup push` | says what first; `--yes` deploys the one-minute schedule and HOST; `--off` removes it | yes |
| `worker --yes` later | keeps the schedule | yes |
| `/_push` | the owner only (a share's sign-in is refused); writes same-site only; keys and devices never served as files | yes |
| `push status` | devices by name, never their push addresses | yes |
| Settings in `make dev-share` | Web Push mode; the device list with "publishes only"; remove works | yes (screenshot) |
| Settings in `make dev` | 023's page banners, no service worker, no errors | yes |
| The service worker | no fetch handler: nothing cached | yes |

**All pass**; the full suite is 268, lint clean.

![Settings with a device listed, in make dev-share](push-settings.png)

## Still to do (needs the owner)

- **Chrome on the Mac, locally:** in `make dev-share`, turn on Notification banners, Send a test; close the
  viewer, `make share ARGS='publish <id>'`, a banner within a minute, clicking it opens the event.
- **Live, on the owner's devices:** Safari and Chrome on the Mac, and the iPhone's Home Screen app (signing in
  once there).

## Going live (2026-12-09)

| Check | Got |
|---|---|
| `setup push --yes` | the Worker redeployed with the one-minute schedule |
| The viewer, `app.js` and `sw.js` | live copies identical to the source |
| `/_push` and `/_push/vapid.json` without a sign-in | sent to Cloudflare's sign-in |
| The site and the fun share | unchanged |
| `push status` | on, no devices yet |
