# Why loops stop to ask "please check this", and how to prevent it

Some loops run cleanly to the end; others stop part-way to ask the owner to try something, or ship steps as
"partial" with a note to check later. This is why, and what the loop skills do about it.

---

## The pattern

Loops started by `{%cmd loop-prep%}` and driven by {%if claude%}`{%loop loop-next%}`{%else%}`{%cmd loop-next%}`{%endif%} are meant to run
`{%cmd feature%}` → `{%cmd plan%}` → implement → `{%cmd ship%}` to the end without help. In practice:

| Kind of steps | What happened |
|---|---|
| Pure code: a protocol layer, a server core, tools, a CLI | Ran to the end with no questions |
| Mixed: protocol work first, then screens | Finished, but only because the plan had already written "manual check" into each screen step |
| Mostly UI: badges, drawers, hover toolbars, drag overlays, animations | Reopened twice; several steps shipped "partial, needs a look"; a walkthrough found bugs the tests couldn't; the step list nearly doubled |

The skills and the care taken over the plans were the same each time. What differed was the **kind of work**.

## The cause

On its own, the agent can:

1. build (type-check and link);
2. run the tests;
3. run whatever the project lets it drive or inspect: a CLI, an API, logs, probes, a headless browser.

What it can't always do is **see** the result the way a person does. A native app's screen, an animation's
timing, how a hover feels: if the project gives the agent no way to look, "it compiles" says nothing about "it
looks right".

Faced with a step like "badge, pulse, drawer, hover toolbar, drop overlay", the agent's honest options are:

- **Defer**: ship the model and its tests, leave the visible part for later. Bugs surface in a later
  walkthrough, and the scope grows.
- **Stop**: end the tick and ask the owner to try it. This is the interruption people complain about.
- **Pretend**: call a view that compiles "done". The worst option: bugs get past `{%cmd ship%}`.

Better planning can't fix this. The limit is what the agent can verify, not the quality of the plan.

## What was actually wrong

Loop steps come in two kinds that the process used to treat as one:

- **auto-verifiable**: the build, the tests and what the agent can run or inspect prove it works (protocols,
  services, schema changes, dispatch, state machines, CLIs);
- **needs a human check**: correctness is an arrangement on screen, a timing, an affordance, a feel.

With no classification and no stop condition for the second kind, the agent improvised per tick, which is what
produced the "sometimes finishes, sometimes asks, sometimes ships partial" behaviour.

## The fixes (built into the loop skills)

### 1. `{%cmd loop-prep%}` classifies every step

Each row of `STEPS.md` has a `Check` column, `auto` or `human`. For any `human` step, `{%cmd loop-prep%}` offers
to:

- **split** it into a code-and-tests step (auto) plus a separate check outside the loop; or
- **accept the stops**: the loop halts at that step for the owner, by design, not by surprise.

### 2. `COMMON-CONTEXT.md` states a verification policy

Decided once, before the loop starts: at a step that needs a human check, the loop stops for the owner (or
the step was split so it never arises). The choice no longer drifts from tick to tick.

### 3. "Needs a human check" is a real stop condition

`{%cmd loop-next%}` stops with `blocked: needs-human-check <step>`. The owner tries it and says "ship it" (the
step is marked ✅ and the loop goes on) or names the bugs (a fix step is added). There is no informal
"partial": a step is pending, active, shipped or blocked.

## The posture

**Don't run loops on work that only a person can judge.** Loops suit work with a strong machine check:
protocols, services, schema, APIs, CLIs, test scaffolding. They suit layout, animation, drag and drop, hover
states and colour poorly.

For that work, prefer one larger feature with an explicit walkthrough by the owner in its lifecycle, rather
than eight tiny features that each "pass" because each compiles.

If the project gives the agent a way to see (screenshots from a headless browser, snapshot tests, a
UI-automation harness), more steps become `auto`; record that in `COMMON-CONTEXT.md`.

## Related

- `LOOP-PROCESS.md`: the loop process itself.
- The project's {%rules%}: how changes are verified in this project.
