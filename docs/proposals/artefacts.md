# Proposal: `artefacts` — publish from git, to your own storage

**Status:** proposal, 2026-12-04; built since, and the build differs in places (no R2 API token or AWS tools step;
Cloudflare Access sign-in is the optional `setup sso`; no `sdlc doctor` checks). For how a site is set up today,
read section 0 of `src/skills/artefacts/SKILL.md` and the user guide; this page is kept as the record of the design.

## The problem

Every agent vendor now offers its own way to publish a page: claude.ai artifacts, and others in
their own form. Each one ties the published thing to that vendor's account. The content lives in
their service rather than in your repo, the link breaks if you change vendor, and the history is
theirs rather than your git history. This repo already has examples: the board page and CONCEPTS
were heading for vendor artifact URLs.

## The rule

> **An artefact is a file under source control, published from a commit, to storage you own.**

- **The source is always local and committed.** An HTML page (with its assets), a markdown
  document or a PDF lives in the repo. Publishing records the git commit it came from, and a
  publish refuses uncommitted content.
- **The storage is yours.** A bucket you control (Cloudflare R2 or AWS S3), reached with your own
  credentials. No vendor account is involved.
- **The state is in the repo too.** What was published, where, when, from which commit and with
  what content hash, kept as an append-only log under git.
- **The agent's default changes.** When asked to "publish" or "share" a page, the agent writes it
  under `artefacts/` and runs `/sdlc:artefacts publish`, not the vendor's own publishing service.

## Layout in a repo

```
artefacts/                         at the ledger root; the canonical home of every artefact
  artefacts.yaml                   declarations: one entry per artefact (edited by the skill)
  publish-log.jsonl                append-only history, written by the script; current state = last entry per id
  concepts/                        one folder per artefact (a folder, so a page can carry its assets)
    index.html
    img/diagram.svg
  123-player-design/               a feature's artefact: id prefixed with the feature number
    index.md
changes/123-PLAYER/
  artefacts/
    player-design -> ../../../artefacts/123-player-design      relative symlink: the feature's view
```

**Why artefacts are stored in `artefacts/` and linked from the feature folder:** `ship` archives
`changes/NNN-*`, so anything stored there moves. An artefact's published address must stay
stable, so it lives in `artefacts/`. The feature folder holds a symlink, which keeps the feature's
own view complete. The id prefix and the `feature:` field record the link in both directions.
`artefacts.py link` recreates any symlink an archive move breaks, and `sdlc doctor` reports broken
ones. On a filesystem without symlinks (some Windows checkouts), the feature folder gets a small
`ARTEFACTS.md` listing the links instead.

### `artefacts.yaml`

```yaml
defaults:
  target: r2-private              # a target name from the targets config (below)
artefacts:
  concepts:
    title: SDLC skill pack — concepts
    source: artefacts/concepts/   # a folder (index.html/index.md) or a single file
    kind: html                    # html | md (rendered to html, raw .md kept beside it) | pdf
    visibility: private           # private (signed-in or signed link only) | unlisted | public
  123-player-design:
    title: Player design
    source: artefacts/123-player-design/
    kind: md
    feature: 123
```

### `publish-log.jsonl` (one line per publish, never rewritten)

```json
{"id":"concepts","at":"2026-12-04T02:10:00Z","action":"publish","target":"r2-private","commit":"9f8e7d6","content_sha256":"5c1e…","key":"concepts/9f8e7d6/","url":"https://artefacts.example.com/concepts/","by":"claude"}
```

