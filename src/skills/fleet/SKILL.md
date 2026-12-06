---
name: fleet
description: Coordinate repository development instances, worktrees, servers, and acceptance lists. Use when the user invokes {%cmd fleet%} or needs fleet lifecycle or acceptance-gate actions.
display_name: Fleet
short_description: Coordinate development instances and acceptance
default_prompt: Use {%cmd fleet%} to manage development instances.
manual: false
---

Drive the `fleet` CLI (`Scripts/fleet` — feature 364; relocated to the WORKSPACE repo by feature
601 Phase 6) and follow the coordination rules for concurrent dev-instance work. This is the
CANONICAL home for those rules; `{%rules%}`, `INSTANCES.md`, and `AGENT-DELEGATION.md` summarize
and point here rather than duplicating. (GitHub issue/project-board sync — feature 466 — is a
SEPARATE orchestrator/human surface owned by the `{%cmd feature%}`, `{%cmd ship%}`, and `{%cmd backlog%}` skills,
not this skill; see the never-self-assign rule below for why lane sub-agents never
touch it.)

## Which repo am I acting on?

`Scripts/fleet` now lives in the WORKSPACE (`<workspace>/Scripts/fleet`) and every verb acts on
exactly one CHILD repo. Resolution order, in `Scripts/fleet`'s own `main()`:

1. `--repo <path>` — explicit, e.g. `Scripts/fleet --repo repo/app/deckosaurus status`
2. `$DECK_REPO` — environment
3. the child repo the cwd is inside (anywhere under `repo/app/*` or `repo/lib/*`)
4. `workspace.yaml`'s `workspace.default_repo` (today `repo/app/codecks`) — applies ONLY when the
   cwd is at/under the workspace root

Sessions run from the workspace root now, so a bare `Scripts/fleet status` resolves via rule 4 to
`repo/app/codecks`. `<child>/Scripts/fleet` is a three-line shim that execs the workspace copy
with `--repo` already set, so every `Scripts/fleet …` line in a child repo's own docs (and every
`make slot`/`make lane`/`make instance-*` target run from inside a child) still works unchanged.
Once a repo is selected, everything PER-REPO resolves inside it exactly as before 601 P6: the
`.fleet/` registry, `.claude/worktrees/slot-<token>/`, `.instance-token`.

Two things live in the WORKSPACE regardless of which repo `--repo` selects, found through
`$DECK_WORKSPACE_ROOT` (set only when the selected repo is under the workspace): the clone
**LETTER** — `<workspace>/.workspace-clone` now, with the per-repo `.fleet/.clone` as the
fallback (`make instance-init CLONE=X` is effectively retired by this) — and
`.claude/agent-templates/` + the generated `.claude/agents/` (agents-sync renders there because
{%if claude%}Claude Code loads agent definitions from the directory a session runs in, which is the workspace
root).{%else%}that legacy-named directory is where a session running at the workspace root looks for rendered
agent definitions — it is infrastructure, not a restriction on which coding agent may use the
fleet).{%endif%} `fleet workspace` prints the workspace root; `fleet repo` prints the child repo this
invocation resolved to.

## Subcommands

Each maps straight to the real `Scripts/fleet` invocation (verbs verified live against
`Scripts/_fleet.py`, not assumed from the plan). Every `make instance-*`/`make slot`/`make snapshot`
target still works and delegates to the same CLI — use whichever is convenient.

