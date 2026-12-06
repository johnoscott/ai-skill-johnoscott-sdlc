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
---

Advance the active sub-branched loop by one milestone — runs `{%cmd feature%}` → `{%cmd plan%}` → implement → ship-to-umbrella for the next un-shipped step. Usage: `{%cmd loop-next-sub-branch%}` (no args).{%if claude%} Designed to be invoked by the `/loop` skill: `{%loop loop-next-sub-branch%}`.{%else%} Invoke it once per milestone.{%endif%}

**Variant of `{%cmd loop-next%}` for "all work on one feature branch" workflow.** Each step branches off the **umbrella feature branch** and ships INTO the umbrella branch (NOT `main`). The umbrella stays alive across every step. Only when the entire loop is `all-shipped` does the user (or a separate `{%cmd ship-umbrella%}` invocation) merge the umbrella into `main`. This trades long-lived branch + bigger final PR for: atomic rollback of the whole loop, easy WIP cherry-picks between steps, and `main` only ever seeing the finished surface.

**Workspace vs target repo (601 Phase 6).** `loops/`, `changes/`, and everything inside a loop dir
(`STEPS.md`, `PROGRESS.md`, `COMMON-CONTEXT.md`, `ITERATION-LOG.md`) are WORKSPACE paths — this
session runs from the workspace root. `loops/` itself has not moved yet: every loop dir still
lives at `repo/app/codecks/loops/NNN-*/`; look at the workspace root first, fall back there if
nothing matches, prefer the workspace-root copy if both exist. `CHANGELOG.md` is a WORKSPACE-root
file (product-level ledger, already moved). Code — build, test, `VERSION`, the step branch, the
step PR — lives and runs in the feature's TARGET REPO, resolved the same way as `{%cmd loop-next%}`:
default `repo/app/codecks`, overridden by the step's own `changes/NNN-STEP-NAME/NNN.00-PROMPT.md`
`repos:` line once that file exists.

**The umbrella branch exists in two places with the same name.** The TARGET REPO's umbrella
(`feature/NNN-UMBRELLA`) is where step branches fork from and PR back into — that's the code
integration point. The WORKSPACE's umbrella (opened by `{%cmd feature%}` for the umbrella feature itself,
per its step 6b) never branches per-step: it stays checked out for the life of the loop, and each
tick's ledger writes (`STEPS.md`, `PROGRESS.md`, `ITERATION-LOG.md`, the step's `NNN.01-HISTORY.md`,
`CHANGELOG.md`) are committed and pushed **directly** on it — no per-step branch, no PR, mirroring
how `{%cmd feature%}` pushes the workspace branch directly rather than through review. Only the target
repo goes through the fork → PR → merge-into-umbrella cycle described below.

**Step slug convention.** Sub-branched loop steps use **umbrella-relative alphabetic suffixes**: for umbrella `NNN-UMBRELLA-NAME`, steps are `NNNa-STEP-NAME`, `NNNb-STEP-NAME`, … `NNNz-STEP-NAME` (max 26 steps per umbrella). Step feature directories at `changes/NNN<a-z>-STEP-NAME/` (workspace path) use `NNN<a-z>.MM-*.md` for inner files (PROMPT, HISTORY, plans). The umbrella's own slug stays at `NNN-UMBRELLA-NAME` (no alphabetic suffix). Allocation happens at `{%cmd loop-prep%}` time (or per the plan body if it names slugs explicitly). This skill reads slugs from `STEPS.md` as-is — it does NOT re-allocate.

**Steps to execute:**

1. **Find the active loop dir.** Same rules as `{%cmd loop-next%}`: look for `loops/NNN-*/PROGRESS.md` files (workspace root first, then `repo/app/codecks/loops/`), pick the one whose `active_step` is set (or the only one with pending rows). If multiple loops are eligible and none active, ask the user.

2. **Read state.** From the chosen loop dir, read all of:
   - `STEPS.md` — the ordered milestone list with status column.
   - `PROGRESS.md` — cursor + narrative + **`umbrella_branch:`** field.
   - `COMMON-CONTEXT.md` — shared context every step's `{%cmd plan%}` ingests.
   - `ITERATION-LOG.md` — append target.

3. **Determine the umbrella branch and target repo.** Read `umbrella_branch:` from `PROGRESS.md`. If missing, derive it from the loop dir name: `loops/NNN-FOO/` → `feature/NNN-FOO`. Resolve the target repo: default `repo/app/codecks`, overridden by the umbrella feature's own `changes/NNN-FOO/NNN.00-PROMPT.md` `repos:` line if present. Verify the branch exists in the target repo with `git -C <target-repo> rev-parse --verify feature/NNN-FOO`; if not, stop with `[loop-next-sub-branch] blocked: umbrella branch missing — create it first`.

