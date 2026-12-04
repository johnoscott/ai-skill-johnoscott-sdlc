---
name: artefacts
description: Publish and share pages, documents and PDFs from files under source control to the user's own storage (e.g. a Cloudflare R2 bucket, private behind signed links), with every version kept and browsable. Use when the user invokes {%cmd artefacts%}, or asks to publish, share, version or roll back a page, document, report or PDF — instead of the agent vendor's own publishing service.
display_name: Artefacts
short_description: Publish committed files to your own storage, every version kept
default_prompt: Use {%cmd artefacts%} to publish this repo's artefacts to my own storage.
scripts: [artefacts.py, artefacts_viewer, artefacts_worker]
---

Publish **artefacts** from this repo to storage the user owns. Usage: `{%cmd artefacts%}` (status),
`{%cmd artefacts%} setup`, `{%cmd artefacts%} new <id> [--feature NNN]`, `{%cmd artefacts%} publish <id>`,
`{%cmd artefacts%} versions <id>`, `{%cmd artefacts%} rollback <id> <commit>`, `{%cmd artefacts%} unpublish <id>`,
`{%cmd artefacts%} open [id]`, `{%cmd artefacts%} signin`, `{%cmd artefacts%} share <id> [--ttl 7d]`, `{%cmd artefacts%} link`, `{%cmd artefacts%} serve` (local targets).

**The rule.** An artefact is a file or folder under `artefacts/` (at the ledger root: the workspace
root, or the repo), **published from a commit, to a bucket the user owns**. It is never published
through the agent vendor's own publishing or sharing service. When the user asks to "publish",
"share" or "put up" a page or document, write it under `artefacts/` and use this skill.

**The script.** Every action is done by `scripts/artefacts.py` in this skill's folder. Run it with
`uv run <this skill's folder>/scripts/artefacts.py <command>` from the repo, and add `--json` when you need to
read the result. Below, `SCRIPT` stands for that command. Never write to the bucket, the viewer
pages or `artefacts/publish-log.jsonl` any other way.

## 0. Setup, the first time (and whenever something is missing)

Run `SCRIPT --json setup status` first, every time. If `complete` is false, or `SCRIPT status` says there
is no `artefacts/artefacts.yaml`, do the setup below before anything else, then continue with what was asked.
Setup is safe to repeat: every step checks first and only acts on what is missing.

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
   run `SCRIPT --json setup <step>`.
   - `"ok": true`: say so in one line and go on.
   - A `would_run` command: it is **outward-facing** (it creates a bucket, attaches a domain, locks
     versions, or writes a test object). Show the user the exact command and what it does, and **wait for
     a yes**. Only then run `SCRIPT --json setup <step> --yes`.
   - **login** fails: the user must run `wrangler login` themselves{%if claude%} (`! wrangler login`){%endif%}.
     Stop until they have.
   - **index**: R2 serves objects, not folders, so a URL ending in `/` would 404. The step proposes a small
     Worker on the hostname that reads the bucket and serves `a/b/` from `a/b/index.html`, plus a tiny probe
     page. Until `access` is done the Worker serves nothing but that probe.
   - **access**: the Worker is the lock. The step makes a signing key (kept in the user's keychain), gives it
     to the Worker as a secret, and checks that the domain refuses requests without a signed link. Nothing
     is done in the Cloudflare dashboard. **Never call a target private while this step fails.** Then
     run `SCRIPT signin`: it opens a sign-in link in the user's browser (it never prints it unless asked).
   - **retention**: explain before asking that the lock keeps every version under `_v/` forever. Once
     it's on, no version can be deleted or overwritten until the rule is removed in the dashboard.
     Nothing ever expires, with or without it.
3. **This repo** (once per repo): `SCRIPT init`. It names the project from the git remote, and the group
   from the remote's owner. Show both and ask before going on: the project name fixes every published
   address. Commit `artefacts/artefacts.yaml`.

## 1. Create

`SCRIPT new <id> [--feature NNN] [--kind md|html|pdf] [--title "…"]`
- The id is kebab-case. With `--feature`, it becomes `NNN-<id>`, and the feature folder gets a symlink
  `changes/NNN-*/artefacts/<id>` → `artefacts/NNN-<id>`. On a `feature/NNN-*` branch, pass that feature
  number.
- For `md`, write markdown in `index.md`: it is published as rendered HTML, with the `.md` kept beside it.
  For `html`, `index.html` plus any assets in the same folder. For a PDF, declare the file itself as the
  source in `artefacts.yaml`.

## 2. Publish

1. **Commit first.** The script refuses uncommitted or untracked content, and says so.
2. `SCRIPT --json publish <id>`. The result is `published`, or `unchanged` (the same content is already
   current, so nothing was written).
3. Commit `artefacts/publish-log.jsonl`, the record of what was published, where, from which commit.
4. Reply with the **artefact URL** and its **viewer URL** (`<url>_/`). Every version stays reachable
   there, and the viewer compares versions.

`--dry-run` shows the files and address without writing anything.

## 3. Versions, rollback, unpublish

- `SCRIPT --json versions <id>` lists the versions **held in the bucket**: commit, subject, date, who
  published it, and the URL of each. It reads the bucket, not git, so it shows exactly what readers
  can reach.
- `SCRIPT rollback <id> <commit>` makes an older version current again. Nothing is deleted.
- `SCRIPT unpublish <id>` removes the current copy only. **Every version stays in the bucket** (locked,
  when retention is on). Say this when the user asks to "delete" something: deleting versions means
  removing the lock rule in the Cloudflare dashboard first, on purpose.

## 4. Status, links, viewer

- `SCRIPT status`: each artefact, whether its source is committed, and whether the published version is
  current, behind or never published. Offer to publish the ones that are behind.
- `SCRIPT link` recreates feature symlinks (e.g. after `{%cmd ship%}` archived a feature folder).
- `SCRIPT open [id]` opens the viewer for this project (or one artefact). Every level of the layout has
  its own viewer at `<level>/_/`, from the target's root down to each artefact.

## 5. Sign-in and sharing

- `SCRIPT signin [--ttl 30d]` opens a sign-in link for the whole target in the user's browser (a cookie
  keeps them signed in until it expires).
- `SCRIPT --json share <id> [--ttl 7d]` makes a link to **one artefact** (its current page, its versions
  and its viewer) that expires. Give the user the link and the expiry. Anyone holding it can read that
  artefact until then, so only make one when asked, and suggest the shortest useful `--ttl`.
- Every link is revoked at once by rotating the key: delete it from the keychain and run `setup access --yes`.

## Rules

- **Never publish what isn't committed**, and never put a secret, token or key in an artefact,
  `artefacts.yaml` or the user config (`~/.config/sdlc/artefacts.yaml`).
- **Outward-facing setup actions need the user's yes every time**: creating a bucket, attaching a
  domain, adding a lock, and the smoke test.
- A published URL needs a signed link. Don't describe it as public, never print a `signin` link, and
  make `share` links only when asked.
