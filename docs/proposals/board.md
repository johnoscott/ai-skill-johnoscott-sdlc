# Proposal: `board` — work tracks

**Status:** proposal, 2026-12-04. Nothing is built yet.
**Based on:** the work-tracks system in `~/Developer/private-agent-projects/loop/`, which has run
every 15 minutes since 24 Nov 2026 (the `work-tracks` and `work-tracks-tick` skills, and
`loop/tools/render.py`). That repo's Claude session was asked for its own account; its reply is
still pending and will be folded in when it arrives.

## What it is

A **board** shows several streams of work side by side. Each stream is a **track**, and each track
is a stack of **milestones** that are done, in progress or planned. It answers "what is everyone
working on, what's next, and what's waiting on me?" across features, repos and agents.

It sits one level above the feature lifecycle:

| Level | Skill | Unit | Source |
|---|---|---|---|
| Strategy | `roadmap` | roadmap item | `ROADMAP.md` |
| **Execution, across streams** | **`board`** | **track → milestone** | **`board/<track>.md` frontmatter** |
| One change | `feature` → `ship` | feature `NNN` | `changes/NNN-*/` |
| Deferred work | `backlog` | backlog item | `BACKLOG.md` |

## What to keep from private-agent-projects

These ideas are proven, and each one exists because of a mistake that was made by hand:

- **The data is in markdown files under git, and everything people see is generated from it.**
  Each track is one file: its YAML frontmatter holds the milestones (the data), and the body holds
  the prose (notes, rules, next actions). A renderer checks the data, then writes the page.
  Generated files are never edited by hand.
- **Addresses.** A milestone is named `track/id`, e.g. `motion/M2` or `cloud-editor/M4.5`. Use the
  address in messages, commits and the backlog (`motion/M2.B1`).
- **Three statuses only:** `done`, `now` and `next`.
- **Times only from a record.** `start` and `end` must be quoted ISO times with a zone, each with a
  `*_source` naming the commit, tag, log or report it came from. A time is never estimated; if no
  record exists, leave it out.
- **The checker enforces consistency.** Only `done` has an `end`; an end is not before its start;
  a done milestone has no unfinished checklist items; ids are unique within a track.
- **`waiting:`** holds the questions for the owner on the milestone they belong to, and the board
  collects them in one place.
- **`verify: auto | owner`** says whether a milestone can be checked without the owner looking.
- **Workers** (`name`, `vendor`, `where`, `role`, nested `delegates`) show who builds what, across
  agents and vendors.
- **The tick.** A routine reads every track, acts on what changed, re-renders, publishes and
  commits. It says nothing when nothing changed.

## What not to copy

- John, Sydney time and the 06:00–20:00 waking hours. These become board settings: `owner`,
  `timezone`, `quiet_hours`.
- The per-track checks hard-coded in the tick skill (npm, the dozable canary, Antigravity quota).
  Each track declares its own `checks:` instead (see below).
- Publishing to a claude.ai artifact URL. The page publishes through the `artefacts` skill, to
  your own storage (see `artefacts.md`).
- The company-board rules (GitHub Project labels, the owner-bot roster). A GitHub Project mirror
  could come later as `board sync --github`, but it is never the source of truth.

## Layout in a repo

```
board/                      at the ledger root (the workspace root, or a standalone repo)
  README.md                 frontmatter: title, intro, owner, timezone, quiet_hours, waiting: []
  <track>.md                one per track: frontmatter (track, slug, order, owner, workers, checks, milestones) + prose
  out/                      generated, never edited by hand
    board.html              the page (an artefact: published by the artefacts skill)
    STATUS.md               the same facts as text, for terminals and git history
```

A milestone can point at a feature, which is how the board and the lifecycle connect:

```yaml
milestones:
- id: M4
  name: Player transport
  status: now
  feature: 123                # → changes/123-*/ ; the checker verifies it exists
  verify: auto
  start: '2026-12-04T01:10:00Z'
  start_source: feature 123 opened (commit a1b2c3d)
  checks:                     # optional: shell commands the tick runs; non-zero exit = needs attention
  - gh run list -R owner/repo -L 1 --json conclusion -q '.[0].conclusion' | grep -qx success
```

## Changes to the existing skills

- **`/sdlc:feature … --track motion/M4`** links the new feature to a milestone, sets the milestone
  to `now`, and records the start from the feature's first commit.
- **`/sdlc:ship`** sets every milestone linked to the feature to `done`, with the merge commit as
  `end_source`.
- **`/sdlc:roadmap`** stays the strategic list. A roadmap item can name the tracks that deliver
  it. Unlike private-agent-projects, the board doesn't generate a second `ROADMAP.md`.

## The skill and its script

**`/sdlc:board`** shows the board, or changes one milestone:

```
/sdlc:board                                  show STATUS (what's now, what's waiting)
/sdlc:board motion/M4 start|done|next        move a milestone (times come from records)
/sdlc:board motion/M4 item "text" [d|n|t]    add or tick a checklist item
/sdlc:board motion/M4 wait "question"        add a question for the owner
/sdlc:board track new <slug> "Name"          add a track
/sdlc:board tick                             one pass: run checks, update, render, publish, commit
```

`{%loop board%}` runs the tick on a schedule (`/loop /sdlc:board tick` in Claude Code).

**`board.py`** is a uv script (PyYAML) bundled inside the skill. It doesn't depend on this repo:
- `board.py check` exits 1 on any problem.
- `board.py render` writes `out/board.html` and `out/STATUS.md`.
- `board.py move motion/M4 done --source "merge 9f8e7d6"` edits the frontmatter without disturbing
  formatting.

The skill tells the agent what to do; the script makes the exact edits, the same split as
`feature` and `Scripts/feature-number`. The page template comes from `loop/tools/board.template.html`
with the John-specific text removed.

**Pack change this needs:** skills must be able to bundle executable scripts as well as reference
docs. Add a `scripts:` frontmatter key beside `bundle:`. It copies `src/scripts/<f>` into
`skills/<name>/scripts/` with the executable bit set. All four vendors allow extra files in a
skill folder.

## Doctor

`sdlc doctor` gains a board section:
- `board.py check` passes.
- `out/` matches a fresh render.
- Every `feature:` link resolves.
- No `now` milestone has been without an update for more than N days (stale cards).

## Open questions

1. Should the folder be called **`board/`** or **`tracks/`**? private-agent-projects uses
   `loop/`, but "loop" already means something else in this pack (`loop-prep` / `loop-next`).
2. Should the tick's `checks:` run arbitrary shell commands from a track file? It's convenient,
   but it means a track file can execute code. One option is to run them only on tracks listed
   in `board/README.md` under `trusted_checks:`.
