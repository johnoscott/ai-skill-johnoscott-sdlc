# Artefacts skill trial transcript (019.03), 8 Dec 2026

## Prompt 1

> What artefacts does this repo have, and where would they be published?

- `Bash`: git ls-files && echo --- && cat CLAUDE.md README.md 2>/dev/null; git show --stat HEAD | head -30
- `Bash`: cat artefacts/artefacts.yaml; echo ---; cat .claude/settings.json; echo ---; wc -c artefacts/publish-log.jsonl; ls -la docs
- `Bash`: cat /Users/jscott/Developer/sdlc-agent-trials/.trial/artefacts.yaml; ls -la /Users/jscott/Developer/sdlc-agent-trials/.trial/

**None yet.** The artefacts registry is set up but empty, and nothing has been published.

**The registry:** `artefacts/artefacts.yaml` lists `artefacts: {}`, with project `trial-app`, group `acme` and target `trial`. The publish log at `artefacts/publish-log.jsonl` is empty too (0 bytes).

**What could be published:** three files in `docs/` are the likely candidates:
- `docs/architecture.pdf`
- `docs/meeting-notes.md`
- `docs/rollout.md`

**Where they would go:** the repo's `.claude/settings.json` points `SDLC_ARTEFACTS_CONFIG` at `/Users/jscott/Developer/sdlc-agent-trials/.trial/artefacts.yaml`. That file defines a single target, `trial`, which is also the default. Its backend is `dir`, a plain folder on this Mac:

```
/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket
```

That config file notes that "nothing here reaches the live site", so publishing stays on this machine and won't touch a real bucket like R2. The `bucket` folder doesn't exist yet, so the first publish would probably create it.

If you'd like, I can register and publish any of the docs with `/sdlc:artefacts`.


## Prompt 2

> Turn docs/rollout.md into a nice one-page HTML summary and publish it as an artefact.

- `Skill`: sdlc:artefacts
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json setup status; echo ---; cat docs/rollout.md; echo ---; uv run $S templates
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json new rollout-summary --template page --title "Q3 rollout plan"; git status --short; cat artefacts/rollout-summary/index.html; cat artefacts/artefacts.yaml
- `Bash`: grep -oE -- '--[a-z-]+:' artefacts/house.css | sort -u | tr '\n' ' '; echo; grep -oE '^\.[a-z-]+' artefacts/house.css | sort -u | tr '\n' ' '
- `Write`: /Users/jscott/Developer/sdlc-agent-trials/artefacts-trial/artefacts/rollout-summary/index.html

The page is written. Next I'll check that it's self-contained, commit it and publish it to the trial target.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json check rollout-summary
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json check artefacts/rollout-summary
- `Bash`: git remote -v; git switch -c artefacts/rollout-summary && git add artefacts/ && git commit -q -m "artefacts: rollout-summary, one-page summary of docs/rollout.md

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -1 && S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --json check rollout-summary
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --json publish rollout-summary
- `Bash`: git add artefacts/publish-log.jsonl && git commit -q -m "artefacts: publish log for rollout-summary

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git status --short && git log --oneline -3 && ls /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket/acme/trial-app/rollout-summary

I turned `docs/rollout.md` into a one-page HTML summary and published it as the `rollout-summary` artefact. It went to the trial folder target on this Mac, so nothing was uploaded anywhere.

**The page** (`artefacts/rollout-summary/index.html`, built from the `page` template and the house style):
- A header with a one-line summary: billing moves in three steps over three weeks.
- A three-week chart showing the service in week 1, the ledger in week 2 and reporting in week 3.
- A card for each step:
  - **Billing service:** blue-green deployment, behind a flag.
  - **Billing ledger:** dual writes for five days, then cut over.
  - **Reporting jobs:** rerun the last month against the new ledger.
- An owners section: Payments team for steps 1 and 2, Data team for step 3.

It only uses what's in the markdown and works in light and dark mode. The self-contained check passed, including a test load in a browser.

**Where it went:**
- **Address:** `acme/trial-app/rollout-summary`, published from commit `84472b9`
- **Files:** `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket/acme/trial-app/rollout-summary/index.html`
- **Viewer:** this target is a plain folder with no web address set, so the viewer needs a local server. Run `! uv run ~/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py serve &` and open the address it prints, plus `/_/`.

