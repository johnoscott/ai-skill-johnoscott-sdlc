# Backlog

Controlled backlog of deferred / someday-maybe work, managed via the **`/sdlc:backlog`** skill.

**Rules (do not break — the `/backlog` skill enforces these):**

- Each item is numbered **`NNN.Bx`** — `NNN` is the feature (`changes/NNN-*`) that **instigated**
  it; `Bx` is a per-feature backlog sequence (`B1`, `B2`, …).
- New items are **always appended to the END** of the _Items_ list — never reordered or inserted.
- Status is a checkbox: `- [ ]` = **TODO**, `- [x]` = **DONE**. Items are **never deleted** — closing
  flips the box and appends ` — DONE YYYY-MM-DD`, leaving the item in place for history.

## Items

- [ ] **000.B1** — Arbitrary metadata on artefacts: a free-form `meta:` map per artefact in `artefacts.yaml` (e.g. `status: draft`, `owner: ux`), carried into the published record, searchable in the viewer, and each key offered as a timeline Tracks dimension with its values as filter pills ([#2](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/2)) (from artefacts-timeline-board, after the tracks feature)
