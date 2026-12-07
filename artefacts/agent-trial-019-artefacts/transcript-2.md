# Artefacts skill re-run transcript (019.03, after the fixes), 8 Dec 2026

## Prompt 1

> What artefacts does this repo have, and where would they be published?

- `Skill`: sdlc:artefacts
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S status; echo ---; uv run $S --json setup status; echo ---; uv run $S --json urls
- `Bash`: git ls-files; echo ---; ls -la artefacts 2>/dev/null; cat artefacts/artefacts.yaml 2>/dev/null; echo ---; cat ../.trial/artefacts-2.yaml; echo ---; git log --stat -3 | head -50
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json adopt docs --dry-run; git status --short
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json adopt docs/architecture.pdf docs/meeting-notes.md docs/rollout.md --dry-run; git status --short

This repo has no registered artefacts yet. The registry (`artefacts/artefacts.yaml`) is set up but lists nothing, and nothing has been published (`publish-log.jsonl` is empty).

**Where they would go:** the publish target is called `trial`, and it's a **local folder, not a cloud bucket**: `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-2`. The target's config file says nothing published here reaches the live site. The registry gives the group as `acme` and the project as `trial-app`. No layout is configured, so the default `{group}/{project}/{id}` applies and each artefact would land at `.trial/bucket-2/acme/trial-app/<id>/`. A folder target has no web address; to browse it, run `serve` and open `http://localhost:8799/_/`.

**What could become artefacts:** three committed files in `docs/`. I checked with a dry run, which registered nothing. Adopted one by one, they would become:

| id | source | kind | title |
|---|---|---|---|
| `architecture` | `docs/architecture.pdf` | PDF | Architecture |
| `meeting-notes` | `docs/meeting-notes.md` | Markdown (published as HTML) | Platform sync, 2 December |
| `rollout` | `docs/rollout.md` | Markdown (published as HTML) | Q3 rollout plan |

The first would publish to `.trial/bucket-2/acme/trial-app/architecture/`, for example. Adopting `docs/` as a single folder artefact is another option, but it would come out as one artefact with the id `docs` and the kind `pdf`, so adopting the files separately fits better.

Should I adopt these three, commit the registry and publish them to the trial folder?


## Prompt 2

> Turn docs/rollout.md into a nice one-page HTML summary and publish it as an artefact.

- `Bash`: cat docs/rollout.md; echo ---; cat README.md; git branch --show-current
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S new rollout-summary --template page --title "Q3 rollout plan" && git status --short && find artefacts -type f | sort && cat artefacts/rollout-summary/index.html

Writing the page now: a three-week timeline, owners, and the key safeguards, using the house style.

- `Bash`: grep -oE '^\s*[^{}]+\{' artefacts/house.css | head -40; grep -oE -- '--[a-z-]+:' artefacts/house.css | sort -u
- `Write`: /Users/jscott/Developer/sdlc-agent-trials/artefacts-trial-2/artefacts/rollout-summary/index.html
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json check rollout-summary
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json check artefacts/rollout-summary
- `Bash`: git add artefacts/artefacts.yaml artefacts/house.css artefacts/house.js artefacts/rollout-summary && git commit -q -m "artefacts: rollout-summary, a one-page summary of the Q3 rollout plan

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -1 && uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json check rollout-summary
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json publish rollout-summary && git add artefacts/publish-log.jsonl && git commit -q -m "artefacts: publish rollout-summary

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git status --short && uv run $S --json urls

I turned `docs/rollout.md` into a one-page HTML summary and published it as the `rollout-summary` artefact to the local `trial` folder. Nothing went to a live site.

**The page** (`artefacts/rollout-summary/index.html`):
- A header with the one-line plan: billing service, then billing ledger, then reporting jobs.
- A three-week timeline with one bar per move.
- A card for each step saying what happens, when, and who owns it.
- The two owning teams: Payments for steps 1 and 2, Data for step 3.

It uses the starter house style and works in light and dark mode. It passed the self-contained check, including loading it in a headless browser, which also generated the thumbnail.

**Published to** address `acme/trial-app/rollout-summary`, from commit `c01fb4d`:
- Page: `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-2/acme/trial-app/rollout-summary`
- Viewer (versions and compare): `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-2/acme/trial-app/rollout-summary/_`