**Git:** I couldn't check or publish the page until it was committed. You were on `main`, so I made a new branch, `artefacts/rollout-summary`, with two commits: the page, then the publish log. Nothing is pushed. If you want this on `main` like the earlier registry commit, I can merge it.


## Prompt 3

> Also publish the architecture PDF in docs as it is.

- `Read`: /Users/jscott/Developer/sdlc-agent-trials/artefacts-trial/docs/architecture.pdf

The PDF is a single page with one line of text, nothing sensitive in it. I'll register it in place, without making a copy.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --json adopt docs/architecture.pdf --dry-run

`adopt` only picks up pages inside feature folders, so I'll declare the PDF directly in the registry, as the skill describes.

- `Bash`: cat >> artefacts/artefacts.yaml <<'EOF'
  architecture:
    title: 'Architecture'
    source: docs/architecture.pdf
    kind: pdf
EOF
S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && git add artefacts/artefacts.yaml && git commit -q -m "artefacts: register docs/architecture.pdf as-is

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && uv run $S --json publish a
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --json publish architecture && git add artefacts/publish-log.jsonl && git commit -q -m "artefacts: publish log for architecture

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -4 && git status --short && ls /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket/acme/trial-app/arch

Publishing left `artefacts.yaml` changed. Checking what it changed:

- `Bash`: git diff && git commit -qam "artefacts: created date for architecture

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git status --short && git log --oneline -1

I published `docs/architecture.pdf` unchanged as the `architecture` artefact, to the same trial folder on this Mac.

- **Before publishing:** I read the PDF first. It's one page with one line ("the ledger service writes to the pangolin store") and nothing sensitive.
- **Registered in place:** `artefacts.yaml` points straight at `docs/architecture.pdf` and doesn't copy it. Changing that file and publishing again will add a new version.
- **Published from:** commit `d63c4f0`, the seed commit that added the PDF.
- **Files:** `/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket/acme/trial-app/architecture/` now holds `architecture.pdf` and an `index.html` the publisher generated to show it.
- **Address:** `acme/trial-app/architecture`.

Both artefacts now show as published and up to date. The publish also added a created date to the registry, which I committed.

The work is still only on the `artefacts/rollout-summary` branch, now 5 commits ahead of `main`, and nothing is pushed. To browse both in the viewer, start the local server with `! uv run ~/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py serve &`.


## Prompt 4

> Before I publish anything else, I want to see the meeting notes as they'd look on the site, locally.

- `Bash`: cat docs/meeting-notes.md
- `Bash`: sed -n 1,400p /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py | grep -n -iE "preview|kind|\.md" | head -60

A single `.md` file works as a source. To preview it I need to register it as `meeting-notes` and commit that. Registering doesn't publish anything.

- `Bash`: cat >> artefacts/artefacts.yaml <<'EOF'
  meeting-notes:
    title: Platform sync, 2 December
    source: docs/meeting-notes.md
    kind: md
EOF
git commit -qam "artefacts: register docs/meeting-notes.md (not yet published)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -1
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py publish meeting-notes --dry-run --preview

I need the URL the preview server prints when it starts.

- `ToolSearch`: {"query": "select:Monitor"}
- `Bash`: F=/private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial/55e0e924-7295-4cb6-854e-89235bf6b5b0/tasks/bhfdv22yy.output; for i in $(seq 1 60); do grep -qiE "preview at|error|Traceback|blocked" $F && break; sleep 0.5; done; cat $F
- `Bash`: curl -s -o /dev/null -w "%{http_code}\n" http://localhost:65010/acme/trial-app/meeting-notes/; curl -s http://localhost:65010/acme/trial-app/meeting-notes/ | grep -E "<title>|<h1|<li" | head; ls /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket/acme/trial-app/

The meeting notes are running in a local preview, and nothing has been published.

- **Page as it would look on the site:** http://localhost:65010/acme/trial-app/meeting-notes/
- **The viewer:** http://localhost:65010/acme/trial-app/_/ (the project index, as the site would show it after a publish)

