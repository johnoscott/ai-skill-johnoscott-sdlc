---
name: artefacts
description: Publish and share pages, documents and PDFs from files under source control to the user's own storage (e.g. a Cloudflare R2 bucket, private behind signed links), with every version kept and browsable. Use when the user invokes {%cmd artefacts%}, or asks to publish, share, version or roll back a page, document, report or PDF — instead of the agent vendor's own publishing service. Also use it for any question or change about this repo's artefacts, such as what artefacts there are and where they would be published, previewing one locally before publishing, finding one by what it says, tagging, moving, unpublishing, deleting or restoring one.
display_name: Artefacts
short_description: Publish committed files to your own storage, every version kept
default_prompt: Use {%cmd artefacts%} to publish this repo's artefacts to my own storage.
manual: false
scripts: [artefacts.py, artefacts_viewer, artefacts_worker, artefacts_templates]
---

Publish **artefacts** from this repo to storage the user owns. Usage: `{%cmd artefacts%}` (status),
`{%cmd artefacts%} setup`, `{%cmd artefacts%} new <id> [--feature NNN]`, `{%cmd artefacts%} adopt <path…>`,
`{%cmd artefacts%} check [id|path]`, `{%cmd artefacts%} vendor <page>`, `{%cmd artefacts%} tag <id> <tag>…`,
`{%cmd artefacts%} publish <id>|--all|--changed`, `{%cmd artefacts%} urls`,
`{%cmd artefacts%} versions <id>`, `{%cmd artefacts%} rollback <id> <commit>`, `{%cmd artefacts%} unpublish <id>`,
`{%cmd artefacts%} delete <id>`, `{%cmd artefacts%} restore <id>`,
`{%cmd artefacts%} open [id]`, `{%cmd artefacts%} signin`, `{%cmd artefacts%} share <id>|--path <folder> [--ttl 7d]`, `{%cmd artefacts%} shares`, `{%cmd artefacts%} link`, `{%cmd artefacts%} serve` (local targets), `{%cmd artefacts%} search "<words>"`, `{%cmd artefacts%} site list|build|preview`.

**The rule.** An artefact is a file or folder under `artefacts/` (at the ledger root: the workspace
root, or the repo), **published from a commit, to a bucket the user owns**. It is never published
through the agent vendor's own publishing or sharing service. When the user asks to "publish",
"share" or "put up" a page or document, write it under `artefacts/` and use this skill. **When the repo's
own rules put pages somewhere else** (e.g. `changes/NNN-*/` or `docs/pages/`), those rules win: leave the
pages there and register them in place with `adopt`, which records where each one lives.