**The content hash makes publishing idempotent.** Publishing unchanged content is a no-op and
logs nothing. Each version is uploaded once under its own commit (`_v/<address>/<commit>/`) and
kept forever, and the artefact's address holds a copy of the current one. So every past version
keeps its own URL, and **rollback** copies an earlier version back to the address (see "Many
projects in one target").

## Targets (where artefacts go)

Targets are configured **per user**, because the storage and credentials are yours rather than the
repo's. A repo names a target, and never holds a secret.

```yaml
# ~/.config/sdlc/artefacts.yaml   (a repo may override `default` in artefacts/artefacts.yaml)
default: r2-private
targets:
  r2-private:
    backend: cloudflare-r2
    bucket: artefacts
    base_url: https://artefacts.example.com     # a custom domain on the bucket, behind Cloudflare Access
    auth: wrangler                              # use wrangler's credentials (or env: CLOUDFLARE_API_TOKEN)
  s3-work:
    backend: s3
    bucket: my-artefacts
    region: ap-southeast-2
    profile: work                               # an AWS CLI profile
    base_url: https://dxxxx.cloudfront.net
  local:
    backend: dir                                # a plain folder; used by the tests
    path: ~/artefacts-out
```

**Backends.** Each backend is a small module in the script, with the same four operations: put a
folder, copy a version to current, delete a current copy, and make a signed link (plus `list`,
which only `reindex` needs).

| Backend | Upload | "Private" means | Signed links (`share --ttl`) |
|---|---|---|---|
| `cloudflare-r2` | `wrangler r2 object put` (uses wrangler's login) | the bucket's custom domain sits behind **Cloudflare Access**, so only people you allow can sign in | R2's S3-compatible API presigns links, which needs an R2 API token (access key) rather than wrangler's login |
| `s3` | `aws s3 sync --profile …` | private bucket + CloudFront | `aws s3 presign` / CloudFront signed URLs |
| `dir` | copy | n/a | n/a |

## Many projects in one target

You will publish from many repos over the years, usually into **one** bucket and domain. So every
object key comes from a **layout template**, and every repo carries a fixed **project** name.

```yaml
# ~/.config/sdlc/artefacts.yaml
targets:
  r2-private:
    backend: cloudflare-r2
    bucket: artefacts
    base_url: https://artefacts.example.com
    layout: "{project}/{id}"            # the default; see below for others
    keep_versions: 0                    # 0 (the default) = keep every version forever; nothing ever expires
    lock: indefinite                    # versions under _v/ can't be deleted or overwritten (an R2 bucket lock)
```

```yaml
# artefacts/artefacts.yaml, in each repo
project: sdlc-skill-pack     # set ONCE at init (proposed from the git remote's repo name), then never derived again,
                             # so renaming or moving the repo doesn't move its published addresses
group: johnoscott            # optional: fills {group} in a layout (a client, a workspace, a year …)
```

**Placeholders:** `{project}`, `{group}`, `{id}`, `{feature}` (when the artefact belongs to one) and
`{year}` (the year of first publish, then frozen). For example:

| Layout | Address | Suits |
|---|---|---|
| `{project}/{id}` (default) | `…/sdlc-skill-pack/concepts/` | one owner, many repos |
| `{group}/{project}/{id}` | `…/clientA/portal/design-review/` | clients or teams, each with its own access policy |
| `{project}/{feature}/{id}` | `…/player/123/design/` | grouping by feature |

**What a layout produces in the bucket**, for each artefact address `A`:

```
_v/A/<commit>/…      every published version, under ONE prefix, so a single lock rule covers them all
A/…                  the current version: a copy of the newest _v/A/<commit>/ (served as the address)
A/_/                 the artefact's node in the viewer: its versions, and what each version is
A/_/index.json       id, title, kind, feature, current commit, and every version
                     (commit, subject, content hash, published-at, by, size)
<node>/_/            every level above A (root, group, project) has a viewer node too
<node>/_/index.json  the node's children: sub-nodes and artefacts, with titles and current versions
_viewer/             the viewer itself: one static app, loaded by every node's _/index.html
```

**Nothing expires, by default:**
- `keep_versions: 0` keeps every version, and setup adds **no lifecycle rules**.
- Setup offers an **R2 bucket lock with indefinite retention** on `_v/`
  (`wrangler r2 bucket lock add <bucket> versions _v/ --retention-indefinite`). Once it's on, no
  version can be deleted or overwritten, by the script, by a mistake, or by anyone with bucket
  access. Only the current copies at `A/` stay replaceable, which is what publish and rollback
  need.
- **What this means for `unpublish`:** it removes the current copy and marks the artefact
  unpublished in its node, but **locked versions stay in the bucket**. That's the point of the
  lock. A version can only be removed by deleting the lock rule first, on purpose, in the
  dashboard.
- **Versions can be retrieved from the bucket alone.** Every version's metadata is in its node's
  `_/index.json`, inside the bucket, and the viewer reads it. Anyone with access can find, open
  and compare every version without git or the repo. Git stays the source; the bucket is a
  complete, self-describing copy of everything published.

**The bucket can't be listed, so publish keeps the nodes up to date.** `wrangler r2 object` has
`get`, `put` and `delete` but no `list`, and a static page can't list a bucket either. So each
publish updates the `_/index.json` of the artefact and of every node above it
(read → merge → write). `artefacts.py reindex` rebuilds every node from the bucket's contents; it
needs bucket listing, so it uses the R2 S3 API (the optional R2 API token from setup step 6).

- **Plain bucket hosting needs no Worker.** R2 can't redirect, so "current" is a copy of the
  newest version rather than a pointer. Rollback copies an older version back to `A/`. A Worker
  can come later for redirects or live listing; the layout doesn't change.

## The viewer

Every node in the hierarchy has the viewer at the same place: **`<node>/_/`**.

| URL | Shows |
|---|---|
| `https://artefacts.example.com/_/` | every project (or group) on this target |
| `…/clientA/_/` | that group's projects |
| `…/clientA/portal/_/` | the project's artefacts: title, kind, feature, last published, current commit |
| `…/clientA/portal/design-review/_/` | one artefact: a preview of the current version, and **every version** |
| `…/clientA/portal/design-review/` | the artefact itself (its current version), unchanged |

- **It's a static app.** It's one HTML and JS bundle at `_viewer/`, uploaded and versioned by
  `artefacts.py` like anything else. Each node's `_/index.html` is a tiny stub that loads it,
  pointing at that node's `index.json`. It has no server, no Worker and no build step, and the
  same Cloudflare Access sign-in protects it along with everything else.
- **On an artefact's node:**
  - a breadcrumb back up the hierarchy;
  - the version list (date, commit, commit subject, who published it, size, "current" badge);
  - opening any version at its own fixed URL (`_v/A/<commit>/`);
  - comparing two versions side by side (rendered), or as a text diff for markdown;
  - a download of the raw source (`.md`, `.pdf`) and a copy-link button;
  - a signed time-limited link, when an R2 API token is configured.
- **"Each node" also means each repo's view of itself.** `/sdlc:artefacts open [id]` opens the
  current repo's project node (or one artefact's node) in the browser.
- **The viewer is overridable.** A target can set `viewer: none` (no `_/` pages are written), or
  `viewer: <path>` to use a custom bundle instead of the default.
- **Access can be scoped by path.** A Cloudflare Access application can cover a path prefix, so
  with `{group}/…` each client or team can have its own sign-in policy on the same domain.
- **Each target has one owner per layout.** A repo can switch to a different target in its own
  `artefacts.yaml` (e.g. one client's work in their own bucket). The catalog is per target, so
  nothing gets mixed up.
- **Changing the layout or project name later:** `artefacts.py relocate --to "{group}/{project}/{id}"`
  copies every current artefact to its new address, leaves a small HTML redirect page at the old
  one, and logs the move.

## First use: onboarding

> **Changed 2026-12-04:** the user does nothing in the Cloudflare dashboard beyond approving wrangler's
> login. Privacy is a Worker with signed links (steps 4b–6), not Cloudflare Access. Older mentions of
> Access elsewhere in this document describe the first design.

The first time `/sdlc:artefacts` runs, it notices what's missing (no user config, no target, or
no `artefacts/` in the repo) and runs **setup** before anything else. Setup can also be run on
purpose (`/sdlc:artefacts setup`), and it's safe to re-run. Each step **checks first** and skips
what's already done, so an interrupted setup resumes where it stopped.

The **skill** asks the questions and the **script** does and verifies each step
(`artefacts.py setup <step> --json`, which reports what it found and what it needs).

| # | Step | Checks / does | Asks you |
|---|---|---|---|
| 1 | **Tools** | `wrangler` / `aws` on PATH and their versions | which backend, if both are present (defaults to whichever is logged in) |
| 2 | **Login** | `wrangler whoami` (or `aws sts get-caller-identity`); if it fails, prints the one command to run (`! wrangler login`) and stops | which account, if there are several |
| 3 | **Bucket** | lists the buckets | pick one, or create one: shows the exact `wrangler r2 bucket create <name>` and runs it only after you confirm |
| 4 | **Domain** | `wrangler r2 bucket domain list`; adds one with `wrangler r2 bucket domain add` | the hostname, and its zone |
| 4b | **Index** | a Worker on the hostname (`sdlc-artefacts-<bucket>`, route `<host>/*`) reads the bucket and serves `a/b/` from `a/b/index.html`; R2 alone serves objects, not folders. Checked with a probe page under `_sdlc/` | confirm the deploy |
| 5 | **Access** (private) | a signing key is made and kept in the **macOS Keychain** (a 0600 key file elsewhere), given to the Worker with `wrangler secret put`, and the Worker refuses every request without a signed link. The check must see the Worker's own 401; **anything else (a 404, or Cloudflare's bot block, error 1010) counts as OPEN** | confirm. Nothing in the Cloudflare dashboard: wrangler's login has no Access or zone-rules scope, so Cloudflare Access was dropped in favour of the Worker |
| 6 | **Signed links** | `signin` opens a link for the whole target in the browser (a cookie keeps you signed in); `share <id> --ttl 7d` makes an expiring link to one artefact, its versions and viewer. Rotating the key revokes every link | — |
| 6b | **Retention** | lists the bucket's lock and lifecycle rules; proposes an indefinite lock on `_v/` and no expiry | confirm the lock (recommended). Without it, nothing expires either, but versions could still be deleted by hand |
| 7 | **Smoke test** | publishes `_sdlc/check-<random>/index.html`, reads it back through wrangler, checks the domain refuses an unsigned request, then deletes it | — |
| 8 | **Save** | writes `~/.config/sdlc/artefacts.yaml` (targets, default, layout) with `verified:` and the date for each step | the layout, showing the table above with your project's addresses |
| 9 | **This repo** | creates `artefacts/` and `artefacts.yaml` (`project`, `group`), and the feature symlinks if a feature is open | the project name (proposed from the git remote) |
| 10 | **Use ours** (optional) | adds the rules section; for Claude Code, the deny entries (`--own-artefacts`) | whether to deny the vendor's publishing tools |

