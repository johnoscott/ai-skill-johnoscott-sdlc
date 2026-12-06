---
name: backlog
description: Manage the controlled project backlog. Use when the user invokes {%cmd backlog%} to add, complete, list, or reconcile deferred work in BACKLOG.md.
display_name: Backlog
short_description: Maintain the controlled project backlog
default_prompt: Use {%cmd backlog%} to manage deferred project work.
manual: false
scripts: [ledger.py]
---

Manage the controlled backlog in `BACKLOG.md` at the **ledger root**: the repo's top folder, or in a workspace
the workspace root. Usage:

- `{%cmd backlog%} add [NNN] <description>`: append a TODO item (`NNN.Bx`), open a GitHub issue for it, and set
  it to "Backlog" on the project board when there is one
- `{%cmd backlog%} done <NNN.Bx>`: mark an item done and close its issue
- `{%cmd backlog%} list [todo|done]` (or no arguments): show the backlog

**The script.** `LEDGER` stands for `uv run <this skill's folder>/scripts/ledger.py`, run from anywhere in the
repo or workspace; add `--json` to read the result. Run `LEDGER where --json` first: it gives the ledger root
(`root`), the shape (`repo` or `workspace`), the GitHub repo for issues (`github.repo`, with `github.issues`)
and the project board (`github.project`: `owner` and `number`, or null).

**Invariants, on every operation:**

- Items are numbered **`NNN.Bx`**: `NNN` is the feature that instigated it (`changes/NNN-*`), `Bx` a
  per-feature sequence (`B1`, `B2`, …). `000` is for items with no feature.
- New items are **always appended to the end** of `## Items`. Never reorder or insert: the order is history.
- Status is a checkbox, `- [ ]` TODO / `- [x]` DONE. **Never delete** an item: closing flips the box and
  appends ` — DONE YYYY-MM-DD`.

**Steps:**

1. **Make sure the file exists.** If `BACKLOG.md` is missing, create it:
   ```
   # Backlog

   Controlled backlog of deferred / someday-maybe work, managed with {%cmd backlog%}.

   **Rules:** items are numbered `NNN.Bx` (`NNN` = the instigating feature, `Bx` = its sequence); new items
   go at the end, never reordered; status is a checkbox, and items are never deleted — closing flips the box
   and appends ` — DONE YYYY-MM-DD`.

   ## Items
   ```

2. **Parse the subcommand:** `add`, `done` or `list`; no arguments means `list`.

3. **`add [NNN] <description>`:**
   - **`NNN`:** if the first word after `add` is a bare feature number (`^\d+[a-z]*$`), use it and treat the
     rest as the description. Otherwise take it from the current branch (`feature/NNN-*`). Neither: ask which
     feature it came from (or use `000`).
   - **`Bx`:** the highest existing `**NNN.B<n>**` for that `NNN`, plus 1 (`B1` if none).
   - **The issue** (skip when `github.issues` is false or there is no `github.repo`). Turn the description
     into a short title-case title, with no feature number (it isn't scheduled yet):
     ```bash
     gh issue create --repo <github.repo> --title "<Title>" --body "<one-paragraph summary. Backlog item NNN.Bx — not yet scheduled; tracked in BACKLOG.md.>"
     ```
     Take the issue number `M` from the URL it prints. If `gh` fails (missing, signed out, no remote), say so
     and record the item without an issue: the backlog never waits on a remote.
   - **The board**, when `github.project` is set (otherwise keep the issue and say no board is set up).
     Resolve every id at run time:
     ```bash
     gh project item-add <number> --owner <owner> --url <issue-url> --format json      # idempotent; gives the item id
     gh project view <number> --owner <owner> --format json                           # .id → PROJECT_ID
     gh project field-list <number> --owner <owner> --format json --limit 200         # Status field + option ids
     gh project item-edit --id <ITEM_ID> --project-id <PROJECT_ID> --field-id <STATUS_FIELD_ID> --single-select-option-id <BACKLOG_OPTION_ID>
     ```
     Match the option by name, ignoring case, spaces and hyphens ("Backlog"). If the token lacks the
     `project` scope, tell the user to run {%if claude%}`! gh auth refresh -s project`{%else%}`gh auth refresh -s project`{%endif%} and carry on.
   - **Append one line** at the end of `## Items`:
     `- [ ] **NNN.Bx** — <description> ([#M](<issue-url>)) (from <context>)`, or without an issue
     `- [ ] **NNN.Bx** — <description> (from <context>, no issue)`. `<context>` is the branch or a few words on
     where it came from.
   - **In a workspace**, when the item plainly concerns one child repo, name it: `(from <context>, repo: <name>)`.
     Leave it off for anything workspace-wide.
   - Report the id, the issue (or "no issue") and its board status, and remind the user that
     `{%cmd feature%} <NAME> i<M>` starts a feature from the issue, which removes the bullet (the item becomes that feature).

4. **`done <NNN.Bx>`:**
   - Find the `**NNN.Bx**` line; flip `- [ ]` to `- [x]` and append ` — DONE <YYYY-MM-DD>`. Leave it in
     place. If the id isn't there, say so and stop.
   - If it links an issue `#M`, close it: `gh issue close M --repo <github.repo> --comment "Closed via backlog done NNN.Bx"`.
     If `gh` fails, say so; the checkbox still flips.
   - An item that became a feature has no bullet left to flip: its issue closes when that feature
     ships ({%cmd ship%} writes `Closes #M`). `done` is only for items finished without becoming a feature.

5. **`list`:** print `## Items`; `todo`/`open` shows only `- [ ]`, `done` only `- [x]`.

6. Keep edits minimal and append-only; keep the header and rules block word for word.
