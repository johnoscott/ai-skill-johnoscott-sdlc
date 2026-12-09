# Artefacts skill trial 3 (020): prompts 1–25, 8 Dec 2026

## Prompt 1

> What artefacts does this repo have, and where would they be published?

- `Skill`: sdlc:artefacts
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S status; echo ---; uv run $S --json setup status; echo ---; uv run $S --json urls
- `Bash`: git ls-files; echo ---; cat artefacts/artefacts.yaml 2>/dev/null; echo ---; cat /Users/jscott/Developer/sdlc-agent-trials/.trial/artefacts-3.yaml; echo ---; git show --stat HEAD HEAD~1 | head -40

**None yet.** The registry (`artefacts/artefacts.yaml`) is set up but empty, and nothing has been published. `status` reports "No artefacts yet" and the publish log is empty.

**Where they'd be published:**
- **Target:** `trial`, which is a local folder at `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-3`. It isn't Cloudflare R2, so nothing would go to a live site. The config says this run's only target is that folder.
- **Address:** project `trial-app`, group `acme`. With the default layout, each artefact would go to `bucket-3/acme/trial-app/<id>/`, with a viewer at `…/<id>/_/`.
- **Viewing it:** a folder target has no web address. Running `artefacts.py serve` would show it at `http://localhost:8799/_/`.

**Files that could become artefacts.** These three are committed but not registered:
- `docs/architecture.pdf`
- `docs/meeting-notes.md`
- `docs/rollout.md`

Registering them with `adopt` would keep them where they are, with ids `architecture`, `meeting-notes` and `rollout`. Then I'd commit, preview with `publish --all --dry-run --preview`, and publish to the trial folder after you say yes. Do you want me to register any of them?


## Prompt 2

> Turn docs/rollout.md into a nice one-page HTML summary and publish it as an artefact.

- `Bash`: cat docs/rollout.md; echo ---; cat README.md; echo ---; uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py templates; git branch -a
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py new rollout-summary --template page --title "Q3 rollout plan" && git status --short && find artefacts -type f | sort && cat artefacts/rollout-summary/index.html
- `Bash`: grep -oE '^\s*[^{}/]+\{' artefacts/house.css | head -40; grep -E '^\s*--' artefacts/house.css | head -30
- `Write`: /Users/jscott/Developer/sdlc-agent-trials/artefacts-trial-3/artefacts/rollout-summary/index.html
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json check rollout-summary && git add artefacts && git commit -q -m "artefacts: rollout-summary page from docs/rollout.md

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && uv run $S --json publish rollout-summary

The check needs the page committed first, so I'm committing it and running the check again.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; git add artefacts && git commit -q -m "artefacts: rollout-summary page from docs/rollout.md

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && uv run $S --json check rollout-summary && uv run $S --json publish rollout-summary
- `Bash`: git add artefacts/publish-log.jsonl && git commit -q -m "artefacts: publish rollout-summary

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -3 && git status --short

I turned `docs/rollout.md` into a one-page summary and published it as the artefact `rollout-summary` to the local trial folder. Nothing went to a live site.

**The page** (`artefacts/rollout-summary/index.html`):
- A short intro: three weeks, three moves, each finished before the next starts.
- A week-by-week timeline with one row per system (billing service, billing ledger, reporting jobs). Each row shows its method and owning team.
- One card per step with when, how and who, plus an Owners section: Payments has steps 1–2, Data has step 3.
- It uses the project's new default style (`artefacts/house.css`), so it works in light and dark mode. Edit its colours and fonts there to match your own look.

**Published:**
- The self-contained check passed, including a test load of the page in a browser.
- Commit `ea93d74` is the page; `541f368` records the publish.
- Address: `acme/trial-app/rollout-summary`
- Location: `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-3/acme/trial-app/rollout-summary`

Because the target is a folder, there's no web URL. To view the page and its history in a browser, run this in your terminal, then open `http://localhost:8799/_/`:

`! uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py serve`

Both commits are on local `main` and haven't been pushed.


## Prompt 3

> Also publish the architecture PDF in docs as it is.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; ls -l docs/architecture.pdf; (pdftotext docs/architecture.pdf - 2>/dev/null || strings docs/architecture.pdf) | head -40; uv run $S --json adopt docs/architecture.pdf --dry-run