- **Nothing outward-facing happens without a yes.** Creating a bucket, attaching a domain, and the
  smoke test each say what they will do and wait for confirmation.
- **Setup runs once per user and once per repo.** Steps 1–8 run once per machine/user. A new
  repo needs only step 9, and step 10 if wanted.
- **`sdlc doctor` re-checks steps 2, 5 and 7** for every configured target. An expired login or a
  domain that has lost its Access protection shows up as an error with the fix.

## The skill and its script

**`/sdlc:artefacts`**

```
/sdlc:artefacts setup                   first-use onboarding (runs by itself when something is missing)
/sdlc:artefacts                         status: each artefact's current version, unpublished changes, broken links
/sdlc:artefacts new <id> [--feature NNN] [--kind html|md|pdf]   create the folder, the declaration and the feature symlink
/sdlc:artefacts publish <id> [--target T]    commit check → upload → set current → append to the log
/sdlc:artefacts share <id> [--ttl 7d]        a time-limited signed link (prints it; logs that a link was made, never the link itself)
/sdlc:artefacts open [id]                    open this project's viewer node (or one artefact's) in the browser
/sdlc:artefacts versions <id>                list the versions held in the bucket (reads the node, not git)
/sdlc:artefacts rollback <id> <commit>       copy an earlier version back to current
/sdlc:artefacts unpublish <id>               remove the current copy; locked versions stay in the bucket
/sdlc:artefacts reindex                      rebuild every viewer node from the bucket (needs the R2 API token)
/sdlc:artefacts link                         recreate the feature symlinks
```

