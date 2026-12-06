# Loop process: running a sequence of feature, plan and ship cycles

A **loop** breaks a multi-step objective into a sequence of small features, each mergeable on its own, and
drives them through the normal lifecycle. Each tick picks the next undone step, starts a feature, plans it,
implements it, ships it, and moves on until every step is done.

The skills: `{%cmd feature%}`, `{%cmd plan%}`, `{%cmd ship%}`, `{%cmd loop-prep%}`, `{%cmd loop-next%}` and
`{%cmd loop-next-sub-branch%}`.{%if claude%} Claude Code's `/loop` can run a tick repeatedly: `{%loop loop-next%}`.{%else%} Run `{%cmd loop-next%}` once per tick, by hand or from whatever scheduler your agent has.{%endif%}

---

## When to use a loop

**Use one when:**

- the objective breaks into 5 or more steps that each ship on their own (each merges cleanly and breaks
  nothing);
- the steps are **known**: a plan lists them in order;
- you want each step to land as its own PR and changelog entry (and version, if the project has one), so
  progress is visible and any step can be rolled back;
- you want the work to keep moving while you do something else.

**Don't, when:**

- it is one cohesive change that gains nothing from splitting;
- the steps are heavy cross-cutting refactors that would mean constant rebasing;
- the step boundaries aren't clear yet: do a planning feature first, then loop;
- the steps can only be judged by a person looking at them (see `WHY-LOOPS-STOP-AND-HOW-TO-FIX.md`).

The work that **defines** the steps is an ordinary feature → plan → ship cycle. Only the implementation after it
runs as a loop.

---

## Where things live

`loops/` and `changes/` are at the **ledger root**: the repo's top folder in a plain repo, the workspace root in
a workspace. In a plain repo the code is in the same repo. In a workspace the code is in a child repo, the
loop's **target**, recorded in the loop's `COMMON-CONTEXT.md` (`target: <child path>`; by default the umbrella
feature's first `repos:` entry, else `workspace.yaml`'s `default_repo`).

```
loops/
  NNN-UMBRELLA-NAME/       one folder per loop, named after the umbrella feature
    STEPS.md               the steps, in order, with their status
    PROGRESS.md            the cursor: done, active, next
    COMMON-CONTEXT.md      what every step's plan reads
    ITERATION-LOG.md       one entry per tick
    INDEX.md               (optional) a one-screen summary
```

The umbrella is usually the planning feature that produced the step list. It ships first, with the loop
folder in it.

---

## The umbrella and the steps

```
NNN-UMBRELLA-NAME     the plan, COMMON-CONTEXT, the loop folder. No implementation code.
NNN+1-STEP-1-NAME     feature → plan → ship. One coherent unit.
NNN+2-STEP-2-NAME     feature → plan → ship.
…
NNN+k-STEP-k-NAME     the last step: polish, and the loop is done.
```

A sub-branched loop (`{%cmd loop-prep%} sub-branched`) names its steps `NNNa-…`, `NNNb-…` under the umbrella's
number, and merges each into the umbrella instead of the default branch (see `{%skill loop-next-sub-branch%}`).

What one step typically delivers: one new module and its tests; a protocol layer and its decode tests; one
screen and a snapshot test; two existing parts joined, with the test that proves it. If a step grows past
about 4–6 hours of estimated work, split it before the loop starts.

---

## The files

### `STEPS.md`

```markdown
# Loop steps — NNN-UMBRELLA-NAME

| # | Status     | Feature slug          | Check | Scope                      | Est | Depends |
|---|------------|-----------------------|-------|----------------------------|-----|---------|
| 1 | ✅ shipped | 187-WIRE-ENVELOPE     | auto  | message envelope + tests   | 2h  | —       |
| 2 | 🟡 active  | 188-SERVER-CORE       | auto  | handshake + dispatch       | 4h  | 1       |
| 3 | ⏳ pending | 189-TOOL-SURFACE      | auto  | the tool calls             | 5h  | 2       |
| 4 | ⏳ pending | 190-SETTINGS-SCREEN   | human | the settings screen        | 3h  | 3       |
```

Status is `⏳ pending`, `🟡 active` (its branch exists with at least one commit, not merged), `✅ shipped` or
`🚫 blocked`. `Check` says whether the agent can verify the step itself (`auto`) or the owner has to look
(`human`).

### `PROGRESS.md`

```markdown
# Progress — NNN-UMBRELLA-NAME

- **active_step**: 188-SERVER-CORE
- **active_branch**: feature/188-SERVER-CORE
- **last_iteration**: 2026-05-09T14:32:00Z
- **shipped_count**: 1 of 4

## Narrative

### Step 1 — 187-WIRE-ENVELOPE — shipped 2026-05-09T13:11Z
One paragraph. Anything that surprised the agent goes here, so the next step's plan inherits the lesson.

### Step 2 — 188-SERVER-CORE — active
What's started, what's left.
```