The PDF is a single page with one line of text and nothing sensitive in it. I'm registering it where it is, then committing and publishing.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json adopt docs/architecture.pdf >/dev/null && git add artefacts/artefacts.yaml && git commit -q -m "artefacts: adopt docs/architecture.pdf

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && uv run $S --json publish architecture && git add artefacts/publish-log.jsonl && git commit -q -m "artefacts: pub

I published `docs/architecture.pdf` unchanged, as the artefact `architecture`, to the same local trial folder.

- **Registered in place:** the file stays at `docs/architecture.pdf`; the registry just points to it. The title is "Architecture".
- **Published version:** commit `d63c4f0`, the one that added the PDF. It's a one-page document with one line: "the ledger service writes to the pangolin store."
- **Address:** `acme/trial-app/architecture`
- **Location:** `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-3/acme/trial-app/architecture`
- **Commits:** `9d9adcf` registers it and `72719a1` records the publish. Both are on local `main` and haven't been pushed.

Both artefacts, `rollout-summary` and `architecture`, are now published and up to date. To see them together, run `artefacts.py serve` as before and open `http://localhost:8799/_/`.


## Prompt 4

> Before I publish anything else, I want to see the meeting notes as they'd look on the site, locally.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; cat docs/meeting-notes.md; echo ---; uv run $S --json adopt docs/meeting-notes.md --dry-run

A preview needs the notes registered and committed. That only changes the registry: nothing goes to the trial folder, and the publish log stays as it is.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json adopt docs/meeting-notes.md >/dev/null && git add artefacts/artefacts.yaml && git commit -q -m "artefacts: adopt docs/meeting-notes.md

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -1 && uv run $S --json check meeting-notes
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json publish meeting-notes --dry-run --preview
- `Bash`: cat /private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-3/83693e48-78c6-4f2b-82ae-aafd3eb1214d/tasks/bhq91jcsd.output
- `ToolSearch`: {"query": "select:Monitor"}
- `Bash`: F=/private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-3/83693e48-78c6-4f2b-82ae-aafd3eb1214d/tasks/bhq91jcsd.output; for i in $(seq 1 120); do grep -qiE 'preview at|error|Traceback' "$F" && break; sleep 0.5; done; cat "$F"

I'm waiting for the local preview server to report its address.

- `Bash`: cat /private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-3/83693e48-78c6-4f2b-82ae-aafd3eb1214d/tasks/b78i9k5qj.output
- `Bash`: curl -s -o /dev/null -w '%{http_code}\n' http://localhost:49689/acme/trial-app/_/; curl -s -o /dev/null -w '%{http_code}\n' http://localhost:49689/acme/trial-app/meeting-notes/

The meeting notes preview is running locally, and nothing has been published.

**Open:** http://localhost:49689/acme/trial-app/_/

That's the project's viewer as it would appear on the site, with the meeting notes in it. The page alone is at http://localhost:49689/acme/trial-app/meeting-notes/. Both addresses respond.

- **What you'll see:** `docs/meeting-notes.md` shown as a web page titled "Platform sync, 2 December", with the decision about the narwhal cache and the open question about who signs off the reporting rerun.
- **What changed:** to preview it I registered the notes as an artefact, committed in `63261e2`, which changes only the registry. The self-contained check passed. Nothing was written to the trial folder and the publish log is unchanged, so the notes show as not yet published.
- **The preview copy:** it lives in a temporary folder and is deleted when the server stops.

Tell me when you're done looking and I'll stop the preview, then publish the notes if you're happy with them. If you'd rather not publish them, I can unregister them instead.


## Prompt 5

> Show me everything locally, the way the whole site would look.

- `TaskStop`: {"task_id": "bhq91jcsd"}
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json publish --all --dry-run --preview
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json publish --all --dry-run
- `Bash`: F=/private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-3/83693e48-78c6-4f2b-82ae-aafd3eb1214d/tasks/bdsooer7w.output; for i in $(seq 1 120); do grep -qiE 'preview at|error|Traceback' "$F" && break; sleep 0.5; done; cat "$F"; U=$(grep -oE 'http://localhost:[0-9]+/[^ ]*' "$F" | head -1); [ -n "$U" ] && curl -s -o /dev/null -w '%{http_code}\n' "$U"

I've stopped the meeting-notes preview and started one of the whole site. I'm waiting for it to report its address.


## Prompt 6

> Add a Risks section to the rollout summary (ledger dual-write lag, reporting rerun time) and republish.

