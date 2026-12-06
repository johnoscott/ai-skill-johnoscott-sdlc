---
name: board
description: The work-tracks board — every stream of work as a track of milestones (done, in progress, planned), kept as markdown under git and rendered to a page. Use when the user invokes {%cmd board%}, asks what is in progress or waiting on them, or asks to start, finish, add or ask about a milestone (an address like motion/M2).
display_name: Board
short_description: Work tracks and milestones, rendered to a page
default_prompt: Use {%cmd board%} to show what's in progress and what's waiting on me.
manual: false
scripts: [board.py, board_template.html]
---

The **board** shows every stream of work side by side. Each stream is a **track** (`board/<slug>.md`),
and each track is a stack of **milestones**: `done`, `now` (in progress) or `next` (planned). A milestone
is named by its **address**, `track/id` (e.g. `motion/M2`): use it in messages, commits and the backlog.
Usage:

```
{%cmd board%}                                   what's in progress, what's waiting on the owner
{%cmd board%} init                              start a board here
{%cmd board%} migrate <dir>                     bring an older tracks folder (tracks/, loop/) into board/
{%cmd board%} track new <slug> "Name"           add a track
{%cmd board%} <addr> add "Name" [--feature N]   add a planned milestone
{%cmd board%} <addr> start|done|next            move a milestone
{%cmd board%} <addr> item "text" [d|n|t]        add a checklist item, or tick one
{%cmd board%} <addr> wait "question"            a question for the owner (unwait N when answered)
{%cmd board%} <addr> note "text"
{%cmd board%} tick                              one pass: checks, render, publish, commit
```

**The script.** Every change is made by `scripts/board.py` in this skill's folder:
`uv run <this skill's folder>/scripts/board.py <command>`, from the repo (add `--json` to read the result).
Below, `BOARD` stands for that command. It edits the frontmatter without disturbing its comments or layout,
and refuses anything the checker would reject. **Never edit `board/out/`**, and don't hand-edit a
milestone's `status`, `start` or `end`: move it with the script, so the rules hold.

**Where.** `board/` sits at the ledger root: the workspace root (where `workspace.yaml` is), else the repo's
top folder. `board/README.md`'s frontmatter holds the board's words and settings (`title`, `intro`, `foot`,
`owner`, `timezone`, `quiet_hours`, `waiting`, `trusted_checks`). Each `board/<slug>.md` holds one track:
`track`, `slug` (its file name), `order`, `owner`, optional `workers` and `checks`, and `milestones`. The
markdown below a track's frontmatter is its notes, for people; keep its next actions there.

## The rules

- **Times come only from a record.** A `start` or `end` is written only with a source: a commit, a tag, a
  deploy log, a report. `BOARD move <addr> now --source "commit a1b2c3d"` takes the time from that commit;
  pass `--at <ISO time>` with the source when the record is not a commit. **Never estimate a time.** With
  no record, move it without `--source` and no time is written (a milestone with a start needs a source to
  be done).
- Only a done milestone has an end; a done milestone has no unfinished checklist items.
- **`waiting:`** holds questions for the owner, on the milestone they belong to (board-wide ones in
  `board/README.md`). Remove a question with `unwait` once it is answered, and record the answer in the
  track's notes.
- **`verify: owner`** marks a milestone that needs the owner's own eyes before it is done: don't move it to
  done until they have said so in this session.
- **`feature: N`** links a milestone to `changes/N-*/`. When a feature starts for a milestone, move the
  milestone to `now` with the feature's first commit as its source; when it ships, run
  `BOARD feature-done N --source "merge <sha>"` to finish every milestone linked to it.

## Steps

1. **Show** (no arguments): `BOARD status`. Report what's in progress and what's waiting on the owner, in
   a few lines. If there's no board, look for an older one first: a folder of track files (markdown whose
   frontmatter has `milestones:`, e.g. `tracks/` or `loop/`). If there is one, offer
   `{%cmd board%} migrate <dir>`; otherwise offer `{%cmd board%} init`. Either way, ask for the owner's
   name and timezone.
2. **Init**: `BOARD init --owner "<name>" --timezone <Area/City> [--title "…"]`, then a first track.
   **Migrate**: `BOARD migrate <dir> --owner "<name>" --timezone <Area/City> [--move]`. It copies the
   track files into `board/` (`--move` moves them with `git mv`), carries the old README's title, intro,
   waiting and quiet hours over, and turns a `verify:` that names a person into `verify: owner`. Report
   what it dropped and any problems, then `BOARD render`. The old renderer, its outputs and any skill
   or docs that point at the old folder are the repo's to retire; list them, don't delete them.
3. **Change**: map the request to one command —
   `start` → `BOARD move <addr> now [--source …]`, `done` → `BOARD move <addr> done --source …`,
   `next` → `BOARD move <addr> next`; `add`, `item`, `wait`, `unwait`, `note`, `track` as above. Find the
   source yourself (`git log`) when the user doesn't name one; if there is no record, say so.
4. After any change: `BOARD render`, then commit `board/` with the address in the message
   (`board: motion/M2 done`). Commit only the board files.

## Tick (the routine)

`{%cmd board%} tick` is one pass;{%if claude%} `{%loop board%} tick` runs it on a schedule.{%else%} run it on a schedule if your agent has one.{%endif%}

1. `BOARD check`. On problems, fix the source files (they are yours to fix), or report them and stop.
2. `BOARD checks` runs each trusted track's `checks:` (shell commands; a non-zero exit needs attention).
   Only tracks listed in `trusted_checks` run: a track file must never run code until the owner has
   added it there. Never add a track to `trusted_checks` yourself.
3. For each `now` milestone, look at its own evidence (its feature's branch and PR, its checks, its
   workers' reports) and move it, tick items or add questions — each change with the script, each time
   from a record.
4. `BOARD render`. If it wrote nothing, nothing changed: **say nothing** and stop.
5. If `artefacts/artefacts.yaml` exists, publish the page with {%cmd artefacts%}
   (`board/out/board.html` registered as the `board` artefact) after committing.
6. Commit `board/` (`board: tick — <what changed>`). During the owner's `quiet_hours`, don't message
   them; keep questions in `waiting:` for the morning.

## Don't

- Don't edit `board/out/`, or another session's track without that session's say-so.
- Don't invent times, durations or sources.
- Don't run a track's checks unless it is in `trusted_checks`.
- Don't publish the board through the agent vendor's own sharing service: it is an artefact.
