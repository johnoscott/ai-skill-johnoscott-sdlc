# Loop Process — Orchestrating Sequential Feature, Plan, and Ship Cycles

A **loop** decomposes a multi-step objective into a sequence of small,
independently-mergeable features and drives them through the standard
project lifecycle. The orchestrator picks the next undone step, starts a
feature, plans it, implements it, ships it, and repeats until done.

Provider syntax differs but the lifecycle is the same:

- **Claude Code:** `{%cmd feature%}`, `{%cmd plan%}`, `{%cmd ship%}`, `{%cmd loop-prep%}`, and `{%cmd loop-next%}`.
  Claude's built-in `/loop` can repeatedly invoke `{%cmd loop-next%}`.
- **OpenAI Codex:** `{%cmd feature%}`, `{%cmd plan%}`, `{%cmd ship%}`, `{%cmd loop-prep%}`, and `{%cmd loop-next%}`.
  No `$loop` skill is installed; invoke `{%cmd loop-next%}` again for each tick or
  schedule those invocations with the Codex task/automation surface available
  in your host.

The rest of this document uses command names without a prefix when describing
shared behavior and shows provider-specific spelling where an invocation matters.

This file is the canonical process doc. It explains how to set up a
loop, what files live where, and what guarantees the loop gives you.

---

## When to use a loop (and when not to)

**Use a loop when:**

