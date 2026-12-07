---
name: diary
description: Post a daily diary entry to DIARY.md (at the ledger root) — built from recent activity, or from the user's text; adds to today's entry if one exists. Use when the user invokes {%cmd diary%} or asks for a diary entry.
display_name: Diary
short_description: Post today's diary entry from recent activity
default_prompt: Use {%cmd diary%} to write today's diary entry from recent activity.
manual: false
scripts: [ledger.py]
---

Post a diary entry to `DIARY.md` at the ledger root (the repo's top folder, or in a workspace the workspace root).
Usage: `{%cmd diary%}` (build today's entry from recent activity) or `{%cmd diary%} <text>` (post that text, tidied into
the diary's style, under today's date). If today already has an entry, add to it.

**The script.** `LEDGER` stands for `uv run <this skill's folder>/scripts/ledger.py`, run from anywhere in the repo or
workspace; add `--json` to read the result. `LEDGER where --json` gives the ledger root (`root`) and the shape.

> **Work at the ledger root.** The owner typing `{%cmd diary%}` IS the go-ahead: write, commit and push without
> asking. **An agent that runs this skill on its own** (no owner typing it) writes and commits, and pushes only when the
> owner said so in this session, only on the default branch (`main`), never on a branch that has no upstream. The
> diary is plain language for the owner, never a re-dump of commit messages. Use the file tools (Read,
> Edit, Write) for the file; shell only for `git`, one plain command per call, literal paths (no wildcards, chains or
> heredocs).

**The file's shape:**
- A short header (kept verbatim), then entries **newest first**, each `## YYYY-MM-DD (Weekday)` in the owner's
  local date.
- An entry reads like the owner's "where are we at" answer:
  - **Shipped / Done**: releases with versions, live changes with where they are.
  - **Running**: work still under way.
  - **Waiting on the owner**: numbered, each with the exact next action, e.g. say "send".
  - **Waiting on time**.
  - **Decisions and rulings**: the owner's words where they matter.
  - **Backlog added**: a table of item, issue and what.
- Commit hashes, file paths and issue numbers are fine. Internal jargon isn't. Australian/British spelling.

**Steps to execute:**

1. **Find today's date** (local) and Read `DIARY.md`. If the file is missing, create it with the header from the
   existing one in git history, or a two-line header saying what the diary is.
2. **Decide: new entry or add to today's.**
   - If a `## <today>` heading exists, **add to it**. Append a `### Later: <short title>` subsection (or `### <HH:MM>
     update`) at the end of today's entry with only what is NEW since that entry's last text. Never rewrite or
     reorder what is already there, except to tick off a "Waiting on the owner" item that has since happened (strike
     it through with `~~…~~` and add "— done").
   - Otherwise insert a new `## <today> (<Weekday>)` entry **above** the previous newest entry.
3. **The content.**
   - **`{%cmd diary%} <text>`**: use the owner's text as the substance, lightly tidied into the diary's style, with nothing
     invented. Add facts only to make it precise (a version, an issue number, a path).
   - **`{%cmd diary%}` alone**: build the entry from recent activity since the last diary text:
     - this conversation;
     - `git log --since=<last entry's date>` in the repo, and in a workspace in each child that moved (`LEDGER status`
       lists them), one plain git command per repo;
     - CHANGELOG headings added;
     - BACKLOG items added or done;
     - `changes/NNN-*` features opened or shipped;
     - releases (`gh release list`, new tags);
     - anything the owner is waiting on.

     Prefer outcomes over activity: "1.4.0 is released: exports now keep their folders", not "ran the release
     script".
   - **Be honest:** what failed, what was rolled back, what is untested.
4. **Write it with Edit or Write.** Then, from the ledger root, `git add DIARY.md`, `git commit -m "diary: <date> — <short gist>"` with the
   session's co-author trailers, and `git push`, each as its own command. Commit on whatever branch the ledger repo is
   on. Never push a branch with no upstream (`git rev-parse @{u}` fails): commit, and say the push is left to
   the owner. An agent running this on its own pushes only as the note above allows.
5. **Report** in two or three lines: whether a new entry was written or today's was added to, and the gist. Don't
   paste the whole entry back.

**Also:** the auto-logging Stop hook, when installed, writes per-feature `NNN.01-HISTORY.md`. The diary is the cross-feature,
human-readable day view, and complements it rather than replacing it.
