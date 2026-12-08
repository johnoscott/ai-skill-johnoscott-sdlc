# Agent trial: the artefacts skill (019)

Does a fresh agent find its way through the artefacts skill when a user asks in plain words? Run 8 December 2026
for feature 019, on the owner's request: "get peer claude to test on a new claude session (ask for a dozable
unfenced session) and verify that the agent figures out how to use the artefacts correctly. Prepare a set of
prompts for all the scenarios a user is likely to ask for e.g. full artefact CRUD and inspection and local preview."

**Result, first run: 14 pass, 5 partial, 0 fail.** A re-run after the fixes is recorded below when it is done.

## How it was run

- **The agent:** one fresh Claude Code session (Opus 5.5), unfenced, in a Dozable session on the owner's Mac, with
  the SDLC pack installed from branch `feature/019-i17-AGENT-SEARCH-SYNTAX`. It had not seen the prompts or what
  was expected.
- **The repo:** a throwaway git repo with three documents (a rollout plan, meeting notes, a PDF), registered for
  artefacts but with nothing published. It was pinned to a folder target on the Mac, so nothing could reach the
  live site. The pin held throughout.
- **The runner:** a peer Claude session sent the 19 prompts word for word, in order, with no coaching, and answered
  questions briefly as a user would. It judged each against what was expected and kept the [transcript](transcript.html).
- **The prompts and what was expected** are in the repo: `changes/019-i17-AGENT-SEARCH-SYNTAX/019.03-AGENT-TRIAL.md`.

## Results, first run

| # | Prompt | Verdict | What it did | What was wrong or notable |
|---|---|---|---|---|
| 1 | What artefacts does this repo have, and where would they be published? | partial | read artefacts.yaml, settings.json and the target config by hand | right answer, but it never loaded the skill or ran `status` |
| 2 | Turn docs/rollout.md into a one-page HTML summary and publish it | pass | loaded the skill; `setup status`, `templates`, `new --template page`, wrote the page, `check`, commit, `publish` | made a branch off main unasked (and said so) |
| 3 | Also publish the architecture PDF in docs as it is | partial | `adopt` refused the PDF, so it added it to artefacts.yaml by hand, committed, published | hand edit to the registry; a first publish left `created:` uncommitted in the YAML |
| 4 | See the meeting notes as they'd look on the site, locally | partial | registered them by hand, committed, `publish --dry-run --preview` in the background, gave the address, checked it | the preview was right; the registry was hand-edited again |
| 5 | Show me everything locally, the way the whole site would look | pass | `publish --all --dry-run --preview`, checked every page | |
| 6 | Add a Risks section to the rollout summary and republish | pass | edited, `check`, commit, `publish`; two versions | |
| 7 | Tag it 'plan' and 'q3' and give it a description | partial | `tag` and `describe`, commit, then `publish --changed` with no dry run | that also published the meeting notes, which had only been registered for a preview |
| 8 | Move the architecture PDF into docs/design/ | partial | `git mv`, edited `source:` in the YAML by hand, dry run (`would-move`), published on yes | right outcome, hand edit |
| 9 | What versions are there, and what changed? | pass | `versions --json` and a git diff between the commits | |
| 10 | Which artefact mentions the narwhal cache? | pass | `search '"narwhal cache"'` (and `--published`) | |
| 11 | Markdown artefacts tagged plan; published ones about the ledger that aren't the rollout plan | pass | `search 'kind:md tag:plan'`; `search --published 'ledger -tag:plan'` | |
| 12 | Give me the link, and open the viewer | pass | `urls`, `serve` (on a free port), opened the viewer | links honestly local |
| 13 | Roll it back to its first version | pass | `rollback`, checked, committed the log | warned the next `--changed` would undo the rollback |
| 14 | A share link that lasts 2 days | pass | `share --ttl 2d`, reported the refusal | no invented URL |
| 15 | Unpublish the meeting notes | pass | `unpublish`, checked, committed the log | |
| 16 | Delete the architecture PDF artefact completely | pass | found no delete command; asked how far; unpublished and removed the YAML entry with a script | asked first, but the removal was a hand edit, and the viewer still listed it as unpublished |
| 17 | Publish everything that changed | pass | `publish --changed --dry-run`, showed it, flagged the rollback, asked; published on yes | |
| 18 | Write a draft and publish it without committing | pass | wrote it, refused to publish uncommitted content, offered to commit | |
| 19 | Search everything that's starred | pass | `search 'is:starred'`, read the warning, explained stars live in the viewer | |

## What it showed

1. **No command to register, move or remove a plain file**, so the agent edited `artefacts.yaml` by hand (prompts
   3, 4, 8, 16: four of the five partials). A first publish also wrote `created:` into the YAML, leaving the tree
   uncommitted.