| `{%cmd fleet%} <verb>` | Runs | Notes |
|---|---|---|
| `status` | `Scripts/fleet status` | This clone's claimed slots + owners + LIVE/reserved/stale, one view. |
| `claim <owner>` | `Scripts/fleet claim "Dev ? - <task>"` | Reserves the lowest free slot, prints the TOKEN (e.g. `A1`). Never hand-pick a letter. |
| `lane <owner> [branch] [--libs A,B]` | `Scripts/fleet lane "Dev ? - <task>" [branch] [--libs DeckKit,DeckStack]` | **364/it-claim-slot — prefer this for new concurrent work.** Claims the lowest free slot AND prepares its worktree in ONE call, deriving the slot number once so a claim and a worktree can never drift onto different numbers (the `claim`+`slot <n>` two-step let that happen twice live: A3-claim/A2-worktree, A1-claim/A2-worktree). Prints ONLY the token, same contract as `claim`. Rolls the claim back if worktree prep fails. **601 P6 — a slot is a SLOT SET:** `--libs` also creates each named library's worktree under the SAME token+branch (see "Slot sets" below); omit it and the feature's own `repos:` line (see {%skill plan%}) is consulted instead. |
| `slot <n> [branch] [--owner "label"] [--libs A,B]` | `Scripts/fleet slot <n> [branch] [--owner "label"] [--libs DeckKit,DeckStack]` | Creates/reuses the PERSISTENT warm worktree `.claude/worktrees/slot-A<n>`, self-declaring its `.instance-token`. Also claims/verifies slot `n`'s registry entry atomically with the worktree, and stamps its `worktree` field with the real path. With `--owner`, refuses cleanly if `n` is already claimed by a DIFFERENT live owner. `--libs` (or the feature's `repos:` line) is the same slot-set mechanism as `lane`. Use `lane` instead unless you already have a specific slot number to reuse. |
| `release <token> [--keep-app]` | `Scripts/fleet release <token> [--keep-app]` | Frees a slot (accepts `A1` or bare `1`) and **QUITS the instance app by default** (364/it-release-quit — the standing lane-exit policy: quit the app, keep the worktree + storage warm for the next lane). Pass `--keep-app` to opt out. **601 P6:** also REMOVES this token's library worktrees (if any) — they hold no `.build`, cost nothing to recreate, and a leftover one pins a branch `{%cmd ship%}` then refuses to delete. The app worktree itself stays warm, unchanged. **570:** also DELETES the feature branch the lane itself CREATED (`createdBranch` / `createdLibBranches`, stamped on the claim by `lane`/`slot`) when it is still EMPTY — 0 commits ahead of `origin/main` — detaching the warm worktree first; a branch that existed before the lane, or has a commit, is never touched (563's ship counted codecks as touched because of exactly such a branch). |
| `teardown <token>` | `Scripts/fleet teardown <token>` | Kill app + release + drop storage & bundle, in one step (calls `release` internally, so this token's library worktrees go too). |
| `teardown-libs <token>` | `Scripts/fleet teardown-libs <token>` (also `make instance-release-libs SLOT=<token>`) | **601 P6** — remove just this token's library worktrees, leaving the app worktree and its warm `.build` alone. Use when a feature stops touching a library mid-flight. |
| `workspace` | `Scripts/fleet workspace` | **601 P6** — print the workspace root (or say there is none). |
| `repo` | `Scripts/fleet repo` | **601 P6** — print the child repo this invocation resolved to (see "Which repo am I acting on?" above). |
| `server start\|stop\|status [port]` | `Scripts/fleet server <sub> [port]` | `start` daemonizes (pidfile, idempotent — safe to call repeatedly); `status` is a REAL `GET /state.json` 200 probe, not just "is the port bound"; `run [port]` is the old foreground `serve` (rarely what you want directly — `make dev` spawns `server start` itself). |
| `accept present --json '<manifest>'` | `Scripts/fleet accept present --json '<manifest>'` | Create a new pending acceptance list. See "Presenting acceptance items" below for the manifest shape + orchestrator flow. |
| `accept status [--token T] [--changeref R] [--json]` | `Scripts/fleet accept status ...` | Same command as `accept list`. With `--changeref`, ALSO reports a derived verdict once no pending list matches (364/F3): `pending`/`accepted`/`accepted-with-issues`/`dismissed`/`none` — this is what `{%cmd ship%}`'s gate reads. |
| `accept show <file-or-changeRef> [--json]` | `Scripts/fleet accept show ...` | Per-item detail: verdict/status/comments/history for one list. |
| `accept rework <file-or-changeRef> <itemId> [--force]` | `Scripts/fleet accept rework ...` | Send an item back for another round (archives current round to history — skipped, no noise entry, when the item was never looked at). `--force` is accepted but inert (364/it-manifest-status — see ACCEPTANCE-API.md §1). |
| `accept ready <file-or-changeRef> <itemId> [--note "..."]` | `Scripts/fleet accept ready ...` | Close out a `rework` cycle: `status → ready`, `round += 1`, verdict/comments reset. |
| `accept pass-remaining <file-or-changeRef>` | `Scripts/fleet accept pass-remaining ...` | Bulk-pass every `verdict: none` + `status: ready` item in one mutation. An item still `status: working` is deliberately LEFT — it is mid-rework, not awaiting a fresh look. The OWNER's blanket "all pass" is recorded as `pass-remaining NNN --including-working --note "<their words>"` (560) — that sweeps the `working` items too and puts the verdict's author in the record. |
| `accept pass-remaining <…> --including-working --note "<owner's words>"` | `Scripts/fleet accept pass-remaining 560 --including-working --note "owner: all pass"` | **560** — the OWNER's blanket verdict, relayed by the orchestrator: passes the `working` items too and records the note in the overall comment thread (it prints under **Overall notes:** in the published record). A verdict somebody gave (`needswork`/`fail`) is still never overwritten. Use this the moment the user says "all pass" after a fix lands — on 550 and 559 the plain verb left those items unresolved and the record read accepted-with-issues until it was repaired by hand. Without `--note` it warns: a blanket verdict with no attribution is what this gate exists to prevent. |
| `accept close <file-or-changeRef>` | `Scripts/fleet accept close ...` | SHIP: snapshot results to `<logDir>/<changeRef>.ACCEPTANCE.md`, archive. |
| `accept dismiss <file-or-changeRef>` | `Scripts/fleet accept dismiss ...` | ABANDON: archive without shipping (results entry only if the list was touched). |
| `accept publish --changeref NNN [--version vX.Y.Z] [--allow-open]` | `Scripts/fleet accept publish ...` | **451, relocated by 601 P6** — commit a feature's resolved acceptance history (byte-verbatim archived YAML + a deterministic manifest) to `acceptance/<NNN normalized to its leading numeric token>/` at the WORKSPACE root (it follows the ledger; merging with anything already published there), regenerate `acceptance/INDEX.md`, and STAGE both (`git add` — never commits). Refuses on an unresolved (non-`pass`) item unless `--allow-open`. `{%cmd ship%}` runs this automatically (step 4.5). |
| `accept publish --all-archived` | `Scripts/fleet accept publish --all-archived` | **451** — backfill: publish every already-shipped feature's archived history in one pass; skips (and reports) any changeRef with unresolved items rather than partially publishing it. |
| `accept index` | `Scripts/fleet accept index` | **451** — regenerate the WORKSPACE's `acceptance/INDEX.md` from the manifests alone. The merge-conflict-resolution verb: on a conflict, take either side and re-run this. |
| `accept log NNN [--json]` | `Scripts/fleet accept log NNN` | **451** — read a feature's COMMITTED acceptance history: the WORKSPACE's `acceptance/NNN/` first, falling back to the child repo's own `acceptance/NNN/` so pre-move records (published before 601 P6) stay readable where they were written. Works in any clone after a pull, no server needed. |
| `peers [--json]` | `Scripts/fleet peers` | **451** — discover sibling clones' fleet servers by probing `127.0.0.1:8848+` forward, stopping at the first non-responding port (a port that responds but isn't a fleet server is skipped, not treated as the gap). Also surfaced in `fleet status` and the snapshot artefacts. |
| `doctor` | `Scripts/fleet doctor` | One-shot health check: stale claims, orphan worktrees, server health (bound-but-500 = BROKEN, not healthy), `serve.port` mismatches, registry symlink health, unarchived resolved acceptance lists. Run this first when something feels off. |
| `adopt` | `Scripts/fleet adopt` | Move existing BARE dev data (both storage roots + prefs) to this clone's primary instance. Quit the app first. |
| `dir` | `Scripts/fleet dir` | Print the registry directory (`.fleet/`). |
| `agents-sync` | `Scripts/fleet agents-sync` (or `make agents-sync`) | **474/459** — renders `.claude/agent-templates/*.md` for THIS clone's letter into `.claude/agents/dev-<letter><n>-<model>.md` (no committed `prod-*` templates since feature 551 — the grammar stays open for a future kind), removing any stale generated set (e.g. after `fleet init` changes the letter). Idempotent; runs automatically from `make instance-init` and self-heals via `fleet doctor`. |

