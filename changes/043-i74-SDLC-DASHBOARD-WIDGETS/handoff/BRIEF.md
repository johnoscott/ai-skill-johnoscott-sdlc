# 005 Progress Dashboards

GitHub issue: #11 — https://github.com/johnoscott/ai-usage-macos/issues/11

## Request (owner, 2026-12-22)

> progress dashboards

## To settle in the plan

- What "progress" means here. Some possibilities:
  - usage over time against each limit (history and burn rate);
  - a projection of whether a limit runs out before it resets;
  - the progress of work.
- Where the dashboards live: a window opened from the panel, a larger panel section, a desktop widget, or a page.
- Which vendors to cover: Claude Code and Antigravity now, with Codex and the Grok vendors later.
- Whether history is stored locally, and how much.

## Constraint (owner, 2026-12-22)

> it needs to be compatible, but not depend on the widgets that deckosarus has

- **Not depend on Deckosaurus.** AI Usage works fully on a Mac without Deckosaurus. Nothing in the app needs the `deck` command, a `.deckosaurus/` folder or `deckosaurus://` sources to work. Nothing here references Deckosaurus's own working tree; whatever we need is copied in.
- **Compatible with Deckosaurus.** The dashboards can also show as Deckosaurus Dashboard widgets with no change to Deckosaurus. Its widget contract, read from `deck help widgets` on 2026-12-22:
  - A widget is a file under a workspace's `.deckosaurus/widgets/`. It is either `<name>.a2ui.jsonl`, native cards in A2UI v1.0 (an open spec, a2ui.org), or `<name>.html`, a self-contained page with no network.
  - An optional sidecar, `<name>.widget.json`, holds the title, icon, size and `sources`. A `file:<path>` source is a JSON file of at most 256 KB, resolved against `.deckosaurus/widgets/`. When that file is rewritten, the widget updates in place. `command:` and network sources are refused.
  - A2UI gets that data in its data model, bound with `{"@path":…}`. Deckosaurus adds its own components: `Metric`, `ProgressBar`, `StatusDot` and `SymbolIcon`.
  - An HTML widget reads `window.deckosaurus.data` and listens for the `deckosaurus:data` event. It should follow `prefers-color-scheme`, and may take the deck's tint from `deckosaurus://deck/current/info`.
  - A2UI is limited to 256 KB, 500 components and 200 lines.
- **What that suggests (for the plan to confirm):**
  - **Native first.** The dashboards are drawn by the app itself, in SwiftUI.
  - **A neutral data file.** The app writes its usage and history as a plain JSON file of its own, under 256 KB, documented in the manual. Any tool can read it, Deckosaurus among them.
  - **Optional widget files.** An opt-in command copies widget files into a chosen workspace's `.deckosaurus/widgets/`: an `.a2ui.jsonl`, using only components from A2UI's basic catalogue, or an `.html` that also renders when opened alone with no `window.deckosaurus`. Each comes with a sidecar pointing a `file:` source at that JSON. The app only writes these on request, and never needs them.

## Lifecycle (owner, 2026-12-22)

> they also need to hook into all the sdlc phases so that they are up to date, and get torn down and archived at sdlc ship

This makes "progress" mean **the progress of each sdlc feature**. A dashboard is born with the feature, follows it through every phase, and is retired when the feature ships. The phases:

| Phase | What the dashboard shows |
|---|---|
| `/sdlc:feature` | The dashboard appears: number, title, issue, branch. |
| `/sdlc:plan` | The plan's phases and its acceptance items, ticked and open. |
| Implementation turns | Commits, pushes, test results, and the turns logged in `NNN.01-HISTORY.md`. |
| `/sdlc:artefacts` | The feature's published artefacts, with links. |
| Gate | The blocks, live: a dirty tree, unpushed commits, open acceptance items. |
| `/sdlc:ship` | The PR, its checks, the merge time. Then teardown: the live dashboard is removed and a final snapshot is archived with the feature. |

What sdlc offers today, read from the pack on 2026-12-22:
- **Hook points.** There are only four: `number`, `version_claim`, `gate` and `ship`. Each one *replaces* a built-in step rather than running beside it; a `ship` hook takes over steps 5 to 9. So sdlc can't call the app at every phase without changes to the pack.
- **Archiving.** `ledger.py archive` moves finished `changes/` folders to `changes/000-ARCHIVED/`, keeping the last 20.

Ways to stay up to date, for the plan to choose between:
1. **Read the ledger, no hooks.** Every phase leaves files behind:
   - `changes/NNN-*/` holds the prompt, history and plans with their acceptance items;
   - the feature branch, its push state, and the PR in `gh`;
   - `artefacts/publish-log.jsonl`.

   The app (or a small script) watches these and rebuilds the dashboard's JSON whenever they change. This needs nothing from sdlc and works for every past and future feature.
2. **Add an event hook to sdlc.** A new `on_phase` hook would run *beside* each step (`feature`, `plan`, `gate`, `ship`, `archive`), not instead of it. The sdlc pack isn't a git repo; the change would need the owner's word.
3. **Both.** Reading the ledger keeps the dashboard correct; a hook only makes updates faster. Teardown follows the ship's merge, detected from the ledger or reported by the hook.

Teardown and archive at ship:
- The final dashboard snapshot (its JSON, and a rendered page or PNG) goes into `changes/NNN-*/`, so `ledger.py archive` later carries it to `000-ARCHIVED` with the feature. It could also be published with `/sdlc:artefacts`.
- Any widget files written into a Deckosaurus workspace for this feature are removed. Deckosaurus moves a removed scratch widget to the Trash.