A sub-branched loop adds `umbrella_branch:`.

### `COMMON-CONTEXT.md`

What every step's plan reads, so no tick re-reads the whole mega-plan: pointers to the umbrella's plan and
supporting docs; the target; the build, test and run commands; decisions that span every step; conventions in
the target; shared test scaffolding; the **verification policy** (what happens at a step that needs a human
check); and known unknowns to flag rather than guess.

It is **read-only** during the loop. If something learned in one step should reach the later ones, update it
**and** log the update in `ITERATION-LOG.md`.

### `ITERATION-LOG.md`

One short entry per tick; the ground truth for what happened:

```markdown
## 2026-05-09T14:32Z — step 2, progress

- Action: handshake and first dispatch
- Tests:  handshake tests, 4/4 pass
- Build:  green
- Commit: c41a8b2 wip(188): server core handshake
- Next:   routing the remaining calls
```

### `INDEX.md` (optional)

A one-screen summary built from `STEPS.md` and `PROGRESS.md`: goal, status (3/8 shipped, step 4 active), the
branch, the build, what's next.

---

## Lifecycle

### Setup

1. `{%cmd feature%} NNN-UMBRELLA-NAME` for the planning umbrella, from the ledger root. In a workspace, name the
   repo the code goes in (`--repos <child path>`); every step inherits it.
2. `{%cmd plan%}`: the implementation plan, with an explicit step list.
3. `{%cmd loop-prep%}`: reads the plan and creates `loops/NNN-UMBRELLA-NAME/`. Step numbers are provisional.
4. `{%cmd ship%}` the umbrella (regular loop): the loop folder lands on the default branch. A sub-branched loop
   keeps the umbrella open instead.
5. Start it: {%if claude%}`{%loop loop-next%}` paces the ticks itself{%else%}run `{%cmd loop-next%}` once per tick{%endif%}.

### Each tick

1. **Read state**: `PROGRESS.md` gives the active step or the next pending one.
2. **Triage**: on the default branch with the previous step shipped → start the next step. On the active
   step's branch → continue it.
3. **Start or continue**: a fresh step runs `{%cmd feature%}` then `{%cmd plan%}`, seeded from
   `COMMON-CONTEXT.md` and the step's row. A continued step reads its plan and history to find where it stopped.
4. **Implement** one coherent unit in the target: build, test, commit there on the feature branch. Ledger
   writes (history, loop folder) go to the ledger root.
5. **Ship or continue**: complete (tests green, scope met, check `auto`) → `{%cmd ship%}`, then update `STEPS.md`
   and `PROGRESS.md`. Needs a human check → stop for the owner. More to do → log it, and leave the next tick to
   the scheduler or the owner.
6. **Stop** when: every step has shipped; the build failed twice on one step; a design question comes up; a step
   needs a human check; or something changed under the loop (a file edited by hand, a branch in an unexpected
   state).

### The end

When the last step ships: `active_step: (none)`, `shipped_count: k of k`, a closing entry in
`ITERATION-LOG.md`, optionally an `INDEX.md`. Then stop. Never start a follow-on loop by yourself.

---

## Hard rules

1. **One loop per umbrella**, and one active loop at a time.
2. **Only the standard skills**: `{%cmd feature%}` → `{%cmd plan%}` → `{%cmd ship%}`. No hand-rolled git beyond the
   commits on a feature branch.
3. **Never force-push.** Never merge outside the ship step. Never change the version file outside it.
4. **Each step ships on its own**: eight steps, eight changelog entries (and eight versions, if versioned).
5. **History is logged**: every step's `NNN.01-HISTORY.md` gets an entry per session, per the project's
   {%rules%}.
6. **The loop folder is the source of truth** for loop state, not git history.
7. **A step estimated past 6h is split**, not shipped: insert the split in `STEPS.md`, then resume.

---

## What this gives you

- Every step is an ordinary PR: reviewable, revertable, testable alone.
- No special branch juggling in a regular loop: each step starts from the default branch and returns to it.
- Failure is bounded: abandon one step's branch; the shipped steps are untouched.
- Restarting is trivial: run the next tick; it reads `PROGRESS.md` and picks up.
- It suits automation: a scheduler can tick it, it ships small steps and stops cleanly.

The cost is more ceremony (eight PRs, not one). For real multi-step work that ceremony is the point: it keeps
progress visible and keeps the option to stop.

---

## Related

- The project's {%rules%}: the process rules every loop follows, including history logging.
- `ROADMAP.md`: a loop is one way to carry out a stage of it.
- `BACKLOG.md`: where a step that turns out to be out of scope goes, rather than being absorbed into the loop.
- `WHY-LOOPS-STOP-AND-HOW-TO-FIX.md`: why loops stop early on work only a person can judge, and how
  `{%cmd loop-prep%}` guards against it.