4. **Triage current branch.** Run `git -C <target-repo> branch --show-current`.
   - On the **target repo's umbrella branch** + `PROGRESS.md` shows previous step `✅ shipped` (or no `active_step`) → **fresh step** (go to 5).
   - On `feature/NNN-STEP-NAME` matching the active step in `PROGRESS.md` → **continue step** (go to 6).
   - On `main` → stop, append `[loop-next-sub-branch] blocked: on main, should be on umbrella` to ITERATION-LOG, exit.
   - On any other branch → stop, append `[loop-next-sub-branch] blocked: branch state unexpected ($branch)` to ITERATION-LOG, exit.

5. **Fresh step.** Take the first row in `STEPS.md` whose status is `⏳ pending`. Run:
   - Ensure the target repo's working tree is clean (`git -C <target-repo> status --short` is empty); if not, stop blocked.
   - `{%cmd feature%} NNN-STEP-SLUG` (uses the slug from the STEPS.md row; pass `--repos <target-repo>` if it differs from the default). **Because the target repo's current branch IS the umbrella, `git -C <target-repo> checkout -b feature/NNN-STEP-SLUG` automatically branches off the umbrella there.** Do NOT switch the target repo to `main` first. The workspace side of `{%cmd feature%}` stays on the workspace's own umbrella branch (see the note above) — do not open a per-step branch in the workspace.
   - Append `COMMON-CONTEXT.md` content into the new feature's `NNN.00-PROMPT.md` (workspace path) after the auto-generated stub, prefixed with `## Loop context (from loops/NNN-UMBRELLA/COMMON-CONTEXT.md)`.
   - `{%cmd plan%}` ({%if claude%}Plan agent receives prompt + the step's row scope + COMMON-CONTEXT pointer{%else%}the planning pass receives the prompt, the step's row scope, and the `COMMON-CONTEXT.md` pointer{%endif%}).
   - Update `STEPS.md` row status to `🟡 active`. Update `PROGRESS.md` `active_step` and `active_branch`. Bump `last_iteration`.
   - Continue to step 7 (implement).

6. **Continue step.** Read the active feature's `NNN.MM-PLAN.md` and `NNN.01-HISTORY.md` (workspace paths). Find the resume point (last completed plan section). Continue to step 7.

