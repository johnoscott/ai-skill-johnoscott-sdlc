---
name: backlog
description: Manage the controlled project backlog. Use when the user invokes {%cmd backlog%} to add, complete, list, or reconcile deferred work in BACKLOG.md.
display_name: Backlog
short_description: Maintain the controlled project backlog
default_prompt: Use {%cmd backlog%} to manage deferred project work.
manual: false
---

Manage the controlled backlog in `BACKLOG.md` (WORKSPACE repo root — 601 Phase 6 moved the
planning ledger up from `repo/app/codecks`; run this from the workspace root
`<workspace root>`). The backlog is now PRODUCT-level, spanning every child
repo under `repo/app/*` / `repo/lib/*`, not just one app — an item may name the repo it concerns
(step 3 below). The `gh issue create` calls below therefore target the WORKSPACE's own GitHub repo
(`johnoscott/deck-factory`), not a child repo's. Usage:

- `{%cmd backlog%} add [NNN] <description>` — append a new TODO item (auto-numbered `NNN.Bx`), create a
  GitHub issue for it, and set it to "Backlog" on the board (feature 466)
- `{%cmd backlog%} done <NNN.Bx>` — mark an item DONE and close its linked GitHub issue
- `{%cmd backlog%} list` (or `{%cmd backlog%}` with no args) — show the backlog

**Invariants — enforce these on every operation:**

- Items are numbered **`NNN.Bx`**: `NNN` = the instigating feature (`changes/NNN-*`), `Bx` = a
  per-feature sequence (`B1`, `B2`, …).
- New items are **always appended to the END** of the `## Items` list. **Never** reorder or insert.
- Status is a checkbox: `- [ ]` TODO / `- [x]` DONE. **Never delete** an item — closing flips the box
  and appends ` — DONE YYYY-MM-DD`.

**Steps to execute:**

1. **Ensure the file exists.** If `BACKLOG.md` is missing, create it with this skeleton:
   ```
   # Backlog

   Controlled backlog of deferred / someday-maybe work, managed via the **`{%cmd backlog%}`** skill.

   <copy the same Rules block that already lives in BACKLOG.md>

   ## Items
   ```

2. **Parse the subcommand** from the arguments: the first token is `add`, `done`, or `list`. If no
   arguments, default to `list`.

