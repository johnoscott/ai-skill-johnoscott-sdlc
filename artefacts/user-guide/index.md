# SDLC skill pack: user guide

A software development lifecycle (`feature → plan → loop → ship`) packaged as skills for coding agents.
You write the skills once, vendor-neutrally. The pack builds them for Claude Code, OpenAI Codex,
Cursor or Google Antigravity and installs them, for every project or for one repo.

This guide covers what's in the pack, how to install it, the everyday workflow, and the artefacts
site, where pages, documents and PDFs are published and browsed.

## 1. What you get

| Skill | What it does |
|---|---|
| `feature` | Starts a tracked feature: a branch, a change folder, a GitHub issue and a board entry. |
| `plan` | Writes the feature's implementation plan with its acceptance items. |
| `loop-prep`, `loop-next`, `loop-next-sub-branch` | Turn the plan into steps and work through them one at a time. |
| `ship` | Versions, opens the pull request, merges, archives the change folder and returns to main. |
| `quick` | The small-change loop: no issue or acceptance list, straight onto the release's branch. |
| `sync` | Brings a clone up to date the one sanctioned way, then names the next feature number. |
| `backlog`, `roadmap` | Keep deferred work and the strategic roadmap, each item linked to an issue. |
| `diary` | Adds a dated entry to `DIARY.md`, from recent activity or your own words. |
| `fleet`, `run`, `graduate`, `promote` | Worktrees and dev servers; build and relaunch the app; move code to a public repo; widen a release. |
| `board` | The work-tracks board: streams of work as milestones, rendered to a page. |
| `artefacts` | Publishes committed pages, documents and PDFs to your own storage, every version kept. |

Every workflow skill is **manual-only**: it runs when you invoke it, never on its own, because
skills push, tag and merge. `artefacts` and `board` can also be picked up from what you ask.

A **Stop hook** logs each turn into the feature's `HISTORY.md` and commits the ledger as work in
progress. It's on by default for one repo and off for every-project installs.

## 2. Install

You need `uv` and Python 3.10 or later.

```bash
uv sync --extra dev
uv run sdlc install -v claude --scope user        # Claude Code, every project: /feature …
uv run sdlc install -v claude-plugin --scope user # as a plugin: /sdlc:feature … (no name clashes)
uv run sdlc install -v antigravity-plugin --scope user          # Google Antigravity (agy): /sdlc:feature …
uv run sdlc install -v antigravity --scope project --project-dir ~/Developer/my-repo --hook --no-skills   # its history hook
uv run sdlc install -v codex --scope project --project-dir ~/Developer/my-repo
uv run sdlc status                                # what is installed where
uv run sdlc doctor --project-dir ~/Developer/my-repo
```

- **User or project.** `--scope user` installs for every project; `--scope project` for one repo.
- **The plugin.** Claude Code's own commands share one namespace with plain skills (a built-in
  `/ship`, for one). The plugin build names every skill `/<namespace>:<skill>`, so nothing collides.
  `--namespace` picks the name (default `sdlc`).
- **Google Antigravity (agy).** Use its plugin: agy's own `/plan` would otherwise win over the pack's.
  Start agy in the project folder. Claude Code and agy can share one project, with the same commands and one
  history. See [Google Antigravity (agy) and the SDLC pack](../antigravity-support/) for the details and how
  the two agents compare.
- **Safe re-installs.** Each install records a hash of every file it placed. Re-installing updates
  what you haven't touched and leaves your local edits alone unless you pass `--force`.
- **Check it.** `sdlc doctor` compares every install with a fresh build, finds conflicts and checks
  the repo, the board and the tools, with the exact command to fix each problem.
- Restart the agent (or reload its skills) after installing.

## 3. The everyday workflow

1. **Start**: `/feature my-change` creates `feature/NNN-my-change`, the folder `changes/NNN-my-change/`,
   an issue and a board entry.
2. **Plan**: `/plan` writes the plan and the acceptance items you'll check before shipping.
3. **Build**: work directly, or `/loop-prep` then `/loop-next` to take the plan one step at a time.
   The Stop hook keeps the history as you go.
4. **Ship**: `/ship` runs the gates, versions, opens and merges the pull request, archives the change
   folder and returns you to main.

Small fixes use `/quick` instead. Deferred ideas go to `/backlog add …`; when one is picked up,
`/feature <name> i<issue>` starts a feature from its issue.

## 4. Artefacts: publish and browse