7. **Implement one coherent unit of progress.** Write code **in the target repo**, per the plan. Run `swift build -j$(sysctl -n hw.logicalcpu)` (or the project's build command) **in the target repo**, and the relevant test slice (`make test FILTER=<Suite>`), same directory. Commit **in the target repo** on the step branch with `wip(NNN-STEP-NAME): <one-line>`. Append to `NNN.01-HISTORY.md` (workspace path) per the auto-logging rule. Write every screenshot, walk or harness output and log made to verify the step into the step's feature dir as
   `changes/NNN-*/NNN.MM-NAME.ext` (the evidence rule), never `/tmp`, and commit it with the step; screenshots and
   recordings go through `Scripts/evidence add NNN <folder>` (the evidence repo, a symlink in the feature dir).

8. **Decide ship-or-continue:**
   - If the step's plan is fully implemented, all tests pass, build is green: **inline sub-branch ship** (do NOT call `{%cmd ship%}` — it targets `main`). Run these commands in order:
     1. `make bump` (patch version) **in the target repo**: `cd <target-repo> && make bump`.
     2. Read `changes/NNN-STEP-NAME/NNN.01-HISTORY.md` (workspace path) for the summary; append a `## [VERSION] — YYYY-MM-DD — STEP-NAME (loop NNN-UMBRELLA step k/N)` section to `CHANGELOG.md` **at the workspace root**.
     3. Commit code (incl. the `VERSION` bump) **in the target repo** on the step branch: `git -C <target-repo> add -A && git -C <target-repo> commit -m "feat(NNN-STEP-NAME): ..."`.
     4. `git -C <target-repo> push -u origin feature/NNN-STEP-NAME`.
     5. `gh pr create --repo <target-repo's remote> --base feature/NNN-UMBRELLA --title "feat: NNN-STEP-NAME (vVERSION) — loop step k/N" --body "<summary + plan ref + test plan>"` — this is the CODE PR, opened against the target repo's umbrella. **The `--base` flag is the critical difference from `{%cmd ship%}` — PRs target the umbrella, not `main`.**
     6. `gh pr merge --merge --delete-branch` (run with the target repo as the working directory, or `--repo` set explicitly). This merges into the target repo's umbrella.
     7. `git -C <target-repo> checkout feature/NNN-UMBRELLA && git -C <target-repo> pull`.
     8. **In the workspace** (no branch switch — it stayed on the workspace's umbrella the whole tick): commit `CHANGELOG.md` plus the ledger writes from the next bullet, and push directly (no PR): `git add -A && git commit -m "feat(NNN-STEP-NAME): ..." && git push`.
     9. Mark `STEPS.md` row `✅ shipped`. Update `PROGRESS.md` `shipped_count` + clear `active_step` + clear `active_branch`. Append `[loop-next-sub-branch] shipped: NNN-STEP-NAME (vX.Y.Z) → feature/NNN-UMBRELLA` to `ITERATION-LOG.md`.
     10. Exit with the single-line status (see step 10).
   - If the step needs more work: append `[loop-next-sub-branch] progressed: NNN-STEP-NAME — <what>` to `ITERATION-LOG.md`{%if claude%}, exit. Do NOT auto-schedule another tick — that's the `/loop` skill's job.{%else%}, then exit. Do NOT auto-schedule another tick — the user invokes the next one.{%endif%}

9. **Stop conditions** (in priority order — apply at any step above):
   - **Umbrella branch missing or wrong name (in the target repo).** Stop, write `[loop-next-sub-branch] blocked: umbrella branch missing` to `ITERATION-LOG.md`, exit.
   - **On `main`.** The umbrella should be the home base; landing on `main` mid-loop indicates someone shipped or reset. Stop blocked.
   - **Build fails twice on the same step.** Stop, write `[loop-next-sub-branch] failed: build broken on NNN-STEP-NAME` to `ITERATION-LOG.md`, exit.
   - **Design ambiguity.** Stop, append the question to `ITERATION-LOG.md` with `[loop-next-sub-branch] blocked: <question>`, exit.
   - **Step exceeds 6h estimated.** Stop, append `[loop-next-sub-branch] blocked: step too large, needs split` to `ITERATION-LOG.md`, exit.
   - **All steps `✅ shipped`.** Mark `active_step: (none)` in PROGRESS, append `[loop-next-sub-branch] all-shipped — ready for {%cmd ship-umbrella%}` and exit.

10. **Output a single-line status** as the final line of the response {%if claude%}so a `/loop` cadence reader can see it{%else%}so the caller can read the loop state{%endif%}: `[loop-next-sub-branch] <verb>: <details>`. Verbs: `started` / `progressed` / `shipped` / `all-shipped` / `blocked` / `failed`.

**Hard rules:**

- Never force-push.
- Never auto-merge into `main` — only into the umbrella branch (target repo) or push directly to the workspace's umbrella (ledger writes only).
- Never modify `VERSION` outside the inline ship step — and it lives in the target repo, one per app.
- Never run two loops simultaneously — if another loop dir has `active_step` set, exit blocked.
- Cap commits per tick at 5 — split a larger run into multiple ticks.
- The loop dir is the source of truth for loop state; trust it over git inference.
- **The umbrella branch may grow arbitrarily large.** Do NOT propose intermediate cleanup or squashing — that's the user's call at the final `{%cmd ship-umbrella%}`.
- If the user has not yet manually merged the umbrella to `main` after `all-shipped`, do NOT do it for them (in either the workspace or the target repo). Surface the state and stop.

**How this differs from `{%cmd loop-next%}`:**

| Aspect | `{%cmd loop-next%}` | `{%cmd loop-next-sub-branch%}` |
|--------|-------------|------------------------|
| Step branches off | `main` (target repo + workspace, both via `{%cmd feature%}`) | Umbrella feature branch (target repo only) |
| Step PR target | `main` | Umbrella feature branch, in the target repo |
| Home base between steps | `main` | Umbrella feature branch (target repo); workspace never leaves its umbrella |
| When `main` updates | Every step | Only at end-of-loop `{%cmd ship-umbrella%}` |
| Final merge to `main` | N/A (already merged) | User-triggered after `all-shipped` |
| Required PROGRESS.md fields | `active_step`, `active_branch`, `last_iteration`, `shipped_count` | + `umbrella_branch:` |

See `process/LOOP-PROCESS.md` at the WORKSPACE root for the full process specification — or, when the workspace has none, the copy bundled with this skill at `references/LOOP-PROCESS.md` (with `references/WHY-LOOPS-STOP-AND-HOW-TO-FIX.md`) (sub-branch variant TBD; this skill is the de facto spec until that doc covers it).
