---
name: loop-next-sub-branch
description: Advance an implementation loop using isolated sub-branch steps. Use when the user invokes {%cmd loop-next-sub-branch%}.
display_name: Loop Next Sub-Branch
short_description: Advance a loop on its sub-branch
default_prompt: Use {%cmd loop-next-sub-branch%} to advance the active loop.
manual: false
bundle:
- LOOP-PROCESS.md
- WHY-LOOPS-STOP-AND-HOW-TO-FIX.md
scripts: [ledger.py]
---

Advance the active sub-branched loop by one step: `{%cmd feature%}` → `{%cmd plan%}` → implement → merge into the
umbrella, for the next step not yet shipped. Usage: `{%cmd loop-next-sub-branch%}` (no arguments).{%if claude%} Made
to be run by the `/loop` skill: `{%loop loop-next-sub-branch%}`.{%else%} Run it once per step.{%endif%}

**How it differs from `{%cmd loop-next%}`.** Each step branches off the **umbrella feature branch** and merges back
into it, not into the default branch. The umbrella stays open for the whole loop; when every step has shipped,
the owner ships the umbrella with `{%cmd ship%}`. The trade: one long-lived branch and a big final PR, for
rolling back the whole loop at once and a default branch that only ever sees the finished work.

**The script.** `LEDGER` stands for `uv run <this skill's folder>/scripts/ledger.py`; add `--json` to read the
result. `LEDGER where --json` gives the shape, the ledger root and the `version` setting; `LEDGER cmd build|test
--repo <target>` gives the project's commands.