- The objective decomposes into 5+ steps that are each shippable on
  their own (each merges cleanly to `main`, doesn't break anything).
- The decomposition is *known* — you have a plan listing the steps in
  order.
- You want each step to land as its own PR / changelog entry / version
  bump (so progress is visible and rollback-able).
- You want repeatable progression while you context-switch, either through
  Claude's `/loop` or a Codex task that invokes `{%cmd loop-next%}` per tick.

**Don't use a loop when:**

- The objective is one cohesive change that wouldn't benefit from
  splitting (e.g. a bug fix touching 3 files).
- The steps have heavy cross-cutting refactors that would force constant
  rebasing.
- Step boundaries aren't clear yet — do a planning feature first, then
  loop.

The audit/planning work that *defines* the steps is a normal feature/plan/ship
cycle. Only the implementation phase afterwards uses the loop.

---

## Directory layout

**Where these live: the WORKSPACE, not a target repo.** `loops/`, `changes/`, `probes/` and this
document are ledger, and the ledger is workspace-level — the same split every other skill works
to. The CODE a loop step writes lives in that step's **target repo** under `repo/app/*` /
`repo/lib/*`, named by the step feature's `repos:` line (written by `{%cmd feature%}`, defaulting to
`workspace.yaml`'s `default_repo`). In a single-repo install — `install-workflow.sh --target` —
the two collapse into one directory and everything below reads the same.

Two new directories at the workspace root:

```
process/
  LOOP-PROCESS.md            # this file — workspace-level convention
loops/
  NNN-UMBRELLA-NAME/         # one dir per loop, parallels probes/ and changes/
    STEPS.md                 # ordered list of step features
    PROGRESS.md              # cursor: what's done, what's active, what's next
    COMMON-CONTEXT.md        # shared context every step's plan should ingest
    ITERATION-LOG.md         # appended each loop tick — what happened
    INDEX.md (optional)      # quick summary card the user can `cat`
```

`NNN-UMBRELLA-NAME` matches the naming convention of `changes/NNN-*` and
`probes/NNN-*`. Typically the umbrella feature is the *planning* feature
that produced the step list; the loop dir is named after it.

The umbrella feature ships first (with this loop dir included). Each
**step** that the loop drives is a separate feature with its own
sequential number — `NNN+1, NNN+2, ...`.

---

## The umbrella vs the steps

```
NNN-UMBRELLA-NAME      ← ships planning artifacts, COMMON-CONTEXT, the
                         loop dir itself. No implementation code.
NNN+1-STEP-1-NAME      ← feature → plan → ship. One coherent unit.
NNN+2-STEP-2-NAME      ← feature → plan → ship.
...
NNN+k-STEP-k-NAME      ← final step ships the polish + closes the loop.
```

Examples of step shapes (what one step's PR delivers):

- A single new module + its tests.
- A wire-protocol layer + decode tests.
- A renderer view + a snapshot test.
- An integration of two existing modules + the integration test.

If a step grows past ~4–6h of estimated work, split it before the loop
starts.

---

## File contents

### `STEPS.md`

The plan-in-table form. Editable by the orchestrator as it ships steps.

```markdown
# Loop Steps — NNN-UMBRELLA-NAME

| # | Status     | Feature slug                  | Scope                       | Est | Depends |
|---|------------|-------------------------------|-----------------------------|-----|---------|
| 1 | ✅ shipped | 187-MCP-WIRE-ENVELOPE         | MCPProtocol.swift + tests   | 2h  | —       |
| 2 | 🟡 active  | 188-MCP-SERVER-CORE           | Handshake + dispatch        | 4h  | 1       |
| 3 | ⏳ pending | 189-MCP-TOOL-SURFACE          | 11 task_* tools             | 5h  | 2       |
| 4 | ⏳ pending | 190-MCP-STDIO-MAIN            | argv early-out + entry      | 2h  | 3       |
| 5 | ⏳ pending | 191-MCP-PROCESS-MANAGER       | Per-workspace fan-out       | 3h  | 4       |
| 6 | ⏳ pending | 192-MCP-CHANGE-PINGS          | RPCServer notify route      | 2h  | 5       |
| 7 | ⏳ pending | 193-MCP-E2E-SMOKE             | Gated subprocess test       | 1h  | 5       |
| 8 | ⏳ pending | 194-MCP-POLISH-AND-DOCS       | README + numbering update   | 2h  | 7       |
```

Status uses three states: `⏳ pending` / `🟡 active` / `✅ shipped`.
`Active` means the step's feature branch exists and has at least one
commit but isn't merged yet.

### `PROGRESS.md`

A cursor + narrative. Top section is machine-parseable; below is
human-readable history.

```markdown
# Progress — NNN-UMBRELLA-NAME

- **active_step**: 188-MCP-SERVER-CORE
- **active_branch**: feature/188-MCP-SERVER-CORE
- **last_iteration**: 2026-05-09T14:32:00Z
- **shipped_count**: 1 of 8

## Narrative

### Step 1 — 187-MCP-WIRE-ENVELOPE — shipped 2026-05-09T13:11Z (v0.2.161)
One paragraph summary. Anything that surprised the orchestrator goes
here so the next step's plan inherits the lesson.

### Step 2 — 188-MCP-SERVER-CORE — active
What's been started, what's still pending.
```

### `COMMON-CONTEXT.md`

The shared context every step's plan should ingest. Each step's feature prompt
seeds from this file *plus* the step's specific
scope. Avoids re-reading 200 lines of mega-plan in each iteration.

Typical contents:

- Pointers to the umbrella's plan + audit + roadmap docs.
- Architectural decisions that span all steps (here: the re-exec design,
  WAL concurrency posture, hand-roll-vs-SDK choice).
- File-path conventions specific to the loop's target package.
- Coding style notes that diverge from repo defaults, if any.
- Common test scaffolding (here: `TasksMCPTestHarness` shape).
- Known unknowns the orchestrator should flag rather than guess on.

This file is **read-only** during the loop. If a finding emerges that
should propagate to later steps, the orchestrator updates COMMON-CONTEXT
*and* logs the update in ITERATION-LOG.

### `ITERATION-LOG.md`

Appended each loop tick. Five-line entry per tick:

```markdown
## 2026-05-09T14:32Z — Step 2 progress

- Action: implemented TasksMCPServer.swift handshake + initial dispatch
- Tests: TasksMCPHandshakeTests.swift — 4/4 pass
- Build: swift build -j10 — green
- Commit: c41a8b2 wip(188): server core handshake
- Next:   tools/list dispatch + tools/call routing in next iteration
```

The log is ground truth for "what happened during the loop." If
anything goes wrong, this is the file that gets read back.

### `INDEX.md` (optional)

A one-screen summary for `cat`-ability. Auto-generated from STEPS +
PROGRESS:

```markdown
# Loop NNN-UMBRELLA-NAME

Goal:    one sentence
Status:  3/8 shipped, step 4 active
Branch:  feature/190-MCP-STDIO-MAIN (3 commits)
Build:   green
Next:    finish stdio main entry, then process manager (step 5)
```

---

## Lifecycle

### Setup phase (mostly automated)

1. Run `{%cmd feature%} NNN-UMBRELLA-NAME` in Claude or `{%cmd feature%} NNN-UMBRELLA-NAME`
   in Codex for the planning umbrella, **from the workspace root**. Name the repos it touches
   (`--repos repo/app/<app>`) — every step of the loop inherits that target repo unless its own
   `NNN.00-PROMPT.md` says otherwise.
2. Run `{%cmd plan%}` or `{%cmd plan%}` to produce the implementation plan with explicit step
   list.
3. Run `{%cmd loop-prep%}` or `{%cmd loop-prep%}` — reads the plan, extracts the step list, and seeds
   `loops/NNN-UMBRELLA-NAME/` with `STEPS.md`, `PROGRESS.md`,
   `COMMON-CONTEXT.md`, and an empty `ITERATION-LOG.md`. Provisional
   feature numbers are pre-allocated based on the next available `NNN`
   in `changes/`.
4. Run `{%cmd ship%}` or `{%cmd ship%}` for the umbrella feature. The loop dir lands on `main`.
5. Kick off the loop. In Claude, `{%loop loop-next%}` self-paces ticks. In Codex,
   invoke `{%cmd loop-next%}` once per tick, manually or through a Codex task. Each tick
   advances one milestone (feature → plan → implement → ship).

### Run phase (per loop iteration)

The orchestrator does this each tick:

1. **Read state.** Open `loops/NNN-UMBRELLA-NAME/PROGRESS.md` to find
   the active step or the next pending step.
2. **Triage.** If we're on `main` (i.e. the previous step shipped),
   start a fresh feature for the next step. If we're on a feature
   branch with the active step, continue that step.
3. **Spawn or continue feature:**
   - **Fresh step:** `{%cmd feature%} NNN+k-STEP-NAME` then `{%cmd plan%}` in Claude, or
     `{%cmd feature%} NNN+k-STEP-NAME` then `{%cmd plan%}` in Codex. Seed the planner from
     COMMON-CONTEXT plus the step's row in STEPS.md.
   - **Continued step:** read `changes/NNN+k-STEP-NAME/NNN+k.MM-PLAN.md`
     and `NNN+k.01-HISTORY.md` to find the resume point.
4. **Implement.** Make one coherent unit of progress **in the target repo**. Build and test
   there (`cd <target-repo> && swift build`, `make test FILTER=<relevant>`), and commit there on
   the feature branch. Ledger writes — the plan, the history file, the loop dir — go to the
   workspace, on the workspace's branch of the same name.
5. **Decide ship or continue:**
   - If the step is *complete* (all tests green, scope met): run `{%cmd ship%}` or
     `{%cmd ship%}`. Update STEPS.md (mark ✅) and PROGRESS.md.
   - If the step needs more work: append to `NNN+k.01-HISTORY.md`,
     append to `loops/NNN-UMBRELLA-NAME/ITERATION-LOG.md`, and
     arrange another tick through the active provider's loop/task surface.
6. **Stop conditions** (in priority order):
   - **All steps shipped:** mark loop complete, exit.
   - **Build failed twice on the same step:** stop, leave a TODO in
     ITERATION-LOG, exit.
   - **Design ambiguity hit:** stop, write the question to
     ITERATION-LOG, exit.
   - **User intervention (file modified out-of-band, branch in
     unexpected state):** stop, exit.

### End phase

When the last step ships, the orchestrator:

- Marks PROGRESS.md `active_step: (none)`, `shipped_count: k of k`.
- Appends a closing entry to ITERATION-LOG.md.
- Optionally generates an INDEX.md.
- Exits cleanly. Does NOT auto-create follow-on loops.

---

## Hard rules

The orchestrator is bound by these on every iteration:

1. **One loop per umbrella.** Don't run two loops on the same NNN.
2. **Standard workflow commands only.** Use `{%cmd feature%} → {%cmd plan%} → {%cmd ship%}` in
   Claude or `{%cmd feature%} → {%cmd plan%} → {%cmd ship%}` in Codex.
   Don't bypass with manual git operations except where the standard
   commands themselves do (e.g. mid-step commits on a feature branch).
3. **Never force-push.** Never auto-merge to main outside the provider's ship
   workflow. Never modify `VERSION` outside that workflow.
4. **Each step ships its own version.** Eight steps = eight version
   bumps = eight changelog entries. That's the deal.
5. **History files are auto-logged.** Per `AGENTS.md` / `{%rules%}`, every step's
   `NNN.01-HISTORY.md` gets an entry per work session. The loop
   orchestrator follows this rule on each tick.
6. **The loop dir is the source of truth for loop state**, not git
   history. Reading PROGRESS.md tells you where you are; reading git
   tells you what got committed but not which step is "active."
7. **If a step grows past 6h estimated, stop and split it** rather
   than shipping a too-large feature. Update STEPS.md to insert the
   split, then resume.

---

## What this gives you

- **Every step is a normal PR.** Reviewable, revert-able, testable
  in isolation.
- **No special "loop branch" or merge complexity.** Each step's
  branch starts from main, ships to main, returns to main.
- **Failure is bounded.** If a step's implementation goes wrong, you
  abandon that one feature branch — earlier shipped steps are
  untouched.
- **Restart is trivial.** Invoke the next tick again; the orchestrator reads
  PROGRESS.md and picks up at the next undone step.
- **Automation-friendly.** Claude's `/loop` or a scheduled Codex task can tick
  at a chosen cadence, ship small steps, and exit cleanly when done.

The cost: more git ceremony (8 PRs instead of 1) and more changelog
entries. For non-trivial multi-step work, that ceremony is the point —
it's how you keep visibility on progress and the option to bail.

---

## How this relates to other process docs

- **[`{%rules%}`](../{%rules%}) / [`AGENTS.md`](../AGENTS.md)** — the workspace's process
  rules, per surface; the loop respects them all, including auto-logging and the
  feature/plan/ship lifecycle. They are also where the workspace-vs-target-repo distinction is
  defined.
- **[`ROADMAP.md`](../ROADMAP.md)** — the ordered strategic direction. A loop is one way to
  execute a stage of it; the umbrella feature is normally the stage.
- **[`BACKLOG.md`](../BACKLOG.md)** — where a step that turns out to be out of scope goes,
  rather than being silently absorbed into the loop.
- **[`WHY-LOOPS-STOP-AND-HOW-TO-FIX.md`](../WHY-LOOPS-STOP-AND-HOW-TO-FIX.md)** — why loops stop
  early on visual work, and what `{%cmd loop-prep%}` should enforce so a visual-only step does not
  masquerade as autonomously shippable.

---

## Open process questions

These don't block the first loop, but should be resolved as the pattern
matures:

1. **Should the loop's iteration cadence be scheduled, self-paced, or
   event-driven?** First loop: self-paced — tick when the previous step is at
   a clean stopping point. Provider hosts can expose different schedulers.
2. **Should there be a `loop-status` workflow command** that reads the
   active loop dir and pretty-prints state? Probably; defer until the
   first loop demonstrates need.
3. **What does "loop telemetry" look like?** Wall-clock per step,
   commit count per step, build-failure count, test-failure count.
   Worth tracking once a loop has run to completion at least once.
