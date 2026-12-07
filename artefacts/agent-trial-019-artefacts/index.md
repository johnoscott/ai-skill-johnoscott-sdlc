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
