# Why `/loop` stops and asks "pause and smoke test" — and how to fix it

A short diagnosis of why some loops run cleanly to completion and others
stop early asking the user to verify, plus three fixes that would make
the behaviour consistent.

---

## Symptom

Loops set up via `{%cmd loop-prep%}` and driven by `{%loop loop-next%}` sometimes
stop part-way through and ask the user to "pause and smoke test" or ship
steps as `⚠️ partial` with a deferral note. The intent of `/loop` is
that careful planning should give the orchestrator everything it needs
to drive `{%cmd feature%} → {%cmd plan%} → implement → {%cmd ship%}` to the end without
human input. That promise breaks more often than expected.

## Evidence — four loops, two outcomes

| Loop                              | Step shape                                           | Outcome                                                                |
|-----------------------------------|------------------------------------------------------|------------------------------------------------------------------------|
| `187-TRIAL-LOOP`                  | Pure code (probe / wire layer)                       | ✅ Clean — completed without human prompts                             |
| `191-TASKS-MCP-SERVER`            | Pure code — protocol, server, tools, stdio, manager  | ✅ Clean — 8/8 shipped end-to-end, no prompts                          |
| `201-PHASE-A-FINISH`              | Mix — wire layer (steps 1–2) + UI work (steps 3–5)   | ✅ Completed, but `COMMON-CONTEXT.md` already documents per-step "manual smoke" blocks — the human verification was baked in |
| `208-TASKS-TO-AGENT-UI-QOL`       | Heavy UI — lifecycle badges, drawers, hover toolbars, drag overlays, animations | ⚠️ Reopened twice. Multiple steps shipped as `⚠️ partial` with "needs visual smoke" deferrals. Walkthrough 1 surfaced bugs unit tests couldn't catch. Final scope ballooned from 9 → 17 rows |

The slash commands (`{%cmd loop-prep%}`, `{%cmd loop-next%}`) are identical across
all four. The plans were equally careful. The difference is the **type
of work** in each step list.

## Root cause

The orchestrator can do three things autonomously:

1. `swift build` — type-check + link.
2. `swift test` — run unit / integration tests.
3. Run probes and the `deck` RPC CLI against a running app.

It **cannot** see the SwiftUI screen. There is no browser to open, no
dev-server URL to hit, no headless renderer. The global harness rule
about "start a dev server and use the feature in a browser" assumes a
web app and is a no-op here.

When a step's scope is "lifecycle badge + pulse + drawer + hover
toolbar + drop overlay", the orchestrator's only honest options are:

- **Defer** — ship the model + unit tests, mark the visual layer as
  follow-up. (208's pattern. Cascades into walkthrough-found bugs and
  scope expansion.)