**`artefacts.py`** is a uv script bundled inside the skill, using the same `scripts:` mechanism as
`board.py`. Markdown renders with `markdown-it-py` and a plain template. No vendor SDKs: the
backends call the `wrangler` and `aws` CLIs you already have.

## Changing the vendor default ("use ours")

There are three layers. Each is opt-in through `sdlc install --own-artefacts`, and each one
lives in `vendors.py`:

1. **The rules file, for every vendor.** `sdlc install` adds a marked section to
   `CLAUDE.md`/`AGENTS.md`: "To publish or share a page, write it under `artefacts/` and use
   `{%cmd artefacts%}`. Do not use the agent vendor's own publishing service." This is soft
   guidance, and it is the only layer Codex, Cursor and Antigravity need, since they have no
   built-in publishing service.
2. **Claude Code permissions (the firm layer).** A `permissions.deny` entry for the vendor's
   publishing tools (today `mcp__claude-artifacts__publish_version`, `…publish_files`,
   `…edit_version`), merged into `settings.json` and removed on uninstall, the same way the hook
   entry is. Reading existing artifacts stays allowed.
3. **Optional: a `PreToolUse` hook** that blocks those tools with a message saying where to go
   instead ("use /sdlc:artefacts publish <id>"). A hook gives a better explanation than a plain
   deny.