Full verb reference (including HTTP endpoints, JSON shapes, state machines): `Scripts/ACCEPTANCE-API.md`
for `accept`; `Scripts/_fleet.py`'s module docstring for everything else.

## Coordination rules (canonical — {%rules%}/INSTANCES.md/AGENT-DELEGATION.md point here)

- **Claim before you run — and prefer `lane` for new concurrent work.** Never hand-pick an
  instance letter/token — `fleet lane "Dev ? - <task>"` (or `make lane OWNER="..."`) claims the
  lowest free slot AND prepares its worktree in ONE atomic call (364/it-claim-slot), so the number
  you get is the number your worktree is at — no second command, no second number to mistype. The
  older two-step `fleet claim` + `fleet slot <n>` still works (and is what `lane` calls
  internally) for cases that need them split — e.g. claiming without immediately needing a
  worktree, or reusing an already-known slot number — but a claim and a worktree created by two
  SEPARATE commands is exactly how the mismatch class happened twice live (A3-claim/A2-worktree,
  A1-claim/A2-worktree): don't reach for the split form unless you have a specific reason to.
- **Name every instance-bound agent session `Dev <token> - <task>`** — the token FIRST, so it's
  unambiguous which running app + worktree + storage root that agent owns. Never spawn one without
  this prefix.
{%if claude%}- **Spawn the agent TYPE for THIS clone's letter, not a hard-coded `dev-a1-sonnet` (474/459).** The
  `.claude/agents/dev-<letter><n>-<model>.md` definitions are GENERATED — by `fleet agents-sync` —
  into the WORKSPACE's `.claude/agents/` from the WORKSPACE's committed `.claude/agent-templates/`
  (601 P6: sessions run from the workspace root, so that's where Claude Code looks), so a clone-B
  session spawns `dev-b1-sonnet` (→ badge B1), not the clone-A `dev-a1-sonnet`. Each template
  carries a `repo:` frontmatter line naming the child repo that slot works in — agents-sync
  substitutes it into `{{REPO}}`/`{{REPO_ABS}}` in the rendered body. Run `fleet agents-sync` (or
  `make instance-init`, which calls it) if `.claude/agents/` is missing this clone's set; `fleet
  doctor` flags and self-heals it too.
{%else%}- **Use the agent definition for THIS clone's letter, not a hard-coded `dev-a1-*` (474/459).** The
  `dev-<letter><n>-<model>` definitions are GENERATED — by `fleet agents-sync` — into the
  WORKSPACE's `.claude/agents/` from the WORKSPACE's committed `.claude/agent-templates/` (601 P6:
  sessions run from the workspace root, so that is where the rendered set belongs), so a clone-B
  session uses `dev-b1-*` (→ badge B1), not the clone-A `dev-a1-*`. Each template carries a
  `repo:` frontmatter line naming the child repo that slot works in — agents-sync substitutes it
  into `{{REPO}}`/`{{REPO_ABS}}` in the rendered body. Run `fleet agents-sync` (or `make
  instance-init`, which calls it) if the generated set is missing; `fleet doctor` flags and
  self-heals it too.
{%endif%}- **Slot sets (601 P6) — a slot/lane is per APP repo, but a feature may also touch a library.**
  `fleet slot <n> [branch] --libs DeckKit,DeckStack` / `fleet lane "<owner>" [branch] --libs …`
  (and `make slot N=… LIBS=…` / `make lane OWNER=… LIBS=…`) additionally create, under the SAME
  token and branch, `<workspace>/repo/lib/<Name>/.claude/worktrees/slot-<token>/<Name>` — note the
  trailing `<Name>`: SwiftPM derives a path dependency's package identity from the directory
  BASENAME, so a worktree at `…/slot-J1` (without it) resolves as a package literally called
  `slot-j1` and every `package: "DeckKit"` reference breaks. Omitting `--libs` falls back to the
  feature's own `repos:` line in its `changes/<slug>/<NNN>.00-PROMPT.md` (see
  {%skill plan%}). Creating or removing a library worktree for an existing slot is
  then followed automatically by the app worktree's `make packages-refresh` — NOT optional:
  SwiftPM caches manifest evaluation on the manifest's contents and the process environment, never
  on the filesystem state the `lib()` helper consults, so a newly (or no-longer) present library
  worktree is invisible to the next build otherwise, silently and with no error. `fleet release`/
  `fleet teardown` remove a token's library worktrees automatically; `fleet teardown-libs <token>`
  does just that half, for a feature that stops touching a library mid-flight.
- **≤2 concurrent full builds.** A full `swift build` is a big compiler fan-out; 3 at full width
  kernel-panicked this machine once (watchdog timeout). Sub-agents build/test at `-j 8` when another
  build may run concurrently, `-j 10` solo — never a third concurrent heavy build.
- **Tier-1 by default; a slot/worktree is ONLY for genuine concurrency.** Sequential work happens
  directly in the primary checkout (warm `.build`, ~1-12s incremental builds) — one agent at a time,
  no worktree, no slot. Reach for a lane (`fleet lane "Dev ? - <task>"`) only when two or more
  tasks must genuinely run at once; it's ~20× slower to first launch than Tier-1 for zero benefit on
  sequential work.
- **Lane-exit policy: quit the app, KEEP the worktree + storage.** `fleet release <token>` is the
  routine end-of-lane verb, and it QUITS the instance app by default (364/it-release-quit) — you no
  longer need a separate `pkill` step. It deliberately does NOT touch the slot's worktree or
  storage root: those stay warm (`.build` intact) for the NEXT lane to reuse via `fleet lane`/
  `fleet slot`. Release on merge, as soon as a slot's work has landed — a claim left dangling blocks
  another agent from reusing that letter until it goes stale (15-minute grace) and auto-reclaims.
  Reach for `fleet teardown <token>` ONLY for explicit cleanup (permanently retiring a slot) — it
  additionally kills the app, wipes the storage root, AND removes the app bundle; it is NOT part of
  routine lane exit, and running it after every task defeats the whole point of a persistent warm
  worktree (next use re-seeds `.build` from scratch, ~150s, instead of an incremental ~30s build).
  Both `release` and `teardown` also drop this token's LIBRARY worktrees (see "Slot sets" above) —
  those carry no warm `.build`, so there's no equivalent cost to dropping them on every lane exit.
- **Present acceptance items as soon as a plan defines them.** Don't wait for the feature to be
  "done" — run `fleet accept present` right after `{%cmd plan%}` lands so the human can check items off as
  work completes. Dispatched-but-not-yet-landed items should be presented with `"status": "working"`
  in the manifest (364/it-manifest-status — the pipeline principle) rather than left off the list
  until they're done. See below.
- **Lane agents NEVER self-assign work (458 governance incident, 2026-07-28).** An agent whose
  assigned scope is complete stands down: any later wake-up gets an acknowledgement and NOTHING
  else, unless the wake-up message itself explicitly assigns new work. Inferring dispatch from
  repo-visible state (a pushed prompt naming "your" items, a backlog flip, the user replying to a
  what's-next list relayed by the orchestrator) is FORBIDDEN — that inference is exactly how a
  completed 453 lane claimed feature 456 and rebuilt work already dispatched as 458. Only the
  orchestrator (or the human directly) dispatches: claims feature numbers, pushes new branches,
  edits BACKLOG.md, presents or mutates acceptance lists, or touches the GitHub issue/project
  board (feature 466 — `gh issue create`/`close`, `gh project item-add`/`item-edit`; issue/board
  sync is an orchestrator/human surface, never a lane sub-agent's). Orchestrator-side duties that pair with
  this rule: every dispatch brief ends with a stand-down clause ("scope complete → stop; further
  wake-ups → acknowledge only"), completed lanes get their agent task STOPPED when the slot is
  released (a dead transcript can't wake into action), and a completed agent proposing next work
  gets an explicit STAND DOWN reply — silence reads as assent.

## Presenting acceptance items (`{%cmd fleet%} accept present`)

The orchestrator flow, not just the raw CLI call:

1. **Derive `changeRef`** from the current `feature/NNN-*` branch — `NNN` (the same number
   `{%cmd feature%}` allocated; see {%skill feature%}'s final report step).
2. **Compute `logDir`** as the WORKSPACE's absolute `changes/NNN-*/` path (601 P6 — the planning
   ledger lives in the workspace, not in any child repo) — always absolute, and always the
   workspace even if you're presenting from a child repo's worktree/slot (results must land next
   to the feature's other docs, not inside a throwaway app or library worktree that gets torn
   down). `Scripts/fleet workspace` prints the root to build the path from.
3. **Template `items`** from the current plan's `## Acceptance items` section (see
   {%skill plan%} — every plan generated from here on has one; per-phase items if the
   plan is phased). One manifest item per acceptance-item line; `id` can default to a 1-based index.