**No repo here?** Don't stop to look for one, and don't make one. A file or folder that isn't in a git repo
(a download, a scratch folder, a workspace folder that isn't under git) is published with
`SCRIPT --json publish-file <path> [--title T] [--tag x] [--description "…"]`. It copies the file into the pack's own
scratch repo (`~/.config/sdlc/loose/`), commits it there and publishes it the usual way: checked, versioned, with
thumbnails. It goes to `<group>/loose/<id>`, the owner's "loose" project. Publishing the same path again adds a new
version of the same artefact. Another file with the same name gets its own id, or give one with `--id`. The group is
fixed on first use: the repo you're in, else the target's name, else `--group`. Inside a repo, use the normal flow
(`new` or `adopt`, commit, `publish`).

**A child repo with its own ledger.** In a workspace, a child repo whose own `sdlc.yaml` says
`artefacts: {ledger: here}` keeps its own artefacts: run from inside it, the script stops at the child instead
of the workspace. Its `artefacts/` (registry and publish log) is the child's, "committed" means committed in the
child's git, and `init` there names the project from the child's own remote, so its addresses
(`<group>/<child project>/<id>`) never collide with the workspace's; the group's index lists both. Only the
artefacts move: the child's feature ledger (`changes/`) is still the workspace's. The publish rules are the same,
and the publish log is committed in the child.

**The script.** Every action is done by `scripts/artefacts.py` in this skill's folder. Run it with
`uv run <this skill's folder>/scripts/artefacts.py <command>` from the repo, and add `--json` when you need to
read the result. Below, `SCRIPT` stands for that command. Never write to the bucket, the viewer
pages or `artefacts/publish-log.jsonl` any other way.

**Never edit `artefacts/artefacts.yaml` or the publish log by hand.** Every change has a command:

| The user wants | Do |
|---|---|
| to know what artefacts there are, and where they go | `SCRIPT status` (and `SCRIPT --json setup status` for the target) |
| a new page or document | `SCRIPT new <id> [--kind md\|html\|pdf] [--template …]`, write it, commit, `publish <id>` |
| an existing committed file or folder published as it is (a PDF, a page, Markdown, anywhere in the repo) | `SCRIPT adopt <path>`, commit, `publish <id>` |
| a file or folder that isn't in any git repo | `SCRIPT --json publish-file <path>` (above): no repo needed |
| to see it before publishing | commit, then `SCRIPT publish <id> --dry-run --preview` (or `--all`): never a home-made server |
| a tag or a description | `SCRIPT tag` / `SCRIPT describe`, commit, `publish <id>` (no new version) |
| a new title | `SCRIPT title <id> "…"`, commit, `publish <id>` (a new version where the title is in the page: Markdown, PDF) |
| a public site of some artefacts (GitHub Pages) | `artefacts/site.yaml`, then `SCRIPT site list` / `site preview`; a workflow deploys it (section 6) |
| it moved | `git mv` and commit: the next publish follows it (same address, no new version) |
| it off the site, kept registered | `SCRIPT unpublish <id>` |
| it gone | `SCRIPT delete <id>` (`--dry-run` first; run it when the user asked to delete that artefact, else ask): off the site and out of the registry, into the viewer's Deleted area, versions kept; its files in git stay (ask before `git rm`). `SCRIPT restore <id>` undoes it |
| to find one | `SCRIPT search '<words or fields>'` (below) |
| to let someone see an artefact or a folder | `SCRIPT share <id>` or `SCRIPT share --path <folder> --dry-run`, then share on a yes; `shares revoke <s_id>` to end it (section 5) |
| to know what slide shows there are, or share one | `SCRIPT slides` / `SCRIPT slides show <c_id>`; `SCRIPT share --slides <c_id> --dry-run`, then share on a yes (section 5) |
| to see who opened a share | `SCRIPT --json shares log <s_id>` (section 5) |
| to share with named people only | `SCRIPT share <id> --to <email>` (needs `setup people` once; section 5) |
| banners on the user's devices, also with the viewer closed | `SCRIPT setup push` (says what first; `--yes` on a yes), then Settings → Notification banners on each device; `SCRIPT --json push status` lists them |
| to know what happened lately | `SCRIPT feed` (the project's newest events, as the viewer's Feed shows them) |
| the feed made again (missing or wrong) | `SCRIPT feed --rebuild --dry-run` first: it says what a rebuild keeps and drops (the records don't keep tag and description changes, rollbacks, or earlier removals and republishes). Show that and rebuild only on the user's yes, with `--yes`. The replaced feed is kept: `SCRIPT feed --undo` puts it back. Never copy a feed file into the target by hand |

**Batches need a dry run and a yes.** Before `publish --all` or `publish --changed`, run it with `--dry-run`,
show the list, and publish only after the user says yes, unless they asked for exactly that batch in so many
words ("publish everything that changed"). `--changed` leaves alone artefacts never published (registered only
for a preview, say); `--include-new` adds them.

## 0. Setup, the first time (and whenever something is missing)

**`check` needs none of this:** `SCRIPT check <path>` says whether a page or folder is self-contained, for
any page in the repo, registered or not, with no target and no `artefacts.yaml`, or outside any repo (it checks a
throwaway copy); it writes nothing.

For everything else, run `SCRIPT --json setup status` first, every time. If `complete` is false, or `SCRIPT status` says there
is no `artefacts/artefacts.yaml`, do the setup below before anything else, then continue with what was asked.
Setup is safe to repeat: every step checks first and only acts on what is missing.

**What a site is made of**, so the user knows what they're agreeing to: an R2 bucket (the files, every version
kept); a custom domain on it; a Worker on the hostname (it serves folders, checks every request's sign-in, and
answers the viewer's own calls: stars, shares, push); the Worker's secrets (the signing key, and the Access
settings when sign-in is on); optionally two or three Cloudflare Access applications (sign-in) and a once-a-minute
schedule (push banners). The viewer's pages (`_viewer/`) arrive with the first publish. The user config,
`~/.config/sdlc/artefacts.yaml`, records the target and what's been set up; it holds no secrets.

**Before starting, check the user has** (say what's missing; don't install anything for them):
- a Cloudflare account with **R2 turned on** (Dashboard → R2: once per account, card on file, free tier);
- the domain they want **as a zone on that same account** (the hostname is a subdomain of it);
- `wrangler` installed{%if claude%} (`npm i -g wrangler`){%endif%} and logged in to that account;
- `uv` (the script brings its own Python packages; Python 3.10 or later);
- for thumbnails and `check`'s page loads: a `chrome-headless-shell` (preferred) or Chrome; PDF thumbnails need
  macOS (`qlmanage`); without them publishing still works, with icons for thumbnails;
- for `sso`: **Zero Trust turned on** in the dashboard (once, Free plan: choose a team name).

1. **A target** (once per user). If `setup status` shows no target, ask the user for the bucket name and
   hostname (suggest `artefacts` and `artefacts.<their domain>`) and the layout (default
   `{group}/{project}/{id}`), then:
   `SCRIPT setup target --name <short name> --backend cloudflare-r2 --bucket <bucket> --host <host> --default`
   **To try it first without a cloud account**, offer a local folder target instead:
   `SCRIPT setup target --name local --backend dir --path ~/artefacts-local --host localhost:8799 --default`.
   It needs no setup steps. The viewer needs http, so tell the user to run `SCRIPT serve` in a terminal of
   their own{%if claude%} (or `! SCRIPT serve &`){%endif%}, then open `http://localhost:8799/_/`.
   An R2 target can be added later and made the default; the local one stays for trials.
2. **Each step in order**: `login`, `bucket`, `domain`, `index`, `access`, `retention`, `smoke`:
   run `SCRIPT --json setup <step>`. These seven make `complete` true.
   - `"ok": true`: say so in one line and go on.
   - A `would_run` command: it is **outward-facing** (it creates a bucket, attaches a domain, deploys the
     Worker, sets its secret, locks versions, or writes a test object). Show the user the exact command and what
     it does, and **wait for a yes**. Only then run `SCRIPT --json setup <step> --yes`.
   - **login** fails: the user must run {%term wrangler login%}.
     Stop until they have. With several Cloudflare accounts, wrangler asks which, or reads `CLOUDFLARE_ACCOUNT_ID`.
   - **domain**: attaches the hostname to the bucket in the zone the hostname belongs to. A hostname under a
     two-part suffix (`x.example.co.uk`) needs `--zone-id <the zone's id>` (Dashboard → the domain → Overview).
   - **index**: R2 serves objects, not folders, so a URL ending in `/` would 404. The step proposes a small
     Worker on the hostname that reads the bucket and serves `a/b/` from `a/b/index.html`, plus a tiny probe
     page. Until `access` is done the Worker serves nothing but that probe. A new route can take up to a minute
     to answer; the step waits. If the site is already behind a sign-in, the step can't see the probe: ask the
     user to open it in their browser, then run `setup index --confirmed`.
   - **access**: the Worker is the lock. The step makes a signing key (kept in the user's keychain, or a
     0600 file off macOS), gives it to the Worker as a secret, turns off the bucket's public r2.dev address, and
     checks that the domain refuses requests without a signed link. Nothing is done in the Cloudflare dashboard.
     **Never call a target private while this step fails.** Then run `SCRIPT signin`: it opens a sign-in link in
     the user's browser (it never prints it unless asked). **Running it again on a machine without the key makes
     a new one and ends every link already given out**: on a second machine, see below first.
   - **retention**: explain before asking that the lock keeps every version under `_v/` forever. Once
     it's on, no version can be deleted or overwritten until the rule is removed in the dashboard (R2 → the
     bucket → Settings → Object lock rules). Nothing ever expires, with or without it.
   - **smoke**: writes a test object to the bucket, reads it back and deletes it, then checks again that the site
     refuses a request without a sign-in.
3. **Sign-in, sharing with people, banners** (optional; each needs the one before it; each says what it will
   do first, and does it on the user's yes with `--yes`):
   - **sso** (recommended): sign in with **Cloudflare Access** instead of signed links, on any device, with an
     emailed one-time code. Zero Trust must be on first (see above). `SCRIPT setup sso` says what it will do;
     with the user's yes, `SCRIPT setup sso --yes` does it all. The user's only part is to authorise it:
     - it opens Cloudflare's token page with two Access permissions already ticked, for this account
       (`--account <id or name>` with several);
     - the user clicks **Create token**, then **Copy**;
     - the script takes the token from the clipboard, checks it with Cloudflare, keeps it in the keychain,
       and clears the clipboard. It never prints it. (Off macOS: put it in `SDLC_CF_API_TOKEN` instead.)

     The script then creates two Access applications. The first covers the site and allows the user's
     Cloudflare login email (`--email` to choose another); sign-ins last a month. The second covers
     `/_share` and is set to Bypass, so share links still work. It redeploys the Worker to accept Access's
     sign-in and checks that the site sends you to the sign-in. Run it again at any time: it updates the
     applications rather than duplicating them. **It resets the site's allow-list to that one email**: emails
     added in the dashboard since are dropped, so add them again after.

     The Worker verifies Access's token itself (RS256, the team's keys, this application's AUD, not
     expired), so nothing gets past it some other way. To do it by hand instead, use `setup sso --how`,
     then `--team` and `--aud`.
   - **people** (needs sso): shares for named people (section 5). Adds a one-time-PIN login and an Access
     application for `/_for`, and records the owner's email: from then on only that email gets the owner's
     Shares panel and push. Each person who signs in uses one of Zero Trust's 50 free seats.
   - **push** (needs sso): banners on the owner's devices with the viewer closed. Adds a once-a-minute schedule
     to the Worker (every later Worker redeploy keeps it); the push keys are made on the site by itself. Then, on
     each device, Settings (⚙) → Notification banners. iPhone and iPad need the site added to the Home Screen and
     opened from there. `setup push --off` removes the schedule.

   `setup status` shows `people` and `push` as true or false; `next` only ever points at the seven steps.
4. **This repo** (once per repo): `SCRIPT init`. It names the project from the git remote, and the group
   from the remote's owner. Show both and ask before going on: the project name fixes every published
   address. Commit `artefacts/artefacts.yaml`.

**A second machine** (the same site, another computer): don't run the setup steps there.
1. Copy the target's whole block from the first machine's `~/.config/sdlc/artefacts.yaml` into the same file on
   the new one (it has no secrets; its `sso` and `push` parts are what a Worker redeploy needs, so a redeploy from
   a machine without them would turn the sign-in off). `setup status` then reads `complete`.
2. `wrangler login` there, to the same account.
3. With sso, that's all: the browser signs in as anywhere else. Without it (or for `signin --print` and link
   shares from the command line), copy the signing key too: on macOS
   `security find-generic-password -s sdlc-artefacts -a <target> -w` on the first machine, and on the second
   `security add-generic-password -s sdlc-artefacts -a <target> -w '<key>'` (elsewhere, the 0600 file
   `~/.config/sdlc/keys/artefacts-<target>.key`). Never `setup access` there: it would make a new key.

**Another agent publishing** (a bot, a cloud session, a sandbox): give it a token limited to R2, never a
`wrangler login`, which opens the whole Cloudflare account.
1. On the owner's machine, `SCRIPT --json setup agent` says what to hand over: the token page (one permission
   ticked: Workers R2 Storage, Edit, this account only; check that it is, and tick it if not), the two
   environment variables (`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`) and the target's settings for the
   agent's `~/.config/sdlc/artefacts.yaml` (`--export FILE` writes them to a new file). It writes nothing to
   Cloudflare. The owner makes the token and gives it to the agent through a secret store, never through chat or a
   file in a repo; never ask for it, print it or write it down.
2. On the agent's machine, `SCRIPT --json setup agent --check` proves it can publish: the target, wrangler, the
   token (asked of Cloudflare), a read of the bucket, and whether it can make thumbnails (advisory: it needs a
   `chrome-headless-shell`, and says how to install one); `--yes` also takes a test thumbnail, and writes, reads back
   and deletes `_sdlc/check-<random>/index.html` (outside the kept versions). Then publish as usual. An agent
   without a browser publishes without thumbnails: fill them in from a machine with one,
   `SCRIPT thumb fill --published` (`--dry-run` first lists them).
