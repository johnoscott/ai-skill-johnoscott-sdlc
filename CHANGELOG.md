# Changelog

What each feature gave the pack, newest first. Features 001–012 were recorded retrospectively on 2026-12-07.

## 042 Linux publish fixes — 2026-12-24

Found publishing from a Linux box (the switchboard bot Cheto):
- A headless browser that hangs is stopped with every process it started, and temporary folders never fail on
  cleanup, so a stuck thumbnail or page check no longer kills the publish.
- A thumbnail that can't be made is skipped (the next publish fills it in), instead of stopping the publish halfway.
- A stopped publish can run again: version files it already wrote are left as they are (the bucket's lock refused a
  rewrite), and the record is written last; a record left by an older interrupted publish is finished on the rerun
  (folder pages, log, feed).
- The skill says how to install a `chrome-headless-shell`, that `wrangler` must be on `PATH` and that a dry run reads
  the bucket. Two browser tests skip where no browser can load a page; a setup test stubs the right login check.

## 041 Setup agent — 2026-12-24

- `artefacts.py setup agent` says what to hand another agent so it can publish with a Cloudflare API token limited to
  R2 (Workers R2 Storage: Edit, this account only) instead of a `wrangler login`: the token page with that permission
  ticked, the account id, the target's settings (`--export FILE`), what the token can and can't do.
- `setup agent --check [--yes]`, on the agent's machine, proves it can publish: the settings, wrangler, the token
  (asked of Cloudflare), a read of the bucket, a write outside the kept versions with `--yes`, and (advice only)
  whether it can make thumbnails, with how to install a headless shell.

## 040 Preview temp cleanup — 2026-12-14

- A preview (`publish --preview` without `--into`) deletes its temporary copy however it is stopped — Ctrl-C, a stopped
  background task, SIGTERM or SIGHUP, while building or serving — and the next preview removes copies left by one that was
  killed outright (each records its process), so they no longer pile up in the temporary folder.

## 039 Stable build stamp — 2026-12-14

- With uncommitted changes, a build stamps a viewer with when its changed files were last written instead of the
  time of the build, so two builds of the same edits agree and the install tests no longer fail at random.

## 038 Page count strip — 2026-12-13

- On an artefact's page, resting on the ‹ n / N › count shows a strip of tiny thumbnails of every artefact in the
  view it was opened from, the current one marked; a click jumps there.

## 037 Artefact page bar fixes — 2026-12-13

- An unpublished artefact's page no longer shows "nullnullnullnull" in its top bar.
- The top bar keeps room for its right-hand buttons (‹ n / N ›, Add to slide show, Share…), so the count no longer
  wraps or overlaps the document column.

## 036 Carousel start and place — 2026-12-13

- The carousel opens on the **newest** artefact of its context (the page, or the chosen folder, search, Starred or
  Deleted) instead of the first in folder order, and keeps the one shown in the address (`?at=`), so a reload or
  a link comes back to it.

## 035 Scope pills — 2026-12-13

- **What narrows the views shows in the search box**: the page (a project or folder that isn't the site's root)
  and the chosen folder as orange pills, All Starred and All Deleted as accent pills; each pill's × clears it (the
  page's × opens the whole site in the same view).
- A project's folder tree starts "Everything in <project>", and a page with none of your stars says how many are
  starred elsewhere on the site, with a link to them.

## 034 Fixes — 2026-12-13

- An artefact's page shows no document-width grabbers in its top bar while the preview is at full width.

## 033 Artefact page redesign — 2026-12-12

- **An artefact's own page is a full-height preview**, with everything else (description, files, versions, compare,
  inspector) in a **Details** tab; `#details` in the address opens there.
- **The top bar**: Back and the path on the left; a centred document column with the title at its left edge and
  the tabs, the preview's light/dark and width buttons and expand at its right; ‹ n / N › and the share buttons on
  the right. Labels fold away as the window narrows.
- **‹ › and ← →** step through the artefacts of the view the page was opened from, in its order, swapping the page
  in place (no reload, no light/dark flash); Back returns to the view.
- **The preview's own theme** (light or dark, or follow the viewer) and **width** (the window, or the document
  width: at most the column's width, centred). Grabbers set the document width (in the bar on hover; at the
  preview's edges after resting 300 ms); ⌥-click on the width button or a double-click on a grabber cycles 720,
  900 and 1200px. All remembered in the browser.

## 032 Install records, and Codex out of agy's sight — 2026-12-11