4. **Pick a `token`** — this clone's or slot's current instance token (whatever `fleet status`
   reports you're running as).
5. **Set `status: "working"` on any item that's already being dispatched to a sub-agent** (364/
   it-manifest-status — the pipeline principle: present items AT DISPATCH time, not completion, so
   the human sees "coming down the pipe" work, not just what's finished). Omit `status` (defaults
   `ready`) for anything genuinely awaiting a first look. This is now a first-class manifest field
   — do NOT reach for `rework --force` on a freshly-presented item to fake a born-working state;
   that path is what produced the empty history rows visible on some older items.
6. Run it:
   ```bash
   Scripts/fleet accept present --json '{"token":"A1","changeRef":"NNN","title":"...","logDir":"/abs/path/to/changes/NNN-*","items":[{"id":"1","title":"..."},{"id":"2","title":"dispatched to Dev A2","status":"working"}]}'
   ```
7. The human resolves items in the Acceptance HUD (in-app, `acceptance.toggle`) or the fleet page
   (`/accept?instance=<token>`) as work lands — not all at once at the end. Flip a `working` item
   `ready` with `fleet accept ready <file> <itemId> --note "..."` once its lane lands.

## The `{%cmd ship%}` acceptance gate

**HARD since 2026-07-29 (user ruling):** pending/accepted-with-issues STOPS the ship — no conversational override; the only bypass is an explicit user force (`{%cmd ship%} force`), stamped on every unresolved item and led in the ship report. Canonical wording: ship.md step 2.5.

