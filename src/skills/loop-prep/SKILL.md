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
scripts: [ledger.py]
---

Set up the loop folder for the current feature, from its plan. Run after `{%cmd plan%}` has written a plan whose
body breaks into a sequence of mergeable steps. Usage: `{%cmd loop-prep%}` (regular loop: each step ships to the
default branch) or `{%cmd loop-prep%} sub-branched` (umbrella loop: each step ships into the umbrella branch).

**The script.** `LEDGER` stands for `uv run <this skill's folder>/scripts/ledger.py`; add `--json` to read the
result. `LEDGER where --json` gives the shape (`repo` or `workspace`), the ledger root, the children and the
configured commands; `LEDGER number` gives the next free feature number.

**Where things live.** `changes/` and `loops/` are at the **ledger root** (the repo's top folder, or the
workspace root). In a plain repo the code is in the same repo. In a workspace the code is in a child repo, the
loop's **target**: the first repo on the umbrella feature's `repos:` line (in `changes/NNN-*/NNN.00-PROMPT.md`),
else `workspace.yaml`'s `default_repo`. Record it in `COMMON-CONTEXT.md` (`target: <child path>`) so every tick
knows where to build, test and commit without working it out again.

**Steps to execute:**

1. **Find the feature.** `git branch --show-current` at the ledger root must be `feature/NNN-FEATURE-NAME`. If
   not, ask which feature this loop is for.

2. **Find the latest plan.** In `changes/NNN-FEATURE-NAME/`, take the `NNN.MM-*.md` with the highest `MM`,
   excluding `NNN.00-PROMPT.md` and `NNN.01-HISTORY.md`. If there is none, stop: run `{%cmd plan%}` first.

3. **Read the plan in full** and find its step list ("Sequencing", "Steps", "Milestones", "Implementation
   order", or `### Step N — <title>` headings). If there is no clear list, stop and ask for one. If there are
   several (code and docs, say), prefer the one marked "Sequencing" or "Implementation order"; if still
   unclear, ask.

4. **Check for an existing loop.** If `loops/NNN-FEATURE-NAME/` exists, ask before overwriting: never silently
   replace `STEPS.md`, `PROGRESS.md`, `COMMON-CONTEXT.md` or `ITERATION-LOG.md`.

5. **Classify each step** (see `references/WHY-LOOPS-STOP-AND-HOW-TO-FIX.md`):
   - **auto-verifiable**: the build, the tests and whatever the agent can run or inspect show it works;
   - **needs-human-check**: correctness is something only a person can judge (layout, animation, hover and
     drag behaviour, look and feel).

   If any step needs a human check, say so and offer: **split** it into a code-and-tests step plus a separate
   check outside the loop, or **accept the stops** (the loop halts at that step for the owner). Record the
   choice as the verification policy in `COMMON-CONTEXT.md`.

6. **Allocate step slugs.**
   - **Regular loop**: steps take the next free numbers, `NNN+1-STEP-NAME`, `NNN+2-STEP-NAME`, … starting from
     `LEDGER number` (it checks `changes/` and every remote, so it sees other clones' work). The numbers are
     **provisional**: `{%cmd loop-next%}` takes a fresh number if one has been used in the meantime. Say so in
     `STEPS.md`.
   - **Sub-branched loop**: steps take letters under the umbrella's number, `NNNa-STEP-NAME` … `NNNz-STEP-NAME`
     (26 at most). No sequential numbers are spent, and the steps sort together in `changes/`. The umbrella
     itself keeps `NNN-NAME`, with no letter.
   - If the plan already names step slugs, use them: the plan is authoritative.

7. **Create `loops/NNN-FEATURE-NAME/`** with four files:

   **`STEPS.md`**: one row per step. Columns `#`, `Status` (⏳ pending), `Feature slug`, `Check`
   (auto / human), `Scope` (one line), `Est`, `Depends`. Add a "Numbering" note (the scheme in use, and that
   regular numbers are provisional) and a status legend (⏳ pending / 🟡 active / ✅ shipped / 🚫 blocked).

   **`PROGRESS.md`**: a machine-readable top section, then one paragraph per step:
   ```
   - **active_step**: (none — loop not yet started)
   - **active_branch**: (none)
   - **umbrella_branch**: feature/NNN-FEATURE-NAME      (sub-branched loops only)
   - **last_iteration**: (none)
   - **shipped_count**: 0 of N
   ```

   **`COMMON-CONTEXT.md`**: what every step's `{%cmd plan%}` reads, so steps don't re-derive the same decisions.
   From the plan:
   - **Where things live**: the source plan, and any roadmap, audit or supporting docs it cites.
   - **Target**: `target: .` in a plain repo; in a workspace, the child path (see above).
   - **Commands**: build, test and run, from `LEDGER cmd build|test|run --repo <target>`. If none is
     configured, write down the ones the plan or the repo's own docs use, or ask; don't guess.
   - **Locked decisions (do not re-open)**: verbatim from the plan's decisions or constraints.
   - **Conventions**: file layout, test folders, naming, in the target.
   - **Test scaffolding**: shared harnesses and fixtures, and the narrow test commands for one area.
   - **Verification policy**: from step 5.
   - **Must not break**: anything the plan marks as critical.
   - **Known unknowns**: the plan's open questions, marked "flag, don't guess".
   - Last line: anything not covered here, read the source plan.

   **`ITERATION-LOG.md`**: a one-line header saying each tick appends to it.

8. **Log it** in `changes/NNN-FEATURE-NAME/NNN.01-HISTORY.md`:
   ```markdown
   ## [LOOP-PREP] NNN-FEATURE-NAME — <date>
   Loop folder `loops/NNN-FEATURE-NAME/`, N steps from `NNN.MM-PLAN-TITLE.md`. Target: <path>.
   Slugs: <NNN+k sequential | NNN<a-z> under the umbrella>. Start with `{%loop loop-next%}`
   (or `{%loop loop-next-sub-branch%}`).
   ```

9. **Report**: the loop folder, the target, the variant, the step count and slugs (e.g. "8 steps, 187 to 194"
   or "8 steps, 187a to 187h"), and any step that needs a human check. For a regular loop, the umbrella ships
   first with `{%cmd ship%}` (the loop folder lands on the default branch), then `{%loop loop-next%}` starts
   it. For a sub-branched loop, the umbrella stays open throughout; `{%loop loop-next-sub-branch%}` starts it.
   If the plan is thin (fewer than three steps, or no estimates), say so, so the owner can fill it out first.

**Hard rules:**

- Never overwrite a loop folder without the owner's yes.
- Never invent steps the plan doesn't have: if it is incomplete, stop and ask.
- Once created, the loop folder is the source of truth for loop state: edit `STEPS.md`, `PROGRESS.md` and
  `COMMON-CONTEXT.md` there, not by re-running `{%cmd loop-prep%}`.

The full process is in `process/LOOP-PROCESS.md` at the ledger root if the project keeps one, else the copy
bundled with this skill at `references/LOOP-PROCESS.md` (with `references/WHY-LOOPS-STOP-AND-HOW-TO-FIX.md`).
