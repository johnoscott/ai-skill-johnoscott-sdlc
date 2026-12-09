# Backlog

Controlled backlog of deferred / someday-maybe work, managed via the **`/sdlc:backlog`** skill.

**Rules (do not break — the `/backlog` skill enforces these):**

- Each item is numbered **`NNN.Bx`** — `NNN` is the feature (`changes/NNN-*`) that **instigated**
  it; `Bx` is a per-feature backlog sequence (`B1`, `B2`, …).
- New items are **always appended to the END** of the _Items_ list — never reordered or inserted.
- Status is a checkbox: `- [ ]` = **TODO**, `- [x]` = **DONE**. Items are **never deleted** — closing
  flips the box and appends ` — DONE YYYY-MM-DD`, leaving the item in place for history.

## Items

- [ ] **000.B1** — Arbitrary metadata on artefacts: a free-form `meta:` map per artefact in `artefacts.yaml` (e.g. `status: draft`, `owner: ux`), carried into the published record, searchable in the viewer, and each key offered as a timeline Tracks dimension with its values as filter pills ([#2](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/2)) (from artefacts-timeline-board, after the tracks feature)
- [ ] **000.B2** — Better examples in the artefact templates (page, slides, mockup-lofi, mockup-hifi): realistic content that shows what each is for and how to fill it in, instead of placeholders ([#3](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/3)) (from artefacts-timeline-board, after the templates)
- [x] **000.B3** — Redesign the artefacts viewer to use the page width in List, Thumbnails and Carousel; a left sidebar with a navigation tree; in List, drop the Folder column and show each folder as a subgroup heading over its rows. Design from the example look the user will provide ([#4](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/4)) (from artefacts-timeline-board, after the templates) — DONE 2026-12-07
- [ ] **018.B1** — Make local hosting discoverable: an agent asked to show artefacts locally hand-rolled a gallery and `http.server` instead of `publish <id>|--all --dry-run --preview` (the real build: viewer, thumbnails, index pages, publish checks). Put a "Preview locally" section near the top of the artefacts skill (and in its description) that says to use it whenever someone wants to see or show an artefact before publishing, never a home-made server; say what it needs (a ledger, committed content) and what to do without them; consider a preview of uncommitted work, so a build can be shown before committing ([#13](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/13)) (from feature/018-i12-CHILD-REPO-ARTEFACTS-LEDGER, after a session on the iso repos hand-rolled its own server)
- [ ] **019.B1** — `open` serves a folder target itself: start `serve` in the background (or reuse a running one) and open the viewer, instead of sending the user to run `serve` ([#19](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/19)) (from feature/019-i17-AGENT-SEARCH-SYNTAX, both agent-trial runs)
- [ ] **025.B1** — Artefact groups: a sidebar on the right allows any combination of artefacts or folders containing artefacts (including exclusions) to be created, saved and shared ([#33](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/33)) (from feature/025-i29-SHARING-PART-2)
- [ ] **024.B1** — Web Push on iPhone: the Safari-tab text, the Home Screen app (sign in once, permission, a lock-screen banner opening the event), and permission still there after a week of pushes ([#35](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/35)) (from feature/024-i32-WEB-PUSH, shipped on the Mac evidence)
- [ ] **000.B4** — Install handles Claude Code built-in name clashes: when the build has a skill named like a built-in (plain `/ship` in the `claude` build), offer to set `"skillOverrides": {"ship-local": "off"}` in the scope's settings (merged like the hook; `--yield-builtins` / `--no-yield-builtins`, asked when interactive; uninstall removes it only if install added it); `sdlc doctor` reports the clash; the install-prompt artefact mentions it. Also find out why "Not loaded: your /ship" appeared with only the plugin build (`/sdlc:ship`) installed ([#37](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/37)) (from main, the owner saw the warning after the install-prompt artefact)