Questions for the plan:
- Where does AI usage fit? For example, the Claude and Antigravity usage spent while a feature was open, shown on its dashboard.
- Is it one dashboard per open feature, or one board listing every open feature, or both?
- Does it cover this repo only, or every repo and workspace with an sdlc ledger?

## Loops and milestones (owner, 2026-12-22)

> they are especially useful for the loop based workflow where there are milestones to track

The main case is a **loop**: `/sdlc:loop-prep`, then `/loop /sdlc:loop-next` (or `-sub-branch`), with milestones on the **board**. It runs unattended for hours, so the dashboard is how the owner follows it without reading logs. What the sdlc pack leaves on disk, read on 2026-12-22:

- **`loops/NNN-*/STEPS.md`**: one row per step, with its status (⏳ pending, 🟡 active, ✅ shipped, 🚫 blocked), feature slug, check (auto or human), scope, estimate and dependencies.
- **`loops/NNN-*/PROGRESS.md`**: a section that tools can read, holding `active_step`, `active_branch`, `umbrella_branch` (sub-branched loops), `last_iteration` and `shipped_count: k of N`.
- **`loops/NNN-*/ITERATION-LOG.md`**: one line per tick, `[loop-next] started|progressed|shipped|all-shipped|blocked|failed: …`. The lines that need the owner are `blocked: needs-human-check <step>`, `blocked: <question>`, `blocked: step too large` and `failed: build broken`.
- **Each step's `changes/NNN<x>-*/` folder**: its own plan and acceptance items, history, and evidence (screenshots, logs).
- **`board/`**: written by `/sdlc:board`. `board/<track>.md` lists milestones (`done`, `now`, `next`) by their addresses (`track/M2`), with times taken only from a record, checklist items, `waiting:` questions for the owner, `verify: owner`, and a `feature: N` link. `board.py` checks and renders it to `board/out/board.html`, and `board tick` publishes that page as the `board` artefact.

What a loop dashboard most needs to show:
1. **How far along.** Steps shipped out of the total, the active step and its phase (plan, implementation, gate, merge), and milestones done, now and next.
2. **What's waiting on the owner.** Blocked ticks, steps that need a human check, `waiting:` questions and `verify: owner` milestones. These come first and stand out, perhaps with a notification.
3. **Is it moving?** The time since the last tick, and a stalled or failed loop shown as such. The AI usage burnt per step or per milestone, and the time left on each limit compared with the steps still to do, belong here too. This is where the app's own data comes in.
4. **The trail.** The iteration log, recent commits and PRs, and links to each step's evidence and artefacts.

Lifecycle for a loop:
- The dashboard appears at `/sdlc:loop-prep`.
- Each tick updates it.
- A step's ship moves it forward.
- It retires once the loop reports `all-shipped` and its feature ships: the umbrella feature in a sub-branched loop, the last step in a regular one. Its final snapshot is archived with the umbrella feature's folder.

For the plan:
- **Reuse the board.** Read `board/` and use `board.py`'s rendered output or its `--json` rather than parsing milestones a second way. A dashboard must never write to `board/` or `loops/`: those belong to sdlc's scripts.
- **Read STEPS.md as it is.** The loop files are Markdown tables and bullet lists, not JSON. Either read them as written, tolerating small changes, or ask the sdlc pack to also write a JSON copy (`PROGRESS.json`), which needs the owner's word.

## Templates, not a free canvas (owner, 2026-12-22)

> deckosaurus has "a dashboard canvas for infinite flexibility and creativity - you can display anything you want to build (as html or native or agent ui)" ; but our apprach should be constrained with templates for repeatable dashboards but with quite a variety to meet variying use cases

- **The difference from Deckosaurus.** Its Dashboard is an open canvas: any HTML, native or A2UI widget, laid out freely. Ours is a fixed set of **templates**. Each dashboard is one template filled with one subject's data: a feature, a loop, a board or a vendor. Two loops look alike, and a dashboard can be rebuilt from its data at any time, including its archived snapshot.
- **A variety of templates** to suit different cases. A starting list, for the plan to cut or extend:

  | Template | For | Shows |
  |---|---|---|
  | Feature | One sdlc feature | Phase, acceptance items ticked and open, gate blocks, PR and checks, artefacts |
  | Loop | One loop | Steps shipped out of the total, active step and phase, what's waiting on the owner, time since the last tick, iteration log |
  | Milestones | A `board/` | Tracks as lanes of done, now and next milestones, `waiting:` and `verify: owner` items |
  | Portfolio | Every open feature and loop across repos | One row each: progress, waiting, last activity |
  | Usage | AI vendors | Each limit, its reset, and the burn rate against what's left |
  | Usage × work | A feature or loop | Usage spent per step or milestone, and a forecast of whether the limits last for the steps left |
  | Attention | Everything | Only what needs the owner now, across all of the above |

- **Templates are made from a small set of shared parts**, so they're consistent and quick to add: a progress bar, a step strip, a milestone lane, a checklist, a status dot, a metric, a log tail, a link list, and a usage gauge reused from the menu bar. Each part has a defined data shape.
- **Variants, not free-form.** Each template offers a few sizes (small, medium, large: the glance row, a card and a full window) and a few options (for example, show the log tail or not), never arbitrary layout.
- **One template, three outputs.** The same template and data render:
  - natively, in SwiftUI in the app;
  - as an A2UI `.a2ui.jsonl` using only the basic catalogue (Deckosaurus-compatible);
  - as a self-contained `.html` (Deckosaurus-compatible, and the archived snapshot at ship).

  The plan should decide whether the templates live as data, such as a declarative layout made of the shared parts, from which all three are generated. Hand-writing three versions of each template is the alternative.
