---
name: plan
description: Create and save a feature implementation plan with acceptance items, or explain the approach without writing one. Use when the user invokes {%cmd plan%} on an active feature branch.
display_name: Plan Feature
short_description: Write a feature plan with acceptance checks
default_prompt: Use {%cmd plan%} to create an implementation plan.
manual: false
scripts: [ledger.py]
---

Write an implementation plan for the current feature and save it in the feature's `changes/` folder. Usage:
`{%cmd plan%} [PLAN-TITLE] [focus…]`, or `{%cmd plan%} explain [focus…]` to describe the approach in the reply
without writing a file or a history entry (for a quick look before committing to a plan).

**The script.** `LEDGER` stands for `uv run <this skill's folder>/scripts/ledger.py`, run from anywhere in the
repo or workspace; add `--json` to read the result. `LEDGER where --json` gives the ledger root (`root`), where
`changes/` lives, and the shape (`repo` or `workspace`).

**In a workspace:** `changes/` is at the workspace root, but the code lives in the child repos it lists. The
plan must say which children it changes (steps 5 and 6).

**Steps:**

1. **The feature.** The branch should be `feature/NNN-FEATURE-NAME` (or `feature/NNN-iM-FEATURE-NAME`); `NNN` is
   the leading number. Not on a feature branch: ask which feature the plan is for.

2. **Read** `changes/<slug>/NNN.00-PROMPT.md` and any earlier plans (`NNN.MM-*.md`) for context. In a workspace,
   read the PROMPT's `repos:` line if it has one ({%cmd feature%} writes it).

3. **The next `MM`.** `00` is the prompt and `01` the history, so plans start at `02`: take the highest `MM`
   among the folder's `NNN.MM-*.md` files and add 1 (at least `02`).

4. **The file name:** the title given after `{%cmd plan%}`, else a short one from the feature (`INITIAL-PLAN`),
   in upper case with hyphens: `NNN.MM-PLAN-TITLE.md` (e.g. `006.03-KEYBINDINGS-PLAN.md`).

5. **In a workspace: the repos it touches.** Every child whose code the plan will change, by its path in
   `workspace.yaml`. Start from the PROMPT's `repos:` line; otherwise work it out from the scope, and add the
   line to the PROMPT if it's missing. Shipping reads it to know which repos to gate and in which order, so a
   wrong list ships the wrong set.

6. **In a workspace: say so at the top of the plan**, e.g. `Repos: <app path>, <library path>`, so the plan
   file alone says where the work lands.

{%if claude%}7. Use the **Plan subagent** (`subagent_type: Plan`) to think the implementation through, and pass it
   this session's model (don't leave the model unnamed). Give it:{%elif codex%}7. Think the implementation through as the Codex orchestrator. For a substantial or ambiguous
   feature, delegate an independent planning or review pass to a Codex subagent with:{%else%}7. Think the implementation through. For a substantial or ambiguous feature, delegate an independent
   planning or review pass to a subagent, when {%vendor%} offers one, with:{%endif%}
   - the feature prompt;
   - the relevant files (in a workspace, from each touched repo);
   - any focus the user gave.
{%if claude%}   It returns a step-by-step plan.{%else%}   Use what comes back as evidence, then write the final step-by-step plan yourself.{%endif%}

8. **Every plan has a `## Acceptance items` section:** the checklist a person uses to judge the feature, one
   checkable `- [ ]` line each. {%cmd ship%}'s gate refuses while any is unticked, so make each one
   something a person can actually check. Phase it (`### Phase 1`, `### Phase 2`, …) when the plan is
   phased, so each phase can be accepted on its own. If the {%if claude%}Plan agent's output{%else%}planning pass{%endif%} has none, add
   it yourself: whatever the plan calls a manual or human check, plus anything only eyes on the running
   result can confirm.

9. **Explain mode stops here:** give the approach, the files it would touch and the acceptance items in the
   reply, and write nothing. Otherwise write the plan to `changes/<slug>/NNN.MM-PLAN-TITLE.md`.

10. **Log it** in `changes/<slug>/NNN.01-HISTORY.md` (create it if needed):
    ```
    ## [PLAN] NNN.MM-PLAN-TITLE — <date>
    Generated plan: `NNN.MM-PLAN-TITLE.md`
    ```

11. Show the plan and ask whether to start implementing.