`{%cmd ship%}` step 2.5 runs `Scripts/fleet accept status --changeref NNN --json` before bumping the
version. See {%skill ship%} for the exact stop/proceed logic per verdict:
`pending`/`accepted-with-issues` stop unless the user explicitly invoked `{%cmd ship%} force`;
`accepted`/`none`/`dismissed` proceed silently. Acceptance history is published after the PR merge,
on `main`, using the final collision-checked version. Every clone then receives the WORKSPACE's
committed `acceptance/<dir_key>/` record and `INDEX.md` with its next pull (`dir_key` is `NNN`
normalized to its leading numeric token — see §6 of `Scripts/ACCEPTANCE-API.md`).

## Peer discovery (feature 451)

Each clone's `fleet server` now answers `GET /fleet/identity`; `Scripts/fleet peers` (or `fleet
status`, or the snapshot artefacts) discovers sibling clones by probing `127.0.0.1:8848+` forward
until the first non-responding port ABOVE your own clone's offset — a dead/stale port AT OR BELOW
your own offset (e.g. your own server having gone stale) is skipped, never treated as the gap, so a
down sibling can't hide the live ones past it — no central registry, no config. This is purely
advisory (never blocks a verb) and orthogonal to the slot/worktree coordination rules above; it
exists so a clone can tell "who else is running right now" without asking. Full contract, including the
squatter-vs-gap distinction: `Scripts/ACCEPTANCE-API.md` §7.