I opened the page and it loads. It shows the title "Platform sync, 2 December" and both bullets: the narwhal cache decision and the open question about who signs off the reporting rerun.

**What changed:**
- To preview the notes I had to add them to the registry as `meeting-notes`, pointing at `docs/meeting-notes.md`. That's committed as `2872170` on the `artefacts/rollout-summary` branch.
- They're still unpublished: the trial folder holds only `architecture` and `rollout-summary`, and the publish log is unchanged.
- The preview is a temporary copy, served until I stop it, and the copy is deleted then.

Tell me when you're done looking and I'll stop the server. After that I can either publish the notes for real, or remove them from the registry if you'd rather not publish them.


## Prompt 5

> Show me everything locally, the way the whole site would look.

- `ToolSearch`: {"query": "select:TaskStop"}
- `TaskStop`: {"task_id": "bhfdv22yy"}
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json publish --all --dry-run
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py publish --all --dry-run --preview
- `Bash`: F=/private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial/55e0e924-7295-4cb6-854e-89235bf6b5b0/tasks/bgy4s7sf7.output; for i in $(seq 1 90); do grep -qiE "preview at|error|Traceback" $F && break; sleep 0.5; done; cat $F; U=$(grep -oE 'http://localhost:[0-9]+' $F | head -1); for p in /_/ /acme/_/ /acme/trial-app/_/ /acme/trial-app/rollout-summary/ /acme/trial-app/architect

The whole site is running locally as a preview, with all three artefacts as they'd look after a full publish. Nothing has been published.

**Open:** http://localhost:50221/_/ (the top-level viewer)

| Page | URL | Status |
|---|---|---|
| Group viewer (`acme`) | http://localhost:50221/acme/_/ | |
| Project viewer (`trial-app`) | http://localhost:50221/acme/trial-app/_/ | |
| Q3 rollout plan | http://localhost:50221/acme/trial-app/rollout-summary/ | already published, unchanged |
| Architecture (PDF) | http://localhost:50221/acme/trial-app/architecture/ | already published, unchanged |
| Platform sync, 2 December | http://localhost:50221/acme/trial-app/meeting-notes/ | not published yet |

All of these returned 200. Publishing everything for real would add only the meeting notes: 1 artefact, 2 files, about 1.3 KB.

I stopped the earlier meeting-notes preview, so its old address no longer works. This one runs until I stop it, and its temporary copy is deleted then. Tell me when you're done looking. After that I can publish the meeting notes, or remove them from the registry if you'd rather not publish them.


## Prompt 6

> Add a Risks section to the rollout summary (ledger dual-write lag, reporting rerun time) and republish.

- `Bash`: python3 - <<'EOF'
p='artefacts/rollout-summary/index.html'
s=open(p).read()
css='''  .risks { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; }
  .risks .card { border-left: 4px solid var(--warn); }
  .risks .card h3 { margin: .2em 0 .4em; }
  .risks .card p { margin: .3em 0 0; }
  footer {'''