- **Stop** — exit the tick and ask the user to smoke test. (The
  symptom you're complaining about.)
- **Pretend** — claim a compiling SwiftUI view is "done". (The worst
  option; bugs leak past `{%cmd ship%}`.)

Both of the first two feel like giving up because they are giving up.
"Carefully planning the loop" cannot fix this — the limitation is the
verification surface, not the plan quality.

## What's actually going wrong (concretely)

Loop steps fall into two categories that the current process treats as
the same:

- **Auto-verifiable** — implementation that builds, has unit tests,
  and exposes a wire / RPC / probe surface the orchestrator can
  inspect. Examples: protocol envelopes, server cores, tool surfaces,
  schema migrations, dispatch directors, state-machine engines.
- **Visually-verifiable-only** — implementation whose correctness is a
  pixel arrangement, an animation timing, a hover affordance, a drop
  overlay dismissing on release. The compiler's "this typechecks"
  signal is uncorrelated with "this looks right".

`{%cmd loop-prep%}` does not currently classify steps. `{%cmd loop-next%}` does not
have a stop condition for "this step needs visual verification". So the
orchestrator improvises per tick, which is what produces the
inconsistent "sometimes finishes, sometimes asks, sometimes ships
partial" behaviour.

The supporting evidence in the existing process:

- {%skill loop-next%} step 7 decides ship-or-continue on "all tests pass,
  build is green" — a code criterion, not a UI criterion.
- `{%rules%}` (now amended) previously had no override for the global
  "browser smoke" rule, so the orchestrator either followed an
  inapplicable rule or invented its own.
- {%skill loop-prep%} flags sparse plans but not visually-unverifiable
  steps.
- 201's `COMMON-CONTEXT.md` already documents per-step "manual smoke"
  blocks — in retrospect this is admitting the loop is partly
  human-driven, but the framework didn't formalise that admission.

## Three fixes

In rough order of payoff:

### 1. Add a fitness gate to `{%cmd loop-prep%}`

Before writing `STEPS.md`, classify each step as:

- `auto-verifiable` — build + unit tests + probe sufficient.
- `needs-human-smoke` — SwiftUI view, animation, drop target, hover
  state, layout, drawer, popover, drag overlay.

If any step is `needs-human-smoke`, refuse to seed the loop and tell
the user to either:

- **Split** the step into a code-and-tests sub-step (auto-verifiable)
  + a separate visual-smoke feature shipped outside the loop.
- **Downgrade** to `{%cmd loop-prep%} --semi`, which seeds the loop but
  documents up-front that it will halt at every visual step for human
  smoke. (Useful when you want orchestration of the surrounding
  ceremony but accept the breakpoints.)

### 2. Add a verification policy to `COMMON-CONTEXT.md`

A new mandatory section every loop must answer before kickoff:

> **Verification policy.** If a step's plan includes UI work, the
> orchestrator should: (a) ship code-only and mark `⚠️ partial`, (b)
> stop the loop and request human smoke, or (c) the step has been
> pre-split so this never arises. Pick one.

Today the orchestrator picks per tick and the choice drifts mid-loop
(208 chose (a) for steps 5–7, the user retroactively wanted (b),
walkthrough 1 reopened the loop).

### 3. Promote `⚠️ partial` to a real stop condition in `{%cmd loop-next%}`

Right now "partial" is informal — the orchestrator invents the marker
when it can't fully ship. Either make it legitimate:

- New stop condition: `[loop-next] partial: needs-smoke <step-name>`.
- Loop halts. No `ScheduleWakeup`. User runs the app, smoke-tests, and
  either says "shipped, continue" (orchestrator marks ✅, picks up next
  step) or "found bugs: …" (orchestrator splits a fix step in).

…or ban it: `STEPS.md` only allows `⏳ pending / 🟡 active / ✅
shipped / 🚫 blocked`. No partial. If you can't ship it fully, the
loop wasn't fit for purpose and `{%cmd loop-prep%}` should have caught it.

## Recommended posture

The deepest version of fix #1: **don't run loops on UI-heavy roadmap
phases at all.** Loops are for work with a strong machine-verification
surface — wire protocols, services, schema migrations, tools-list
dispatchers, RPC routes, tests. 191 (pure protocol/server) was perfect
for a loop. 208 (lifecycle UI, drawers, hover toolbars, animations)
was not, and trying to force it through is what produced the
partial-shipped, walkthrough-reopen, scope-explosion pattern.

A pragmatic split:

- **Loop-friendly phases:** schema, model, service, protocol, RPC,
  CLI, probe, test scaffolding.
- **Loop-hostile phases:** view layout, animations, drag/drop, hover
  affordances, accent colours, popovers — anything that fails the "a
  human looks at the screen" test.

For loop-hostile work, prefer one bigger feature with `make dev` +
explicit human walkthrough as part of the lifecycle, rather than
pretending eight tiny SwiftUI features can be auto-shipped because
each compiles in isolation.

## Cross-references

- [`process/LOOP-PROCESS.md`](../process/LOOP-PROCESS.md) — canonical
  loop spec. (Note: {%skill loop-next%} currently mis-references this as
  `workflow/LOOP-PROCESS.md` — separate small fixup.)
- [`{%rules%}` § Verifying changes](../{%rules%}) — repo-level
  override of the global "browser smoke" rule.
- [`loops/208-TASKS-TO-AGENT-UI-QOL/ITERATION-LOG.md`](../loops/208-TASKS-TO-AGENT-UI-QOL/ITERATION-LOG.md)
  — case study of the failure mode.
- [`loops/191-TASKS-MCP-SERVER/ITERATION-LOG.md`](../loops/191-TASKS-MCP-SERVER/ITERATION-LOG.md)
  — case study of the success mode.
