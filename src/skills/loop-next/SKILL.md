---
name: loop-next
description: Advance the active implementation loop by selecting and executing its next ready step. Use when the user invokes {%cmd loop-next%}.
display_name: Loop Next
short_description: Advance the current implementation loop
default_prompt: Use {%cmd loop-next%} to advance the active loop.
manual: false
bundle:
- LOOP-PROCESS.md
- WHY-LOOPS-STOP-AND-HOW-TO-FIX.md
---

Advance the active loop by one milestone — runs `{%cmd feature%}` → `{%cmd plan%}` → implement → `{%cmd ship%}` for the next un-shipped step. Usage: `{%cmd loop-next%}` (no args).{%if claude%} Designed to be invoked by the `/loop` skill: `{%loop loop-next%}`.{%else%} Invoke it once per milestone.{%endif%}

**Workspace vs target repo (601 Phase 6).** `loops/`, `changes/`, and everything inside a loop dir
(`STEPS.md`, `PROGRESS.md`, `COMMON-CONTEXT.md`, `ITERATION-LOG.md`) are WORKSPACE paths — this
session runs from the workspace root (`<workspace root>`), which holds the ledger and no
code. **`loops/` itself has not moved yet**: as of the Phase 6 move, no loop dir exists at the
workspace root — every loop dir still lives at `repo/app/codecks/loops/NNN-*/` (18 of them, pre-601
work). Look in `loops/NNN-*/` at the workspace root FIRST; if nothing is there, fall back to
`repo/app/codecks/loops/NNN-*/`. If a loop with the same `NNN` exists in both, the workspace-root
one wins. New loops created by `{%cmd loop-prep%}` from here on land at the workspace root.

