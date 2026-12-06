---
name: roadmap
description: Maintain and reconcile the strategic project roadmap. Use when the user invokes {%cmd roadmap%} to inspect, add, complete, or review roadmap items.
display_name: Roadmap
short_description: Maintain and reconcile the product roadmap
default_prompt: Use {%cmd roadmap%} to review product direction.
manual: false
scripts: [ledger.py]
---

Manage **`ROADMAP.md`** at the ledger root: the direction layer above {%cmd backlog%}. Its main job is
**reconciling**: keeping the roadmap honest against what actually shipped (`CHANGELOG.md`, `changes/NNN-*`), the
backlog (`BACKLOG.md`) and the feature in progress.

**The script.** `LEDGER` stands for `uv run <this skill's folder>/scripts/ledger.py`, run from anywhere in the
repo or workspace; add `--json` to read the result. `LEDGER where --json` gives the ledger root (`root`), where
these files live, and the shape.

Usage:

- `{%cmd roadmap%}`: show the roadmap, then reconcile and report any drift.
- `{%cmd roadmap%} add [Now|Next|Later|<Theme>] <description>`: add an item under a horizon or theme.
- `{%cmd roadmap%} done <item text or keyword>`: mark an item shipped.
- `{%cmd roadmap%} review` (or `sync`): reconcile fully and apply the edits once confirmed.

**Invariants:**

- The roadmap holds **themes and multi-feature directions**. Single deferred items belong in `BACKLOG.md`;
  detail of the work in progress belongs in its `changes/NNN-*`. Don't copy backlog items here: raise a
  *theme* only when several backlog or feature items point the same way.
- Sections: **`## Now`** (in flight or just shipped), **`## Next`** (committed), **`## Later`** (exploring), then
  standing theme sections (e.g. "Performance", "Accessibility"). Keep the header block.
- Shipped items are **marked, not deleted**: prefix `✅ ` and note the feature and version that delivered it,
  e.g. `(042, v1.4.0)`, so the file shows the trajectory.
- Add at the end of a section; don't reorder, except that `done`/`review` moves a shipped item up to `Now`.

**Steps:**

1. **Make sure the file exists.** If `ROADMAP.md` is missing, create it with a short header (what it is, how it
   relates to {%cmd backlog%} and `changes/`, the horizon legend) and the three empty horizon sections.

2. **Parse the subcommand:** `add`, `done`, `review`/`sync`, or none (show and reconcile).

3. **Show and reconcile (default):**
   - Print the roadmap.
   - Read the latest `changes/NNN-*` folders, the top `CHANGELOG.md` entries, the current branch
     (`feature/NNN-*`) and `BACKLOG.md`. **In a workspace**, also check the feature's branch in the children
     its `repos:` line names: one repo may have merged before another.
   - Report briefly:
     - **Shipped but still listed as future:** `Next`/`Later` items a recent feature or changelog entry
       delivered; suggest `{%cmd roadmap%} done`.
     - **Themes to raise:** recurring backlog or feature themes not on the roadmap; suggest `Next`/`Later`.
     - **You are here:** where the current branch sits on the roadmap.
   - Suggest only; don't edit unless the user confirms or used `review`.

4. **`add [section] <description>`:** if the first word names a section (`Now`/`Next`/`Later` or an existing
   theme heading, any case), add it there; otherwise under `## Next`. A new theme name creates its section.
   Append one bullet at the end of the section and say where it went.

5. **`done <item>`:** find the matching bullet (ask if more than one matches). Prefix `✅ `, append
   `(NNN, vVERSION)` from the current branch or the latest changelog entry (ask if unclear), and move it up to
   `## Now` if it was under `Next` or `Later`. Never delete.

6. **`review` / `sync`:** reconcile as in step 3, show a one-line summary of the edits, and apply them once
   confirmed. Keep edits minimal and within the conventions.

Keep the header block and theme sections intact; only the horizon sections churn.