- **Codex installs into `.codex/skills/`** (`~/.codex/skills/` at user scope), which Codex reads and Antigravity
  doesn't, so agy never shows the pack twice beside its plugin. A re-install moves a Codex install made in
  `.agents/skills/`, keeping locally edited files; `doctor` points to it.
- **A hook-only install makes no skills folder**: its record sits beside the hook script. A re-install moves an old
  record and removes the empty folder, so it no longer blocks a Codex install or trips skill-folder checks.
- `status`, `doctor` and `uninstall` find an install's record wherever it is.

## 031 Fixes — 2026-12-11

- **The artefacts viewer:** clicking a notification while an artefact's own page was open no longer opens the whole
  viewer inside that page's preview frame. The service worker now uses only whole tabs and windows.

## 030 Google Antigravity (agy) as a first-class target — 2026-12-11

- **`antigravity-plugin`**: the pack as an agy plugin (`~/.gemini/config/plugins/sdlc/`, switched on in
  `~/.gemini/config/config.json`), so every skill is `/sdlc:<skill>` as in Claude Code and agy's own `/plan`
  (Planning Mode) can't take the pack's. It carries the pack's agy rules (`rules/AGENTS.md`: start in the project
  folder, sandbox off and yolo, check pushes) and passes `agy plugin validate --strict`.
- **History hooks per project, never machine-wide**: `sdlc install … --scope project --hook --no-skills` installs
  only the Stop hook into one repo (agy: `.agents/hooks.json`; Claude Code: `.claude/settings.json`). The agy plugin
  carries no hook.
- **The hook reads agy**: its transcript steps (`USER_INPUT`, `PLANNER_RESPONSE`), with turns told apart by step,
  since agy's `executionNum` is always 0. Claude Code's slash commands are now logged as the prompt typed.
- **Long skills split for agy**, which reads only a skill's first 24,000 bytes: the artefacts skill's agy build is
  in parts that it lists.
- **`{%term X%}`**: "run `X` in your own terminal"; only Claude Code builds mention `! X`.
- **Warnings** from `install` and `doctor`: a plain agy install whose `plan` loses to Planning Mode, the plain
  install beside the plugin, a Codex copy in `.agents/skills/` that agy would load, the plugin switched off.
- **Docs**: the agy support page, with how agy compares with Claude Code, and a trial record (deck-factory
  clone G re-checked it in its clone).

## 029 A self-documenting docs site — 2026-12-10

- **A welcome page leads the public site**: what the pack is, each of the viewer's views with a link into it (the
  feed of everything, cards, list, carousel, timeline, slides), things to try (present the sample slide show,
  compare versions, a pinned slide, dark mode), what's on the site, and how the site is made.
- **`featured:` in `site.yaml`**: the artefact that leads Home's showcase on the site, whatever changed since.

## 028 A public docs site on GitHub Pages — 2026-12-10

- **A public site of chosen artefacts**: `artefacts/site.yaml` picks them (ids, patterns, folders), with the site's
  title, an intro and slide shows to ship with it. `artefacts.py site list|build|preview` (`make site`) builds a
  static, read-only copy and serves it locally as GitHub Pages will.
- **Its history**: every version the publish log records, each built from its own commit at the time it was
  published, so the timeline, the feed and version compare work on the site.
- **The viewer in site mode**: the site's own name, stars kept in the browser, view-only slide shows (step
  through, the grid, present, pinned versions); no sign-in, sharing, owner panel or notifications.
- **Deploys itself**: a GitHub Actions workflow builds the site on each pull request and deploys it from `main`.
- **`artefacts.py title <id> "…"`**: change an artefact's title without editing `artefacts.yaml`.
- **More Lantern demos**: a PDF station guide, a picture-tour slideshow and second versions of the app mockups,
  wireframes and ridership chart.
- **Fixed**: the deprecated positional `maxsplit` (Python 3.13). `SDLC_CHROME_ARGS` passes extra flags to Chrome
  (`--no-sandbox` on CI runners).

## 027 Sharing slide shows — 2026-12-10

- **Share a slide show**: **Share**, beside Slideshow, sends a show as a link or to named people. **Live** by
  default (your later edits, order and name reach them), or "only the slides there now" (a snapshot of the list).
- **A view-only recipient**: the link opens the show in the Slides view — step through, the grid, zoom, shape,
  Picture/Live (their own) and present — with no editing, adding, pinning or sharing, and nothing else on the site.
- **Pin this version**: fixes a slide to the version it is at now, for presenting and for anyone it's shared with;
  the caption says when there's a newer one.
