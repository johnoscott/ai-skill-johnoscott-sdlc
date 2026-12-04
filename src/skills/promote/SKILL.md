---
name: promote
description: Move an already-published build of an app (doz / Dozer Sandbox, Deckosaurus) to a wider release channel — stable (default) or beta — never rebuilding. Use when the user invokes {%cmd promote%} or says "promote".
display_name: Promote
short_description: Move a published build to beta or stable
default_prompt: Use {%cmd promote%} to move the newest published build to the stable channel.
manual: true
---

Move an already-published build of an app to a wider release channel. Usage:
`{%cmd promote%}` · `{%cmd promote%} <app>` · `{%cmd promote%} <app> <channel>` — e.g. `{%cmd promote%} doz stable`, `{%cmd promote%} doz beta`,
`{%cmd promote%} deckosaurus stable`. (Owner, 2026-10-09: "optional because if the context is known then it should be
just {%cmd promote%}".)

> **Run this from the WORKSPACE root.** The owner typing `{%cmd promote%}` IS the go-ahead — do not ask again for
> anything this page can resolve. Ask only when the app or the build is genuinely ambiguous.
> **Promote, never rebuild**: both apps move a build between channels by editing their feed; the bytes a stable
> user gets are the bytes that soaked on canary. Never narrow a channel (stable → beta): the scripts refuse it.

**Steps to execute:**

1. **Resolve the arguments** (each one: the argument, else the context, else the default):
   - **app** — `doz` / `dozer` / `dozer-sandbox` → `repo/app/dozable`; `deckosaurus` / `deck` →
     `repo/app/deckosaurus`. No argument: the app whose release this conversation was just talking about;
     else the app with the most recent release (its newest tag); if two are equally plausible, ask.
   - **channel** — `stable` (default — the published, recommended channel) or `beta`. `canary` is never a
     promotion target (it is where builds are published).
   - **build** — the NEWEST published build that is not yet on the target channel (read from the live feed,
     below). If there is none, say "nothing to promote" with what each channel holds, and stop.
   Say in one line what you are about to do — "promoting doz 0.31.2 (build 3) canary → stable" — then do it.

2. **Dozer Sandbox** (`repo/app/dozable`; feed `https://updates.dozable.com/v1/feed.json` — the old
   `updates.dozersandbox.com` 301s there):
   - Find the build: fetch the feed (`curl -s "$URL?x=$RANDOM"`), list each entry's version and channel.
   - `make promote VERSION=<v> CHANNEL=<channel> PUSH=1` (writes the feed fragment + the channel formulas in the
     release checkouts named by `Makefile.config`, commits, pushes; idempotent).
   - **To stable only**: `gh release edit v<v> --repo dozable/dozable --prerelease=false --latest`
     (a shipped version is a pre-release until it is stable).
   - Verify: the live feed lists `<v>` on the channel (GitHub Pages takes ~1 min to rebuild —
     `gh api repos/dozable/updates/pages/builds/latest`), the formula's `version` on
     `raw.githubusercontent.com/dozable/homebrew-tap/main/Formula/doz.rb` (stable) / `doz-beta.rb`, and
     that the new commits' author AND committer email is the owner's GitHub noreply address
     (`gh api repos/<org>/<repo>/commits -q '.[0].commit'`: `dozable/updates`, `dozable/homebrew-tap` — both moved
     by 2026-10-20) — public repos never carry the personal email.
   - **The posts waiting on this release** (stable only; owner, 2026-10-18 — the 0.34 post and two tool-news posts
     sat unpublished because nothing looked). Release news is written for a version reaching STABLE, so a promotion
     is when its drafts become due. List every `status: draft` post in the private posts repo (the `newsletter`
     checkout beside the release checkouts: `grep -rn -E "^(status|date|title|topics):" posts`), and say which
     concern this release: its release post, and tool-news posts that wait on it ("published once 0.N is on
     stable" in the post's comment, or a tool that this release ships). Point out any that name a version stable
     users skip (a 0.N that never reached stable belongs in this release's post). Then ASK whether to update them
     for `<v>`, preview them (`python3 tools/blog-build.py ../newsletter --drafts --out <scratch>` from the website
     checkout, never into it) and publish — publishing and emailing are the owner's word, never part of the
     promotion itself. No drafts: say "no posts waiting".

3. **Deckosaurus** (`repo/app/deckosaurus`; Sparkle appcast `https://updates.deckosaurus.com/appcast.xml`):
   - Find the build with `Scripts/appcast.py show` (never `sed` on the appcast — see its {%rules%}), or read
     the live appcast's `sparkle:version` / `sparkle:channel` (no channel element = stable).
   - `make promote BUILD=<n> CHANNEL=<channel>` (both arguments required; it edits one fragment, re-renders,
     pushes; it never touches the GitHub release or the tap).
   - Verify the live appcast shows build `<n>` on the channel.

4. **Report** in two lines: what moved (app, version, build, from → to), what the live feed now holds per
   channel, and anything that still needs the owner (for a Dozer stable promotion, the posts waiting on it). Users on the channel are offered the build
   at their next update check.