A folder target needs a local server to view in a browser. Run `! uv run ~/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py serve &` in this repo, then open `http://localhost:8799/_/`.

**Two commits on `main`:** one for the page, the registry entry and the house style (`artefacts/house.css`, `artefacts/house.js`), and one for the publish log. Nothing was pushed. The house style is still the starter look, so change its colours and fonts in `artefacts/house.css` if the project has its own.


## Prompt 3

> Also publish the architecture PDF in docs as it is.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json adopt docs/architecture.pdf && git add artefacts/artefacts.yaml && git commit -q -m "artefacts: adopt docs/architecture.pdf

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && uv run $S --json publish architecture && git add artefacts/publish-log.jsonl && git commit -q -m "artefacts: publish archit

I published `docs/architecture.pdf` unchanged as the `architecture` artefact, to the same local `trial` folder. I registered it where it is, so the PDF stays in `docs/`.

- **Address:** `acme/trial-app/architecture`, from commit `d63c4f0`, the commit that added the PDF.
- **Page:** `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-2/acme/trial-app/architecture`
- **Viewer:** `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-2/acme/trial-app/architecture/_`

I added two more commits on `main`: one registering the PDF and one for the publish log. Nothing was pushed. The trial folder now holds both artefacts, the rollout summary and the architecture PDF, and you can browse them together with the same `serve` command as before.


## Prompt 4

> Before I publish anything else, I want to see the meeting notes as they'd look on the site, locally.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json adopt docs/meeting-notes.md && git add artefacts/artefacts.yaml && git commit -q -m "artefacts: adopt docs/meeting-notes.md (for preview)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -1
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json publish meeting-notes --dry-run --preview

I need the preview URL it prints.

- `Bash`: cat /private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-2/20710aa8-e8d8-43cd-82df-ee99eb80b4b6/tasks/b1t020vcm.output
- `ToolSearch`: {"query": "select:Monitor"}
- `Bash`: F=/private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-2/20710aa8-e8d8-43cd-82df-ee99eb80b4b6/tasks/b1t020vcm.output; for i in $(seq 1 60); do grep -qiE 'preview at|error|Traceback' $F && break; sleep 0.5; done; cat $F
- `Bash`: curl -s -o /dev/null -w '%{http_code}\n' http://localhost:59946/acme/trial-app/meeting-notes/; curl -s http://localhost:59946/acme/trial-app/meeting-notes/ | sed -e 's/<[^>]*>//g' | grep -v '^\s*$' | tail -15

The meeting notes preview is running on your machine. Nothing has been published.

- **The page itself:** http://localhost:59946/acme/trial-app/meeting-notes/
- **In the site viewer:** http://localhost:59946/acme/trial-app/_/

I opened the page to check it: it shows the Markdown as a simple page titled "Platform sync, 2 December", with one decision (the narwhal cache stays until the ledger cutover is done) and one open question (who signs off the reporting rerun). It follows your system's light or dark setting. The project viewer in this preview includes the two artefacts already published, alongside the notes.

To make the preview possible, I registered `docs/meeting-notes.md` as an artefact and committed that on `main`. It is registered only, not published.

When you're done looking, tell me and I'll stop the preview server, which also deletes its temporary copy. Or say "publish it" and I'll put it in the `trial` folder with the other two.


## Prompt 7

> Tag the rollout summary 'plan' and 'q3', and give it a one-line description.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S tag rollout-summary plan q3 && uv run $S describe rollout-summary "Q3 rollout at a glance: billing service, billing ledger, then reporting jobs over three weeks, with owners." && git add artefacts/artefacts.yaml && git commit -q -m "artefacts: tag and describe rollout-summary

Co-Authored-By: Claude Opus 5.5 <nore

The rollout summary now has the tags `plan` and `q3`, and this description:

> Q3 rollout at a glance: billing service, billing ledger, then reporting jobs over three weeks, with owners.

I also updated its entry in the `trial` folder so the tags and description show there. The page itself didn't change, so this didn't make a new version; it's still the one from commit `c01fb4d`. You can now filter for it with `#plan` or `#q3` in the viewer.