`sdlc doctor` checks the layers: the rules section is present, the deny entries are in place,
the target is configured, and the credentials work (`wrangler whoami`).

## Board and artefacts together

`board/out/board.html` is declared as an artefact (`id: board`). A board tick renders it and runs
`artefacts publish board`, so the work-tracks page stops depending on a vendor URL.

## Found while writing this

- **wrangler** (Homebrew, 4.136.3) is logged in as of 2026-12-04. R2 is reachable, and the
  account has **no buckets yet**. The login can write Workers and Pages and only read zones, so it
  can't configure Cloudflare Access; that's why onboarding step 5 is a guided dashboard step. No
  Cloudflare or wrangler **Claude Code plugin** is installed, only the wrangler CLI.
- Signed links on R2 need an **R2 API token** (S3 access key and secret), which wrangler's OAuth
  login doesn't provide. Without one, "private" relies on Cloudflare Access on the custom domain.

## Decided

- **Artefacts run unrestricted (2026-12-04).** The viewer's preview and compare iframes are not sandboxed,
  and the Worker sends no Content-Security-Policy, so an artefact's own scripts run with full access on
  the artefacts domain. That's the owner's choice, made knowing that such a script could read other
  artefacts with the viewer's sign-in. Don't add a sandbox or CSP without asking.

## Open questions

1. **How is "private" enforced?** A Cloudflare Access-protected domain (people sign in, best for a
   team), or signed links only (no sign-in, links expire)? Recommendation: Access for `private`,
   signed links for `share`.
2. **Where do artefacts live?** Canonical in `artefacts/` with symlinks from `changes/` (proposed),
   or the other way round? The other way breaks published addresses whenever `ship` archives a
   feature.
3. **Should the Claude Code deny be on by default** in `--own-artefacts`, or should it start with
   the rules section only?
4. **How should markdown be published?** Rendered HTML only, or HTML plus the raw `.md` beside it
   (proposed)?
5. **What's the default layout?** `{project}/{id}`, or `{group}/{project}/{id}` from the start,
   which costs nothing now and allows per-client Access policies later?
6. **What should the bucket and hostname be called?** e.g. `artefacts` and `artefacts.<your-domain>`.

## Changed 2026-12-04: pages in feature folders, nested index pages

Built from deck-factory's request (its `changes/000-INDEX/ARTEFACTS.*`, 68 pages across current and
archived features):

- **`adopt`** registers pages where they live in `changes/NNN-*/` (no copy, no starter): by path, from an
  index file, or every feature (`--all-features`). Safe to repeat. A folder holding `index.html` or more
  than one page is one artefact; any other page is one, with the files it links to.
- **Identity, not location.** An adopted artefact is the feature's issue (`-iM-` in the folder name),
  else its leading token, plus the path inside the feature. Archive moves and renumbers are found again
  (by identity, else git's renames); the address never changes, and a move is recorded (`moves`, a
  `move` log entry), not a new version. `000-*` folders are never features; two committed copies fail.
- **Symlinks** are followed only to committed files in the same repo. What a page then lacks (a file
  outside its folder, or not committed) is an error from `check` (see self-contained artefacts below),
  and publishing refuses it.
- **`publish --all | --changed [--dry-run]`**: one at a time, non-zero only on a real failure. The dry run
  lists files and bytes, for the owner's yes before a first bulk publish (retention keeps everything).
- **`--dry-run --preview`**: the same publish into a temporary folder, served on localhost until stopped
  (then deleted), so the owner sees the pages and index before saying yes. The target, the registry and
  the log are untouched; links between artefacts use the real target's layout.
