---
name: quick
description: The small-change loop (feature 563) — implement a small change directly on the release's rolling umbrella, targeted tests, push, CI in parallel with the owner's look; no per-change issue or acceptance list. Use when the user invokes {%cmd quick%} or asks for a small fix.
display_name: Quick Change
short_description: A small change in 3-5 minutes on the release umbrella
default_prompt: Use {%cmd quick%} to make a small change directly on the release umbrella branch.
manual: true
---

The small-change loop (feature 563, owner ruling 2026-09-23: "i want 3-5 mins"). Usage:
`{%cmd quick%} <what to change>` — or `{%cmd quick%} open <VERSION>` to open a release's rolling umbrella.

> **Run this from the WORKSPACE root.** It applies only to a SMALL change: one repo, no change to a
> persisted format, no library, no new dependency, roughly under 100 lines. Anything larger is a
> `{%cmd feature%}`. The point is that the orchestrator does the work itself — a lane's cold start alone
> is 8–15 minutes, and the whole loop here is meant to take 3–5.

**Steps to execute:**

1. **Find the umbrella.** The current release's umbrella is the newest `changes/NNN-*-FIXES/` dir
   (branch `feature/NNN-<VERSION>-FIXES`, e.g. `feature/564-0.2.x-FIXES`). If there is none, or
   the owner said `open`, claim one with `{%cmd feature%} <VERSION>-FIXES --repos <app>` — one issue for
   the whole batch, `NNN.00-PROMPT.md` says "rolling umbrella for small fixes to <VERSION>"; the
   app branch is opened and `Scripts/feature-bump` claims the next version. Then open a DRAFT PR for the app branch at once (`gh pr create --draft`): CI triggers on
   `pull_request`, not on pushes to a feature branch, so without it a `{%cmd quick%}` push runs no CI
   (measured on the first one). That is the only bookkeeping a batch ever pays.
2. **Work on it directly.** Check the app's primary checkout out on the umbrella (`git -C
   repo/app/<app> checkout feature/NNN-…`; if it is on another feature's branch that is not yet
   shipped, use a fleet slot instead — never edit someone else's working tree). Make the change
   yourself. No sub-agent.
3. **Verify the small way.** `make -C repo/app/<app> dev` (warm: ~12 s) for anything visible, and
   ONLY the affected suite: `make -C repo/app/<app> test FILTER=<Suite>` (10–20 s). Do NOT run the
   full gates — CI is the independent full run.
4. **Commit and push.** `fix(NNN): <what>` (or `feat(…)`), trailer as usual, `git push`. CI's
   `gates` job starts on m1b (~3 min) **in parallel** with step 5. Never wait on it before step 5.
5. **The owner looks** at the running dev build if the change is visible. Say what to look at in
   one line. Record nothing in an acceptance list — a visual item that needs a recorded verdict
   belongs in a `{%cmd feature%}`.
6. **Stamp the time** with `Scripts/quick-stamp start "<what>"` at the request, `pushed <sha>`, `green`,
   `looked`, then `report` — it appends one line to the OPEN umbrella's `NNN.01-HISTORY.md`, so the
   loop's speed stays measured, not assumed. It finds that file on WHATEVER branch holds it (570 —
   it used to glob the working tree and, with the workspace on `main`, wrote nowhere): the working
   tree when you are on the umbrella; the worktree that has it checked out; otherwise a
   no-checkout commit onto the umbrella branch (local or origin, never one already on `main`). It
   prints where the line landed; with no open umbrella it says so, exits 1 and keeps the stamps.
7. **Shipping is the umbrella's, not the change's.** When the owner says ship (or on the daily
   canary cadence), `{%cmd ship%}` fans the umbrella out once: CHANGELOG lines come from the commit
   subjects (`Scripts/ship` scaffolds them; the prose is one sentence per fix), the app version
   was claimed at step 1, CI is already green on the head. A red CI on the umbrella is fixed on
   the umbrella before the ship, never bypassed.

**What this deliberately skips, and why it is safe:** no per-change issue (the batch has one), no
acceptance list (the owner looked at it live), no double gate run (CI is the second run), no
lane (the change is small enough to read in a diff). The umbrella is still a feature: it has a
number, a branch in every repo it touches, a HISTORY, and it ships through `{%cmd ship%}` with every
gate. Only the per-change ceremony is gone.