`artefacts` publishes committed files (HTML pages, Markdown, PDFs) to your own bucket, for example
Cloudflare R2 behind your own domain. Every version is kept, and the site is private to you.

### Set up once

**What you need first:**
- a Cloudflare account with R2 turned on (once, in the dashboard);
- your domain as a zone on that account (the site is a subdomain of it, such as `artefacts.example.com`);
- `wrangler`, logged in (`wrangler login`);
- for thumbnails, a headless Chrome (`chrome-headless-shell`) or Chrome;
- for sign-in with a code by email, Zero Trust turned on in the dashboard (once, Free plan).

**Then run the skill and follow its onboarding.** `setup status` says what's done and what's next, and each step
says what it will do in your Cloudflare account before it does it:

| Step | What it makes |
|---|---|
| `target` | The site's name, bucket and hostname, in `~/.config/sdlc/artefacts.yaml` (no secrets). |
| `login` | Checks `wrangler` is logged in. |
| `bucket` | The R2 bucket. |
| `domain` | The hostname, attached to the bucket. |
| `index` | The Worker on the hostname, which serves folders and checks every request's sign-in. |
| `access` | The signing key (in your keychain, and the Worker's secret); the bucket's public address turned off. |
| `retention` | A lock that keeps every version for good. |
| `smoke` | A test write and read, and a check that the site refuses anyone not signed in. |
| `sso` *(optional, recommended)* | Sign-in with Cloudflare Access: a one-time code by email, on any device, for a month. You authorise one token; it sets up the rest. Share links still work for people without an account. |
| `people` *(optional, needs sso)* | Shares for named people, who sign in with a code to their email. |
| `push` *(optional, needs sso)* | Banners on your devices with the viewer closed; then turn on Notification banners in each device's Settings. |

The viewer appears with your first publish.

**Another computer.** Don't run the steps again there: copy the site's block from `~/.config/sdlc/artefacts.yaml`,
and `wrangler login`. With `sso` that's all. Without it, copy the signing key from your keychain too: running
`setup access` on a machine without the key makes a new one and ends every link already given out.

**After updating the pack**, `artefacts.py worker --yes` and `artefacts.py viewer` bring the live site's Worker and
viewer up to date (any publish updates the viewer too).

Then, once per repo: `artefacts.py init` names the project (from the git remote) and its group (the
remote's owner). Every published address is `<group>/<project>/<id>`, so check the names first.

In a workspace the artefacts live at the workspace's root. A child repo can keep its own instead: put
`artefacts: {ledger: here}` in the child's `sdlc.yaml` and run `init` there. It then publishes what's committed
in the child, under its own project name.

### Make and publish

| Command | What it does |
|---|---|
| `new <id> [--kind md\|html\|pdf]` | Starts an artefact in `artefacts/<id>/`. |
| `new <id> --template <name>` | Starts from a template: `page`, `slides`, `mockup-lofi` or `mockup-hifi`, in the project's house style. |
| `restyle <id>` | Takes the project's current house style (`artefacts/house.css`) into a template artefact. |
| `adopt <path…>` | Registers committed files where they already are: a page, Markdown, a PDF or a folder, anywhere in the repo (and pages in feature folders). Later moves (`git mv`) are followed. |
| `check [<id>]` | Tests that a page is self-contained, including what its scripts fetch. |
| `vendor <page>` | Copies what a page loads from outside it into the page, pinned. |
| `publish <id>` / `publish --changed [--dry-run]` | Publishes. Only committed content is ever published. `--changed` leaves alone artefacts never published (`--include-new` adds them). |
| `unpublish <id>` | Takes it off the site; it stays registered and every version is kept. |
| `delete <id> [--dry-run]` / `restore <id>` | Takes it off the site and out of the registry, into the viewer's Deleted area (versions kept, files in git left alone); `restore` brings it back, ready to publish. |
| `tag <id> <tag>…` | Tags show in the viewer and filter it (`#tag`). |
| `describe <id> "text"` | A description: commentary shown with the artefact and searchable. |
| `created <id> <date>` | Sets when it was created: where the timeline places it. |
| `share <id>` / `share --path <folder>` / `share --slides <show>` | A link that expires, for someone without an account; `--to <email>` shares with named people instead, who sign in with a code. `shares` lists, extends, narrows and revokes them, and shows who opened each. |
| `search "<words>" [--published]` | Finds artefacts by what they say: this repo's, or everything published. Takes the viewer's syntax (`name:`, `tag:`, `kind:pdf`, `after:2026-01-31`, `"a phrase"`, `-word`…). |

A content change makes a new version. A change of tags, description, place or date updates the
record without one.

### Templates, the house style and thumbnails

A template starts a page that already looks like the project's other artefacts. There's a single
page, a slideshow of images, lo-fi black-and-white wireframes and hi-fi mockups. Their colours and
type come from the project's own `artefacts/house.css`, written the first time and yours to change.
Each artefact keeps a copy, so a published page keeps its look. They follow light and dark mode.

Thumbnails are taken from `index.html?thumbnail`, with reduced motion, in three sizes: the viewer loads
the small one first and the large one where it draws them big. A page with a dark look (as house-style pages
have) gets a dark thumbnail too, which the viewer shows in dark mode. A page shows the
state to remember it by there: an animation at its end, a slideshow on its first slide, controls
hidden. A page can name an image instead with `<meta name="artefact:thumbnail" content="poster.png">`, and a
second one for dark mode with the same tag plus `media="(prefers-color-scheme: dark)"`. `thumb fill` makes
thumbnails that are missing (`--redo` makes them all again), and each artefact's page has an Inspector showing every
thumbnail and when it was made.

### The viewer

Every folder of the site has the same viewer, laid out like VS Code (in its Light+ and Dark+ themes):
a **side bar** with starred artefacts, a **folder tree** and the tags, under a head that is always shown:
the side-bar button (shows and hides the side bar, or ⌘\), the name and the search (⌘F or `/`); the views as tabs (⌘1–⌘7; hold ⌘ to see the keys on the page), and a status bar. Drag the side bar's edge to make it wider or narrower (double-click to reset). Choosing a folder narrows every view to what's in it; on a phone the
side bar slides over the page. The file icon in the Folders header lists the artefacts in the tree too,
as files with their type's icon. Clicking one selects it in the view you're in; hover its row for ↗ (its own
page) and a button that copies its link.

- **Home** (the default): the last ten changes as a hero that moves on by itself (thumbnails under it, a thin line timing the next
  slide, a play / pause button, and hovering a thumbnail shows its slide), a few figures, recent changes by day, and your
  starred artefacts. Star (☆) anything to pin it there and in the side bar. Signed in, your stars
  follow you to every browser and device; on a local preview they stay in the browser.
- **Feed** (⌘2): what happened, newest first, by day: each publish, rollback, move, tag change, description,
  unpublish, delete and restore, with who did it ("Johno Scott via claude-code"). **List** gives three lines a
  row (the title and what happened; the commit and its message; where it is); **Posts** shows one column of
  cards with the thumbnail full width. The size slider sets each. Filter by Published, Changed or Removed, or
  Starred only; the side bar's folder and the search narrow it too. A line marks what's new since your last
  visit, and Quick Look on an event opens the version it made. `artefacts.py feed` shows the same from a terminal.
- **Notifications**: while the viewer is open, anything published, moved or removed arrives within a minute as a
  card in the top right, with its thumbnail, **Open** and **Show in Feed**. A publish's card goes by itself after a
  few seconds; a removal's stays until you close it. The bell counts what you haven't seen in the Feed, and hides
  or shows the cards.
- **Deleted** artefacts stay where they were, struck through and dimmed. The side bar's **Deleted** section
  lists them, with **All Deleted** to see only those, and an eye button that hides them everywhere else.
  Search finds them with `is:deleted`.
- A **size slider** sets the thumbnail size in Home, Feed, Cards, List and the Carousel, each remembered.

- **Timeline** (the default). Artefacts placed in time over a calendar of months, weeks and days,
  opening on the last month with today near the right edge. The weeks around today are named (This
  week, Last week, 2 weeks ago …).
  - Zoom with the wheel, a pinch, `+` `−`, or Today / Day / Week / Month. **Fit** shows everything.
  - Cards sit in rows either side of the axis; close ones interleave, and only when the rows are full
    do they stack into a **cluster** with a count. A cluster spread over days zooms in. A cluster from
    one day opens as a **grid** over three quarters of the screen.
  - Empty stretches are shortened, marked with how long they were.
  - **Horizontal, vertical or isometric**, where the timeline is laid on the ground and each card
    stands on its own plot.
  - **Tracks** split it into swimlanes by tag, group, group / project or kind. The pills above filter
    them.
  - Card layouts (title below, title beside, pictures only) and a size slider trade detail for room.
- **Cards**: a grid of cards across the full width. **Details** shows the thumbnail only, with its name, or
  with all its details; **Group by** Folder (the repo's folders, nested), None,
  Tag or Day (the day each was created, newest first), and **Sort by** any of the List's columns (the two views share it); newest first to start with.
- **List**: sortable columns (name, file, current version, created, published). **Group by** Folder
  (each folder a heading over its rows), None, Tag (a heading per tag) or Day (the day each was created, newest first).
- **Carousel**: one artefact at a time, live and filling the window: its title and description above,
  previous / next and a strip of the rest below.
- **Slides** (⌘7): collect artefacts into a slide show and present it, laid out as Google Slides: the numbered
  slides down the left, the current one large in the middle (the live page at 16:9, 4:3 or filling the space, or its
  picture), a toolbar above and tools down the right. Add slides with the ▭ button on any card, row, Quick Look, a
  folder in the side bar (the whole folder) or an artefact's own page, or with **Add** in the view. Drag to reorder
  (⌘↑/⌘↓ too), Delete to remove, ⌘Z to undo. **Pin** fixes a slide to the version it is at now. Your slide shows
  are listed in the side bar, and kept on the site for every device you sign in on (in a local preview, in the
  browser). **Share** (beside Slideshow) sends one as a link or to named people: they open it view-only and can
  present it, and your later edits reach them unless you share "only the slides there now".

**Presenting.** **Slideshow** goes full screen from the current slide (▾ for from the beginning, or in a new
window). → or Space for the next slide, ← back, a number then Enter to jump, B for a black screen, Esc to leave;
swipe on a phone or tablet. Slides that aren't published are skipped.

An artefact's own page has its preview, files and every version kept, with **Back** to the index you
came from and the same status bar.

Clicking a card opens a full-page **preview**, with ← → to step through time. Popups are in the
address and in the browser's history, so **Back** or **Esc** closes only the top one, and a link
can open one.

Small thumbnails show a larger copy when you rest the mouse on them. Larger ones have a **Quick Look** button
(the eye): the artefact live over most of the window, with the view still behind it. ← → step through the
artefacts in the order the view shows them, and **Space** opens and closes it, as in Finder. Unlike the
preview, which steps through time, Quick Look follows the list in front of you. On a touch screen the button
is always shown and a tap opens it.

The search sits in the middle of the title bar. It finds words anywhere, including descriptions and what the
artefacts themselves say (pages, Markdown and PDFs), with a snippet showing where. Focus it to see your recent
searches. Its ▾ opens **Search by**, a form for searching one field at a time, which writes the query for you;
or type it, as in Gmail: `name:bob`, `tag:x` (or `#x`), `folder:`, `kind:pdf`, `text:` (content only), `desc:`,
`file:`, `feature:14`, `commit:`, `is:starred`, `after:2026-01-31`, `before:`, `"two words"`, and `-word` to
leave something out. In the side bar's Tags, a click
chooses one tag, Shift-click adds more, and ✕ clears them. The theme button
switches light and dark, and previews follow it.

### On a phone or tablet

Pinch zooms the timeline, not the page; a swipe pans it, and a flick carries on. On narrow screens
the settings fold behind the settings button so the timeline gets the height.

The site is an installable app: in Chrome choose **Install app** (or **Add to Home screen**). It
opens in its own window, with no browser tabs or address bar. Viewer updates arrive on the next
load, installed or not.

### An artefact's own page

Each artefact has a page with its description, tags, every version kept (with who published it and
from which commit), a side-by-side compare of any two versions, and copy buttons for its links.

### A public site (GitHub Pages)

Some artefacts can also go on a public site: the project's documentation, or a demo. `artefacts/site.yaml` says
which (by id, pattern or folder), with the site's title, an intro and any slide shows to ship with it.
`artefacts.py site preview` (or `make site`) builds it and serves it as GitHub Pages will; a GitHub Actions
workflow builds it on each pull request and deploys it from `main`. The site is the same viewer, read-only: every
version each page was published in, the timeline and the feed, and view-only slide shows; no sign-in, sharing or
notifications. Everything on it is public.

## 5. Where things live

```
src/        the source: skills, shared docs, scripts, the Stop hook. Edit here.
sdlc/       the build and install tool (sdlc build | install | uninstall | status | doctor)
dist/       build output (regenerated, not committed)
artefacts/  this repo's published artefacts and artefacts.yaml
tests/      render, install, hook and artefacts tests
```

Run the tests with `uv run pytest -q`.
