---
name: sync
description: Bring this clone up to date the one sanctioned way — fetch with tags in the repo (and, in a workspace, every child), fast-forward the default branch where safe, never touch a dirty tree or move a feature branch, then report and give the next feature number. Use when the user invokes {%cmd sync%}, at session start, or before {%cmd feature%} / {%cmd ship%}.
display_name: Sync
short_description: Fetch and fast-forward every repo in this clone
default_prompt: Use {%cmd sync%} to bring this clone up to date.
manual: false
scripts: [ledger.py]
---

Bring this clone up to date. Usage: `{%cmd sync%}`, `{%cmd sync%} --fetch-only` (look, don't move), or
`{%cmd sync%} --no-number` (skip the feature-number scan).

**The script.** `LEDGER` stands for `uv run <this skill's folder>/scripts/ledger.py`, run from anywhere in the
repo or workspace; add `--json` to read the result.

This is the **one** way to pull. Don't write an ad-hoc pull loop: hand-rolled ones skip tags, pull over a dirty
tree or merge `main` into a feature branch by accident, which is exactly what this avoids.

**Steps:**

1. **The project's own command first:** `LEDGER cmd sync`. If it prints a command, run that from the ledger
   root instead of step 2, and read its report the same way.

2. **Run it:** `LEDGER sync` (with `--fetch-only` or `--no-number` if asked). For each repo (in a workspace,
   the workspace first, then each child in `workspace.yaml`):
   - `git fetch --tags --prune origin`; tags matter, since releases and pins are named by them.
   - On the default branch, clean, nothing unpushed: fast-forward it. It never merges or rebases.
   - On another branch: move the local default-branch ref forward if that's a fast-forward, and leave the
     checked-out branch alone. Your branch isn't rebased for you; `main` just stops being stale.
   - A dirty tree or unpushed commits on the default branch: fetch, report, move nothing.

3. **Read the report.** One line per repo:
   - `main pulled (N commits)`, or `main current`;
   - `on <branch>; local main advanced N`, or `on <branch>; local main current`;
   - `NOT pulled: <reason>` (uncommitted files, unpushed commits, diverged, fetch failed). These are the
     user's to resolve by hand: commit or stash, push, or rebase knowingly. Never "fix" one with a
     `git reset` or a `pull --rebase` you haven't read through.
   - `not cloned`: a workspace child missing on disk.

   It ends with the **next feature number**, the same scan {%cmd feature%} uses. An `unreachable` remote means
   that number is unverified: say so.

4. **In a workspace:** when a library moved, an app that depends on it may need its own refresh step before it
   builds against the new code; that's the app's command (`LEDGER cmd <name> --repo <app>`), not sync's. A new
   library tag that an app should pin is a feature's job.

5. **When to run it:** at the start of a session; before {%cmd feature%} (the number scan is in the report);
   before {%cmd ship%} (a stale repo is the usual reason a gate is red); after hearing that something merged.

Show the user the report lines that matter (anything pulled, anything NOT pulled, the next number); don't paste
the whole thing when every line says current.