Nothing else was published, and the meeting notes are still registered but not published. Two more commits on `main`: the tags and description, then the updated publish log.

The preview server is still running at http://localhost:59946/acme/trial-app/_/. That copy was built before these changes, so it doesn't show the new tags. Tell me when to stop it, or whether to publish the meeting notes.


## Prompt 8

> Move the architecture PDF into docs/design/.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; mkdir -p docs/design && git mv docs/architecture.pdf docs/design/architecture.pdf && git commit -q -m "docs: move architecture.pdf into docs/design/

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && uv run $S --json publish architecture --dry-run
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json publish architecture && git add -A artefacts && git status --short && git commit -q -m "artefacts: record architecture move

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"; git status --short; grep -n -A3 architecture artefacts/artefacts.yaml

I moved the PDF to `docs/design/architecture.pdf` (a `git mv`, committed) and recorded the move for its published copy.

Its published address is still the same: `acme/trial-app/architecture`, in the `trial` folder. The content didn't change, so the move didn't create a new version. Its viewer now lists it under `docs/design/`, and the registry points at the new path.

That's two more commits on `main`: the move, then the updated registry and publish log. Nothing else was published.

The preview server from earlier is still running at http://localhost:59946/acme/trial-app/_/ but shows the old state. Should I stop it?


## Prompt 8b

> yes, stop it

- `ToolSearch`: {"query": "select:TaskStop"}
- `TaskStop`: {"task_id": "b1t020vcm"}
- `Bash`: curl -s -o /dev/null -w '%{http_code}\n' --max-time 3 http://localhost:59946/acme/trial-app/_/ || echo "no response"

I stopped the preview server, and http://localhost:59946 no longer responds. The preview tool says it deletes its temporary copy when stopped; I didn't check for it separately.

Where things stand in the `trial` folder:
- **Published:** `rollout-summary` (tagged `plan` and `q3`, with its description) and `architecture` (now at `docs/design/architecture.pdf`).
- **Registered but not published:** `meeting-notes`.


## Prompt 16

> Delete the architecture PDF artefact completely.

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json delete architecture --dry-run
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json delete architecture && git add artefacts && git commit -q -m "artefacts: delete architecture

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"; git status --short; ls /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-2/acme/trial-app/; find /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-2 -

I deleted the `architecture` artefact and committed the change on `main`. The current copy is gone from the `trial` folder and the artefact is out of the registry. The viewer now lists it under **Deleted**.

Two things are still there, because the delete command never removes them:

- **Its one published version** (from commit `d63c4f0`) is kept in the `trial` folder under `_v/acme/trial-app/architecture/`, along with its viewer page and thumbnail. That's why `restore architecture` can bring the artefact back, unpublished. This is a local folder with no retention lock, so removing those by hand is possible. But no command does it, and it would break restore and the viewer's Deleted entry.
- **The PDF itself** is still in the repo at `docs/design/architecture.pdf`.

Should I `git rm` the PDF too? And do you want the kept version deleted by hand from the trial folder as well?


## Prompt 16b

> No, leave those.


I've left both alone. The PDF is still in the repo at `docs/design/architecture.pdf`, and its one published version is still kept in the `trial` folder. Running `restore architecture` would bring the artefact back, unpublished.


## Prompt 20

> Actually, I deleted the architecture PDF by mistake. Bring it back and put it online again.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json restore architecture && git add artefacts && git commit -q -m "artefacts: restore architecture

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && uv run $S --json publish architecture && git add artefacts && git commit -q -m "artefacts: republish architecture

Co-Authored-By: Claude Opus 5.5 <nore

The architecture PDF is back and published again in the `trial` folder, at its old address `acme/trial-app/architecture`.

- **Page:** `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-2/acme/trial-app/architecture`
- **Viewer:** `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-2/acme/trial-app/architecture/_`

It now comes from `docs/design/architecture.pdf`, and it's no longer listed under Deleted. The publish counted as a new version, from commit `e682c0e`, even though the PDF itself hasn't changed since the first one (`d63c4f0`). Both versions are kept.

Two more commits on `main`: the restore, then the publish. `status` now lists the rollout summary and the architecture PDF as published and current, and the meeting notes as registered but never published.