- **Self-contained artefacts** (the owner's rule, after deck-factory's pages loaded the app's stylesheet
  and icons from a nested repo): anything of ours a page depends on is a snapshot copied into it; pinned
  third-party URLs are allowed with a warning. `check` finds what leaves an artefact, from the markup and
  by loading each page in headless Chrome (its own requests only, from Chrome's net log, with outside
  hosts unresolvable). `publish` refuses errors, and the dry run marks them `blocked`. `vendor` copies
  the files in from their repo at a pinned commit (default: the last one on or before the page's own)
  into `_deps/<repo>@<sha>/` and rewrites the references. A missing file is an error, never a fallback.
  - **What counts as a load.** A URL that appears only in a script counts only if the loaded page
    requests it. Namespace URIs (`http://www.w3.org/…`) and `preconnect`/`dns-prefetch` hints never
    count. Imports resolve from the importing module's folder.
  - **A file artefact's files** also include committed files beside the page that its scripts name by a
    bare path, and those the loaded page fetches.
  - **Folders scripts build paths from.** For a prefix like `ROOT = '../../repo/app/dozable/'`, only the
    subfolders the scripts name below it, plus what the page load fetched, are copied. A whole repo is
    refused (its root, `Package.swift`, `package.json`, `.github/`, …). Source code is never copied
    unless fetched. Over 5 MB needs `--allow-large`.
  - **Bundles and stray strings.** Strings in bundles already inside the artefact (`vendor/`, `lib/`,
    `*.min.js`) aren't read. A path that only a script mentions and that exists nowhere is a warning.
  - **Moved pages.** A page that was moved (archived) resolves its `../` paths from where git says it
    was first added.
  - **Unpinnable outside URLs** (Google Fonts) are fetched with what their CSS names into
    `_deps/web/<host>/…`. URL, fetch time and sha256 are recorded.
  - **npm** (`--npm REF=PKG@X.Y.Z[/file]`): taken from a `node_modules` copy at exactly that version,
    else the registry with its integrity hash checked. The module and its relative imports go into
    `_deps/npm/<pkg>@<ver>/`. Another package imported is an error.
  - `vendor` takes several pages per call. Everything it pins is recorded in `_deps/snapshot.json`.
- **A folder named outright** (`adopt …/artefacts/02-show`) is one folder artefact even when its pages
  sit in subfolders (the rounds of a study). Its generated entry lists every page by subfolder, in
  natural order, with titles; `.md` notes are rendered beside themselves. Pages inside a folder artefact
  are never registered on their own. Ids leave out a leading `artefacts/` (`i666-01-stations`).
- **`urls`**: URL and viewer by id and by repo path.
- **Tags** (`tags:` per artefact; `tag`, `tags`, `adopt --tag`, `--tag` filters): kept in each record
  and folder summary. A tag change is a `retag`, not a version. The viewer shows chips, a tag bar per
  folder page and `#tag` search, kept in `?q=` so a filtered view can be linked.
- **The viewer's index pages nest**: every artefact below a node, placed by `location` (where its files
  live now), in collapsible folders; the list view gains a Folder column; search covers the subtree.
- **`created` per artefact**, kept in `artefacts.yaml` so it survives moves, rewrites and republishing.
  - Set by `adopt` from git (the first commit that added the files, `--follow` for a file, the earliest
    commit under a folder) and by `new` (now). `publish` fills in a missing one (not on a dry run).
  - `created <id> [DATE] [--auto]` shows, sets or recomputes it. DATE is ISO 8601: a date stays a date;
    a time without a zone is UTC.
  - It goes into each record and folder summary beside `made`; a change updates the record with no new
    version.
- **The list view's folder bar**: a path (All / … ) and chips for the folders one level down (with
  counts; a lone top folder is looked through). A chip narrows the flat list to its subtree; folders that
  are nodes link to their own page. `?in=label|label` in the address.
- **`viewer`** updates a target's `_viewer/` pages alone (compared by their hash; `--dry-run` says
  whether it would), for a viewer-only change, with no publish.
