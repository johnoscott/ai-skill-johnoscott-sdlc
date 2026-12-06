---
name: roadmap
description: Maintain and reconcile the strategic project roadmap. Use when the user invokes {%cmd roadmap%} to inspect, add, complete, or review roadmap items.
display_name: Roadmap
short_description: Maintain and reconcile the product roadmap
default_prompt: Use {%cmd roadmap%} to review product direction.
manual: false
---

Manage the strategic **`ROADMAP.md`** (WORKSPACE repo root — 601 Phase 6 moved the planning
ledger up from `repo/app/codecks`; run this from the workspace root
`<workspace root>`) — the *direction* layer above the granular `{%cmd backlog%}`.
The skill's distinguishing job is **reconciliation**: keep the roadmap honest against what's
actually shipped (the WORKSPACE's `CHANGELOG.md` / `changes/NNN-*`), the controlled backlog
(`BACKLOG.md`, also at the workspace root), and the active feature branch — which may now span
the workspace AND one or more child repos under `repo/app/*` / `repo/lib/*` (a feature's branch
name is shared across all of them; see `docs/WORKSPACE.md`).

Usage:

- `{%cmd roadmap%}` (no args) — show the roadmap, then run a **reconcile** pass against the
  current plan/context and report any drift.
- `{%cmd roadmap%} add [Now|Next|Later|<Theme>] <description>` — add a roadmap item under a
  horizon or theme section.
- `{%cmd roadmap%} done <item-text-or-keyword>` — mark a roadmap item shipped.
- `{%cmd roadmap%} review` (alias `sync`) — full reconciliation pass with concrete proposed
  edits, applied on confirmation.

**Invariants — enforce on every operation:**

- The roadmap is the **strategic** layer: themes + multi-feature directions. Granular
  deferred items belong in `BACKLOG.md` via `{%cmd backlog%}`; in-flight detail belongs in
  the active feature's `changes/NNN-*`. **Do not duplicate backlog items here** —
  promote a *theme* up only when several backlog/feature items point the same way.
- Section shape: horizon sections **`## Now`** (in flight / just shipped),
  **`## Next`** (committed direction), **`## Later`** (exploring), then standing theme
  sections (e.g. Identity & branding, Other models). Keep the header/intro block.
- Shipped items are **marked, not deleted**: prefix with `✅ ` and annotate the
  delivering version/feature (e.g. `(317, v0.2.312)`), so the file shows trajectory.
- Append within a section; don't reorder existing items unless `done`/`review` is
  moving a shipped item from `Next` → `Now`.

**Steps to execute:**

1. **Ensure the file exists.** If `ROADMAP.md` is missing, create it with the header
   intro block (purpose, layering vs `{%cmd backlog%}` + `changes/`, the horizon legend) and
   the three empty horizon sections.

2. **Parse the subcommand** — first token is `add`, `done`, `review`/`sync`, or none.
   No args ⇒ **show + reconcile** (step 3).

3. **show + reconcile (default):**
   - Print the roadmap.
   - Reconcile against the current context, reading: the most recent `changes/NNN-*`
     dirs, the top `CHANGELOG.md` entries (both in the WORKSPACE), the current git branch
     (`feature/NNN-*` — check it in the workspace and, when a feature's `repos:` line names
     child repos, in those too, since a multi-repo feature's branch may have merged in one repo
     before another), and `BACKLOG.md`. Report, concisely:
     - **Shipped but still listed as future** — `Next`/`Later` items that a recent
       feature/CHANGELOG entry has delivered → suggest `{%cmd roadmap%} done`.
     - **Drift to promote** — recurring `BACKLOG.md` / feature themes not yet on the
       roadmap → suggest adding to `Next`/`Later`.
     - **You are here** — where the active branch (if any) sits on the roadmap.
   - Make suggestions only; don't edit unless the user confirms or used `review`.

4. **`add [section] <description>`:** if the first token after `add` names a section
   (`Now`/`Next`/`Later` or an existing theme header, case-insensitive), add under it;
   else default to `## Next`. Create the section if it's a new named theme. Append one
   bullet at the end of that section. Report where it landed.

5. **`done <item>`:** locate the roadmap bullet matching the text/keyword (confirm if
   ambiguous). Prefix `✅ `, append the delivering `(NNN, vVERSION)` derived from the
   current branch / latest CHANGELOG entry (ask if unclear), and — if it was under
   `## Next`/`## Later` — move it up to `## Now`. Never delete.

6. **`review` / `sync`:** do the full reconcile (step 3) and **apply** the proposed
   edits (mark shipped items ✅ + move to `Now`, add promoted themes) after a one-line
   confirmation summary. Keep edits minimal and within the section conventions.

Keep the header/intro block and standing theme sections intact; only the horizon
sections churn.
