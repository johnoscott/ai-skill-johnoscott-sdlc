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
scripts: [ledger.py]
---

Advance the active loop by one step: `{%cmd feature%}` → `{%cmd plan%}` → implement → `{%cmd ship%}` for the next
step not yet shipped. Usage: `{%cmd loop-next%}` (no arguments).{%if claude%} Made to be run by the `/loop` skill:
`{%loop loop-next%}`.{%else%} Run it once per step.{%endif%}

**The script.** `LEDGER` stands for `uv run <this skill's folder>/scripts/ledger.py`; add `--json` to read the
result. `LEDGER where --json` gives the shape and the ledger root; `LEDGER cmd build|test --repo <target>` gives
the project's commands.

**Where things live.** `loops/` and `changes/` are at the ledger root. The code is in the loop's **target**:
`target:` in the loop's `COMMON-CONTEXT.md` (`.` in a plain repo). A step's own `NNN.00-PROMPT.md` `repos:` line,
once `{%cmd feature%}` has written it, wins for that step. In a workspace, `{%cmd feature%}` opens the same branch
name at the ledger root and in the target; the two must agree.

**Steps to execute:**

1. **Find the active loop.** Among `loops/*/PROGRESS.md`, take the one whose `active_step` is set; if none is,
   the only loop whose `STEPS.md` has pending rows. Several candidates and none active: ask which. None with
   pending rows: exit `[loop-next] all-shipped`.

2. **Read** `STEPS.md`, `PROGRESS.md` and `COMMON-CONTEXT.md` in that loop folder.

3. **Check the branch** in the target (`git -C <target> branch --show-current`):
   - on the default branch, with the previous step `✅ shipped` (or none started) → **fresh step** (4);
   - on `feature/NNN-STEP-NAME` matching `active_step` → **continue** (5);
   - anything else, or the ledger root and the target disagree on the branch → stop, append
     `[loop-next] blocked: branch state unexpected` to `ITERATION-LOG.md`, exit.

4. **Fresh step.** Take the first `⏳ pending` row of `STEPS.md`.
   - If its number has been taken since `{%cmd loop-prep%}` (check `LEDGER number`), use the next free one and
     update the row.
   - `{%cmd feature%} NNN-STEP-SLUG`, from the ledger root (in a workspace, name the target: `--repos <target>`).
   - Append `COMMON-CONTEXT.md` to the new `NNN.00-PROMPT.md`, under
     `## Loop context (from loops/NNN-UMBRELLA/COMMON-CONTEXT.md)`.
   - `{%cmd plan%}` ({%if claude%}the Plan agent gets the prompt, the step's row and the `COMMON-CONTEXT.md` pointer{%else%}the planning pass gets the prompt, the step's row and the `COMMON-CONTEXT.md` pointer{%endif%}).
   - Mark the row `🟡 active`; set `active_step`, `active_branch` and `last_iteration` in `PROGRESS.md`.
   - Go to 6.

5. **Continue.** Read the step's latest plan and `NNN.01-HISTORY.md`, find where it stopped, go to 6.

6. **Make one coherent unit of progress** in the target, per the plan:
   - Build and run the relevant tests there, with the commands in `COMMON-CONTEXT.md` (or `LEDGER cmd`). Cap
     parallel build jobs if the machine struggles.
   - Commit in the target on the feature branch: `wip(NNN-STEP-NAME): <one line>`.
   - Append to `NNN.01-HISTORY.md` (the auto-logging rule).
   - Keep the evidence (screenshots, logs, test output) in the step's `changes/NNN-*/` folder as
     `NNN.MM-NAME.ext`, never `/tmp`, unless the project's {%rules%} says where else; commit it with the step.

7. **Ship or continue.**
   - Plan done, tests pass, build green, and the step's check is `auto` → `{%cmd ship%}`. Once it is back on the
     default branch: mark the row `✅ shipped`, update `shipped_count`, append to `ITERATION-LOG.md`, exit
     `[loop-next] shipped: NNN-STEP-NAME (vX.Y.Z)` (the version only if the project has one).
   - Done but the step needs a human check → stop: `[loop-next] blocked: needs-human-check NNN-STEP-NAME`. The
     owner tries it and says "ship it" or names the bugs (which become a fix step).
   - More to do → append `[loop-next] progressed: NNN-STEP-NAME — <what>` to `ITERATION-LOG.md`{%if claude%} and exit. Don't schedule the next tick: that's the `/loop` skill's job.{%else%} and exit. Don't schedule the next tick: the owner starts it.{%endif%}

8. **Stop conditions** (in this order, at any point):
   - the build fails twice on the same step → `[loop-next] failed: build broken on NNN-STEP-NAME`;
   - a design question the plan doesn't answer → `[loop-next] blocked: <question>`;
   - the step is estimated over 6h → `[loop-next] blocked: step too large, needs split`;
   - every step shipped → set `active_step: (none)`, `[loop-next] all-shipped`.

   Each goes in `ITERATION-LOG.md`, then exit.

9. **End with one status line** {%if claude%}so a `/loop` reader can see it{%else%}so the caller can read the loop state{%endif%}:
   `[loop-next] <verb>: <details>`, the verb one of `started`, `progressed`, `shipped`, `all-shipped`,
   `blocked` or `failed`.

**Hard rules:**

- Never force-push. Never merge except through `{%cmd ship%}`.
- Never change the version file except through `{%cmd ship%}` (or `{%cmd feature%}`, when the project claims
  versions at feature start).
- One loop at a time: if another loop has `active_step` set, exit blocked.
- At most 5 commits per tick; split a bigger run over several ticks.
- The loop folder is the source of truth for loop state; trust it over what git suggests.

The full process is in `process/LOOP-PROCESS.md` at the ledger root if the project keeps one, else the copy
bundled with this skill at `references/LOOP-PROCESS.md` (with `references/WHY-LOOPS-STOP-AND-HOW-TO-FIX.md`).