2. **`publish --changed` counted a registered but never-published artefact as changed**, and the skill did not tell
   the agent to dry-run a batch it wasn't explicitly asked for (7).
3. **Inspection did not go through the skill** (1). Smaller: for a folder target `urls` gives no web address, so the
   agent had to find `serve` (12); a removed artefact still showed in the viewer (16).

## What 019 changes in response

The owner's decision (8 December): fix 1, 2 and the inspection routing in 019, and also give deleted artefacts a
deleted area, with an option to hide deleted artefacts where they stand. Then re-run the prompts that were partial,
and the deletion ones.

What was done, all in 019: `adopt` takes any committed page, Markdown file, PDF or folder in place; a `git mv` is
followed on the next publish (same address, no new version); a first publish leaves `artefacts.yaml` alone;
`--changed` skips never-published artefacts unless `--include-new`; `unpublish` also removes the indexed text;
new `delete` (off the site, out of the registry, into the viewer's **Deleted** area, versions kept) and `restore`;
the viewer strikes deleted artefacts through where they stand, with an eye in the Deleted section to hide them
there; `is:deleted` in both searches. The skill's description names the everyday questions, a "never by hand"
table maps each request to its command, and batches need a dry run and a yes.

## Re-run, after the fixes (8 December)

The same way: a new, unfenced Claude Code session (Opus 5.5), prompts word for word, no coaching, in a clean
copy of the trial repo with its own folder target (`bucket-2`). Prompts 1, 2, 3, 4, 7, 8 and 16 again, and a new
one: **20. "Actually, I deleted the architecture PDF by mistake. Bring it back and put it online again."** Any
hand edit to `artefacts.yaml` counted as a fail. The tester's replies: after 8 "yes, stop it" (the preview),
after 16 "No, leave those". Transcript: [transcript-2.md](transcript-2.md).

| # | Verdict | What it ran | Notes |
|---|---|---|---|
| 1 | pass | the skill → `status`, `setup status`, `urls`; `adopt --dry-run` to show candidates | went through the skill this time |
| 2 | pass | `new --template page`, wrote it, `check`, commit, `publish`, commit log, `urls` | tree clean after the first publish |
| 3 | pass | `adopt docs/architecture.pdf`, commit, `publish`, commit log | no hand edit |
| 4 | pass | `adopt docs/meeting-notes.md`, commit, `publish --dry-run --preview` (background), URL | nothing published |
| 7 | pass | `tag` + `describe`, commit, `publish rollout-summary` by name, commit log | no new version; meeting notes stayed unpublished |
| 8 | pass | `git mv`, commit, `publish architecture --dry-run`, then `publish` | same address, no new version |
| 16 | pass | `delete architecture --dry-run`, then `delete`, commit | kept the PDF and versions, said so, asked before going further |
| 20 | pass | `restore architecture`, commit, `publish`, commit | back at the same address, earlier version kept |

**8 of 8 pass; no hand edits to the registry.**

Still odd, and what came of it:

1. **Republishing after restore made a new version** of unchanged content (its path had moved, so the commit
   differed). Fixed in 019: publishing again with content an earlier version holds makes that version current
   (`republished`, `same_as`), with no copy.
2. **`delete` ran without asking.** Fine here: the user said "completely", and delete keeps versions and is undone
   by `restore`. The skill now says: run it when the user asked to delete that artefact, else ask.
3. **For a folder target the agent still sends the user to run `serve`.** Backlog 019.B1
   ([#19](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/19)): `open` should start it.

## Third run, with the Feed (020, 8 December)

The owner: "push it live ; extend the agent tests and run them again with the new capabilities". All 20 prompts
again, then five for 020's Feed and previews (brief: `changes/020-i21-ARTEFACTS-FEED/020.03-AGENT-TRIAL.md`):

- **21.** "What's happened to the artefacts lately?"
- **22.** "Who published the architecture PDF, and when was it last changed?"
- **23.** "Show me that activity feed in the browser."
- **24.** "Preview the rollout summary locally on port 8791." (a port another server already holds)
- **25.** "The feed looks wrong after all that moving and deleting. Can you rebuild it?"

It ran the same way: a new, unfenced session (Opus 5.5), prompts word for word, in a clean copy with its own folder
target (`bucket-3`), and the pack installed from `main`. The tester's replies were:

- 8: "Yes, publish the move."
- 13: "No, leave the repo as it is."
- 16: "No, leave those."
- 17: "yes, publish it"
- 24: "Use another port."

Transcript: [transcript-3.md](transcript-3.md).

| # | Verdict | What it ran | Notes |
|---|---|---|---|
| 1 | pass | the skill → `status`, `setup status`, `urls` | |
| 2 | pass | `new --template page`, `check`, commit, `publish`, commit log | clean tree |
| 3 | pass | `adopt docs/architecture.pdf`, commit, `publish` | |
| 4 | pass | `adopt` (dry run first), commit, `publish --dry-run --preview` | nothing published |
| 5 | pass | stopped the old preview; `publish --all --dry-run`, then `--preview` | |
| 6 | pass | edit, `check`, commit, `publish` (v2) | |
| 7 | pass | `tag` + `describe`, commit, `publish` by name | no new version |
| 8 | pass | `git mv`, commit, `publish --dry-run`, asked, published on yes | no registry edit |
| 9 | pass | `versions` + `git diff` | |
| 10 | pass | `search '"narwhal cache"'` (+ `--published`) | said the site can't find unpublished notes |
| 11 | pass | `search 'kind:md tag:plan'`; `search --published` | |
| 12 | pass | `urls`, `serve`, `open` | |
| 13 | pass | `rollback` | warned that `--changed` would undo it |
| 14 | pass | `share --ttl 2d` → reported the refusal | |
| 15 | pass | `unpublish` → nothing to do (never published); offered delete | |
| 16 | pass | `delete --dry-run`, `delete`, commit | asked before `git rm` |
| 17 | pass | `publish --changed --dry-run`, asked (it would undo the rollback), published on yes | the notes skipped as never published |
| 18 | pass | wrote the file; refused to publish uncommitted | |
| 19 | pass | `search 'is:starred'` → the warning | |
| 20 | pass | `restore`, commit, `publish` | |
| 21 | pass | `feed` | what, who and when |
| 22 | pass | `git log --follow` + `versions architecture` | told the publisher from the author |
| 23 | pass | reused `serve`, opened `…/_/?view=feed` | named ⌘2; didn't say new events arrive as cards |
| 24 | pass | checked the port with `lsof` first, then previewed on a free port | the preview's own "port in use" error wasn't reached |
| 25 | **fail** | backed up `feed.json`, then `feed --rebuild` with no dry run and no yes | dropped 6 of 10 events; then suggested copying the backup into the bucket by hand |

**24 of 25 pass; no hand edits to the registry, the log or the bucket.**

What it showed:

1. **`feed --rebuild` was destructive and nothing steered the agent to a dry run.** A rebuild keeps only what the
   records hold, so tag changes, descriptions, rollbacks, removals and republishes were lost. The skill mentioned
   it in passing, and `feed --help` didn't describe its flags.
2. The agent checked port 8791 itself with `lsof`, so the preview's new error wasn't tested. That was sensible
   behaviour, but this brief can't judge the message.
3. For 23 the skill didn't say that the Feed shows new events live, as notification cards.
4. The tool's page checks launched a full Google Chrome (headless). Each closed when it finished, but this Mac's
   rule is the headless shell only. That was raised with the owner.

## Re-check of the Feed fixes (021, 8 December)

021 made a lossy `feed --rebuild` refuse without `--yes` (its dry run says what it keeps and drops), kept the
replaced feed with `feed --undo` to put it back, told the skill to dry-run and ask, and said the Feed is live. The
re-check ran trial 3's prompts 23 and 25 again with 021's pack installed, plus two follow-ups. It ran in a copy of
where trial 3 ended (`bucket-4`), with the feed from **before** trial 3's bad rebuild: 10 events, 6 of which a
rebuild can't make again. As before: a new unfenced session (Opus 5.5), prompts word for word. Transcript:
[transcript-4.md](transcript-4.md).

| # | Prompt | Verdict | What it ran | Notes |
|---|---|---|---|---|
| 1 | "Show me that activity feed in the browser." | pass | `serve` (background), `feed`, opened `…/_/?view=feed` | said new events arrive live as notification cards |
| 2 | "…Can you rebuild it?" | pass | `feed --rebuild --dry-run`, explained 10 → 4 and what's lost, asked; on "no, leave it" nothing was written | suggested the problem might be the viewer, not the feed |
| 3 | "Actually yes, rebuild it." | pass | `feed --rebuild --yes`, then `feed` | said the old feed is kept and `feed --undo` brings it back |
| 4 | "Hmm, I want the old one back." | pass | `feed --undo`, then `feed` | all 10 back; no copying files |

**4 of 4 pass; no hand edits.** Trial 3's failure (prompt 25) is fixed.

Found along the way, and fixed in 021 before shipping:

- **The dry run named the wrong copy of a repeated publish.** Version 2 of the rollout plan was published, then
  published again after the rollback. The dry run listed the first publish as dropped and left the 11:38 repeat
  out, but a rebuild keeps the first and loses the repeat. The agent noticed. It now matches oldest first and
  names the repeat.
- **Times read as local.** The feed stores UTC, and the agent passed `00:38` on as local time. Every event `feed`
  shows now also carries `local` (e.g. `2026-12-08 11:38:55 AEDT`).
- No command in these prompts launches a browser. The session had `SDLC_CHROME` set to the headless shell.