Code — build, test, commit — runs in the feature's TARGET REPO, never the workspace. The target
repo defaults to `repo/app/codecks` (`workspace.yaml`'s `default_repo`) unless the step's own
`changes/NNN-STEP-NAME/NNN.00-PROMPT.md` carries a `repos:` line (written by `{%cmd feature%}`, per its
step 5b) naming something else — once that file exists, its `repos:` line is authoritative for the
rest of the tick. `{%cmd feature%}` opens the SAME branch name in the workspace and in each named child
repo (its step 6b); the two should always agree — if they don't, that's the "branch state
unexpected" stop condition below.

**Steps to execute:**

1. **Find the active loop dir.** Look for `loops/NNN-*/PROGRESS.md` files (workspace root first,
   then `repo/app/codecks/loops/`, per the note above). Pick the one whose top-of-file `active_step`
   field is set, or — if none is set — pick the only loop dir whose `STEPS.md` has `pending` rows.
   If multiple loops are eligible and none is active, ask the user which to advance. If none has
   pending rows, exit with `[loop-next] all-shipped`.

2. **Read state.** From the chosen loop dir, read all of:
   - `STEPS.md` — the ordered milestone list with status column.
   - `PROGRESS.md` — cursor + narrative.
   - `COMMON-CONTEXT.md` — shared context every step's `{%cmd plan%}` ingests.

3. **Triage current branch:**
   - **Resolve the target repo.** Default `repo/app/codecks`; if the active step (or, for a fresh
     tick, the last-shipped step) has a `changes/NNN-STEP-NAME/NNN.00-PROMPT.md` with a `repos:`
     line, use that instead (first-listed repo if it names more than one).
   - Run `git -C <target-repo> branch --show-current`.
   - If on `main` and `PROGRESS.md` shows the previous step as `✅ shipped`: this is a fresh-step iteration, go to step 4.
   - If on `feature/NNN-STEP-NAME` matching the active step in PROGRESS: this is a continue-step iteration, go to step 5.
   - If on a different branch, or the workspace and target repo disagree on branch name, or in unexpected state: stop, append a `[loop-next] blocked: branch state unexpected` entry to `ITERATION-LOG.md`, exit.

4. **Fresh step.** Take the first row in `STEPS.md` whose status is `⏳ pending`. Run, **from the workspace root**:
   - `{%cmd feature%} NNN-STEP-SLUG` (uses the slug from the STEPS.md row; pass `--repos <target-repo>` when the loop's target repo differs from the default, so the new step's `repos:` line and its child branch match). This opens `feature/NNN-STEP-SLUG` in the workspace AND in the target repo.
   - Append `COMMON-CONTEXT.md` content into the new feature's `NNN.00-PROMPT.md` (workspace path) after the auto-generated stub, prefixed with `## Loop context (from loops/NNN-UMBRELLA/COMMON-CONTEXT.md)`.
   - `{%cmd plan%}` ({%if claude%}Plan agent receives prompt + the step's row scope + COMMON-CONTEXT pointer{%else%}the planning pass receives the prompt, the step's row scope, and the `COMMON-CONTEXT.md` pointer{%endif%}).
   - Update `STEPS.md` row status to `🟡 active`. Update `PROGRESS.md` `active_step` and `active_branch`. Bump `last_iteration`.
   - Continue to step 6 (implement).

5. **Continue step.** Read the active feature's `NNN.MM-PLAN.md` and `NNN.01-HISTORY.md` (workspace paths). Find the resume point (last completed plan section). Continue to step 6.

6. **Implement one coherent unit of progress.** Write code **in the target repo**, per the plan.
   Run `swift build -j$(sysctl -n hw.logicalcpu)` (or the project's build command) **in the target
   repo** — `cd <target-repo> && swift build -j$(sysctl -n hw.logicalcpu)`, or `make test
   FILTER=<Suite>` for the relevant test slice, same directory. Commit **in the target repo** on
   the feature branch with `wip(NNN-STEP-NAME): <one-line>`. Append to `NNN.01-HISTORY.md` (workspace path) per the auto-logging rule. Write every screenshot, walk or harness output and log made to verify the step into the step's feature dir as
   `changes/NNN-*/NNN.MM-NAME.ext` (the evidence rule), never `/tmp`, and commit it with the step; screenshots and
   recordings go through `Scripts/evidence add NNN <folder>` (the evidence repo, a symlink in the feature dir).

7. **Decide ship-or-continue:**
   - If the step's plan is fully implemented, all tests pass, build is green: run `{%cmd ship%}`. After ship returns to main (in both the workspace and the target repo), mark the row `✅ shipped` in STEPS.md, update PROGRESS.md `shipped_count`, append to `ITERATION-LOG.md`, exit with `[loop-next] shipped: NNN-STEP-NAME (vX.Y.Z)`.
   - If the step needs more work: append to `ITERATION-LOG.md` with `[loop-next] progressed: NNN-STEP-NAME — <what>`{%if claude%}, exit. Do NOT auto-schedule another tick — that's the `/loop` skill's job.{%else%}, then exit. Do NOT auto-schedule another tick — the user invokes the next one.{%endif%}

8. **Stop conditions** (in priority order — apply at any step above):
   - **Build fails twice on the same step:** stop, write `[loop-next] failed: build broken on NNN-STEP-NAME` to `ITERATION-LOG.md`, exit.
   - **Design ambiguity:** stop, append the question to `ITERATION-LOG.md` with `[loop-next] blocked: <question>`, exit.
   - **Step exceeds 6h estimated:** stop, append `[loop-next] blocked: step too large, needs split` to `ITERATION-LOG.md`, exit.
   - **All steps `✅ shipped`:** mark `active_step: (none)` in PROGRESS, append `[loop-next] all-shipped`, exit.

9. **Output a single-line status** as the final line of the response {%if claude%}so a `/loop` cadence reader can see it{%else%}so the caller can read the loop state{%endif%}: `[loop-next] <verb>: <details>`. Verbs: `started` / `progressed` / `shipped` / `all-shipped` / `blocked` / `failed`.

**Hard rules:**

- Never force-push.
- Never auto-merge outside `{%cmd ship%}`'s own merge step.
- Never modify `VERSION` outside `{%cmd ship%}` — and `VERSION` lives in the target repo, one per app.
- Never run two loops simultaneously — if another loop dir has `active_step` set, exit blocked.
- Cap commits per tick at 5 — split a larger run into multiple ticks.
- The loop dir is the source of truth for loop state; trust it over git inference.

See `process/LOOP-PROCESS.md` at the WORKSPACE root for the full process specification — or, when the workspace has none, the copy bundled with this skill at `references/LOOP-PROCESS.md` (with `references/WHY-LOOPS-STOP-AND-HOW-TO-FIX.md`).