- **Ending it**: revoking ends a presentation within a step; deleting a show ends its live shares (Undo brings them
  back; snapshots go on); an unpublished slide drops out.
- **CLI**: `artefacts.py slides` / `slides show <id>`, and `share --slides <id or title> [--snapshot] [--to …]`.
- **Fixed**: the Shares panel showed its Emails row for "Anyone with the link".
- Five demo artefacts (Lantern, a made-up bike share) under `artefacts/demo/`.

## 026 Slides: slide shows of artefacts, and presenting — 2026-12-10

- **A Slides view** (⌘7) in the artefacts viewer, laid out as Google Slides: the show's name and **Slideshow ▾**
  above, a toolbar (add, undo/redo, zoom, 16:9 / 4:3 / Page, Live / Picture), numbered slides down the left (drag
  or ⌘↑/⌘↓ to reorder, a grid, fold away), the live page scaled to fit in the middle, tools down the right. A gallery
  of slide shows and a **Slide shows** section in the side bar.
- **Add to a slide show** on cards, List rows, Quick Look, the Carousel, the folder tree (a whole folder) and an
  artefact's own page; **Add** in the view picks with the search syntax.
- **Presenting**: full screen (the whole window where it can't), keys that work inside the slide's page too, a
  number then Enter, a black screen, swipe; unpublished and missing slides skipped. Links open a show on a slide,
  and `&present` offers to start it.
- **Kept once per site** for the owner: a new owner-only Worker endpoint, `/_owner/collections`
  (`_owner/collections.json`, never served as a file), merged per show with the later change winning; in the
  browser where there's no such Worker.
- Sharing a slide show, pinned slides and a `slides` command are backlog 026.B1 (#41).

## 016 Thumbnails in three sizes, light and dark — 2026-12-10

- Every thumbnail is made in three sizes (small, medium and large, WebP), plus a dark copy for any page that looks
  different in dark mode. The viewer shows the copy that matches its theme, swaps them all when the theme changes, and
  loads the size each place draws (small first, then larger as the size slider goes up).
- Dark copies follow the page as the viewer shows it: `prefers-color-scheme`, or the page's own `data-theme` switch.
  A page that names a poster image can name one for dark mode too:
  `<meta name="artefact:thumbnail" content="poster-dark.webp" media="(prefers-color-scheme: dark)">`.
- `thumb fill ID|--all|--published [--versions] [--redo] [--dry-run]` makes missing thumbnails (or all of them again)
  from the bucket, without new versions or Feed events. `--published` covers every project on the site, and the
  Feed's events get the new thumbnails too. Reads and uploads to R2 retry, and one failed artefact doesn't stop a batch.
- Pages whose animation never settles are shot after 3 s of real time instead of hanging.
- Quick Look opens full height and wider, and can be moved and resized (remembered in the browser). It no longer
  flashes white in dark mode.
- An Inspector at the foot of each artefact's page: every field of its record, and each version's thumbnails in
  each size and theme, with pixel size, bytes and when each was written (the Worker now sends `Last-Modified`).
- The viewer's version (its build time, e.g. `2026.12.09-2105`) in the status bar; hovering it shows the build,
  commit, content hash and when it reached the site, with **Check for updates**.
- Still to come (016.B1): thumbnails captured from the artefact's own page, a chosen cover, and `thumb add|list|cover|remove`.

## 024 Web Push: banners with the viewer closed — 2026-12-09

- The owner's devices get banners for new changes even with the viewer closed: each publish, move or delete queues them in the bucket, and the Worker sends them once a minute (several in one run make one summary). Clicking one opens that change in the Feed.
- Settings: the Notification banners switch subscribes this device; the devices are listed, with remove, Only publishes and Send a test. Where Web Push isn't available it falls back to 023's page banners.
- `setup push [--off]` turns it on for a site (says what first); `push status` lists the devices; every Worker redeploy keeps the schedule. `make dev-share` runs it locally.
- iPhone and iPad get banners in the Home Screen app; checking that is backlog 024.B1.

## 025 Sharing, part 2: who opened it, the owner's panel, shares for named people — 2026-12-09

- An access log per share: each opening and page viewed (time, page, a cut-down IP, country, browser; by email for people shares), kept 180 days and 2,000 entries; `shares log <s_id>`.
- The owner's Shares panel in the viewer (signed in through Cloudflare Access): make a share from an artefact or a folder, copy its link, hide or show what it covers, extend it, give it a new link, see who opened it, revoke or delete. A recipient sees a "Shared with you" banner, and "This share has ended" if it's revoked during the visit.
- Shares for named people: `share <id> --to <email>` (or "Only these people" in the panel). Each person signs in at `/_for/…` with a code emailed to them and sees what's shared with their email; such a share may last until revoked. `shares invite|uninvite`; `setup people` makes the sign-in once per site.
- `make dev-share` runs the real Worker locally, with a stand-in for Cloudflare's sign-in on `/_for`.

## 022 Sharing, part 1: shares as records — 2026-12-08

- `share <id>`, `share --path <folder>` (with `--hide`, `--snapshot`) and `share --everything`, each a recorded link with an expiry (at most 90 days) and `--versions` for earlier versions; `--dry-run` lists what it would show.
- `shares` lists and manages them: show, hide/unhide, extend, link, relink (a new link that ends the old), revoke (on the recipient's next request), delete.
- The Worker reads the share records on every shared request and cuts indexes, feed and metadata down to what a share shows; `_shares/` is never served. Share links made before 022 no longer work.
- Testing: the real Worker runs against a folder bucket in the tests, and locally with `make dev-share` (`make share ARGS=…`).
- Still to come (022.B1): the access log, the owner's Shares panel, shares for named people.

## 023 macOS banners and auto-refresh — 2026-12-08

- The viewer's **Settings** (⚙ beside the bell): **macOS banners** turn new feed events into system notifications (thumbnail, what happened, by whom) while the viewer isn't in front; clicking one shows the event in the Feed. Permission is asked once, on your click.
- **Auto-refresh** (on by default): new artefacts and changes appear without a reload, where you were; a new viewer version reloads the page when idle. Off, the status bar offers it.
- Closed-app notifications (Web Push) are still to come.

## 021 A safe feed rebuild — 2026-12-08

- `feed --rebuild` says what it keeps and drops (its dry run names the events the records can't make again); one that would drop events refuses without `--yes`. The replaced feed is kept and `feed --undo` puts it back. `feed --help` describes every flag; events also show their local time.
- The skill tells an agent to dry-run a rebuild and ask, never to copy a feed file by hand, and that the Feed shows new events live as cards.
- Page checks and thumbnails prefer a `chrome-headless-shell` (on `PATH` or in the usual caches) over the Chrome app; `SDLC_CHROME` still wins.
- From the agent trial's third run (24 of 25; prompt 25 lost 6 events to an unasked rebuild); the re-check passed 4 of 4.
- The Feed's List (shipped alongside, #23): centred with a timeline, controls that stay in view, Quick Look on every thumbnail.

## 020 The Feed and notifications — 2026-12-08

- The viewer's second view, **Feed** (⌘2): what happened, newest first, by day, as a List (three lines: what happened, the commit, the path and who) or Posts (one column, the thumbnail full width), each with its size on the slider; filters, Starred only, "new since your last visit", folded runs of publishes; Quick Look opens the version an event made.
- Notification cards with thumbnails arrive while the viewer is open (checked every minute); a bell counts what you haven't seen.
- Every command that changes the site writes its event to the project's `feed.json` (the newest 500), seeded from the records' history; `artefacts.py feed [--rebuild]`.
- Previews serve in-process: a taken port is a plain error, stopping a preview stops its server, and thumbnails no longer drop under load.

## 019 Agents search and manage artefacts on their own — 2026-12-08

- `artefacts.py search` takes the viewer's syntax (`name:`, `tag:`/`#`, `folder:`, `kind:`, `text:`, `desc:`, `file:`, `feature:`, `commit:`, `is:unpublished`/`is:deleted`, `after:`/`before:`, phrases, `-exclude`), locally and with `--published`.
- `adopt` registers any committed page, Markdown file, PDF or folder in place; a `git mv` is followed on the next publish; a first publish no longer writes into `artefacts.yaml`.
- `publish --changed` leaves never-published artefacts alone (`--include-new` adds them); publishing again content an earlier version holds makes that version current (`republished`), no copy.
- `unpublish` also removes the indexed text. New `delete` and `restore`: the viewer strikes deleted artefacts through where they stand, lists them in a side-bar Deleted area, and can hide them.
- The skill's description names the everyday questions; a "never by hand" table maps each request to its command; batches need a dry run and a yes.
- Tested by a fresh agent in a peer session: 14 pass, 5 partial, then 8 of 8 after the fixes (the trial is published as an artefact).

## 014 Search what artefacts say — 2026-12-07

- Each publish keeps the current version's text beside it (a page's visible and alt text, Markdown, a PDF's text); `publish --all` fills it in for artefacts published before, without new versions.
- The viewer's search matches inside the content too, with a snippet marking where.
- The search moved to a title bar, centred on the content, with the view tabs on its left. Focusing it lists recent searches; its "Search by" form writes Gmail-style queries: `name:`, `tag:`/`#`, `folder:`, `kind:`, `text:`, `desc:`, `file:`, `feature:`, `commit:`, `is:starred`, `after:`/`before:`, `"phrases"`, `-exclude`.
- The viewer's icons are Lucide's, inlined, replacing the text glyphs.
- `artefacts.py search "<words>" [--published] [--json]` lets agents find artefacts by what they say.

## 015 Stars that follow you — 2026-12-07

- Signed in, your stars follow you to every browser and device: the Worker keeps each person's stars in the bucket (`/_prefs`), merged so the later star or unstar wins; the browser keeps a copy for offline and local previews. Share links can't read or save them.
- `artefacts.py worker [--yes]` redeploys the site's Worker with this pack's code and the target's settings.

## 018 A child repo's own artefacts ledger — 2026-12-07

- In a workspace, a child repo whose `sdlc.yaml` says `artefacts: {ledger: here}` keeps its own artefacts: its registry and publish log live in the child, "committed" means committed in the child's git, and it publishes under its own project name (`<group>/<child>/<id>`), never colliding with the workspace's. The group page lists both.
- `sdlc doctor` accepts the `artefacts` key in `sdlc.yaml`.

## 017 Thumbnail controls: hover to enlarge, and Quick Look — 2026-12-07

- Small thumbnails (List, Home, the Carousel strip, Timeline cards) show a larger copy with their title after a short hover.
- Larger thumbnails (Cards; List and Home with the size turned up) have a Quick Look button: the artefact live over three quarters of the window, stepping with ← → / ↑ ↓ through the list as the view shows it, without flashing.
- Space opens and closes Quick Look on the focused or picked item, as in Finder; it's in the address (`?look=`) and the browser history.
- On touch screens, no hover copies, and the button is always shown.

## 013 The artefact page in the VS Code look, and artefacts in the file tree — 2026-12-07

- An artefact's own page: a top bar with Back (to the view you came from) and the breadcrumbs, the status bar, VS Code headings, table and buttons.
- The folder tree can list artefacts as files with their type icons; a click selects one in the current view, hover gives ↗ and copy-link. Folder rows open and close like VS Code's explorer, with expand-all / collapse-all on hover.
- The side bar's head (☰, name, search) is always shown; the side bar is resizable; the activity bar is gone; Thumbnails is renamed Cards.
- Keys: ⌘1–⌘5 for the views, ⌘F to search, ⌘\ for the side bar; holding ⌘ shows them.
- Home's hero steps through the last ten changes by itself, with a timer line, play / pause and hover-to-show.
- All Starred narrows every view to the starred artefacts; a tag click chooses one tag, Shift-click adds, ✕ clears.
- Cards: Details (Thumbnail / Name / Details), Group by (Folder / None / Tag / Day), Sort by (shared with the List). The List: Group by Folder / None / Tag / Day.
- The Carousel's title, description and date sit above the live preview.

### Fixed

- A publish from an older installed pack no longer reverts a newer live viewer: viewer copies carry a build stamp, a later-built viewer is kept (`viewer --force` overrides), and `viewer` reads the upload back.
- `ledger.py where` prints no YAML anchors.

## 012 A generic pack: any git repo, or a workspace of repos — 2026-12-06

- `ledger.py`: shape, next number, sync, status, gate, archive, bump, configured commands and hooks.
- An optional `sdlc.yaml`; examples in `docs/examples/`, including deck-factory's.
- The skills rewritten without project facts; fleet, graduate and promote returned to deck-factory; the importer retired.
- `sdlc doctor` checks `sdlc.yaml` and its hooks.
- Design: `docs/proposals/generic.md`.

## 011 Fixes from deck-factory's pilot of the pack — 2026-12-06

- Only the outward skills (feature, ship, quick) are user-only, so agents can run the rest.
- Re-import from deck-factory main (the 900 ruling); old command-file names become skill references; `make import-check` (both retired in 012).
- `board migrate`; `artefacts check` without setup; a repo's own page rules win.
- diary: an agent running it on its own pushes only on the default branch with the owner's word; never a branch with no upstream.

## 010 The viewer redesign: full width, side bar tree, VS Code look, Home — 2026-12-06

- Thumbnails and List use the full width; a side bar with search, the folder tree and tags; choosing a folder narrows every view; List groups rows under folder headings.
- The VS Code look: Light+/Dark+, activity bar, side bar sections, tabs, breadcrumbs, status bar.
- Home: a dashboard with the latest change as a hero and recent changes grouped by day.
- Stars pin artefacts; a size slider per view, remembered in local storage.

## 009 Templates for new artefacts in the project's house style — 2026-12-06

- `add --template page|slides|mockup-lofi|mockup-hifi`, styled by the project's `artefacts/house.css` (`restyle` takes the current one).
- A thumbnail protocol: a page loaded with `?thumb` settles into its thumbnail state.
- Four template demos (tag `template`) and the guide's templates section.
- Follow-up in the backlog: 000.B2, better examples (#3).

## 008 This repo's own artefacts: screenshots and the user guide — 2026-12-06

- 31 screenshots of the viewer with commentary (descriptions), under `artefacts/screenshots/`.
- The user guide in markdown and illustrated HTML, under `artefacts/user-guide/`; published, with the publish log committed.

## 007 The viewer as an installable web app; descriptions — 2026-12-06

- A web app manifest, icons and theme colour; no service worker and no `?v=`, because `_viewer/` is served no-cache.
- A description per artefact (`describe`), published with it, shown across the viewer and searchable.

## 006 Artefacts that stand alone: check and vendor — 2026-12-06

- `check`: from the markup and by loading each page in headless Chrome; `publish` refuses what fails. It needs no setup and takes any page in the repo.
- `vendor`: snapshots what a page loads (repo files at a pinned commit, web fonts, npm modules at an exact version) into `_deps/`, named by their bytes, reused on re-vendor.
- Links to a page that is its own artefact go to its published copy.
- Tags, and the viewer's `#tag` search.

## 005 Sign in with Cloudflare Access; share links — 2026-12-05

- `setup sso`: the Access applications are made by the skill; the owner only authorises a token.
- Share links under `/_share`.

## 004 The viewer's zoomable Timeline — 2026-12-06

- A zoomable calendar timeline (years → days), horizontal or vertical, using the whole page; size slider and three card layouts; clusters that list their members.
- Today and Day/Week/Month zoom; a day's cluster opens a popup grid; popups are browser history; an isometric view.
- Tracks (swimlanes) by tags, group, group/project or kind, with filter pills.
- Phones: pinch zoom, momentum pan, settings behind ⚙.
- `created` dates: from git, a folder's earliest add followed through renames; grid and list sort by them.
- The timeline is the default view, opening on the last month, with named weeks.

## 003 The board: work tracks of milestones, rendered to a page — 2026-12-06

- `board.py`: tracks of milestones (done, now, next) in `board/*.md`, checked rules (times only from a record), edits that keep the files' layout, trusted checks, render to `board/out/board.html` and `STATUS.md`.
- Dates in a fixed day-month order whatever the locale; Antigravity's pixel mark for an Antigravity worker.
- `board migrate` brings an older tracks folder into `board/`.
- Design: `docs/proposals/board.md`.

## 002 Artefacts: publish committed files to the owner's own bucket — 2026-12-04

- `artefacts.py`: onboarding (`setup`), `add`, `publish` (every version kept, nothing expires), `history`, `share`, `adopt` (pages where they live in feature folders, following archive moves).
- The viewer at every node: Thumbnails, List and Carousel; dark mode; copy-link; full-height previews; nested index pages.
- `--own-artefacts`: the rule and deny list that make this skill the way to publish, not the vendor's service.
- `publish --all|--changed --dry-run --preview`.
- Design: `docs/proposals/artefacts.md`.

## 001 The skill pack: build per vendor, install into prefs — 2026-12-04

- Vendor-neutral sources in `src/`, rendered per vendor (Claude Code, Codex, Cursor, Antigravity) by `sdlc build`; template tags `{%cmd%}`, `{%skill%}`, `{%rules%}`, `{%if vendor%}`.
- `sdlc install|uninstall|status` at user or project scope, manifest-tracked so local edits are kept; the Stop hook merged into each vendor's hook config.
- The `claude-plugin` target with a configurable `--namespace` (`/sdlc:feature`), avoiding Claude Code's built-in `/ship`.
- `sdlc doctor`: install health, conflicts, repo readiness, tools.
- CONCEPTS.md and the illustrated CONCEPTS.html.
- The skills imported from deck-factory's workflow (later made generic in 012).