3. **`add [NNN] <description>`:**
   - Determine `NNN`: if the first argument after `add` is a bare feature number (matches `^\d+[a-z]*$`),
     use it and treat the rest as the description. Otherwise derive `NNN` from the current git branch
     (`feature/NNN-*`). If neither yields a feature number, ask the user which feature instigated it.
     *(Number-allocation exception, active 2026-08-31: features are filling the 500s while 600 stands
     reserved — see {%skill feature%} step 2a. A 5xx instigator is normal; never bump one toward 600+.)*
   - Compute the next `Bx`: scan `BACKLOG.md` for existing `**NNN.B<n>**` entries with that `NNN`, take
     the highest `<n>`, add 1 (start at `B1` if none).
   - **May name the repo it concerns.** The backlog is product-level across every child repo now
     (`repo/app/*`, `repo/lib/*`), not scoped to one app — if the description clearly concerns one
     repo, say so in the item line (step 3's append format below has a `(repo: <name>)` slot); leave
     it off for anything workspace-wide (tooling, ledger, cross-repo process).
   - **Create a GitHub issue for the item (feature 466), in the WORKSPACE repo.** 601 Phase 6 moved
     the ledger up, so the issue is created against `johnoscott/deck-factory` — run `gh` from the
     workspace root (the normal case) or pass `--repo johnoscott/deck-factory` explicitly if invoked
     from elsewhere. Humanize the description into a natural title (title case, concise, no
     change-number suffix — backlog items aren't scheduled yet):
     ```bash
     gh issue create --repo johnoscott/deck-factory --title "<Humanized Title>" --body "<one-paragraph summary from the description. Backlog item NNN.Bx — not yet scheduled; tracked in BACKLOG.md.>"
     ```
     Parse the issue number `M` from the printed URL. If `gh` fails (no remote, unauthenticated),
     tell the user and still record the item in `BACKLOG.md` without an issue link rather than
     blocking.
   - **Set the issue to "Backlog" on the board when configured.** Shared workflow config is now at
     the WORKSPACE's `.claude/github-project.json` (`{"owner", "number"}`) — read it relative to the
     workspace root. If it is absent, keep the issue link, skip the board move, and report that no
     board is configured. Otherwise resolve every ID at runtime (add `--repo johnoscott/deck-factory`
     to `gh issue`/`gh project item-add` calls if not already run from the workspace root):
     ```bash
     OWNER=$(python3 -c "import json;print(json.load(open('.claude/github-project.json'))['owner'])")
     NUM=$(python3 -c "import json;print(json.load(open('.claude/github-project.json'))['number'])")
     gh project item-add "$NUM" --owner "$OWNER" --url <issue-url> --format json    # idempotent; returns the item id
     gh project view "$NUM" --owner "$OWNER" --format json                          # .id → PROJECT_ID
     gh project field-list "$NUM" --owner "$OWNER" --format json --limit 200        # Status field id + option ids (avoids the 30-result default truncation)
     gh project item-edit --id <ITEM_ID> --project-id <PROJECT_ID> --field-id <STATUS_FIELD_ID> --single-select-option-id <BACKLOG_OPTION_ID>
     ```
     Match the option by normalized name (our board's live option is "Backlog"). If the token
     lacks the `project` scope, tell the user to run {%if claude%}`! gh auth refresh -s project`{%else%}`gh auth refresh -s project`{%endif%} and continue
     without blocking.
   - Append a single line to the END of the `## Items` list:
     `- [ ] **NNN.Bx** — <description> ([#M](<issue-url>)) (from <context>)`
     — or, without an issue (the `gh` fallback above): `- [ ] **NNN.Bx** — <description> (from <context>, no issue)`
     where `<context>` is the branch/feature or a short note of where it came from. If a repo was
     named (above), append it too: `(from <context>, repo: DeckKit)`.
   - Report the new id (e.g. "Added **310.B1**"), the issue number/URL (or "no issue"), and its
     board status.
   - Remind the user: when the item is picked up, `{%cmd feature%} <NAME> i<M>` starts a feature against
     the existing issue (moves it to "In Progress" and removes this bullet from `BACKLOG.md` —
     see {%skill feature%} step 2b).

4. **`done <NNN.Bx>`:**
   - Find the item line whose id is `**NNN.Bx**`. Flip `- [ ]` → `- [x]` and append ` — DONE <today's date YYYY-MM-DD>`.
   - Leave the line in place (do not move or delete it). If the id isn't found, warn and stop.
   - **If the line has a linked `#M` (feature 466), close the issue**: `gh issue close M --repo
     johnoscott/deck-factory --comment "Closed via {%cmd backlog%} done NNN.Bx"`. If `gh` fails, tell the
     user and still flip the checkbox — the local record must not block on a remote call.
   - **Note — done-flips at ship time**: a backlog item that GRADUATES into a feature (via
     `{%cmd feature%} <NAME> i<M>`) already has its bullet REMOVED at graduation time (step 2b of
     {%skill feature%}), so there is nothing left in `BACKLOG.md` for `{%cmd backlog%} done` to flip. Its
     issue closes automatically when that feature ships (`{%cmd ship%}`'s `Closes #M` on merge — see
     {%skill ship%} step 6/7), and the board's own automation moves it to "Done" — no separate
     `{%cmd backlog%} done` call is needed or possible for a graduated item. `{%cmd backlog%} done` above is
     only for items that reach completion WITHOUT ever becoming a tracked feature.

5. **`list` (or no args):**
   - Print the `## Items` section. If the user passed `todo` / `open`, filter to `- [ ]` items only;
     if `done`, filter to `- [x]`.

6. Keep edits minimal and append-only; preserve the file's existing header/Rules block verbatim.