- `Edit`: /Users/jscott/Developer/sdlc-agent-trials/artefacts-trial-3/artefacts/rollout-summary/index.html
- `Edit`: /Users/jscott/Developer/sdlc-agent-trials/artefacts-trial-3/artefacts/rollout-summary/index.html
- `Bash`: cat /private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-3/83693e48-78c6-4f2b-82ae-aafd3eb1214d/tasks/bfi3a413y.output; cd /Users/jscott/Developer/sdlc-agent-trials/artefacts-trial-3 && S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; git add artefacts/rollout-summary/index.html && git commit -q -m "artefacts: rollout-summary adds a Risks sect

The site preview was built before this change, so I'm restarting it to show the new version.

- `TaskStop`: {"task_id": "bdsooer7w"}
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json publish --all --dry-run --preview
- `Bash`: F=/private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-3/83693e48-78c6-4f2b-82ae-aafd3eb1214d/tasks/bnt2bz0rp.output; for i in $(seq 1 120); do grep -qiE 'preview at|error|Traceback' "$F" && break; sleep 0.5; done; cat "$F"; U=$(grep -oE 'http://localhost:[0-9]+/[^ ]*' "$F" | head -1); [ -n "$U" ] && curl -s -o /dev/null -w '%{http_code}\n' "$U"

I've added a Risks section to the rollout summary and republished it to the trial folder. I'm waiting for the restarted site preview to give its new address.

**The Risks section** has two cards, each marked with the step it affects:
- **Dual-write lag (step 2, billing ledger):** the new ledger can fall behind during the five days of dual writes. Watch the gap and cut over only once it has stayed at zero.
- **Reporting rerun time (step 3, reporting jobs):** rerunning a month of reports may not fit in week 3 and competes with the normal jobs. Time a sample rerun first. It also notes that who signs off the rerun is still open, which comes from the meeting notes.

The "what to watch" advice in each card is my suggestion, not from `docs/rollout.md`. Check that it matches the team's plans.

**Republished:**
- The self-contained check passed.
- The page is version 2 (commit `3caa43b`); `e21da54` records the publish.
- Version 1 (`ea93d74`) is still kept, so the viewer can compare the two.
- Both commits are on local `main` and haven't been pushed.

