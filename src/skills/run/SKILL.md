---
name: run
description: Build and relaunch the development app. Use when the user invokes {%cmd run%}.
display_name: Run App
short_description: Build and relaunch the development app
default_prompt: Use {%cmd run%} to build and relaunch the app.
manual: false
---

Build (incremental debug) and relaunch an app. Sessions run from the workspace root, but every
`make dev`-style target lives in a child repo — default to the private dev app below unless told
otherwise.

**Default:** `cd repo/app/codecks && make dev` — Deckosaurus Dev (`Codeck`), kills any running
instance, opens the new build. Same repo also has `make termisaur-dev` (Termisaur — terminal-only
decks; the Core-only flavor).

**New public app:** `cd repo/app/deckosaurus && make dev` (`com.deckosaurus.mac`).

**Safety rule — never relaunch an app you did not start:** in the PRIMARY checkout, `make dev`
ALWAYS builds that repo's primary instance. To build an isolated instance, run `make dev` FROM a
slot worktree whose `.instance-token` `make slot` wrote. Report the result — on success just say
"launched"; on build failure show the errors.