**Where things live.** `loops/`, `changes/` and `CHANGELOG.md` are at the ledger root. The code is in the
loop's **target**: `target:` in `COMMON-CONTEXT.md` (`.` in a plain repo).
- **Plain repo**: one umbrella branch. Step branches fork from it and merge back by PR; the ledger writes
  (`STEPS.md`, `PROGRESS.md`, `ITERATION-LOG.md`, the step's history, `CHANGELOG.md`) ride on the step branch
  and arrive with its PR.
- **Workspace**: the umbrella exists at the ledger root and in the target, with the same name. Only the target
  forks step branches and takes PRs. The ledger root stays on its umbrella for the whole loop, and each tick's
  ledger writes are committed and pushed straight onto it (no step branch, no PR).

**Step slugs** are letters under the umbrella's number: umbrella `NNN-NAME`, steps `NNNa-STEP-NAME` …
`NNNz-STEP-NAME`, with folders `changes/NNN<a-z>-STEP-NAME/` holding `NNN<a-z>.MM-*.md`. `{%cmd loop-prep%}`
allocates them; this skill reads them from `STEPS.md` and never re-allocates.

**Steps to execute:**

1. **Find the active loop**, as `{%cmd loop-next%}` does: the `loops/*/PROGRESS.md` with `active_step` set, else
   the only one with pending rows; ask if several qualify.

2. **Read** `STEPS.md`, `PROGRESS.md` (including `umbrella_branch:`), `COMMON-CONTEXT.md` and `ITERATION-LOG.md`.

3. **Find the umbrella.** `umbrella_branch:` from `PROGRESS.md`, else from the loop folder's name
   (`loops/NNN-FOO/` → `feature/NNN-FOO`). Check it exists in the target
   (`git -C <target> rev-parse --verify <umbrella>`); if not, stop:
   `[loop-next-sub-branch] blocked: umbrella branch missing — create it first`.

4. **Check the branch** in the target:
   - on the umbrella, previous step `✅ shipped` (or none started) → **fresh step** (5);
   - on `feature/NNN<x>-STEP-NAME` matching `active_step` → **continue** (6);
   - on the default branch → stop: `[loop-next-sub-branch] blocked: on the default branch, should be on the umbrella`;
   - anything else → stop: `[loop-next-sub-branch] blocked: branch state unexpected (<branch>)`.

5. **Fresh step.** Take the first `⏳ pending` row of `STEPS.md`.
   - The target's tree must be clean (`git -C <target> status --short` empty); if not, stop blocked.
   - `{%cmd feature%} NNN<x>-STEP-SLUG` (in a workspace, `--repos <target>`). The target is on the umbrella, so
     its new branch forks from the umbrella: **don't** switch to the default branch first. In a workspace, the
     ledger root stays on its umbrella; don't open a step branch there.
   - Append `COMMON-CONTEXT.md` to the new `NNN<x>.00-PROMPT.md`, under
     `## Loop context (from loops/NNN-UMBRELLA/COMMON-CONTEXT.md)`.
   - `{%cmd plan%}` ({%if claude%}the Plan agent gets the prompt, the step's row and the `COMMON-CONTEXT.md` pointer{%else%}the planning pass gets the prompt, the step's row and the `COMMON-CONTEXT.md` pointer{%endif%}).
   - Mark the row `🟡 active`; set `active_step`, `active_branch` and `last_iteration`. Go to 7.

6. **Continue.** Read the step's latest plan and `NNN<x>.01-HISTORY.md`, find where it stopped, go to 7.

7. **Make one coherent unit of progress** in the target, per the plan: build and run the relevant tests with the
   commands in `COMMON-CONTEXT.md` (or `LEDGER cmd`), capping parallel build jobs if the machine struggles;
   commit on the step branch (`wip(NNN<x>-STEP-NAME): <one line>`); append to `NNN<x>.01-HISTORY.md`; keep the
   evidence in the step's `changes/` folder as `NNN<x>.MM-NAME.ext`, never `/tmp`, unless the project's
   {%rules%} says where else.

8. **Ship into the umbrella, or continue.**
   - Plan done, tests pass, build green, check `auto`. **Don't** run `{%cmd ship%}`: it targets the default
     branch. Instead:
     1. **Version**, only if the project is versioned (`version` in `LEDGER where --json`): run the
        `version_claim` hook if `LEDGER cmd version_claim --repo <target> --n NNN<x>` prints one, else
        `LEDGER bump <target>`.
     2. Add a `## [VERSION] — YYYY-MM-DD — STEP-NAME (loop NNN-UMBRELLA step k/N)` section to `CHANGELOG.md` at
        the ledger root, from the step's history (leave out `[VERSION]` when unversioned).
     3. Commit the code (and any version bump) on the step branch: `feat(NNN<x>-STEP-NAME): …`.
     4. `git -C <target> push -u origin feature/NNN<x>-STEP-NAME`.
     5. `gh pr create --base <umbrella> --title "feat: NNN<x>-STEP-NAME — loop step k/N" --body "<summary, plan,
        tests>"`, from the target (or with `--repo`). **`--base` is the point: the PR goes into the umbrella.**
     6. `gh pr merge --merge --delete-branch`, from the target.
     7. `git -C <target> checkout <umbrella> && git -C <target> pull`.
     8. Mark the row `✅ shipped`, update `shipped_count`, clear `active_step` and `active_branch`, and append
        `[loop-next-sub-branch] shipped: NNN<x>-STEP-NAME → <umbrella>` to `ITERATION-LOG.md`.
     9. Ledger writes: in a plain repo, commit them on the umbrella now and push; in a workspace, commit them
        at the ledger root (still on its umbrella) and push.
   - Done but the step needs a human check → stop: `[loop-next-sub-branch] blocked: needs-human-check NNN<x>-STEP-NAME`.
   - More to do → append `[loop-next-sub-branch] progressed: NNN<x>-STEP-NAME — <what>`{%if claude%} and exit. Don't schedule the next tick: that's the `/loop` skill's job.{%else%} and exit. Don't schedule the next tick: the owner starts it.{%endif%}

9. **Stop conditions** (in this order, at any point), each logged in `ITERATION-LOG.md`, then exit:
   - umbrella missing or misnamed in the target → `blocked: umbrella branch missing`;
   - on the default branch mid-loop (someone shipped or reset) → `blocked`;
   - the build fails twice on the same step → `failed: build broken on NNN<x>-STEP-NAME`;
   - a design question the plan doesn't answer → `blocked: <question>`;
   - the step is estimated over 6h → `blocked: step too large, needs split`;
   - every step shipped → `active_step: (none)`, `[loop-next-sub-branch] all-shipped — ready for {%cmd ship%}`.

10. **End with one status line** {%if claude%}so a `/loop` reader can see it{%else%}so the caller can read the loop state{%endif%}:
    `[loop-next-sub-branch] <verb>: <details>`, the verb one of `started`, `progressed`, `shipped`,
    `all-shipped`, `blocked` or `failed`.

**Hard rules:**

- Never force-push. Never merge into the default branch: only into the umbrella (and, in a workspace, push
  ledger writes straight onto the ledger root's umbrella).
- Never change the version file outside step 8.
- One loop at a time: if another loop has `active_step` set, exit blocked.
- At most 5 commits per tick.
- The loop folder is the source of truth for loop state.
- The umbrella may grow large. Don't propose squashing or tidying it: that's the owner's call when it ships.
- After `all-shipped`, don't ship the umbrella yourself. Report and stop; the owner runs `{%cmd ship%}`.

| | `{%cmd loop-next%}` | `{%cmd loop-next-sub-branch%}` |
|---|---|---|
| A step branches off | the default branch | the umbrella (in the target) |
| A step's PR goes into | the default branch | the umbrella |
| Between steps, sits on | the default branch | the umbrella |
| The default branch changes | every step | once, when the umbrella ships |
| `PROGRESS.md` fields | `active_step`, `active_branch`, `last_iteration`, `shipped_count` | the same + `umbrella_branch` |

The full process is in `process/LOOP-PROCESS.md` at the ledger root if the project keeps one, else the copy
bundled with this skill at `references/LOOP-PROCESS.md` (with `references/WHY-LOOPS-STOP-AND-HOW-TO-FIX.md`).