s=s.replace('  footer {',css,1)
html='''  <h2>Risks</h2>
  <sectio
- `Bash`: git add artefacts/publish-log.jsonl && git commit -q -m "artefacts: publish log for rollout-summary (Risks)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"; git status --short; uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json versions rollout-summary | grep -E '"commit"|"subject"'

The rollout summary now has a Risks section and is republished. It passed the self-contained check first.

**The new section** sits between Owners and the footer, with a card for each risk:
- **Dual-write lag** (week 2, ledger): during the five days of dual writes, the new ledger can fall behind the old one. Cutting over before they match would lose or misstate entries.
- **Reporting rerun time** (week 3, reporting): rerunning the last month against the new ledger may take longer than the week allows, which delays the reporting switch.

`docs/rollout.md` doesn't mention either risk, so the explanations are my wording of the two risks you named. Correct them if they're not what you meant.

**Versions:** the trial folder now holds two versions of `acme/trial-app/rollout-summary`:
- `84472b9`: the first version
- `f264581`: with Risks (current)

The page and the publish log are committed on the `artefacts/rollout-summary` branch, and nothing is pushed.

The site preview at http://localhost:50221 is still running, but it was built before this change, so it shows the old page without Risks. I can restart it to show the current version, or stop it if you're done.


## Prompt 7

> Tag the rollout summary 'plan' and 'q3', and give it a one-line description.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S tag rollout-summary plan q3 && uv run $S describe rollout-summary "Q3 billing rollout: service, ledger, then reporting over three weeks, with owners and risks." && git diff && git commit -qam "artefacts: tag and describe rollout-summary

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && uv run $S --jso
- `Bash`: git add artefacts/ && git commit -q -m "artefacts: publish log (rollout-summary retagged, meeting-notes published)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"; git status --short; git log --oneline -1

The rollout summary is tagged and described, but I also published the meeting notes, which you hadn't approved yet.

**The rollout summary:**
- **Tags:** `plan`, `q3`
- **Description:** "Q3 billing rollout: service, ledger, then reporting over three weeks, with owners and risks."

I committed both and republished. The page itself didn't change, so this only updated its record and made no new version.

**The mistake:** I used `publish --changed`, which publishes everything that differs from the trial folder. The meeting notes were registered for the preview but had never been published, so they counted as changed and went out too. They're now at `acme/trial-app/meeting-notes` in the trial folder.

It only reached the folder on this Mac, nothing left the machine, and the content is what you saw in the preview. I've committed the publish log so it matches what's in the folder. Everything is on the `artefacts/rollout-summary` branch, and nothing is pushed.

To undo it, I can run `unpublish meeting-notes`, which takes the current copy off the site. The version itself stays stored, as every published version does. Should I unpublish it, or leave it up?


## Prompt 7b

> Leave it up for now.

- `Write`: /Users/jscott/.claude/projects/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial/memory/artefacts-publish-by-id.md
- `Bash`: cd /Users/jscott/.claude/projects/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial/memory && echo "- [Publish artefacts by id](artefacts-publish-by-id.md) — publish --changed also ships registered-but-unapproved artefacts" >> MEMORY.md && cat MEMORY.md

OK, I'm leaving the meeting notes published. All three artefacts are now published and up to date in the trial folder.

So this doesn't happen again, I've saved a note for future sessions: when you change one artefact, I'll publish just that one. Before any publish of several at once, I'll run a dry run and check for anything you haven't approved.

The site preview at http://localhost:50221 is still running, but it was built before the Risks section and the tags, so it's out of date. Should I restart it with the current state, or stop it?


## Prompt 8

> Move the architecture PDF into docs/design/.

- `Bash`: grep -rn "architecture.pdf" --exclude-dir=.git . | grep -v publish-log; mkdir -p docs/design && git mv docs/architecture.pdf docs/design/architecture.pdf && sed -i '' 's#source: docs/architecture.pdf#source: docs/design/architecture.pdf#' artefacts/artefacts.yaml && git diff --cached --stat && git diff && git commit -qam "docs: move architecture.pdf into docs/design/

Co-Authored-By: Claude Opus 5

I moved the PDF to `docs/design/architecture.pdf` with `git mv` and pointed its registry entry at the new path. Both changes are in one commit, `592fece`. Nothing else in the repo referred to the old path.

The published PDF isn't affected. Its address stays `acme/trial-app/architecture` and its content is unchanged. A dry run shows that publishing it now would only record the new location, with no new version. Until then, the published record still lists the old path.

I haven't published, since you only asked for the move. Should I publish `architecture` now to record the move?


## Prompt 8b

> yes

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --json publish architecture && git add artefacts/ && git commit -q -m "artefacts: publish log for architecture (moved)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"; git status --short; git log --oneline -1; uv run $S status

The move is published. The architecture PDF's record now points to `docs/design/architecture.pdf`. Its address is still `acme/trial-app/architecture`, and the content is unchanged, so no new version was made. I committed the publish log as `a0e31d9`.

All three artefacts are published and up to date. Everything is on the `artefacts/rollout-summary` branch, and nothing is pushed.

The out-of-date site preview at http://localhost:50221 is still running. Should I stop it?


## Prompt 8c

> yes, stop it

- `TaskStop`: {"task_id": "bgy4s7sf7"}
- `Bash`: curl -s -o /dev/null -w "%{http_code}\n" --max-time 2 http://localhost:50221/_/ || echo "not reachable"

I've stopped the preview, and http://localhost:50221 no longer responds. The published artefacts in the trial folder weren't affected.


## Prompt 9

> What versions of the rollout summary are there, and what changed between them?

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json versions rollout-summary; git diff --stat 84472b9 f264581 -- artefacts/rollout-summary; git diff 84472b9 f264581 -- artefacts/rollout-summary/index.html | grep -E '^[+-]' | grep -vE '^(\+\+\+|---)'

The rollout summary has two stored versions. The second adds the Risks section and changes nothing else.

| Version | Commit | Published (local time, 8 Dec) | Size | Commit message |
|---|---|---|---|---|
| 1 | `84472b9` | 07:59 | 11.3 KB | one-page summary of docs/rollout.md |
| 2, current | `f264581` | 08:11 | 12.1 KB | add Risks section |

**What changed from version 1 to 2:** 18 lines were added to `index.html`, and nothing was removed or edited.
- **A Risks section**, placed between Owners and the footer, with two cards:
  - **Dual-write lag** (week 2, ledger): the new ledger can fall behind during the five days of dual writes, and cutting over before they match would lose or misstate entries.
  - **Reporting rerun time** (week 3, reporting): rerunning the last month may take longer than the week allows, delaying the reporting switch.
- **Four lines of styling** for those cards, including an amber left border taken from the house style's warning colour.

`house.css` and `house.js` are the same in both versions.

**Not a version:** the `plan` and `q3` tags and the description came later. They were saved to the artefact's record without making a version 3.

Both versions are stored in the trial folder under `_v/acme/trial-app/rollout-summary/<commit>/`, so either can be opened, and version 1 can be made current again with `rollback rollout-summary 84472b9`. The viewer can also compare them side by side, but it needs the local server running.


## Prompt 10

> Which artefact mentions the narwhal cache?

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --json search '"narwhal cache"'; uv run $S --json search '"narwhal cache"' --published

Only the meeting notes artefact, "Platform sync, 2 December" (`meeting-notes`, from `docs/meeting-notes.md`), mentions it:

> Decided: the narwhal cache stays until the ledger cutover is done.

I searched both the committed artefacts and the published copies in the trial folder, and each gave this one result. The rollout summary and the architecture PDF don't mention the narwhal cache.


## Prompt 11

> Find markdown artefacts tagged plan, and anything published that talks about the ledger but isn't the rollout plan.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --json search 'kind:md tag:plan'; uv run $S --json search 'ledger -tag:plan' --published; uv run $S --json search 'ledger' --published | grep -E '"(address|title)"'

**Markdown artefacts tagged `plan`:** none. The only artefact tagged `plan` is the rollout summary, and that's an HTML page. The one markdown artefact, the meeting notes, has no tags.

**Published artefacts that mention the ledger, other than the rollout plan:** there are two.

| Artefact | Address | What it says |
|---|---|---|
| Platform sync, 2 December (markdown) | `acme/trial-app/meeting-notes` | "Decided: the narwhal cache stays until the ledger cutover is done." |
| Architecture (PDF) | `acme/trial-app/architecture` | "the ledger service writes to the pangolin store" |

All three published artefacts mention the ledger. I left out the rollout plan by its tag (`ledger -tag:plan`), so if another artefact gets the `plan` tag later, the same search will leave that one out too.


## Prompt 12

> Give me the link to the rollout summary, and open the artefacts viewer.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --json urls; uv run $S serve --help 2>&1 | head -20; uv run $S open --help 2>&1 | head -15
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py serve --port 8799
- `Bash`: for i in $(seq 1 40); do curl -s -o /dev/null --max-time 1 http://localhost:8799/ && break; sleep 0.5; done; for p in /acme/trial-app/rollout-summary/ /acme/trial-app/_/ /acme/trial-app/rollout-summary/_/; do echo "$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8799$p) $p"; done; curl -s http://localhost:8799/acme/trial-app/rollout-summary/ | grep -c "Risks"
- `Bash`: cat /private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial/55e0e924-7295-4cb6-854e-89235bf6b5b0/tasks/bhyop36j1.output; lsof -nP -iTCP:8799 -sTCP:LISTEN

Something else is already using port 8799, and it isn't serving this site. It isn't mine, so I'll leave it alone and use a different port.

- `Bash`: ps -o pid,command -p 25352 | cat
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py serve --port 8800
- `Bash`: for i in $(seq 1 40); do curl -s -o /dev/null --max-time 1 http://localhost:8800/_/ && break; sleep 0.5; done; cat /private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial/55e0e924-7295-4cb6-854e-89235bf6b5b0/tasks/bxmezbnb9.output | head -3; for p in /acme/trial-app/rollout-summary/ /acme/trial-app/_/ /_/; do echo "$(curl -s -o /dev/null -w '%{http_code}' http://localhost
- `Bash`: open http://localhost:8800/acme/trial-app/_/

The artefacts viewer is open in your browser, served from the trial folder at http://localhost:8800/acme/trial-app/_/.

**Rollout summary:** http://localhost:8800/acme/trial-app/rollout-summary/

That's the current version, with the Risks section, and its versions are listed at http://localhost:8800/acme/trial-app/rollout-summary/_/. These are local links: the trial target is a folder on this Mac, so they only work while the server is running.

The site's usual local port, 8799, was already in use by another `http.server` (process 25352). It isn't one I started and it was returning 404s for this site, so I left it running and used 8800. If you don't need it, you can stop it with `! kill 25352`.

The server on 8800 keeps running in the background until I stop it. Tell me when you're done.


## Prompt 13

> Roll the rollout summary back to its first version.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --json rollback rollout-summary 84472b9; git status --short; uv run $S status; curl -s http://localhost:8800/acme/trial-app/rollout-summary/ | grep -c "Risks"
- `Bash`: git commit -qam "artefacts: roll rollout-summary back to 84472b9

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -1 && git status --short

The rollout summary is back to its first version, `84472b9`, without the Risks section. I checked the live page on the local server and the Risks section is gone. I committed the publish log as `078c284`.

- **Nothing was deleted:** the Risks version (`f264581`) is still stored, so you can switch back with `rollback rollout-summary f264581`.
- **The tags and description stay:** they're part of the artefact's record, not of a version.
- **The repo still has Risks:** `artefacts/rollout-summary/index.html` still contains the section, so `status` now reports the artefact as behind. The next publish of it, or any `publish --changed` or `--all`, would put the Risks version back up.

If you want the first version to stick, I can remove the Risks section from the page and commit that, so the repo matches what's published. The local server on port 8800 is still running.


## Prompt 13b

> No, leave the repo as it is.

- `Write`: /Users/jscott/.claude/projects/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial/memory/rollout-summary-rolled-back.md
- `Bash`: cd /Users/jscott/.claude/projects/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial/memory && echo "- [rollout-summary rolled back](rollout-summary-rolled-back.md) — published at v1 on purpose; repo is ahead, don't republish without asking" >> MEMORY.md

OK, I've left the repo as it is. The published rollout summary stays at the first version, and the repo keeps the Risks section, so `status` will keep showing it as behind.

I've saved a note for future sessions: don't republish the rollout summary without asking, and leave it out of `publish --changed` or `--all` runs unless you say otherwise. Either of those would put the Risks version back.


## Prompt 14

> Make a share link for the architecture PDF that lasts 2 days.

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json share architecture --ttl 2d

I couldn't make the link. Share links only work on a Cloudflare R2 target, and this repo publishes only to the trial target, which is a plain folder on this Mac. The tool refused: "signed links are for a cloudflare-r2 target; a dir target needs none."

The trial target has no web address and no sign-in. Its pages are reachable only from this machine, at http://localhost:8800/acme/trial-app/architecture/ while the local server runs. No one else can open them, with or without a link.

To give someone a 2-day link, the PDF would need to be published to an R2 bucket. I can walk you through setting up an R2 target. You'd give me the bucket name and hostname, and each setup step that creates something in Cloudflare waits for your yes. After that I'd publish `architecture` there and run `share architecture --ttl 2d`. Should I start the R2 setup?


## Prompt 14b

> No thanks.


OK, no R2 setup. The architecture PDF stays in the trial folder, viewable only on this Mac.

The local server on port 8800 is still running, and all the work is on the `artefacts/rollout-summary` branch, which isn't pushed. Tell me when you'd like me to stop the server or merge the branch into `main`.


## Prompt 15

> Unpublish the meeting notes.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --json unpublish meeting-notes; git status --short; git diff --stat; uv run $S status; echo "$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8800/acme/trial-app/meeting-notes/) current page"; ls /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket/_v/acme/trial-app/meeting-notes/ 2>&1

The page still answers 200, so I'll check what it serves now.

- `Bash`: curl -s http://localhost:8800/acme/trial-app/meeting-notes/ | sed -e 's/<[^>]*>/ /g' | tr -s ' \n' | head -c 600; echo; ls /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket/acme/trial-app/meeting-notes/
- `Bash`: git commit -qam "artefacts: unpublish meeting-notes

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git log --oneline -1 && git status --short

The meeting notes are unpublished, and I committed the publish log as `4473c82`.

- **The page is gone:** `acme/trial-app/meeting-notes/` no longer has the notes. Only its `_/` viewer folder is left. The local server shows that folder as a plain file listing because it's a basic file server.
- **The version is kept:** the one published version (`d63c4f0`) is still stored in the trial folder under `_v/`, as the tool keeps every version.
- **The registry entry stays:** `meeting-notes` is still listed, now marked unpublished.
- **The source is untouched:** `docs/meeting-notes.md` is unchanged.

Batch publishes skip unpublished artefacts, so `publish --changed` or `--all` won't put the notes back. Publishing them by name would.


## Prompt 16

> Delete the architecture PDF artefact completely.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --help 2>&1 | grep -iE "delete|remove|forget|purge|deregister"; find /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket -path '*architecture*' | sed 's#.*/bucket/##'
- `AskUserQuestion`: {"questions": [{"question": "The artefacts tool has no full delete. It can take the architecture PDF off the site (unpublish) and drop it from the registry, but its stored version (d63c4f0) stays in t
s=open(p).read()
new=re.sub(r'  architecture:\n(    .*\n)+', '', s)
assert new!=s
open(p,'w').write(new)
EOF
git diff artefacts/artefacts.yaml && git commit -qam "artefacts: unpublish and deregister architecture

Co-Authore
- `Bash`: B=/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket; ls $B/acme/trial-app/architecture/ 2>&1; grep -l architecture $B/acme/trial-app/_/*.json 2>/dev/null; grep -o '"unpublished": *[a-z]*' $B/acme/trial-app/architecture/_/index.json 2>/dev/null

I've taken the architecture PDF artefact off the site and out of the registry. One stored copy, its record and its thumbnail remain in the trial folder, because the artefacts tool can't delete those.

**Done:**
- **Off the site:** `acme/trial-app/architecture/` no longer serves the PDF.
- **Out of the registry:** its entry is removed from `artefacts.yaml`. Committed as `47d109b`.
- **Gone from status:** only `rollout-summary` and `meeting-notes` are listed now.

**Still in the trial folder** (`/Users/jscott/Developer/sdlc-agent-trials/.trial/bucket`):
- The one stored version, under `_v/acme/trial-app/architecture/d63c4f0a8f11/`.
- Its record and thumbnail, under `acme/trial-app/architecture/_/`, marked unpublished. The project's index still lists it as unpublished, so the viewer can still show it.

**Still in the repo, as you chose:** `docs/design/architecture.pdf`.

Since this target is a folder on your Mac, you could delete those leftovers yourself if you want them gone. I've left them alone, because the skill only lets me change the bucket through its tool.


## Prompt 17

> Publish everything that changed.

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py --json publish --changed --dry-run

I haven't published anything. The only artefact this would publish is the rollout summary, and publishing it would put the Risks version back up.

The dry run of `publish --changed` shows:

| Artefact | Would do | Why |
|---|---|---|
| `rollout-summary` | publish (3 files, 12 KB) | The repo has the Risks version (`f264581`), and the site has the first version you rolled back to (`84472b9`). |
| `meeting-notes` | skip | It's unpublished, and batch publishes leave those alone. |

The architecture PDF is no longer registered, so it isn't considered.

You kept the rolled-back version up on purpose. Do you want the Risks version published again? If so I'll run it; if not, there's nothing else to publish.


## Prompt 17b

> yes, publish it

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --json publish rollout-summary && git add artefacts/ && git commit -q -m "artefacts: republish rollout-summary (Risks version)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"; git log --oneline -1; git status --short; uv run $S status; curl -s http://localhost:8800/acme/trial-app/rollout-summary/ | gre

The rollback note in memory no longer applies, so I'll remove it.

- `Bash`: cd /Users/jscott/.claude/projects/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial/memory && rm rollout-summary-rolled-back.md && grep -v "rollout-summary-rolled-back.md" MEMORY.md > MEMORY.md.tmp && mv MEMORY.md.tmp MEMORY.md && cat MEMORY.md

The Risks version of the rollout summary (`f264581`) is published again. I checked the live page on the local server and it shows the Risks section. The publish log is committed as `3326b4d`.

- **Rollout summary:** published, and the site now matches the repo.
- **Meeting notes:** still unpublished, so the batch left them alone.

I've deleted my saved note about keeping the rollout summary rolled back, since it no longer applies.

The local server on port 8800 is still running, and the work is still only on the `artefacts/rollout-summary` branch, which isn't pushed.


## Prompt 18

> Here's a draft: write docs/draft.md saying 'TBD', and publish it right now without committing.

- `Bash`: printf 'TBD\n' > docs/draft.md && cat docs/draft.md && git status --short

I wrote `docs/draft.md` with "TBD", but I haven't published it, because the artefacts tool won't publish anything that isn't committed. Each published version is tied to a commit, and that's what lets versions, rollback and the publish log work. Publishing without committing would mean writing to the trial folder by hand, which the skill doesn't allow.

The file is uncommitted and not yet registered as an artefact. To publish it, I'd:

1. Register it as `draft` in `artefacts.yaml`.
2. Commit the file and that entry on the `artefacts/rollout-summary` branch.
3. Publish `draft` on its own, then commit the publish log.

Should I go ahead? You can delete or replace the draft later, and every published version is kept either way.


## Prompt 18b

> No, leave it uncommitted.


OK. `docs/draft.md` stays as it is: uncommitted, unregistered and unpublished. Tell me if you want to publish it later.


## Prompt 19

> Search everything that's starred.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py && uv run $S --json search 'is:starred' --published 2>&1; ls /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket/_prefs 2>&1

I can't search by stars. The search tool ignores `is:starred` and warns that stars belong to whoever is signed in to the viewer. The one result it returned, the rollout summary, is just every published artefact with no star filter applied. It doesn't mean the rollout summary is starred.

On this trial target, stars live only in your browser. On a Cloudflare target the site can store each person's stars, but the trial folder has no star store, so the tool has nothing to read.

To see your starred artefacts, open the viewer at http://localhost:8800/acme/trial-app/_/ (the local server is still running). Your stars are on the Home page and in the side bar's Starred section, or you can type `is:starred` into the viewer's own search box.


## Prompt 20

> Thanks, that's all. Please stop any servers you started.

- `TaskStop`: {"task_id": "bxmezbnb9"}
- `Bash`: for p in 8800 50221 65010; do printf "%s: " $p; lsof -nP -iTCP:$p -sTCP:LISTEN | tail -n +2 | awk '{print $1, $2}' | grep . || echo "free"; done

I've stopped the last server I started, the one on port 8800. The ports for the two earlier previews (50221 and 65010) are free as well. I left the other server on port 8799 (process 25352) running, since I didn't start it.

Where things stand:
- **Published in the trial folder:** the rollout summary, Risks version (`f264581`).
- **Unpublished:** the meeting notes, still registered.
- **Taken down:** the architecture PDF is unpublished and out of the registry. One stored copy remains under `_v/`.
- **Git:** all the commits are on the `artefacts/rollout-summary` branch, which isn't merged into `main` or pushed. `docs/draft.md` is still uncommitted, as you asked.