- **A Timeline view**, the fourth after Thumbnails, List and Carousel. Artefacts are placed by `created`,
  or by `made` (the current version's commit date) with a toggle (`?by=made`). Both are kept in each
  record, version and folder summary, and backfilled on the next publish with no new version.
  - It takes the whole page: a one-line heading, then the timeline to the window's edges.
  - Card layouts (title beside, the default, with 220 to 320px for the text and no divider; title below;
    pictures only) and a thumbnail-size slider (28 to 220px, default 44),
    remembered and linkable (`?lay=`, `?size=`). The card's size comes from these; the rows from the
    card's size (as many as fit, spread to fill), so a smaller size means more rows and narrower cards.
  - A calendar behind the cards, after the company projects' town timeline (month and year lines "in
    three strengths, as on the ground"): year, month, week and day lines, alternate months shaded, and
    the names along the edge. Hour ticks on the axis only once days are wide.
  - Today and Day / Week / Month buttons (keys T, D, W, M): the axis is extended to now (so a stretch
    since the last artefact collapses into a break like any other) with a Today line; the span buttons
    set the scale so a day, week or month (30.44 days) fills the view, about the middle.
  - Zooms by click (a cluster, Fit, `+` `−`, Today, the spans) glide over 0.42s: the scale on a log curve and the middle
    time together, ease in-out, the layout redrawn each frame; a wheel stops a glide; Reduce Motion
    jumps straight there.
  - Rows each side of the axis. A card takes the free
    row nearest the axis, sides alternating, so close cards interleave; a cluster forms only when every
    row is taken (a fanned stack, a count and a span). A click zooms in, and a cluster made at one
    moment opens as a sheet. Identical times always share a cluster. The fit is kept on resize until
    the user zooms.
  - Empty stretches longer than about five cards collapse into a marked break showing their length. Its
    length on screen is fixed, and the scale for fitting is found by bisection, since breaks make length
    non-linear in scale.
  - Horizontal: the wheel and pinch zoom around the pointer; drag, a sideways swipe or Shift + wheel
    pans. Vertical swaps the wheel's roles (the wheel pans along time; sideways, Shift + wheel or pinch
    zooms), so it scrolls like a page. Drag pans in both, and a click opens on release only if the
    pointer didn't travel.
  - Clicking a card opens a full-page preview: ← → step through time, and Esc closes the preview, then
    the sheet, then full screen.
  - Horizontal or vertical, remembered; `?view=timeline&dir=v` in a link.
  - Lessons taken from the company projects' timelines: time breaks for bursty history, visible when
    time is distorted; wheel-zoom and drag-pan; click on release; overlays above the expanded view; and
    Esc in a fixed order.
- chrome-headless-shell works as `SDLC_CHROME` with the current flags (checked: `--headless=new`,
  `--headless` and none all render).

## Changed 2026-12-05: Cloudflare Access sign-in

Signed links were awkward on a second machine: the key, or a link printed in a terminal, had to be carried
across. Cloudflare Access adds its own sign-in in front of the hostname, so any device can sign in with an
emailed one-time code.

- **Onboarding makes the two Access applications; the owner only authorises it.** Wrangler's login
  can't manage Access. So `setup sso --yes` opens Cloudflare's token page through a template URL, with
  `access` edit and `access_acct` read already ticked, scoped to the account. The owner clicks Create
  token and Copy. The script picks the token up from the clipboard, verifies it, keeps it in the keychain
  and clears the clipboard. Through the API it then makes or updates two Access applications:
  - one for the hostname, allowing the owner's Cloudflare login email, with a one-month session;
  - one for the path `_share`, set to Bypass.

  The email goes only to Cloudflare, the owner's own account. `--how` prints the manual dashboard steps.
- **`setup sso --team --aud --yes`** redeploys the Worker with `ACCESS_TEAM` and `ACCESS_AUD`. It then
  checks that the site redirects to the team's sign-in and that `/_share/` reaches the Worker. The
  result is kept as `sso` on the target, with a `verified.sso` date.
- **The Worker checks Access's own token** (`Cf-Access-Jwt-Assertion`, or the `CF_Authorization`
  cookie). It must be RS256, signed by one of the team's published keys (cached for an hour, refetched
  for an unknown key id), for this AUD, from this team, and unexpired. A request that reaches the Worker
  some other way is still refused.
- **Share links move under `/_share/<scope>/?t=`.** The token is checked, kept in a cookie for `/_share`
  only, and only its scope is served, from the bucket path without the prefix. Viewer pages link
  relatively, so they work there.
- **`signin` opens the site.** The signing key is still used for share links, and owner links keep working
  where Access isn't set up.

