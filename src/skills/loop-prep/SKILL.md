---
name: loop-prep
description: Prepare a feature plan for iterative loop execution, including dependencies and verification. Use when the user invokes {%cmd loop-prep%}.
display_name: Prepare Loop
short_description: Prepare a feature plan for iterative work
default_prompt: Use {%cmd loop-prep%} to prepare the next implementation loop.
manual: false
bundle:
- LOOP-PROCESS.md
- WHY-LOOPS-STOP-AND-HOW-TO-FIX.md
---

Set up the loop working directory for the current feature, derived from its plan. Run after `{%cmd plan%}` produces an implementation plan whose body decomposes into a sequence of mergeable steps. Usage: `{%cmd loop-prep%}` (regular loop — each step ships to `main`) or `{%cmd loop-prep%} sub-branched` (umbrella loop — each step ships to the umbrella branch, not `main`).

**Workspace vs target repo (601 Phase 6).** This session runs from the workspace root
(`<workspace root>`). `changes/NNN-FEATURE-NAME/` and the plan it holds are WORKSPACE
paths (that's where `{%cmd feature%}` and `{%cmd plan%}` write today). The loop dir this skill creates,
`loops/NNN-FEATURE-NAME/`, is ALSO a workspace path — write new loops at the workspace root.
**Note for the executing agent:** as of this move, no loop dir exists at the workspace root yet;
every existing one still lives at `repo/app/codecks/loops/NNN-*/` (pre-601). Before creating a new
one, check both `loops/NNN-FEATURE-NAME/` (workspace root) and
`repo/app/codecks/loops/NNN-FEATURE-NAME/` for a clash — the "already exists" check in step 4
below must look in both locations. The umbrella/step features' own code changes happen in a TARGET
REPO (default `repo/app/codecks`) named by the feature's `repos:` line
(`changes/NNN-FEATURE-NAME/NNN.00-PROMPT.md`, written by `{%cmd feature%}`) — record that repo in
`COMMON-CONTEXT.md`'s build/test section (step 6 below) so every step's `{%cmd plan%}` and `{%cmd loop-next%}*`
tick knows where to run `swift build`/`swift test`/`make dev` without re-deriving it.

**Steps to execute:**

1. **Detect the current feature.** Run `git branch --show-current`. The branch must be `feature/NNN-FEATURE-NAME`. If not, ask the user which feature this loop is for. This check runs wherever the umbrella branch was opened for this feature — normally the workspace, since that is where `{%cmd feature%}` claims the number; if the umbrella also has a target-repo branch of the same name (it should, per `{%cmd feature%}` step 6b), that's expected and not a conflict.

2. **Find the latest plan.** In `changes/NNN-FEATURE-NAME/` (workspace path), locate plan files matching `NNN.MM-*.md` excluding `NNN.00-PROMPT.md` and `NNN.01-HISTORY.md`. Pick the one with the highest MM number. If none exists, stop and tell the user to run `{%cmd plan%}` first.

3. **Read the plan in full.** Identify its step-list section — typically titled "Sequencing", "Steps", "Milestones", "Implementation order", or numbered headings like `### Step N — <title>`. If no clear step list is present, stop and ask the user to add one to the plan (or provide one inline).

4. **Check whether a loop dir for this feature already exists.** Look in BOTH `loops/NNN-FEATURE-NAME/` (workspace root) and `repo/app/codecks/loops/NNN-FEATURE-NAME/` (the pre-move location). If either exists, ask whether to overwrite — never silently clobber `STEPS.md` / `PROGRESS.md` / `COMMON-CONTEXT.md` / `ITERATION-LOG.md`. Always create NEW loop dirs at the workspace root (`loops/NNN-FEATURE-NAME/`), even when overwriting one found in the old location.

5. **Pre-allocate step feature slugs.** Two slug schemes depending on loop variant:

   - **Regular loop** (default — each step ships to `main` via `{%cmd loop-next%}`): scan `changes/` (workspace root; this is where feature numbers are allocated post-601) for the highest existing `NNN-*` directory; first step is highest + 1, subsequent steps increment by one. Resulting slugs: `NNN+1-STEP-NAME`, `NNN+2-STEP-NAME`, … Numbers are *provisional* — if the user ships a non-loop feature before the loop runs, `{%cmd loop-next%}` re-resolves at execution time (prefer `Scripts/feature-number` over a hand-rolled scan, since it also checks every remote). Mention the provisional nature in `STEPS.md`.

   - **Sub-branched loop** (invoked as `{%cmd loop-prep%} sub-branched` — each step ships to the umbrella via `{%cmd loop-next-sub-branch%}`): step slugs are umbrella-relative alphabetic suffixes. For umbrella `NNN-UMBRELLA-NAME`, steps become `NNNa-STEP-NAME`, `NNNb-STEP-NAME`, … through `NNNz-STEP-NAME` (max 26 steps). NO sequential `NNN+k` allocation — sub-step features live under the umbrella's number. This is preferred for sub-branched loops because it (i) makes umbrella membership obvious from the slug, (ii) doesn't burn sequential feature numbers needed for standalone features, and (iii) groups all step dirs together alphabetically when listing `changes/`.

   **Pick the variant up-front.** When invoked as `{%cmd loop-prep%} sub-branched`, use the umbrella-relative scheme. Otherwise default to the sequential `NNN+k` scheme. If the plan body itself names step slugs in the umbrella-relative form (e.g. it says "step 1 = `257a-FOO`"), prefer the plan's slugs — the plan is authoritative.

6. **Create the loop directory** at `loops/NNN-FEATURE-NAME/` (workspace root) with these four files:

   **`STEPS.md`** — ordered table of step features.
   - One row per step from the plan.
   - Columns: `#`, `Status` (⏳ pending), `Feature slug` (`NNN+k-STEP-NAME-FROM-PLAN` for regular, or `NNN<a-z>-STEP-NAME-FROM-PLAN` for sub-branched), `Scope` (one-line summary), `Est`, `Depends`.
   - Add a "Numbering note" section explaining the slug scheme in use (regular: sequential `NNN+k`; sub-branched: umbrella-relative `NNN<a-z>`) and any provisional caveats. For sub-branched, also note that the umbrella's own `NNN` does NOT get an alphabetic suffix — only the steps do.
   - Add a "Status legend" at the bottom (⏳ pending / 🟡 active / ✅ shipped).

   **`PROGRESS.md`** — cursor + per-step narrative.
   - Top section (machine-parseable):
     - `active_step: (none — loop not yet kicked off)`
     - `active_branch: (none)`
     - `last_iteration: (none)`
     - `shipped_count: 0 of N` (where N is the step count).
   - Narrative section: one paragraph per step with status + scope.

   **`COMMON-CONTEXT.md`** — shared context every step's `{%cmd plan%}` ingests so steps don't re-derive the same decisions. Extract from the plan:
   - **Where things live** — links to the source plan, mega-plan / roadmap if present, audit / probes / supporting docs the plan references (workspace paths unless the plan itself names a target-repo file).
   - **Target repo(s)** — the feature's `repos:` line (from `NNN.00-PROMPT.md`), or the single repo the plan's scope implies if `{%cmd feature%}` hasn't run yet for the umbrella. Default `repo/app/codecks` when the plan doesn't say. This is what every step's `{%cmd loop-next%}*` tick reads to know where `swift build`/`swift test`/`make dev` run.
   - **Architectural decisions (locked — do NOT re-litigate)** — pull verbatim from any "Locked decisions" / "Architecture decisions" / "Constraints" section of the plan.
   - **File-path conventions** — package layout, test dirs, README locations, IN THE TARGET REPO.
   - **Test scaffolding** — reusable harness/factory references, test-command slices.
   - **Build / test commands** — project-specific (e.g. `swift build`, `make dev`), and explicitly note they run in the target repo, not the workspace.
   - **Stdout / wire / safety discipline** — anything specifically marked as critical-do-not-violate in the plan.
   - **Known unknowns** — the plan's "Open questions" list, marked as "flag rather than guess".
   - **Naming consistency** — wire-level / argv / commit-tag conventions.
   - End with a pointer to the source plan for "anything not covered above".

   **`ITERATION-LOG.md`** — empty seed file with a one-line header noting it is appended each `{%cmd loop-next%}` (or `{%cmd loop-next-sub-branch%}`) tick.

7. **Append a history entry** to `changes/NNN-FEATURE-NAME/NNN.01-HISTORY.md` (workspace path):

   ```markdown
   ## [LOOP-PREP] NNN-FEATURE-NAME — <date>
   Generated loop dir at `loops/NNN-FEATURE-NAME/` (workspace root) with N steps from
   plan `NNN.MM-PLAN-TITLE.md`. Target repo: <repo path>. <slug scheme summary — sequential NNN+k
   OR umbrella-relative NNN<a-z>>. Run `{%loop loop-next%}` (or
   `{%loop loop-next-sub-branch%}` for sub-branched) to kick off step 1.
   ```

8. **Report to the user.** Show:
   - Path to the loop dir (workspace root).
   - Target repo the steps will build/test/commit in.
   - Loop variant (regular or sub-branched).
   - Step count + slug list (e.g. regular: "8 steps allocated as 187 through 194"; sub-branched: "8 steps allocated as 187a through 187h").
   - For regular: reminder that the umbrella feature should `{%cmd ship%}` first (the loop dir lands on `main`), then `{%loop loop-next%}` kicks off.
   - For sub-branched: reminder that the umbrella stays alive across every step; the user invokes `{%loop loop-next-sub-branch%}` to kick off.
   - If the plan was sparse (e.g. fewer than 3 steps, or steps without estimates), flag the gap so the user can refine the plan before kicking off.

**Hard rules:**

- Never overwrite an existing loop dir (workspace root OR the pre-move `repo/app/codecks/loops/` location) without explicit user confirmation.
- Never invent steps not present in the plan — if the plan is incomplete, stop and ask the user to update it.
- The loop dir is the single source of truth for loop state going forward; once created, edits to STEPS.md / PROGRESS.md / COMMON-CONTEXT.md happen in the loop dir, not by re-running `{%cmd loop-prep%}`.
- If the plan has multiple step-list sections (e.g. one for code, one for docs), prefer the one explicitly marked as "Sequencing" or "Implementation order"; if ambiguous, ask the user.

See `process/LOOP-PROCESS.md` at the WORKSPACE root for the full process specification — or, when the workspace has none, the copy bundled with this skill at `references/LOOP-PROCESS.md` (with `references/WHY-LOOPS-STOP-AND-HOW-TO-FIX.md`).
