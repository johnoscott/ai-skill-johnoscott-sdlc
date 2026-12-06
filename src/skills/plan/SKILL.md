---
name: plan
description: Create and save a feature implementation plan with acceptance items. Use when the user invokes {%cmd plan%} on an active feature branch.
display_name: Plan Feature
short_description: Write a feature plan with acceptance checks
default_prompt: Use {%cmd plan%} to create an implementation plan.
manual: false
---

Generate an implementation plan for the current feature and save it to the changes directory.

**601 Phase 6 note:** the planning ledger (`changes/`) lives in the WORKSPACE repo
(`<workspace root>`), not in any child repo — run this from the workspace
root. The feature's actual code changes happen in one or more CHILD repos under `repo/app/*` /
`repo/lib/*`; the plan you write must say which.

**Steps to execute:**

1. Detect the current feature from the git branch name. The branch should be `feature/NNN-FEATURE-NAME`. Parse out `NNN` and `FEATURE-NAME`. If not on a feature branch, ask the user which feature this plan is for.

2. Read `changes/NNN-FEATURE-NAME/NNN.00-PROMPT.md` for context. Also read any existing plan files (`NNN.MM-*.md`) to understand prior planning. Read the PROMPT's `repos:` line if present (`{%cmd feature%}` records it, see {%skill feature%}) — it names every child repo this feature touches.

3. Determine the next MM number for plans: scan for files matching `NNN.MM-*.md` in the feature dir (excluding PROMPT and HISTORY files). Take the highest MM found and add 1. If none, MM = `01`.

4. Determine the plan name: use any name provided after `{%cmd plan%}`, otherwise derive a short slug from the feature name (e.g. `INITIAL-PLAN`). Convert to UPPERCASE and hyphenate spaces. Format: `NNN.MM-UPPERCASE-PLAN-TITLE.md` (e.g. `006.03-KEYBINDINGS-PLAN.md`).

5. **Determine which repo(s) this feature touches** — every child under `repo/app/*` / `repo/lib/*`
   whose code the plan will actually change (an app never depends on an app; a library never
   depends on an app; see `docs/WORKSPACE.md`). Prefer the PROMPT's `repos:` line if `{%cmd feature%}`
   already recorded one; otherwise derive it from the feature's scope and reconcile with the
   PROMPT (add a `repos:` line there if it's missing — `{%cmd feature%}`'s job, but don't leave the ledger
   silent on it). This is not paperwork: `fleet slot --libs` / `fleet lane --libs` (see
   {%skill fleet%}) reads exactly this to know which library worktrees a lane needs,
   and `Scripts/ship-gate` reads it to know which repos' gates (`make audit-resolved`, library
   clean+tagged+pushed) apply to this changeRef. Get it wrong and a slot silently builds against
   the wrong (or no) library worktree, or `{%cmd ship%}` checks the wrong set of repos.

6. **State the touched repo(s) near the top of the plan itself**, e.g.:
   ```
   Repos: repo/app/codecks, repo/lib/DeckKit
   ```
   so anyone reading the plan file alone (not just the PROMPT) knows where the work lands, and
   `{%cmd fleet%} accept present`'s `logDir` (always the WORKSPACE's `changes/NNN-*/`, never a child repo
   — see {%skill fleet%}) is understood as separate from where the CODE changes are.

{%if claude%}7. Use the **Plan subagent** (`subagent_type: Plan`) to think through the implementation. Pass it:{%elif codex%}7. Think through the implementation as the Codex orchestrator. For a substantial or ambiguous
   feature, delegate an independent planning/review pass to a Codex subagent (normally
   `gpt-5.6-terra` at medium effort) with:{%else%}7. Think through the implementation. For a substantial or ambiguous feature, delegate an
   independent planning/review pass to a subagent, when {%vendor%} offers one, with:{%endif%}
   - The feature prompt content
   - The touched repo(s) from step 5, and the current codebase context (relevant files) from each
   - Any specific focus from the user's message
{%if claude%}   The Plan agent will return a detailed step-by-step plan.{%else%}   Use the returned analysis as evidence, then write the final detailed step-by-step plan yourself.{%endif%}

8. **Every plan MUST include a `## Acceptance items` section** — the human-verification checklist
   this feature will be judged against, usable VERBATIM as the manifest for `{%cmd fleet%} accept present`
   (feature 364/F3). One line per checkable item (a plain list is fine — it becomes one manifest
   `items[]` entry each); phase the section (`### Phase 1`, `### Phase 2`, …) if the plan itself is
   phased, so each phase can be presented and resolved independently rather than all at once at the
   end. If the {%if claude%}Plan agent's output{%else%}planning pass{%endif%} doesn't include this section, add it yourself before writing the
   file — derive items from whatever the plan already calls out as "human smoke"/"manual smoke"/
   "user verifies" plus anything else only eyes-on-screen can confirm.

9. Write the plan output to `changes/NNN-FEATURE-NAME/NNN.MM-UPPERCASE-PLAN-TITLE.md` — in the
   WORKSPACE's `changes/` directory, regardless of which child repo(s) the plan targets.

10. Append a log entry to `changes/NNN-FEATURE-NAME/NNN.01-HISTORY.md` (create if needed):
   ```
   ## [PLAN] NNN.MM-UPPERCASE-PLAN-TITLE — <date>
   Generated plan: `NNN.MM-UPPERCASE-PLAN-TITLE.md`
   ```

11. Show the plan to the user and confirm readiness to implement.