3. The token can publish, unpublish, delete and update the viewer; it can't deploy the Worker, change sign-in,
   make sign-in links or shares (the signing key stays with the owner), or delete a kept version. Deleting the
   token on the same page ends it.

**After updating the pack**, the site keeps the Worker and viewer it had until they're updated: `SCRIPT worker`
(then `--yes`) and `SCRIPT viewer` (each on the owner's word: they change the live site). Any publish also
brings the viewer up to date, never replacing a newer one.

**When something stops working:**
- On another machine (a server, a box without a display): `wrangler` must be on `PATH` (the script runs it by
  name), and `publish --dry-run` reads the bucket too, so it needs the same Cloudflare access as a publish.
- A publish stopped halfway (a lost connection, a kill): run it again. Version files it already wrote are left as
  they are (the lock would refuse a rewrite), and it finishes the folder pages, the log and the feed.
- `wrangler` says not authenticated, or an R2 call fails with an auth error: the login expired. The user runs
  `wrangler login` again. (`setup status` reports when each step last passed; it doesn't re-check.)
- The site answers 404 for everything, or `setup smoke` fails after a change: `SCRIPT worker` (then `--yes`)
  redeploys the Worker with this target's route, bucket and sign-in settings.
- `access` or `smoke` fails with "Cloudflare error 1010": the zone's bot protection refused the check, so it
  couldn't tell whether the site is private, and counts it as open. Check the zone's Security settings (Browser
  Integrity Check, Bot Fight Mode) and run the step again; never call the site private until it passes.
- A token step says a permission is missing: make the token again from the page the step opens (the
  permissions are ticked there).
- Everything is signed out at once: the signing key changed (`setup access` ran on a machine without it).
  Every link given out has ended; sign in again, and re-send shares with `shares relink`.

## 1. Create

`SCRIPT new <id> [--feature NNN] [--kind md|html|pdf | --template page|slides|mockup-lofi|mockup-hifi] [--title "…"]`
- The id is kebab-case. With `--feature`, it becomes `NNN-<id>`, and the feature folder gets a symlink
  `changes/NNN-*/artefacts/<id>` → `artefacts/NNN-<id>`. On a `feature/NNN-*` branch, pass that feature
  number.
- For `md`, write markdown in `index.md`: it is published as rendered HTML, with the `.md` kept beside it.
  For `html`, `index.html` plus any assets in the same folder. For a PDF, declare the file itself as the
  source in `artefacts.yaml`.

### Templates and the house style

`SCRIPT new <id> --template <name> [--title "…"]` starts an HTML artefact from a template
(`SCRIPT templates` lists them). Prefer a template to a blank page whenever one fits:

| Template | For |
|---|---|
| `page` | A single page: write-up, proposal, report, explainer. Hero, cards, body. |
| `slides` | A slideshow of images: each slide a `<figure>` with an image in `slides/` and a caption. ← → and swipe, a strip of thumbnails, `#3` links to a slide, full screen with F; prints one per page. |
| `mockup-lofi` | Black-and-white wireframes: phone, tablet and desktop frames, boxes, placeholders and text lines, numbered notes. Structure and flow, no styling. |
| `mockup-hifi` | Mockups in the house style: device frames, real type, colour and content, numbered notes. |

- **The house style** is the project's own `artefacts/house.css` (tokens: colours for light and dark,
  fonts, radii) and `artefacts/house.js` (the theme button and the thumbnail switch). The first
  template use writes the pack's default there: change the tokens to the project's look, and commit.
- Each artefact gets a **copy** of both, so a published page keeps the look it was made with.
  `SCRIPT restyle <id>` takes the current house style into one.
- **Light and dark.** Pages follow the system, a `data-theme="light|dark"` on `<html>` (the viewer
  sets it on previews), or their own theme button. Build with the tokens (`var(--accent)`), never
  fixed colours, so both work.
- Fill in the template's content; keep its structure. Add screens to a mockup by copying a `.shot`.

**The thumbnail protocol** (every page, template or not). The publisher loads `index.html?thumbnail`
in headless Chrome, 1200×800, with reduced motion, and keeps the screenshot in three sizes (WebP: small 300,
medium 600, large 1200 wide). It is taken in light mode, and again in dark mode when the page has a dark look
(a file mentions `prefers-color-scheme`, `color-scheme` or `data-theme`, as house-style pages do) and looks
different there; otherwise only the light one is kept. A PDF's first page, or a poster image, is light only.
- `house.js` turns `?thumbnail` into `data-thumbnail` on `<html>` and `window.ARTEFACT_THUMBNAIL = true`.
- So a page with animation shows **the state to remember it by**: in CSS,
  `[data-thumbnail] .chart span { animation: none; }` (the end state); in a script,
  `if (window.ARTEFACT_THUMBNAIL) drawFrame(chosen); else requestAnimationFrame(loop);`.
  Hide controls with `.no-thumb`, or fit wide content (the mockups put every screen on one row).
- A slideshow's thumbnail is its first slide, or the `<figure data-thumbnail>`.
- `<meta name="artefact:thumbnail" content="poster.png">` uses an image in the artefact instead.

### Files that already exist: adopt

**Anywhere in the repo:** `SCRIPT --json adopt <path…>` registers a committed page, Markdown file, PDF, or a
folder of them, **where it is** (`source:` its path, the kind from its extension, the title from its `<title>`
or first `#` heading, else its name; the id from its file or folder name). Commit `artefacts.yaml`, then
publish it. Paths in feature folders are handled as below.

**In feature folders:**

A page (or a set of pages) written inside a feature folder, `changes/NNN-*/`, is published **where it
lives**, never copied: `SCRIPT --json adopt <path…>`, or `--from-index <file listing paths>`, or
`--all-features` (every committed `.html` in every feature folder, current and archived). Add `--dry-run`
to see what it would register. It writes no starter page. Safe to repeat (for example from a ship or
index script): known pages are left alone and new ones are added.

- **One artefact per set of pages.** A folder below the feature that holds `index.html`, or more than one
  page, is one artefact (its `index.html`, or a generated list of its pages, is the entry). **A folder
  named outright** (`adopt changes/810-*/artefacts/02-show`) is one artefact even when its pages sit in
  subfolders (the rounds of a study). Its generated entry lists every round's pages in natural order
  (v2 before v10) with their titles, and its `.md` notes are rendered beside themselves. Pages inside a
  folder artefact are never registered again on their own. Any other page
  is one artefact with the files it links to beside it (images, CSS and what the CSS links to).
- Ids are `i<issue>-<path>` when the feature folder names its issue (`794-i634-…`), else `<NNN>-<path>`.
  A leading `artefacts/` in the path is left out (`changes/810-i666-*/artefacts/01-stations` → `i666-01-stations`).
  Titles: the page's `<title>`, else its first `<h1>`, else the file name.
- **Moves are followed.** The identity is the feature's issue (else its number) plus the path inside the
  feature. When a feature is archived (`changes/000-ARCHIVED/<chunk>/`) or renumbered, the page is found
  again, by that identity or by git's renames. Its address, URL and versions **stay the same**; the next
  publish records a `moved` event instead of a new version. Two committed copies of one page is an error:
  say which with `source:` in `artefacts.yaml`.
- A page's own files are what it links to beside it, every committed file or folder beside it that one of
  its scripts names (`'shots-before/'`), and (with Chrome) the committed files beside it that it fetches
  when loaded. Symlinks whose target isn't committed in this repo are
  skipped, with a warning.

### Self-contained pages: check, vendor

**An artefact is self-contained.** Anything of ours it depends on (stylesheets, scripts, icons, our own
libraries) is a snapshot copied into it, never a reference to a file outside it. It may load a pinned
third-party URL (a CDN address with an exact version, `name@1.2.3`), and that is reported as a warning.

- `SCRIPT --json check [<id>]` (every artefact without an id) reports each artefact's **errors**: what it
  loads from outside itself (root-absolute `/…` and `../` paths to our files), files it needs but doesn't
  have, and outside URLs with no exact version. Warnings cover pinned third-party URLs, links (`<a>`)
  that leave it, and loads from another artefact's published copy. It reads the markup, stylesheets
  and scripts, then **loads each page in headless Chrome** on localhost to catch what scripts fetch. A
  URL that only appears in a script counts only if the loaded page asks for it. Namespace URIs
  (`http://www.w3.org/…`) and `preconnect` hints are never loads. Inline `<script>` text is read as
  code, never as markup attributes.
  Outside hosts are blocked, so nothing leaves the machine. `--no-load` skips the load. The page load
  needs a browser: a `chrome-headless-shell` (on `PATH`, or in the usual download caches; preferred, as it never
  opens a window) or else Chrome, Chromium or Edge; `SDLC_CHROME` pins one. Install the headless shell where none
  is found (`npx @puppeteer/browsers install chrome-headless-shell@stable`, or
  `npx playwright install chromium-headless-shell`): full Chrome can hang on a server without a display. A browser
  that doesn't finish in time is stopped with everything it started, and the publish goes on without that
  thumbnail.
  Without one, only the markup is read: each row says `page_load_checked: false`, and you must tell
  the user that what scripts fetch went unchecked.
- **`publish` refuses a page with errors**, and the dry run (and `--preview`) lists it as `blocked`.
  Don't work around it: make the page self-contained.
- **`SCRIPT --json vendor <page or folder>… [--dry-run]`** makes it self-contained. It copies what the page
  loads from outside itself out of the git repo that holds it, **at a pinned commit**, into
  `_deps/<repo>@<sha>/` beside the page, then points the page's references there. That covers markup,
  stylesheets, and script paths (a folder a script builds paths from is copied whole). A copied
  stylesheet's own fonts and images come too.
  - An outside URL with no version to pin (Google Fonts' `css2?family=…`) is fetched and copied in with
    the font files its CSS names, under `_deps/web/<host>/…`. Its URL, fetch time and sha256 are
    recorded in `snapshot.json`. A dry run lists these URLs without fetching them.
  - The commit defaults to that repo's last commit on or before the page's own, so the page keeps the
    look it was made with. `--commit <sha>` overrides it.
  - `--map OLD=NEW` reads a path the page names from where it lives now (a renamed repo or folder).
  - A folder a script builds paths from is not copied whole. Only the folders below it that the
    scripts name (`ROOT + 'Sources/…/icons/'`) are copied, plus what the page fetched under it. A whole
    repo is refused (a `.git` root, `Package.swift`, `.github/`, …). Source code (`.swift`, `.py`, …) is
    never copied unless fetched. Anything over 5 MB needs `--allow-large`.
  - Strings in third-party bundles already in the artefact (`vendor/`, `lib/`, `*.min.js`) are not read.
    A path only a script mentions that exists nowhere is left alone, with a warning.
  - A page that was moved (archived, renumbered) has its `../` paths resolved from where it was made.
  - **npm packages**: `--npm <ref>=<package>@<X.Y.Z>[/<file>]` (repeatable) copies an npm module in for a
    reference the page makes (`--npm ./isometric-diagram.js=@scope/engine@0.25.0`). The version must be
    exact. The file defaults to the package's export named like the reference (`"./isometric-diagram.js"`
    in its `exports`), else its `"."` export (browser/import), else `module`, else `main`.
    - It is read from a `node_modules` copy in the workspace at exactly that version, else from the npm
      registry, with the tarball's integrity hash checked.
    - The module and every module it imports by a relative path go to `_deps/npm/<package>@<version>/`,
      recorded under `npm` in `snapshot.json`.
    - A module importing another package fails: add an `--npm` for that one, or use a bundled file.
    - Pin the version that was in use when the page was made (the lockfile's history in git says which).
  - A file missing at that commit is an error, never a silent skip.
  - An outside URL (Google Fonts) is fetched once. A fetched file is named from its bytes (a font is
    `.woff2` whatever its URL or Content-Type), so it is served with the right type. A re-vendor reuses
    the copies `snapshot.json` records, so the files don't change because the service's answer did;
    `--refresh` fetches again and warns when a copy differs. `check` warns when a file's bytes and
    extension disagree.
  - **A generated page** loses vendor's rewrite at its next render, and `check` then blocks it. Fix
    the generator instead (keep the fonts as repo files beside the pages, or have it emit `_deps/` paths).
  - It loads the page too, and reports anything fetched by a path built at runtime, which it can't
    rewrite: fix those by hand.
  - It writes only the working tree, and records the pins in `_deps/snapshot.json`. Show the user the
    result (`publish <id> --dry-run --preview`), commit the page with its `_deps/`, then publish.

## 2. Publish

1. **Commit first.** The script refuses uncommitted or untracked content, and says so.
2. `SCRIPT --json publish <id>`. The result is `published`, or `unchanged` (the same content is already
   current, so nothing was written).
3. Commit `artefacts/publish-log.jsonl`, the record of what was published, where, from which commit.
4. Reply with the **artefact URL** and its **viewer URL** (`<url>_/`). Every version stays reachable
   there, and the viewer compares versions.

`--dry-run` shows the files and address without writing anything. It is a report, not a page: to let
the user *see* the result first, add `--preview` (`publish --all --dry-run --preview`, or one id). That
builds everything, thumbnails and nested index pages included, into a temporary folder and serves it at
`http://localhost:<port>/…/_/` until stopped (`--port N` picks the port, else a free one); the copy is
deleted then. `--into DIR` keeps the copy in that folder instead (emptied on each run; it refuses a folder a
preview didn't make), and `--dev` links the copy's `_viewer/` files to the viewer's source, so a change to the
viewer shows on a reload with nothing republished. Nothing goes to the target, and
the registry and the log are untouched. It serves until stopped, so start it in the background{%if claude%}
(Bash with `run_in_background`){%else%} (a command left running, not waited for){%endif%}, give the user the `preview at …` URL it prints on stderr, and
stop it when they are done.

**Many at once:** `SCRIPT --json publish --changed` publishes only what changed or moved since its last
publish (it asks the bucket nothing about the rest); `--all` checks every artefact. One at a time; a
failure is reported and the rest carry on; the exit is non-zero only on a real failure. Unpublished
artefacts are left alone. `--tag <tag>` limits a batch to artefacts with that tag.
Each row's `action`:
- **On a real run:** `published` (a new version), `moved` (same content, new folder: no version),
  `retagged` (only its tags changed: no version), `unchanged`, `failed` (with the `error`; a page that
  isn't self-contained fails here), `skipped (unpublished)`, or (with `--changed`) `skipped (never published …)`.
- **On a dry run:** `would-publish`, `would-move`, `would-retag`, `would-redate` (only its created or
  made date differs from the record: no version), `unchanged`, or `blocked` (not self-contained, with its
  `errors`). The totals under `to_publish` leave out the blocked ones.

**Before the first bulk publish, run `publish --all --dry-run`** and show the user its list and the
totals (artefacts, files, bytes): with retention on, everything published is kept for good. Offer the
`--preview` so they can look before they decide. Publish only after their yes.

## 3. Versions, rollback, unpublish

- `SCRIPT --json versions <id>` lists the versions **held in the bucket**: commit, subject, date, who
  published it, and the URL of each. It reads the bucket, not git, so it shows exactly what readers
  can reach.
- `SCRIPT rollback <id> <commit>` makes an older version current again. Nothing is deleted.
- Publishing again after `unpublish` or `restore`, with content an earlier version already holds, makes that
  version current again (`republished`, `same_as` its commit; dry run `would-republish`): no copy of it.
- `SCRIPT unpublish <id>` removes the current copy (and its indexed text) only. **Every version stays in the
  bucket** (locked, when retention is on). It stays registered, shown as unpublished.
- `SCRIPT delete <id>` (try `--dry-run` first) unpublishes it, takes it out of `artefacts.yaml` and marks its
  record deleted: the viewer shows it struck through where it was (or hides it there: the eye in the side bar's
  Deleted section) and lists it in the **Deleted** area. Its versions stay, and its registry entry is kept in
  the record, so `SCRIPT restore <id>` (or its address) brings it back, unpublished, into the registry. Its
  files in git are left alone: ask before removing them. Commit the registry and the log after either.
- Deleting versions themselves means removing the lock rule in the Cloudflare dashboard first, on purpose: say
  so when the user asks to delete "everything".

## 4. Status, links, viewer

- `SCRIPT status`: each artefact, whether its source is committed, and whether the published version is
  current, behind or never published. Offer to publish the ones that are behind. This is the answer to "what
  artefacts are there?": not reading the YAML.
- **A folder target** (a local trial) has no web address: `urls` gives folder paths. To show it in a browser,
  run `SCRIPT serve` in the background and give its `http://localhost:…/_/` address.
- `SCRIPT link` recreates feature symlinks (e.g. after `{%cmd ship%}` archived a feature folder).
- `SCRIPT --json urls`: every artefact's URL and viewer, `by_id` and `by_source` (each repo path, every page
  of a folder artefact included), so a repo's own index can link to the published pages.
- Each viewer page lists **everything below it, nested by the repo's folders** (where each artefact's files
  live now), with search over the whole subtree. It looks and works like VS Code (its Light+ and Dark+
  themes): a title bar, a side bar, a breadcrumb bar over the view, and a status bar. The title bar, always shown:
  the side-bar button (shows and hides the side bar) and the name over the side bar; the views (Home, Feed, Cards, List, Carousel, Timeline, Slides)
  as tabs from the content's left edge (icons only below 1280px; a second row on a phone); the search, wide, in the
  space to their right. Icons are Lucide's (ISC licence), inlined in `app.js` (`LUCIDE`, `ico()`): add any new one
  there rather than a text glyph. Focusing the
  search lists recent searches (kept in the browser; ↑/↓ and Enter, ✕ forgets one). Its ▾ opens a **Search by** form
  (name, words, content, tag, folder, kind, description, file, feature, created after/before, starred) that writes
  the query, as Gmail does. The query syntax: a word matches anywhere (details or content); `name:`, `tag:` (or
  `#x`), `folder:` (`in:`), `kind:` (`type:`), `text:` (content only), `desc:`, `file:`, `feature:`, `commit:`,
  `is:starred|unpublished|published`, `after:`/`before:` (created, `YYYY-MM-DD`) search one field; `"two words"`
  is a phrase; `-word` leaves out what matches. Keys: ⌘1–⌘7 (Ctrl elsewhere) the views, ⌘F or `/` the
  search, ⌘\ the side bar; holding ⌘ for 300 ms shows each key on its control. Drag the side bar's right edge to
  resize it (remembered; double-click resets).
  The views are **Home**, **Feed**, Cards, List, Carousel, **Timeline** and **Slides**; Home is the default.
  - **Feed** (⌘2) is what happened, newest first, by day: every publish, republish, rollback, move, tag change,
    description, unpublish, delete and restore. Each command writes its event to `feed.json` beside its project's
    index (the newest 500; a project's first event brings the history its records hold; `SCRIPT feed --rebuild`
    makes it again, losing what the records don't keep: dry-run it and ask, as in the table above). Shown as a **List** (the title and what happened; the commit and its message; the path and
    who, "author via agent") or **Posts** (one column, the thumbnail full width), each with its size on the slider;
    filters All, Published, Changed, Removed, and Starred only; the side bar's folder and the search narrow it.
    Quick Look on an event opens the version it made (`?look=<path>@<commit>`). A line marks what's new since the
    last visit; repeated publishes of one artefact fold into one row.
  - **It's live**: with the viewer open (the Feed, or any view), new events arrive on their own as notification
    cards; no reload is needed. Say so when you open the Feed for the user.
  - **Notifications**: while a viewer tab is visible it reads the feeds every minute; events made since it opened
    arrive as cards in the top right (the thumbnail, what happened, Open, Show in Feed; a publish goes after 8 s, a
    removal stays; pointing pauses them). The bell counts what hasn't been seen in the Feed (in this browser).
  - **Settings** (⚙ beside the bell, kept in this browser): **Notification banners**. Where the site has Web
    Push (`setup push`) and the owner is signed in, it subscribes this device: new events arrive as system
    banners (the thumbnail, what happened, by whom) **also with the viewer closed**, within about a minute (the
    Worker sends what each command queued, once a minute; several events in one run make one summary banner).
    Clicking one opens that event in the Feed. Each device is listed there (remove one to stop its banners), with
    **Only publishes** and **Send a test** for this device. Elsewhere (no Web Push, or a share's visitor) the same
    switch shows banners only while the viewer is open but not in front. Turning it on asks the browser once.
    **iPhone and iPad**: banners come only to the Home Screen app (Share → Add to Home Screen), never a Safari
    tab; the app is its own browser, so the owner signs in there once, then turns the switch on there.
    **Auto-refresh** (on by default) keeps an open page current: new artefacts and changes appear without a
    reload, and a new version of the viewer reloads the page once it's idle (a minute without input, nothing
    open). Off, the status bar offers "New changes: refresh" or "A new version of the viewer: reload" instead.
  - **Web Push setup**: `SCRIPT setup push` says what it would do (redeploy the Worker with a one-minute schedule;
    its push key is made in the bucket on first use); run it with `--yes` only on the user's yes (outward-facing),
    `--off` to stop. After that every publish, move or delete queues a banner (the output says so; a failed queue
    never fails the command). `SCRIPT --json push status` lists the devices by name (never their push
    addresses) and the last send. Locally, `make dev-share` has it on, with the schedule run every minute.
  - **Cards** has a bar above it: **Details** (Thumbnail only, with its Name, or all the Details; the title is
    in each card's tooltip), **Group by** Folder (nested, the default), None, Tag (an artefact shows under
    each of its tags; Untagged last) or Day (the day each was created, newest first), and **Sort by** with ▲/▼, the same sort as the List's. Both remembered.
  - **Home** is a dashboard: the last ten changes as a hero that moves on by itself (every 7 s, with their
    thumbnails under it, a thin timer line under the current one, a play / pause button, always in view and remembered;
    hovering a thumbnail shows its slide until the pointer leaves; it waits while the pointer is over it, and starts paused for reduced motion; Preview, its page, Open), figures (artefacts,
    folders, changed this week, starred), recent changes by day, starred ones, and the kinds.
  - **Stars** (☆ on cards, list rows, the carousel, the hero and an artefact's own page) pin artefacts to
    Home and the side bar's Starred section. They follow the signed-in person: the Worker's `/_prefs` keeps
    each person's stars in the bucket (`_prefs/<hash of who>.json`, never served as a file), for a Cloudflare
    Access sign-in (by its email) or an owner's link; share links can't. The browser keeps a copy and the two
    merge on load, when the tab comes back and after each change, the later change winning per star. Without
    `/_prefs` (a local preview, an older Worker) stars stay in the browser; the status bar's ★ says which.
  - A **size slider** in the breadcrumb bar sets the thumbnail size of Home, Cards, List and the
    Carousel's strip, each remembered separately; the Timeline has its own.
  - **Thumbnail controls**, by the width a thumbnail is drawn: a small one (under 112px: the List, Home, the
    Carousel's strip, the Timeline's cards at their default sizes) shows a larger copy with its title after 0.3 s of
    hover; a medium or large one (Cards; the List or Home with the slider up) has a **Quick Look** button (an eye,
    labelled from 240px). Quick Look shows the artefact live over three quarters of the window, the view dimmed
    behind it; ← → (or ↑ ↓) step through the items as the view shows them (its sort, grouping and filters), and the
    view picks each one. **Space** opens it on the focused item, or the one picked in the tree, and closes it, as in
    Finder. No hover copies on touch screens, where the button is always shown.
  - **Thumbnails follow the theme and the size they are drawn at**: dark ones in dark mode where the page has
    them, switching with the theme button or the system; the small size loads first, and a view that draws them
    big (Home's hero, the Carousel, Cards with the slider up, the hover copy) swaps in the large one once loaded.
  - The side bar has Starred, a **folder tree** with counts, and the tags. Choosing a folder shows only
    what is inside it, in every view (in the address as `?in=`). A folder with its own page (a feature or
    project) also links there (↗). A folder's chevron opens and closes it; its name chooses and opens it, and closes it only when it is
    already the chosen folder. On
    hover a folder row has expand-all and collapse-all buttons for everything in it. Remembered. The side-bar button hides the sidebar,
    remembered; on a narrow screen it slides over the page. The file icon in the Folders header (always shown) shows the
    **artefacts in the tree** too, as files with their type's icon (`</>`, `M↓`, `PDF`) after each folder's
    sub-folders. Clicking one selects it in the view that's open (the carousel moves to it; the others highlight it
    and scroll to it); on hover its row has ↗ for its own page and a button that copies its link. Remembered.
  - The breadcrumb bar says where you are (the pages up the address, then the chosen folder); the
    status bar the count, the stars, when it was published, and the theme button.
  - The grid and List show each artefact's **created** date (else when it was first made) and sort by
    it, newest first; the publish time follows as "published …" (its own column in the List).
  - In the List each folder is a **heading over its rows** (its path from the chosen folder, each part a
    link into it), with no folder column. Its **Group by** (Folder, None, Tag: a heading per tag, an artefact
    under each of its tags, Untagged last; or Day: the day each was created, newest first) is its own setting, remembered. Dates are one line each, the full date in their tooltip.
  - The Carousel's title, description and date sit above its live page, which fills the height left; the
    previous / next controls and the strip of thumbnails sit below it.
  - **Slides** (⌘7) collects artefacts into **slide shows** and presents them, laid out as Google Slides: the
    show's name (click to rename), how it's kept and **Slideshow ▾** above; a toolbar (Add, undo, redo, zoom, the
    shape 16:9 / 4:3 / Page, Live / Picture); the numbered slides down the left (their width on the size slider;
    a grid button shows them all; both fold away, remembered); the current slide large in the middle, the live
    page laid out at 1280×720 (or 1280×960) and scaled to fit, or its thumbnail with **Picture**; tools down the
    right (Add, its page, open, Quick Look, star, **Pin**, remove). Without a show chosen it lists them, with a card to make
    one; the side bar has a **Slide shows** section. Search and the folder don't narrow it.
    - **Adding**: the ▭ button on a card, a List row, Quick Look, the Carousel, a tree row, a tree folder (the
      whole folder, in tree order) and an artefact's own page opens "Add to a slide show" (ticked where it's in
      one; click again to take it out; type a name for a new one). **Add** in the view picks from everything on
      the page with the search box's syntax, and puts them after the current slide.
    - **Editing**: drag a slide (a long press on a phone) to move it; ↑/↓ choose, ⌘↑/⌘↓ move, ⌘⇧↑/⌘⇧↓ to the start
      or end, Delete removes (with Undo), ⌘Z / ⌘⇧Z undo and redo. A slide whose artefact is unpublished shows its
      picture, dimmed; one no longer on the site says so, with "Remove the missing slides".
    - **Presenting**: Slideshow (⌘↵ from this slide, ⌘⇧↵ from the start, or ▾ In a new window) goes full screen
      (the whole window where it can't, as on an iPhone), each slide its live page. → Space PageDown Enter next,
      ← PageUp Backspace back, Home/End, a number then Enter, B black, F full screen, Esc leaves; the keys work
      inside a slide's page too, and on a touch screen a swipe moves. Unpublished and missing slides are skipped.
      `?view=slides&show=<id>&slide=N` opens a show on a slide; `&present` adds a "Start slide show" button.
    - **Where they're kept**: in the browser, and, for the owner where the Worker has `/_owner/collections`
      (owner-only, like the Shares panel), once for the whole site in `_owner/collections.json` (never served as a
      file), merged on load, when the tab comes back and after each change, the later change winning per show. The
      status bar (▭ n) and the view say which. A local preview keeps them in the browser only.
    - **Pin this version** (the rail) fixes a slide to the version it is at now: a pin on its thumbnail, "pinned
      abc1234" under it, and "newer: …" once there is a later one. Presenting and anyone it's shared with see that
      version. **Unpin** follows the newest again.
    - **Sharing** (027): **Share**, right of Slideshow, once the show is kept on the site, opens the Shares panel on
      it: a link or named people, **live** (your edits, order and name reach them) or "only the slides there now" (a
      snapshot of the list; a slide still shows its newest version unless pinned). The link opens the show in the
      Slides view, **view only**: step through, the grid, zoom, shape, Picture/Live (theirs alone) and present; no
      adding, removing, moving, pinning, starring or sharing. They see only the show's published slides, and a
      pinned slide's one version. Deleting the show ends its live shares (Undo brings them back; snapshots go on);
      an unpublished slide drops out. Revoking ends a presentation within a step or two. The timeline is the default view. The view you choose is remembered per browser, and a link can pick one: `…/_/?view=timeline&dir=v`.
- **An artefact's own page** keeps its one-column layout (title, description, the live preview, files,
  versions, compare) in the same VS Code style: a top bar with **Back** (to the index page and view it was
  opened from; opened directly, to its folder's page) and the breadcrumbs, and the status bar (its path,
  version count, current commit, kind, when it was published, the theme button).
- **The viewer's own pages** (`_viewer/`, shared by every index on a target) update on any publish.
  After a change to the viewer alone, `SCRIPT viewer [--target T] [--dry-run]` updates just those pages:
  no artefact, record or log is touched. It writes to the live site, so check with `--dry-run` first, and
  run it only when the owner has asked for the site to be updated.
  - **A newer viewer is never replaced by an older one.** Every publish uploads its pack's viewer too, so an
    older install publishing would undo a newer one. Each viewer copy carries when it was built (`.built.json`
    from the build; git in a source checkout), `_viewer/version.json` records it, and a publish or `viewer`
    leaves a later-built viewer alone (`kept-newer`). `viewer --force` replaces it anyway. `viewer` reads the
    target back after uploading and fails if the new version isn't there.
  - **The Worker.** After a change to the Worker (`artefacts_worker/index.js`), `SCRIPT worker [--target T]`
    says what it would deploy, and `worker --yes` redeploys it with the target's route, bucket and Access
    settings (the signing key, a Worker secret, is kept). It changes the live site: only on the owner's word.
- **Searching what artefacts say.** Each publish keeps the current version's text beside it
  (`<address>/_/text.txt`: a page's visible text and alt text, Markdown as written, a PDF's text), named as `text` in
  its record and its folder's index. The viewer's search matches a word in an artefact's details **or** its text
  (`#tag` stays tags-only), fetching the texts the first time a search needs them, and shows a snippet with the words
  marked where they matched the text. Artefacts published before this have no text: `publish --all --dry-run` lists
  them as `would-index`, and `publish --all` (or `--changed`) fills it in without a new version.
- **Thumbnails made before the sizes and dark copies** (a single medium PNG): `publish --all --dry-run` lists the
  current versions as `would-thumb`, and `publish --all` (or `--changed`) makes them without a new version or a
  feed event. Older versions keep their PNG until `SCRIPT thumb fill --all --versions` (`--dry-run` first; it reads
  each version's files back from the bucket, so it is slow on R2). To make them all again, those already made
  included (after a change to the sizes or quality, or to a page's thumbnail state), add `--redo`: rows say
  `would-rethumb`, then `rethumbed`. It replaces the thumbnails in place (they aren't locked under `_v/`); still no
  new version and no feed event. It is a batch: dry-run it, show the count, and run it on the user's yes.
  The Feed's events keep a copy of their thumbnails; a fill updates those too (`feed_events_updated`).
  `thumb fill --published [--versions]` does every project on the target, from the bucket alone (no repo needed;
  it prints its progress): for thumbnails published from other repos.
  - **For an agent:** `SCRIPT search "<words>" [--json]` searches this repo's artefacts as committed (no network);
    `--published [--target T]` searches everything published to the target, every project, from the kept texts.
    It takes the viewer's syntax: a plain word matches the details or the text; `name:`, `tag:` (or `#x`),
    `folder:`, `kind:` (md, html, pdf), `text:` (content only), `desc:`, `file:`, `feature:`, `commit:`,
    `is:unpublished` or `is:deleted` (with `--published`), `after:`/`before:` (created, `YYYY-MM-DD`) search one field; `"a phrase"`;
    `-word` or `-tag:x` leaves out what matches. `is:starred` is ignored with a warning (stars belong to the viewer's
    signed-in person). Every term must hold; results are ranked (title first, then how often the words occur), each
    with its id or address, title, URL and a snippet. Reach for it before reading artefacts one by one, e.g.
    `SCRIPT --json search 'kind:pdf after:2026-11-01 billing'`.
- **Created dates.** Each artefact keeps when it was created as `created:` in `artefacts.yaml`.
  - `adopt` sets it from git: the author date of the commit that first added its files, followed through
    renames and archive moves. `new` sets it to now. `publish` fills it in if it's missing.
  - `SCRIPT created <id>` shows it (and what git says). `SCRIPT created <id> 2025-03-01` (or a date and
    time; with no zone it's UTC) sets it, for work older than its repo or brought in from elsewhere.
    `--auto` recomputes it from git. Commit `artefacts.yaml`, then `publish --changed`: the record
    updates with no new version.
  - Records carry `created` beside `made` (when the current version's commit was made). Both are added
    to older records on their next publish; `publish --all` backfills every one without a new version.
- **The timeline** places each artefact by `created` (the **Created** toggle, the default), or by `made`
  (**Last changed**); either falls back to `made`, then to when it was published. A link can pick it:
  `?by=made`.
  - **Calendar.** Behind the cards, as on a calendar: year, month, week and day lines in falling
    strengths, alternate months shaded, and the year and month names along the top (or left) edge. Finer
    lines and day numbers appear as you zoom in; the axis shows hours once a day is wide enough.
  - **Cards.** Three layouts: the title **beside** the thumbnail (the default: short cards with room for
    the whole title, so more rows fit), **below** it, or **pictures only** (the title and date in the
    tooltip). The **Size** slider sets the thumbnail height (28 to 220px; 44 by default): smaller shows
    more at once. Both are remembered per browser, and a
    link can set them: `?lay=beside&size=56`.
  - **Rows, then clusters.** Cards sit in rows either side of the axis, as many as fit the view's
    height (or width, vertically) at the chosen size, spread to fill it. A card takes the free row nearest the axis,
    the sides alternating, so close cards interleave. Only when every row is taken does a card join the
    nearest cluster: a fanned stack with a count and its date span. With titles beside, a cluster also
    lists its members' names (shortened) in the text area: as many as its height and width hold, in up
    to three columns, then "+N more". Artefacts with the very same time
    always share a cluster. Clicking a cluster that spans several days zooms in to spread it out,
    animated (as are Fit and `+` `−`; the wheel and pinch follow the hand directly, and Reduce Motion turns the
    animation off). A cluster whose members all fall on **one day** opens instead as a **popup grid** of
    their thumbnails, over three quarters of the screen.
  - **Breaks.** An empty stretch longer than a few cards is drawn as a marked, shortened break with its
    length (for example "41 days"), so bursts of work stay readable.
  - **Moving around.** Horizontal: scroll or pinch zooms around the pointer; drag, a sideways swipe or
    Shift + scroll pans. Vertical flips the wheel, so scrolling moves through time as on any page: scroll
    or drag pans; a sideways swipe, Shift + scroll or pinch zooms. `+`, `−`, `0` and the Fit button zoom
    in both. **Today** (`T`) glides to now, marked by an accent line (the axis always runs to today, a
    long gap before it shortened). **Day**, **Week** and **Month** (`D`, `W`, `M`) zoom so that one of
    them fills the view, about the time in the middle. A drag never opens a card. Ticks run from minutes to years, and
    the first one carries the full date.
  - **Preview.** Clicking a card, on the timeline or in a day's grid, opens the artefact full page, with
    ← → stepping through time (or through the grid) and a link to its versions.
  - **Popups are history.** The grid and the preview are in the address (`?group=2026-11-03`,
    `&open=<path>`), each a step in the browser's history. So **Back** or **Esc** closes only the top one:
    the preview returns to its grid, and the grid to the timeline. Forward reopens them, and a link with them opens
    them. A click outside the grid closes it too. Esc then leaves full screen. Quick Look is one too (`?look=<path>`):
    Back closes it, Forward reopens it, and closing puts the focus on the item last shown.
  - **Layout.** It uses the whole page: the heading shrinks to one line, and the timeline fills the
    window's width and the rest of its height. The controls' help is in the info (i) tooltip. Horizontal, vertical or
    **isometric** (the toggle; remembered; `?dir=h|v|iso`), and a full-screen button.
  - **Isometric.** The horizontal timeline is laid on the ground and seen from above at an angle, as in
    the town's avenue of weeks. The calendar is painted on the ground, and time runs away down to the
    right towards today. Each card stands up on its own plot, nearer ones in front, and a hovered card
    comes to the front. Zoom, pan, Fit, Today, Day / Week / Month, clusters and the popups all work as in
    horizontal.
  - **Opens on the last month.** A fresh timeline opens at a one-month span, with today near its right
    edge. If everything shown already fits in that space, it opens fitted. Fit takes you to the whole
    range, and a link can open there: `?span=fit`.
  - **Weeks by name.** Once a week is wide enough, the calendar names the weeks around today on its
    third row: This week (shaded), Last week, 2 weeks ago … 12 weeks ago, and Next week.
  - **Touch and small screens.** On a phone or tablet, pinching zooms the timeline, not the page.
    Two fingers also pan as they move. One finger pans, and a flick keeps it moving as it slows down.
    Below 900px wide, the view buttons show only their icons. The orientation, placing, tracks, card
    layout and size settings fold behind a settings button, which closes when you touch the timeline. Zoom
    and Today / Day / Week / Month stay on one row, and the tags and track pills each scroll in a
    single row. The timeline gets the rest of the height.
  - **Installable.** The site can be installed as an app (Install app in Chrome or Edge; Add to Home
    Screen on Android and iOS). It opens in its own window, with its own icon, at the site's root. The
    manifest and icons are in `_viewer/`. `app.js` adds the links to them, so pages published before
    this was added are installable too. There is no service worker and no version in the file
    addresses. The worker serves `_viewer/` as `no-cache`, so every load checks with the server, and a
    `viewer` update shows on the next reload in the browser and in the installed app alike. The
    manifest is fetched with the sign-in's cookie, so installing works behind Cloudflare Access.
  - **Tracks (swimlanes).** The Tracks toggle splits the timeline into a band per value of a
    dimension: **Tags**, **Group**, **Group / project** or **Kind**. An artefact with several tags is in
    each of their tracks, and an untagged one is in "(untagged)". Each track has its own name, colour and
    axis. With few tracks each gets several rows; with many, one row each, and the view scrolls across.
    Pills above the timeline list every value with its count, and they filter. With no pill on, every
    track shows. With some on, only those tracks show. "Show all" clears them. A day's cluster in a track
    opens that track's grid (`?group=2026-11-03@tags:plan`). Tracks are remembered. A link can choose
    them: `?tracks=kind&only=PDF|Markdown`. Tracks work in all three orientations.
- **Descriptions.** `SCRIPT describe <id> "text"` sets an artefact's description (`--clear` removes
  it; with no text it shows it). The description is commentary on the artefact, kept as `description:` in
  `artefacts.yaml` and folded to one line. The viewer shows it on grid cards, in the list, in the carousel and
  preview captions, in the timeline's tooltips and popup grid, and under the title on the artefact's own page.
  Search finds words in it. Commit, then `publish --changed`: a description change updates the record without a
  new version, and the dry run says `would-describe`.
- **Tags.** `SCRIPT tag <id> <tag>… [--remove]` tags an artefact (lowercase words: `wizard`, `ux`, `v2`).
  `adopt --tag <tag>` tags what it adds. `SCRIPT --json tags` lists the tags in use. `status`, `urls`,
  `check` and `publish --all|--changed` take `--tag <tag>` (repeat it to need all of them). A tag change
  is in `artefacts.yaml`: commit it, then `publish --changed` updates the record (`retagged`) with no new
  version. In the viewer, tags show on each artefact. The side bar's Tags section lists them: clicking one
  filters to that tag alone (clicking it again clears it), Shift-click adds or removes it from the chosen ones, and
  ✕ in the section's header clears them. Search takes `#tag` (that exact tag), and the search is kept in the
  address (`…/_/?q=%23wizard`) so a filtered view can be shared as a link.
- `SCRIPT open [id]` opens the viewer for this project (or one artefact). Every level of the layout has
  its own viewer at `<level>/_/`, from the target's root down to each artefact.

## 5. Sign-in and sharing

- **With Cloudflare Access** (`setup sso` done): just open the site on any device and sign in with the
  emailed code; Access keeps the browser signed in for the session duration set on the application.
  `SCRIPT signin` simply opens the site. To let someone else in for good, add their email to the Access
  policy in the dashboard.
- **Without it:** `SCRIPT signin [--ttl 30d]` opens a sign-in link for the whole target in the user's
  browser (a cookie keeps them signed in until it expires). On another machine, the user prints one in their
  own terminal (`signin --print`) and opens it there.
- **Shares** are records on the target (`_shares/`, read by the Worker on every shared request), so each can
  be listed, narrowed and revoked on its own, taking effect on the recipient's next click:
  - `SCRIPT --json share <id> [--ttl 7d] [--versions] [--label T]`: one artefact.
  - `SCRIPT --json share --path <folder> [--hide <id|folder>]… [--snapshot] --dry-run`: a folder of this repo
    (as the viewer shows it), or a group/project address. **Dry-run it first**, show the user what it lists,
    and share only on their yes. Later publishes into the folder show up unless `--snapshot`.
    `--everything` shares the whole target: only when asked in so many words.
  - Recipients see only the share's artefacts (indexes, feed, search and thumbnails are cut down to them),
    the current version unless `--versions`, until it expires (at most 90 days). Anyone holding the link gets
    in: suggest the shortest useful `--ttl`. A recipient can always save what they can view: there's no
    "view but not download".
  - `SCRIPT --json shares` lists them; `shares show <s_id>` (what it shows), `shares hide|unhide <s_id>
    <id|folder>…`, `shares extend <s_id> --ttl 14d`, `shares link <s_id>` (the link again), `shares relink
    <s_id>` (a new link; the old ones stop), `shares revoke <s_id>` (ends it at once), `shares delete <s_id>`
    (forgets a revoked one; `--purge-log` drops its access log too).
  - **A slide show** (027): `SCRIPT --json share --slides <c_id or exact title> [--snapshot] [--to <email>] --dry-run`
    lists its published slides in order (with any pins); share on a yes. Live by default: the owner's later edits
    reach the recipient; `--snapshot` keeps the list as it is now. The link opens the show read-only in the Slides
    view. Deleting the show ends its live shares (`shares` marks them "show deleted"; the viewer's Undo brings
    them back). `SCRIPT slides` lists the slide shows on the target (made in the viewer, read-only here);
    `SCRIPT --json slides show <c_id>` gives each slide's title, state (published, unpublished, deleted, missing)
    and pin, and the shares that use it.
  - **Who opened it:** the site logs each share's use: opening the link and each page or PDF viewed, with the
    time, the page, the country, a short browser and OS and a cut-down IP (never the full IP or browser string);
    the same viewer on the same page within 15 minutes counts once. `shares log <s_id>` shows it, newest first
    (`--limit N`), and `shares` gives each share's count and last opening. It's a record the site keeps, not
    tamper-proof evidence: say so when the user wants proof. A link share can't say who a viewer was, only that
    someone with the link opened it.
  - **Only named people:** `share <id>|--path <folder> --to <email>` (repeat or comma-separate) makes a people
    share: each person signs in at the address it prints with a code emailed to them, sees only what's shared
    with their email (all their shares together), and is logged by email; anyone else who signs in sees "not
    shared with you". It may last `--ttl never` (until revoked; links can't). `shares invite|uninvite <s_id>
    <email>…` changes who. Suggest it over a link when the user wants to know who opened something. It needs
    `setup people --yes` once per site (a Cloudflare Access application for `/_for`; outward-facing: show what
    it would do first), and each person who signs in uses one of Zero Trust's 50 free seats.
  - **The owner's panel:** signed in as the owner, the viewer has a Shares button (beside ⚙) listing every
    share, each with its link, a new link, more time, hide and show, who opened it, revoke and delete; folders
    and artefacts in its side bar, and an artefact's page, offer "Share…". It keeps the same records as these
    commands, so either can be used. A recipient sees a "Shared with you" banner, and "This share has ended"
    once it's revoked. To try it without publishing: `make dev-share` where the repo has one (the real Worker
    on localhost).
  - Give the user the link and the expiry; make shares only when asked. Never edit `_shares/` by hand.
- Rotating the key (delete it from the keychain, `setup access --yes`) ends every link at once, the owner's
  and every share's. Do it only on purpose; on a second machine, copy the key instead (section 0).
- To let someone else in for good with sso, add their email to the site's Access application in the dashboard
  (Zero Trust → Access → Applications). A later `setup sso --yes` resets that list to the owner: add them again.

## 6. A public site (GitHub Pages)

A static, read-only copy of a chosen set of artefacts, for a public host: the project's documentation, a demo. No
Worker, bucket or sign-in. **Everything on it is public**: choose only what the user says can be.

- **`artefacts/site.yaml`** (committed) chooses it:
  ```yaml
  title: <the site's name>          # the viewer's name on the site
  intro: <one paragraph on Home>
  featured: <id>                    # leads Home's showcase: the site's introduction (a page linking into each view)
  include: [user-guide, template-*, artefacts/demo/]   # ids, id patterns, folders (ending in /)
  exclude: []                       # applied after include
  history: log                      # log: every version the publish log records; current: today's only
  slideshows:                       # view-only slide shows, shipped with the site
    - {id: c_tour01, title: A tour, items: [user-guide, demo-x@1a2b3c4d5e6f], opts: {aspect: "16:9", show: live}}
  ```
  A slide show's id is `c_` and 6–24 letters, digits, `-` or `_`; `id@commit` pins a slide to a version.
- `SCRIPT --json site list`: what it would hold (each artefact, its versions, the slide shows).
- `SCRIPT --json site build [--into DIR]` (default `_site/`, emptied only if a site build made it). The layout is
  `{id}`, so the site's root is the project. With `history: log`, each commit the publish log records is published
  from a temporary git worktree, oldest first, at the logged time, so the timeline, the feed and version compare
  show the history; then today's tree, dated by its last commit. Nothing a Worker serves goes in (`_owner`,
  `_shares`, `_push`, `_prefs`); the registry, the publish log and the real target are untouched. It writes
  `.nojekyll` and a `404.html`, and needs a full clone (`fetch-depth: 0`) for the history.
- `SCRIPT site preview [--port 8792]` (`make site` where the repo has it) builds into `.dev/site/<project>/` and
  serves it under `/<project>/`, as GitHub Pages will. Preview it before the user publishes.
- **Make it explain itself**: a welcome artefact as `featured`, linking into the viewer with paths relative to the
  site's root and `target="_top"` (it is also shown inside the viewer): `../_/?view=feed`, `../_/?view=slides&show=<c_id>`,
  `../<id>/_/` (an artefact's page), `../_/?view=grid&q=%23tag` (a search). They work on the private site too.
- **The viewer on the site** has the site's title and intro, keeps stars in the browser, and has no sign-in,
  Shares, owner panel or push; its slide shows are view-only (step through, the grid, present).
- **Deploying**: a GitHub Actions workflow (`.github/workflows/pages.yml` in this pack's repo is one to copy)
  builds on each pull request and deploys from the default branch with `actions/deploy-pages`. Pages must be set to
  "GitHub Actions" once, an outward step on the user's yes: `gh api -X POST repos/<owner>/<repo>/pages -f
  build_type=workflow`. Thumbnails need Chrome on the runner (`SDLC_CHROME`; `SDLC_CHROME_ARGS=--no-sandbox` on
  Ubuntu 24.04 runners).

## Rules

- **Never publish what isn't committed**, and never put a secret, token or key in an artefact,
  `artefacts.yaml` or the user config (`~/.config/sdlc/artefacts.yaml`).
- **Outward-facing setup actions need the user's yes every time**: creating a bucket, attaching a
  domain, deploying or redeploying the Worker and setting its secrets (`index`, `access`, `worker`), adding a
  lock, the smoke test, and `sso`, `people` and `push` (Access applications, sign-in methods, the schedule).
- A published URL needs a sign-in (Cloudflare Access) or a signed link. Don't describe it as public,
  never print a `signin` link, and make shares only when asked.
- **Publish only self-contained artefacts.** When `check` or the dry run reports errors, fix the page,
  with `vendor` or by hand. Never get round a check: don't drop files from an artefact, edit a page's
  references to hide them, or add an unpinned URL's version by guessing.
- `vendor` changes the working tree only. Show the user the result (the dry run and `--preview`), and
  commit the page with its `_deps/` before publishing. Pin versions and commits from records (git
  history, a lockfile), never by guessing. It fetches from outside (fonts, the npm registry) only on a
  real run, never on a dry run.
