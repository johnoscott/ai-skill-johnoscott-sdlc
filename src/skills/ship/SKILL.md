---
name: ship
description: Ship the current feature — gate it (pushed, accepted, project gates green), write the CHANGELOG entry, bump the version, open the pull request, wait for CI, merge, archive the ledger and close the issue; in a workspace, every repo it touches in dependency order. Use when the user invokes {%cmd ship%} or {%cmd ship%} force.
display_name: Ship Feature
short_description: Merge an accepted feature and return to main
default_prompt: Use {%cmd ship%} to release the current accepted feature.
manual: true
scripts: [ledger.py, board.py, board_template.html]
---

Ship the current feature. Usage: `{%cmd ship%}`, or `{%cmd ship%} force` (see the gate).

**The owner typing {%cmd ship%} is the go-ahead to merge.** Never merge for a feature the owner has not shipped
this way.

**The script.** `LEDGER` stands for `uv run <this skill's folder>/scripts/ledger.py`. Run it from anywhere in the
repo or workspace, and add `--json` to read its results.

**Hooks.** A project can hand a step to its own tooling. Before a step marked *(hook: X)*, run
`LEDGER cmd X --n NNN [--repo R]`. If it prints a command, run that from the ledger root instead of the built-in
step, and read its report the same way. If it prints nothing, do the built-in step.

**Steps to execute:**

1. **Where, and which feature.**
   - Run `LEDGER where --json`; work from the ledger root.
   - The ledger repo must be on `feature/NNN-*`; if not, say so and stop.
   - `NNN` is the leading number token only: `feature/467-i12-FOO` gives `467`, `257a-X` gives `257a`.
   - **The linked issue `M`** is the `iM` segment of the slug, else the `GitHub issue: #M` line in
     `changes/<slug>/NNN.00-PROMPT.md`, else there is none.

2. **Commit what's outstanding.**
   - Run `git status` in the ledger repo and, in a workspace, in each child carrying the branch.
   - Commit leftover work (`wip: final cleanup`) and push it, or ask the user to.
   - Never `git reset`, stash or rebase a tree you haven't read.

3. **The gate** *(hook: gate)*. Run `LEDGER gate NNN`; for `{%cmd ship%} force`, run `LEDGER gate NNN --force`.
   It blocks (exit 1) when:
   - the feature's branch or its `changes/` folder is missing;
   - any repo carrying the branch has uncommitted files, or commits it hasn't pushed;
   - a `gates:` command from `sdlc.yaml` fails;
   - an item under `## Acceptance items` in the feature's plans is still `- [ ]`.

   Read the blocks to the user, and stop on any of them.

   **The acceptance rule.**
   - An open item needs **the owner's own word**.
   - An agent never ticks the owner's items, and doesn't count the {%cmd ship%} itself, or an earlier "sounds
     good", as acceptance.
   - If the owner says an item passes, tick it and record their words beside it.

   **Force.** `force`, or the owner replying "force" after seeing the block, gets past open acceptance items
   **only**. Nothing gets past a failing gate command, a dirty tree or an unpushed branch: fix those. On a forced
   ship:
   - add `shipped by force YYYY-MM-DD — verdict outstanding` under each open item;
   - start the final report with **FORCED SHIP — <what was skipped>**.

   In a workspace, the gate's `touched` list is the fan-out plan. A child whose branch has no commits ahead of
   its default branch is skipped, as the gate says.

4. **The fan-out** *(hook: ship)*. If a `ship` hook is set, it does steps 5–9: run it with the feature number,
   relay its report, and stop. Otherwise carry on.

5. **CHANGELOG and version.**
   - **CHANGELOG.** In `CHANGELOG.md` at the ledger root (create it if missing), add an entry at the top in the
     Keep a Changelog style: `## [X.Y.Z] — YYYY-MM-DD — NNN Feature Name` (no version if the project isn't
     versioned), with `Added` / `Changed` / `Fixed` lines.
     - Write it from the plan and history. It should say what a user gets, not which files moved.
   - **Version.** When `version` is set and the version wasn't claimed at feature start, run `LEDGER bump`
     *(hook: version_claim)* for the repo, or each versioned app child.
     - It is a no-op when the branch is already ahead of origin.
   - Commit both and push.

6. **PR, CI, merge.** For the repo (in a workspace, for each child, in the order below):
   - **PR.**
     - Find an existing one first: `gh pr list --head feature/<slug> --state all`.
     - Otherwise run `gh pr create`, with the title `feat: <slug> (vX.Y.Z)`. For the body, use the plan's summary
       and the CHANGELOG entry, then `Closes #M`.
     - Move the board item to **In Review**, matching the option by name.
   - **CI.** Run `gh pr checks <N> --watch`. "No checks reported" for a few seconds after a push is not green:
     wait and look again.
     - A red check is fixed on the branch and pushed, never bypassed.
   - **Merge.**
     - Run `gh pr merge <N> --merge --delete-branch`. A draft PR needs `gh pr ready` first.
     - A conflict stops the ship: merge the default branch in (`git merge origin/<default>`), resolve, push,
       and run {%cmd ship%} again. Never resolve it blind.
   - **A merge counts only when GitHub says so.** Poll `gh pr view <N> --json mergedAt,state` for up to 30 s,
     then check that the branch's head commit is on the default branch.
     - Exit code 0 from `gh pr merge` is not proof.
     - Nothing after a merge runs until it is proven.

   **In a workspace, the order matters:**
   1. **Libraries first.**
      - Test (`LEDGER cmd test --repo <lib>`), merge, then tag the next `vX.Y.Z` on the merged default branch.
      - Push that tag alone, never `--tags`.
      - A library whose branch changes no shipped code (CI or docs only) merges untagged.
   2. **Apps next.**
      - Re-pin the libraries just tagged, if the app pins them, then PR, CI and merge as above.
      - A child PR's body says `Refs <owner/ws>#M`. Only the workspace PR says `Closes`, so the issue closes
        once.
   3. **The workspace last.** Its PR carries the CHANGELOG and the ledger, and records what the children did.

7. **Archive and records.** On the default branch, after the merge:
   - Run `git pull --ff-only`.
   - Run `LEDGER archive` to move old, finished `changes/` folders away. Commit and push if it moved any.
   - If a `board/` exists, finish its milestones linked to this feature. Use the board script (see {%skill board%}):
     `uv run <this skill's folder>/scripts/board.py feature-done NNN --source "merge <sha>"`, then `… board.py render`
     and commit `board/`.

8. **Close.**
   - The merge's `Closes #M` closes the issue; check with `gh issue view M`, and close it by hand if it didn't.
   - The project board's own automation usually moves the item to **Done**. If not, set it, matching the option
     by name.
   - Board and `gh` failures are reported, never blocking.

9. **Back to the default branch.** In each repo that shipped, check out the default branch and pull, then run
   `{%cmd sync%}`.

10. **Report.** In a few lines:
    - the version and the CHANGELOG heading;
    - each repo's PR URL, and the `mergedAt` time that proved its merge;
    - in a workspace, the library tags;
    - what was archived;
    - the issue closed;
    - anything skipped, and why.

    A forced ship leads with the FORCED line.

**Running it again is safe.** An existing PR is reused, a merged PR is not merged again, a version already ahead
is not bumped, and an existing CHANGELOG entry stands. After fixing a stop, run {%cmd ship%} again.