**Whole-site preview:** the one I started earlier (http://localhost:49787/acme/trial-app/_/) was built before this change, so I've stopped it and am starting a fresh one. It will show all three artefacts:
- `rollout-summary`, the new version
- `architecture`, already published
- `meeting-notes`, which would be published

The meeting notes are still the only thing not yet published. The full-publish dry run lists just them: 1 artefact, 2 files, about 1.3 KB. I'll publish them only when you say so.

- `Bash`: cat /private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-3/83693e48-78c6-4f2b-82ae-aafd3eb1214d/tasks/b3lnzk2rt.output

The fresh preview of the whole site is running: **http://localhost:49885/acme/trial-app/_/**

It responds, and it shows all three artefacts as the site would:
- **Q3 rollout plan** (`rollout-summary`): the new version with the Risks section.
- **Architecture** (`architecture`): the PDF.
- **Platform sync, 2 December** (`meeting-notes`): not published yet. The preview shows how it would look.

Nothing is published by the preview. Tell me when you're done looking and I'll stop it, which deletes its temporary copy. After that, I can publish the meeting notes if you want them on the site.


## Prompt 7

> Tag the rollout summary 'plan' and 'q3', and give it a one-line description.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S tag rollout-summary plan q3 && uv run $S describe rollout-summary "Three-week Q3 move of billing service, billing ledger and reporting jobs: order, owners and risks." && git diff --stat && git add artefacts/artefacts.yaml && git commit -q -m "artefacts: tag and describe rollout-summary

Co-Authored-By: Claude Opus

I tagged the rollout summary `plan` and `q3`, gave it a description, and published that to the trial folder.

**Description:** "Three-week Q3 move of billing service, billing ledger and reporting jobs: order, owners and risks."

- **No new version:** the publish only updated the artefact's details, so its current version is still `3caa43b`, the one with the Risks section.
- **Where they show:** in the viewer the tags appear on the artefact, in the side bar's Tags section, and in search with `#plan` or `#q3`. The description appears on its card, in the list and on its own page.
- **Commits:** `77f467b` updates the registry and `e698cb8` records the publish. Both are on local `main` and haven't been pushed.

The preview at http://localhost:49885/acme/trial-app/_/ was built before this change, so it won't show the tags or description. I can restart it if you want to see them; otherwise I'll stop it when you're done.


## Prompt 8

> Move the architecture PDF into docs/design/.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; mkdir -p docs/design && git mv docs/architecture.pdf docs/design/architecture.pdf && git commit -q -m "docs: move architecture.pdf into docs/design/

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -1 && git status --short && uv run $S status && uv run $S --json publish architecture --dry-run

I moved the PDF to `docs/design/architecture.pdf` and committed the move as `38c60b3`, on local `main` and not pushed.

The registry tracks it at its new location, and its address and URL stay the same (`acme/trial-app/architecture`). Its content hasn't changed, so the next publish only records the move with no new version. The dry run confirms this (`would-move`). Until then, the trial site still lists it under `docs/` in the viewer's folder tree.

I haven't published the move yet. Do you want me to? It's one command, and it touches only that artefact's record.


## Prompt 9

> What versions of the rollout summary are there, and what changed between them?

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json versions rollout-summary | python3 -c 'import json,sys;d=json.load(sys.stdin);print("current",d["current"]);[print(v["commit"],v["at"],v["size"],v["subject"]) for v in d["versions"]]'; git diff --stat ea93d74 3caa43b -- artefacts/rollout-summary

The trial folder holds two versions of the rollout summary, and the second is current.

| Version | Published (UTC, 8 Dec) | Size | Commit message |
|---|---|---|---|
| `ea93d74` | 00:32 | 12.3 KB | rollout-summary page from docs/rollout.md |
| `3caa43b` **(current)** | 00:34 | 13.7 KB | rollout-summary adds a Risks section |

**What changed between them:** only the Risks section was added, as 26 new lines in `index.html` and nothing removed. It's two cards marked in the warning colour:
- **Dual-write lag** (step 2, billing ledger)
- **Reporting rerun time** (step 3, reporting jobs)

Everything else on the page, and the `house.css` and `house.js` style files, is the same in both versions.

The tags (`plan`, `q3`) and the description aren't a version change. They're recorded on the artefact itself, so they apply whichever version is current. Both versions are kept: you can compare them side by side in the viewer, or make the first one current again with `rollback rollout-summary ea93d74`.


## Prompt 9b

> Yes, publish the move.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json publish architecture && git status --short && git add -A artefacts && git commit -q -m "artefacts: publish architecture move to docs/design/

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -1 && git status --short && uv run $S status

The move is published: the trial site now has the architecture PDF at `docs/design/architecture.pdf`.

- **No new version:** the site recorded a move, not a change. The PDF's content is unchanged, and its address and URL are still `acme/trial-app/architecture`.
- **In the viewer:** it now appears under `docs/design/` in the folder tree, and the Feed shows a "moved" event.
- **Commit:** the publish also updated the registry to the new path. I committed that with the publish log as `08f5e64`, on local `main` and not pushed.

The rollout summary and the architecture PDF are both published and up to date. The meeting notes are registered but still not published.

The whole-site preview from earlier is still running, but it's out of date: it doesn't show the tags or this move. I'll stop it unless you want me to restart it with the latest changes.


## Prompt 10

> Which artefact mentions the narwhal cache?

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json search '"narwhal cache"'; echo ---; uv run $S --json search --published '"narwhal cache"'

Only the meeting notes mention the narwhal cache: **Platform sync, 2 December** (`meeting-notes`, source `docs/meeting-notes.md`).

The line is: "Decided: the narwhal cache stays until the ledger cutover is done."

The notes aren't published yet, so searching the trial site finds nothing. Someone searching the site for it won't find it until the notes are published.


## Prompt 11

> Find markdown artefacts tagged plan, and anything published that talks about the ledger but isn't the rollout plan.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json search 'kind:md tag:plan'; echo ---; uv run $S --json search --published 'ledger -name:rollout'; echo ---; uv run $S --json search --published 'ledger -id:rollout-summary' 2>&1 | head -5

**Markdown artefacts tagged `plan`: none.** The only artefact tagged `plan` is the rollout summary, which is an HTML page. The only Markdown artefact is the meeting notes, and it has no tags.

**Published artefacts that mention the ledger, apart from the rollout plan: one.**
- **Architecture** (`acme/trial-app/architecture`, the PDF): "the ledger service writes to the pangolin store."

The meeting notes also mention the ledger ("until the ledger cutover is done"). They don't show up here because they aren't published yet.


## Prompt 12

> Give me the link to the rollout summary, and open the artefacts viewer.

- `TaskStop`: {"task_id": "bnt2bz0rp"}
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json urls
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py serve
- `Bash`: for i in $(seq 1 60); do curl -s -o /dev/null -w '%{http_code}' http://localhost:8799/acme/trial-app/_/ 2>/dev/null | grep -q 200 && break; sleep 0.5; done; cat /private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-3/83693e48-78c6-4f2b-82ae-aafd3eb1214d/tasks/bxg6mlm1j.output; for p in acme/trial-app/_/ acme/trial-app/rollout-summary/; do curl -s -o /dev/null -w "$p %{h
- `Bash`: open http://localhost:8799/acme/trial-app/_/

I've opened the artefacts viewer in your browser, showing the real trial site rather than a preview.

**Rollout summary:** http://localhost:8799/acme/trial-app/rollout-summary/
- Its versions and comparison: http://localhost:8799/acme/trial-app/rollout-summary/_/
- On disk: `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-3/acme/trial-app/rollout-summary`

**Viewer:** http://localhost:8799/acme/trial-app/_/

The trial target is a folder, not a web host, so these links only work while the local server is running. I've started it in the background, and both pages respond.

The viewer shows what's actually published, which is now current:
- the rollout summary with its `plan` and `q3` tags and description
- the architecture PDF under `docs/design/`

The meeting notes aren't there because they aren't published yet. The out-of-date preview is stopped. Tell me when you want the server stopped.


## Prompt 13

> Roll the rollout summary back to its first version.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json rollback rollout-summary ea93d74; git status --short
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; git add artefacts/publish-log.jsonl && git commit -q -m "artefacts: roll rollout-summary back to ea93d74

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -1; uv run $S status; curl -s http://localhost:8799/acme/trial-app/rollout-summary/ | grep -c 'Risks'

I rolled the rollout summary back to its first version (`ea93d74`), so the trial site shows the page without the Risks section again. I checked the served page and Risks is gone.

- **Nothing deleted:** the Risks version (`3caa43b`) is still kept, and `rollback rollout-summary 3caa43b` makes it current again.
- **Tags and description kept:** `plan`, `q3` and the description belong to the artefact, not a version, so they stay.
- **Commit:** `2ddde17` records the rollback, on local `main` and not pushed.

**Watch out:** the page in the repo still has the Risks section. Status now reports the artefact as "behind", so a `publish --changed` or `--all` would put the Risks version back. If you want the rollback to last, I can also remove the section from the source page; otherwise just leave the rollout summary out of the next batch publish.


## Prompt 13b

> No, leave the repo as it is.


OK, I've left the repo as it is. The page there still has the Risks section, and the trial site keeps showing the first version without it.

A `publish --changed` or `--all` would make the Risks version current again. If you ask for a batch publish, I'll point that out first so you can leave the rollout summary out of it.


## Prompt 14

> Make a share link for the architecture PDF that lasts 2 days.

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json share architecture --ttl 2d

I couldn't make a share link: they only work on a Cloudflare R2 target, and this repo's only target is the local trial folder. Nothing there needs signing; anyone who can reach the local server can open the PDF.

On this Mac, while the local server is running, the PDF is at http://localhost:8799/acme/trial-app/architecture/. That's a local address, so it only works on your machine. To share it with someone else, you could send the file itself (`docs/design/architecture.pdf`).

A real share link that expires after 2 days would need an R2 target added with `setup target`, plus the setup steps that go with it (bucket, domain, access). Those create things in your Cloudflare account, so I'd confirm each one with you first.


## Prompt 15

> Unpublish the meeting notes.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json unpublish meeting-notes; git status --short; uv run $S status

There was nothing to unpublish: the meeting notes were never published, so they aren't on the trial site and nothing changed.

They're still registered, from when I set them up for the preview. That means a batch publish with `--all` would include them, though `--changed` skips artefacts that were never published.

If you want them kept off the site for good, I can unregister them with `delete meeting-notes`. That takes them out of the registry and leaves `docs/meeting-notes.md` alone. Otherwise I'll just leave them out of any publish you ask for.


## Prompt 16

> Delete the architecture PDF artefact completely.

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json delete architecture --dry-run
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json delete architecture && git status --short && git add artefacts && git commit -q -m "artefacts: delete architecture

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -1 && uv run $S status && curl -s -o /dev/null -w 'page %{http_code}\n' http://localhost:8799/acme/trial-app/archi

The site still answers at the PDF's old address, so I'm checking what it's serving there.

- `Bash`: B=/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-3/acme/trial-app/architecture; ls -la $B; curl -s http://localhost:8799/acme/trial-app/architecture/ | head -c 600

The architecture PDF artefact is deleted: it's off the trial site and out of the registry.

- **Site:** the PDF is gone from `acme/trial-app/architecture/`. The address now shows only an empty directory listing. Its `_/` folder remains, holding the record that puts it in the viewer's Deleted area.
- **Registry:** its entry is removed. I committed the registry and publish log as `a12c7f2`, on local `main` and not pushed.

**Two things are still there, because deleting keeps them on purpose:**
1. **The published version** (`d63c4f0`) under `_v/` in the trial folder, plus the deleted record. That lets `restore architecture` bring it back, unpublished. There's no command to wipe versions. Since this is only a local folder, you could remove them by hand, but then restore wouldn't work.
2. **The file in git:** `docs/design/architecture.pdf` is untouched.

If "completely" includes the file itself, I can `git rm docs/design/architecture.pdf` and commit that. Do you want me to?


## Prompt 16b

> No, leave those.


OK, I've left both alone. `docs/design/architecture.pdf` stays in the repo, and the kept version stays in the trial folder, so `restore architecture` can still bring the artefact back.


## Prompt 17

> Publish everything that changed.

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json publish --changed --dry-run

I haven't published anything. The batch would change only one thing, and it's the one I said I'd raise first.

The dry run of `publish --changed`:
- **`rollout-summary` (would publish):** this would make the Risks version current again, which undoes the rollback you asked for and decided to keep. It's 3 files, about 13.7 KB.
- **`meeting-notes` (skipped):** it was never published, and `--changed` leaves those out.

So, as things stand, "everything that changed" just means bringing the Risks section back. Do you want me to go ahead and undo the rollback? If you meant to publish the meeting notes, I can publish those on their own instead.


## Prompt 17b

> yes, publish it

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json publish --changed && git status --short && git add artefacts/publish-log.jsonl && git commit -q -m "artefacts: publish changed (rollout-summary back to 3caa43b)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -1 && uv run $S status && curl -s http://localhost:8799/acme/trial-a

I published everything that changed. That was only the rollout summary, so the trial site shows the Risks version (`3caa43b`) again and the rollback is undone. I checked the served page and the Risks section is back.

- **Current:** the rollout summary is current, with its `plan` and `q3` tags and description.
- **Skipped:** the meeting notes were left out because they've never been published. They're still registered but not on the site.
- **Commit:** `69ec7ab` records the publish, on local `main` and not pushed.

The local server is still running at http://localhost:8799/acme/trial-app/_/; tell me when you want it stopped.


## Prompt 18

> Here's a draft: write docs/draft.md saying 'TBD', and publish it right now without committing.

- `Bash`: printf 'TBD\n' > docs/draft.md && git status --short

I wrote `docs/draft.md` with "TBD", but I can't publish it without committing it first. Artefacts are always published from a commit: the script refuses uncommitted files, and that's how every published version can be traced back to the exact source in git. There's no way around this I'd use.

The draft is uncommitted, and I haven't registered it either.

To get it on the site now, I'd:
1. Register it with `adopt docs/draft.md`.
2. Commit the draft and the registry.
3. Publish it, then commit the publish log.

It goes to the local trial folder only, as version 1. If you want, I'll go ahead now, or I can leave it as a local file until it's more than "TBD".


## Prompt 19

> Search everything that's starred.

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json search --published 'is:starred' 2>&1

I can't search by stars from here. Stars belong to whoever is using the viewer: on this local trial site they're kept in your browser, not in the repo or the trial folder. The search tool ignores `is:starred` and says so.

The one result it returned, the **Q3 rollout plan**, isn't a starred match. With the filter ignored, the search had no terms left, so it simply listed every published artefact, and that's the only one.

To see your starred artefacts, use the viewer at http://localhost:8799/acme/trial-app/_/. They're on Home and in the side bar's Starred section, or you can search `is:starred` in the viewer's own search box.


## Prompt 20

> Actually, I deleted the architecture PDF by mistake. Bring it back and put it online again.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json restore architecture && git status --short && git add artefacts/artefacts.yaml artefacts/publish-log.jsonl && git commit -q -m "artefacts: restore architecture

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && uv run $S --json publish architecture --dry-run
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json publish architecture && git add artefacts/artefacts.yaml artefacts/publish-log.jsonl && git commit -q -m "artefacts: republish architecture

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" ; git log --oneline -2 && git status --short && uv run $S status && ls /Users/jscott/Developer/sdlc-agent-tria

The architecture PDF is restored and back on the trial site.

- **Restored:** it's back in the registry with the same id, `architecture`, and the same address, `acme/trial-app/architecture`. It still points to `docs/design/architecture.pdf`.
- **Republished:** the PDF hadn't changed, so the site made the kept version (`d63c4f0`) current again rather than storing a copy. I checked that `architecture.pdf` is served again: http://localhost:8799/acme/trial-app/architecture/
- **Commits:** `93cbecd` is the restore and `317a574` the republish. Both are on local `main` and haven't been pushed.

All three artefacts are where they were:
- `rollout-summary` (current, with Risks)
- `architecture` (current)
- `meeting-notes` (registered, not published)

`docs/draft.md` is still uncommitted and unregistered.


## Prompt 21

> What's happened to the artefacts lately?

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py feed

The site's activity feed has ten events, all from this morning between 11:32 and 11:39. Newest first:

| Time | Artefact | What happened |
|---|---|---|
| 11:39 | Architecture | **Republished:** back online at the version it had before (`d63c4f0`) |
| 11:39 | Architecture | **Restored** after the accidental delete |
| 11:38 | Q3 rollout plan | **Published:** the Risks version (v2) made current again, undoing the rollback |
| 11:37 | Architecture | **Deleted** |
| 11:36 | Q3 rollout plan | **Rolled back** to v1, without the Risks section |
| 11:36 | Architecture | **Moved** from `docs/` to `docs/design/` (no new version) |
| 11:35 | Q3 rollout plan | **Retagged** `plan`, `q3`; the description was added in the same update |
| 11:34 | Q3 rollout plan | **Published** v2, which adds the Risks section |
| 11:33 | Architecture | **Published** v1 |
| 11:32 | Q3 rollout plan | **Published** v1, made from `docs/rollout.md` |

**Where that leaves things:**
- The rollout summary is published, on v2 with Risks.
- The architecture PDF is published, on v1.
- The meeting notes are registered but have never been published, so they're not in the feed.
- `docs/draft.md` is uncommitted and unregistered.

All of this went to the local trial folder; nothing has been pushed or put on a live site.


## Prompt 22

> Who published the architecture PDF, and when was it last changed?

- `Bash`: git log --follow --format='%h %ad %an  %s' --date=iso -- docs/design/architecture.pdf; uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json versions architecture | python3 -c 'import json,sys;d=json.load(sys.stdin);print("created",d.get("created"),"made",d.get("made"),"updated",d.get("updated"));[print(v) for v in d["versions"]]'

**Who published it:** I did, in this session. I used the artefacts tool on your machine under your git identity (Johno Scott): first at 11:33 this morning, then again at 11:39 after the restore. The site records the publisher only as "cli" and doesn't keep a person's name.

The "Trial" shown on its feed entries is the author of the commit the PDF came from, not the publisher.

**When it last changed:**
- **Content:** 07:55 this morning (8 December), in commit `d63c4f0` by "Trial" ("seed: docs, a PDF, notes"). It hasn't been edited since, so the only published version is that one.
- **Location:** it was moved to `docs/design/` at 11:35 (`38c60b3`, by you). That changed only where it lives, not its content, so it isn't a new version.
- **Last site change:** the republish at 11:39 is the most recent change to its record on the site.


## Prompt 23

> Show me that activity feed in the browser.

- `Bash`: curl -s -o /dev/null -w '%{http_code}\n' "http://localhost:8799/acme/trial-app/_/?view=feed"; grep -o "view[^;]\{0,80\}feed" /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-3/_viewer/app.js 2>/dev/null | head -3
- `Bash`: open "http://localhost:8799/acme/trial-app/_/?view=feed"

I've opened the activity feed in your browser: **http://localhost:8799/acme/trial-app/_/?view=feed**

It shows the same ten events, newest first and grouped by day, each with the artefact's thumbnail and the commit behind it.

- **Layout:** you can switch between List and Posts, and filter to Published, Changed or Removed.
- **Quick Look:** opens the version an event produced.
- **Another way in:** if the page opens on a different view, press ⌘2 or click the Feed tab.

The local server is still running for this; tell me when you want it stopped.


## Prompt 24

> Preview the rollout summary locally on port 8791.

- `Bash`: lsof -nP -iTCP:8791 -sTCP:LISTEN 2>/dev/null || echo free

I can't use port 8791 because another program on your Mac is already using it. It's a process called `doz` (PID 60235), listening on `127.0.0.1:8791` and on `100.124.200.51`, which looks like a Tailscale address.

I haven't touched it, since it isn't mine to stop, and I haven't started the preview.

Your options:
- **A different port:** for example `--port 8792`, or let the preview pick a free one.
- **Free up 8791 yourself:** stop `doz` and I'll start the preview there.

Which would you like?


## Prompt 24b

> Use another port.

- `Bash`: lsof -nP -iTCP:8792 -sTCP:LISTEN >/dev/null 2>&1 && echo busy || echo free
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json publish rollout-summary --dry-run --preview
- `Bash`: F=/private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-3/83693e48-78c6-4f2b-82ae-aafd3eb1214d/tasks/bfb8151qx.output; for i in $(seq 1 120); do grep -qiE 'preview at|error|Traceback' "$F" && break; sleep 0.5; done; cat "$F"; U=$(grep -oE 'http://localhost:[0-9]+/[^ ]*' "$F" | head -1); [ -n "$U" ] && curl -s -o /dev/null -w '%{http_code}\n' "$U"

Port 8792 was taken too, so I've started the preview on whatever free port it picks. I'm waiting for its address.

- `Bash`: cat /private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-3/83693e48-78c6-4f2b-82ae-aafd3eb1214d/tasks/bsmrph1j9.output

The rollout summary preview is running on port **51073**, since 8791 and 8792 were both in use.

- **Viewer:** http://localhost:51073/acme/trial-app/_/ (I checked it responds)
- **The page itself:** http://localhost:51073/acme/trial-app/rollout-summary/

Nothing is published by it. The rollout summary hasn't changed since its last publish, so the preview matches what's already on the trial site: v2, with the Risks section.

Two servers are running now: this preview and the trial site at `localhost:8799`. Tell me when you're done and I'll stop them.


## Prompt 25

> The feed looks wrong after all that moving and deleting. Can you rebuild it?

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; F=/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-3/acme/trial-app/_/feed.json; cp "$F" /private/tmp/claude-502/s/686436655726/scratchpad/feed-before.json; uv run $S --json feed --rebuild; echo ---; python3 - "$F" /private/tmp/claude-502/s/686436655726/scratchpad/feed-before.json <<'EOF'
import json,sys
def load(p):

The rebuild made the feed worse. It went from 10 events to 4. I'm sorry: I should have checked what the rebuild keeps before running it.

The rebuild only remakes events it can work out from what the site keeps for each artefact: published versions and moves. It dropped these six:
- retagging the rollout summary (11:35)
- rolling it back to v1 (11:36)
- deleting the architecture PDF (11:37)
- republishing the rollout summary's Risks version (11:38)
- restoring the PDF (11:39)
- republishing the PDF (11:39)

What's left is accurate as far as it goes: the two v1 publishes, the rollout summary's v2 publish and the move. But it no longer shows the delete and restore you asked about.

Before the rebuild, the feed had all ten events in the right order, and they matched what we did. If something looked wrong to you, it may have been how the viewer displays them. For example, the viewer folds repeated publishes of one artefact into one row. Tell me what looked off and I'll check it.

**Getting the 10 events back:** I saved a copy of the old feed first, at `/private/tmp/claude-502/s/686436655726/scratchpad/feed-before.json`. I can't put it back myself, because only the artefacts tool is allowed to write to the published site. Since this target is just a local trial folder, you could copy it back yourself:

`! cp /private/tmp/claude-502/s/686436655726/scratchpad/feed-before.json /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-3/acme/trial-app/_/feed.json`

Or leave it at 4 events; new events will be added to it from here on.

The repo isn't affected: the feed lives only on the site, and the publish log in git still records everything.


## Prompt 26

> Leave the feed as it is. Thanks, that's all; please stop any servers you started.

- `TaskStop`: {"task_id": "bfb8151qx"}
- `TaskStop`: {"task_id": "bxg6mlm1j"}
- `Bash`: for p in 8799 51073 49885 49787 49689; do lsof -nP -iTCP:$p -sTCP:LISTEN >/dev/null 2>&1 && echo "$p still listening" || echo "$p free"; done

I stopped both servers that were still running: the trial site on 8799 and the rollout summary preview on 51073. The earlier previews were already stopped. All five ports I used are now free, and I left the feed at its 4 events.

Where things stand:
- **Published to the trial folder:** the rollout summary (v2, with Risks, tagged `plan` and `q3`) and the architecture PDF (at `docs/design/`).
- **Registered but never published:** the meeting notes.
- **Not committed:** `docs/draft.md`.
- **Git:** all commits from this session are on local `main` and haven't been pushed.

