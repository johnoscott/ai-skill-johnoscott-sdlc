---
name: sync
description: Bring this workspace clone up to date the one sanctioned way — fetch + tags in the workspace and every child, fast-forward main, never a dirty tree or a feature branch, then status and the next feature number. Use when the user invokes {%cmd sync%}, at session start, or before {%cmd feature%} / {%cmd ship%}.
display_name: Sync Workspace
short_description: Fetch and fast-forward every repo in this clone
default_prompt: Use {%cmd sync%} to bring the workspace and every child up to date.
manual: false
---

Bring this clone up to date. Usage: `{%cmd sync%}` (default), `{%cmd sync%} --fetch-only` (look, don't move),
`{%cmd sync%} --no-number` (skip the feature-number scan).

> **Run this from the WORKSPACE root.** It is the ONE way to pull: do not write an ad-hoc
> `for r in repo/*/*; do git -C $r pull; done` loop — every clone that did invented a slightly
> different one, and the differences (tags not fetched, a dirty tree pulled over, a feature
> branch merged with main by accident) are exactly the bugs this exists to prevent.

**Steps to execute:**

1. Run it:
   ```bash
   make sync            # == python3 Scripts/workspace.py sync
   ```
   What it does, per repo (the workspace first, then every child in `workspace.yaml`):
   - `git fetch --tags --prune origin` — tags matter: a library's new tag is what an app's pin
     resolves against, and `make audit-resolved` reads it.
   - If `main` is checked out and the tree is clean and local main has nothing unpushed:
     `git pull --ff-only origin main`. Fast-forward only — it never merges or rebases.
   - If a feature branch is checked out: advances the local `main` REF (`fetch origin main:main`)
     and leaves the branch untouched. Your branch is not rebased for you; `main` is simply no
     longer stale when you do.
   - If the tree is dirty, or local main has unpushed commits: fetches, reports, moves nothing.
   Then it prints `make status` and the next feature number (`Scripts/feature-number --dry-run`).

2. Read the report. Every line is one of: `main pulled (N commits)`, `main current`,
   `local main advanced N`, or a **NOT pulled** line with the reason. A NOT-pulled line is
   yours to resolve by hand (commit/stash the dirty tree; push or rebase the unpushed main) —
   do not "fix" it with a `git reset` or a `pull --rebase` you did not read.

3. **After a library moved** (a `main pulled` line under `repo/lib/*`), the app that consumes it
   as a path dependency rebuilds against the new code on its next build — no pin bump needed in
   local mode. If a NEW TAG arrived and an app's pin should move, that is a feature's job, not
   sync's.

4. When to run it: at the start of a session; before `{%cmd feature%}` (the number scan is part of the
   report); before `{%cmd ship%}` (which fetches again, but a stale child is the usual reason a ship
   gate is red); after another clone tells you something merged.

**Never:** run it inside a slot worktree (it acts on the primary checkouts; slots rebase from the
primary's `main` via `make slot`), or pass it a child path (it is workspace-wide by design).
